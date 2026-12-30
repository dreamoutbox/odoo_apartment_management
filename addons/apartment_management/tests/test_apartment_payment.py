from datetime import date

from odoo import Command
from odoo.tests import TransactionCase, tagged

from ..models.enums.billing_month import BillingMonth
from ..models.enums.payment_tx_state import PaymentTxState


@tagged("post_install", "-at_install")
class TestApartmentPayment(TransactionCase):
    """Tests that online payment transactions reconcile apartment invoices to paid."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not cls.env.company.chart_template:
            cls.env["account.chart.template"].try_loading(
                "generic_coa", company=cls.env.company, install_demo=False
            )
        cls.bank_journal = cls.env["account.journal"].search(
            [("type", "=", "bank"), ("company_id", "=", cls.env.company.id)], limit=1
        )
        cls.payment_method = cls.env["payment.method"].with_context(active_test=False).search(
            [("code", "=", "card")], limit=1
        )
        if not cls.payment_method:
            cls.payment_method = cls.env["payment.method"].with_context(active_test=False).search([], limit=1)

        cls.provider = cls.env.ref("payment.payment_provider_stripe")
        cls.provider.write({
            "state": "test",
            "is_published": True,
            "journal_id": cls.bank_journal.id,
            "payment_method_ids": [Command.link(cls.payment_method.id)],
        })
        if not cls.payment_method.active:
            cls.payment_method.active = True
        has_line = cls.bank_journal.inbound_payment_method_line_ids.filtered(
            lambda l: l.payment_provider_id == cls.provider
        )
        if not has_line:
            pm = cls.env["account.payment.method"].search(
                [("code", "=", cls.provider.code), ("payment_type", "=", "inbound")], limit=1
            )
            if pm:
                cls.env["account.payment.method.line"].create({
                    "name": cls.provider.name,
                    "journal_id": cls.bank_journal.id,
                    "payment_method_id": pm.id,
                    "payment_provider_id": cls.provider.id,
                })

        cls.room = cls.env["apartment.room"].create({
            "code": "P-401",
            "name": "Payment Room 401",
            "monthly_rent": 1200.0,
            "initial_electricity_meter": 100.0,
            "initial_water_meter": 10.0,
        })
        cls.tenant = cls.env["res.partner"].create({
            "name": "Payment Tenant",
            "email": "pay_tenant@example.com",
        })
        cls.lease = cls.env["apartment.lease"].create({
            "room_id": cls.room.id,
            "tenant_id": cls.tenant.id,
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
        })
        cls.lease.action_activate()
        cls.env["apartment.utility.rate"].create({
            "billing_year": 2026,
            "billing_month": BillingMonth.MAY,
            "electricity_unit_price": 0.20,
            "water_unit_price": 1.00,
        })

    def test_payment_transaction_reconciles_apartment_bill(self):
        """Completing a payment.transaction creates account.payment and pays the apartment bill."""
        reading = self.env["apartment.meter.reading"].create({
            "room_id": self.room.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.MAY,
            "electricity_curr": 200.0,  # 100 kWh * 0.20 = 20.0
            "water_curr": 20.0,         # 10 m3 * 1.00 = 10.0
        })
        reading.action_confirm()
        bill = self.lease.create_monthly_bill(2026, BillingMonth.MAY, auto_post=True)
        self.assertAlmostEqual(bill.amount_total, 1230.0, places=2)
        self.assertEqual(bill.apartment_payment_tx_state, PaymentTxState.NONE)

        tx = self.env["payment.transaction"].create({
            "provider_id": self.provider.id,
            "payment_method_id": self.payment_method.id,
            "reference": "APT-TEST-TX-001",
            "operation": "online_direct",
            "amount": bill.amount_total,
            "currency_id": bill.currency_id.id,
            "partner_id": self.tenant.id,
            "invoice_ids": [Command.set([bill.id])],
        })
        tx._set_done()
        tx._post_process()

        self.assertTrue(tx.payment_id)
        self.assertAlmostEqual(tx.payment_id.amount, bill.amount_total, places=2)
        self.assertIn(bill.payment_state, ("paid", "in_payment"))
        self.assertAlmostEqual(bill.amount_residual, 0.0, places=2)
        self.assertEqual(bill.apartment_payment_tx_state, PaymentTxState.DONE)
        self.assertEqual(self.lease.payment_transaction_count, 1)
