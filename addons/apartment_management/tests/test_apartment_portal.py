from datetime import date

from odoo import Command
from odoo.tests import HttpCase, tagged

from ..models.enums.billing_month import BillingMonth


@tagged("post_install", "-at_install")
class TestApartmentPortal(HttpCase):
    """HTTP tests verifying tenant-scoped portal bills, Pay Now links, and payment history."""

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
        cls.provider = cls.env.ref("payment.payment_provider_stripe")
        cls.provider.write({
            "state": "test",
            "is_published": True,
            "journal_id": cls.bank_journal.id,
            "payment_method_ids": [Command.link(cls.payment_method.id)],
        })
        if not cls.payment_method.active:
            cls.payment_method.active = True

        portal_group = cls.env.ref("base.group_portal")
        cls.tenant_a_user = cls.env["res.users"].create({
            "name": "Portal Tenant A",
            "login": "portal_tenant_a",
            "password": "portal_tenant_a",
            "email": "tenant_a@example.com",
            "groups_id": [Command.set([portal_group.id])],
        })
        cls.tenant_b_user = cls.env["res.users"].create({
            "name": "Portal Tenant B",
            "login": "portal_tenant_b",
            "password": "portal_tenant_b",
            "email": "tenant_b@example.com",
            "groups_id": [Command.set([portal_group.id])],
        })

        cls.room_a = cls.env["apartment.room"].create({
            "code": "PT-101",
            "name": "Portal Room 101",
            "monthly_rent": 750.0,
            "initial_electricity_meter": 100.0,
            "initial_water_meter": 10.0,
        })
        cls.room_b = cls.env["apartment.room"].create({
            "code": "PT-102",
            "name": "Portal Room 102",
            "monthly_rent": 850.0,
            "initial_electricity_meter": 200.0,
            "initial_water_meter": 20.0,
        })

        cls.lease_a = cls.env["apartment.lease"].create({
            "room_id": cls.room_a.id,
            "tenant_id": cls.tenant_a_user.partner_id.id,
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
        })
        cls.lease_a.action_activate()

        cls.lease_b = cls.env["apartment.lease"].create({
            "room_id": cls.room_b.id,
            "tenant_id": cls.tenant_b_user.partner_id.id,
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
        })
        cls.lease_b.action_activate()

        cls.env["apartment.utility.rate"].create({
            "billing_year": 2026,
            "billing_month": BillingMonth.JUNE,
            "electricity_unit_price": 0.25,
            "water_unit_price": 1.50,
        })

        reading_a = cls.env["apartment.meter.reading"].create({
            "room_id": cls.room_a.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.JUNE,
            "electricity_curr": 140.0,  # 40 * 0.25 = 10
            "water_curr": 16.0,         # 6 * 1.50 = 9
        })
        reading_a.action_confirm()
        cls.bill_a = cls.lease_a.create_monthly_bill(2026, BillingMonth.JUNE, auto_post=True)

        reading_b = cls.env["apartment.meter.reading"].create({
            "room_id": cls.room_b.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.JUNE,
            "electricity_curr": 220.0,
            "water_curr": 24.0,
        })
        reading_b.action_confirm()
        cls.bill_b = cls.lease_b.create_monthly_bill(2026, BillingMonth.JUNE, auto_post=True)

        cls.tx_b = cls.env["payment.transaction"].create({
            "provider_id": cls.provider.id,
            "payment_method_id": cls.payment_method.id,
            "reference": "TENANT-B-TX-001",
            "operation": "online_direct",
            "amount": cls.bill_b.amount_total,
            "currency_id": cls.bill_b.currency_id.id,
            "partner_id": cls.tenant_b_user.partner_id.id,
            "invoice_ids": [Command.set([cls.bill_b.id])],
        })
        cls.tx_b._set_done()
        cls.tx_b._post_process()

        # Also pay bill_a with a second bill? Keep bill_a unpaid for Pay Now check, and add a May paid bill for tenant A!
        cls.env["apartment.utility.rate"].create({
            "billing_year": 2026,
            "billing_month": BillingMonth.JULY,
            "electricity_unit_price": 0.25,
            "water_unit_price": 1.50,
        })
        reading_a_paid = cls.env["apartment.meter.reading"].create({
            "room_id": cls.room_a.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.JULY,
            "electricity_curr": 160.0,
            "water_curr": 20.0,
        })
        reading_a_paid.action_confirm()
        cls.bill_a_paid = cls.lease_a.create_monthly_bill(2026, BillingMonth.JULY, auto_post=True)
        cls.tx_a = cls.env["payment.transaction"].create({
            "provider_id": cls.provider.id,
            "payment_method_id": cls.payment_method.id,
            "reference": "TENANT-A-TX-001",
            "operation": "online_direct",
            "amount": cls.bill_a_paid.amount_total,
            "currency_id": cls.bill_a_paid.currency_id.id,
            "partner_id": cls.tenant_a_user.partner_id.id,
            "invoice_ids": [Command.set([cls.bill_a_paid.id])],
        })
        cls.tx_a._set_done()
        cls.tx_a._post_process()

    def test_anonymous_redirected_to_login(self):
        """Unauthenticated visitors to portal apartment routes are redirected to login."""
        res_bills = self.url_open("/my/apartment/bills", allow_redirects=False)
        self.assertIn(res_bills.status_code, (302, 303))
        self.assertIn("/web/login", res_bills.headers.get("Location", ""))

        res_payments = self.url_open("/my/apartment/payments", allow_redirects=False)
        self.assertIn(res_payments.status_code, (302, 303))
        self.assertIn("/web/login", res_payments.headers.get("Location", ""))

    def test_tenant_portal_bills_payments_and_isolation(self):
        """Authenticated tenant sees own bills, Pay Now link, and payments, never other tenants'."""
        self.authenticate("portal_tenant_a", "portal_tenant_a")

        bills_res = self.url_open("/my/apartment/bills")
        self.assertEqual(bills_res.status_code, 200)
        self.assertIn(self.bill_a.name, bills_res.text)
        self.assertIn("PT-101", bills_res.text)
        self.assertNotIn(self.bill_b.name, bills_res.text)
        self.assertNotIn("PT-102", bills_res.text)

        detail_res = self.url_open(f"/my/apartment/bills/{self.bill_a.id}")
        self.assertEqual(detail_res.status_code, 200)
        self.assertIn("40.00", detail_res.text)
        self.assertIn(f"/my/invoices/{self.bill_a.id}", detail_res.text)
        self.assertIn("Pay Now", detail_res.text)

        other_detail = self.url_open(f"/my/apartment/bills/{self.bill_b.id}")
        self.assertEqual(other_detail.status_code, 404)

        payments_res = self.url_open("/my/apartment/payments")
        self.assertEqual(payments_res.status_code, 200)
        self.assertIn("TENANT-A-TX-001", payments_res.text)
        self.assertNotIn("TENANT-B-TX-001", payments_res.text)
