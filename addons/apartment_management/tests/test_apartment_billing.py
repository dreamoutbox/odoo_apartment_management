from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.enums.billing_month import BillingMonth
from ..models.enums.meter_reading_state import MeterReadingState


@tagged("post_install", "-at_install")
class TestApartmentBilling(TransactionCase):
    """Tests for single and batch monthly rent + utility invoice generation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not cls.env.company.chart_template:
            cls.env["account.chart.template"].try_loading(
                "generic_coa", company=cls.env.company, install_demo=False
            )
        cls.room = cls.env["apartment.room"].create({
            "code": "B-301",
            "name": "Billing Room 301",
            "monthly_rent": 1000.0,
            "initial_electricity_meter": 500.0,
            "initial_water_meter": 20.0,
        })
        cls.tenant = cls.env["res.partner"].create({
            "name": "Billing Tenant",
            "email": "billing_tenant@example.com",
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
            "billing_month": BillingMonth.APRIL,
            "electricity_unit_price": 0.25,
            "water_unit_price": 2.00,
        })

    def test_generate_post_duplicate_and_cancel_rebill(self):
        """Generate invoice with rent + utilities, block duplicates, and re-bill after cancel."""
        reading = self.env["apartment.meter.reading"].create({
            "room_id": self.room.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.APRIL,
            "electricity_curr": 600.0,  # 100 kWh * 0.25 = 25.0
            "water_curr": 30.0,         # 10 m3 * 2.00 = 20.0
        })

        # Unconfirmed draft reading blocks billing
        with self.assertRaises(UserError):
            self.lease.create_monthly_bill(2026, BillingMonth.APRIL)

        reading.action_confirm()
        wizard = self.env["apartment.generate.bills.wizard"].create({
            "billing_year": 2026,
            "billing_month": BillingMonth.APRIL,
            "auto_post": True,
        })
        action = wizard.action_generate_bills()
        bills = self.env["account.move"].search(action["domain"])
        self.assertEqual(len(bills), 1)
        bill = bills[0]

        self.assertEqual(bill.state, "posted")
        self.assertEqual(len(bill.invoice_line_ids), 3)
        self.assertAlmostEqual(bill.amount_total, 1045.0, places=2)
        self.assertEqual(reading.state, MeterReadingState.BILLED)
        self.assertEqual(reading.invoice_id, bill)

        # Duplicate bill for same lease & period fails
        with self.assertRaises(UserError):
            self.lease.create_monthly_bill(2026, BillingMonth.APRIL)
        with self.assertRaises(ValidationError):
            self.env["account.move"].create({
                "move_type": "out_invoice",
                "partner_id": self.tenant.id,
                "apartment_lease_id": self.lease.id,
                "apartment_room_id": self.room.id,
                "apartment_billing_year": 2026,
                "apartment_billing_month": BillingMonth.APRIL,
            })

        # Cancelling the invoice reverts reading back to confirmed and permits re-billing
        bill.button_draft()
        bill.button_cancel()
        self.assertEqual(bill.state, "cancel")
        self.assertEqual(reading.state, MeterReadingState.CONFIRMED)
        self.assertFalse(reading.invoice_id)

        rebill = self.lease.create_monthly_bill(2026, BillingMonth.APRIL, auto_post=True)
        self.assertEqual(rebill.state, "posted")
        self.assertAlmostEqual(rebill.amount_total, 1045.0, places=2)
        self.assertEqual(reading.state, MeterReadingState.BILLED)
        self.assertEqual(reading.invoice_id, rebill)

    def test_add_invoice_lines_wizard_from_customer_invoice(self):
        """Wizard on draft customer invoice populates rent and utility lines for selected tenant."""
        no_partner_inv = self.env["account.move"].create({"move_type": "out_invoice"})
        with self.assertRaises(UserError):
            no_partner_inv.action_open_add_apartment_lines_wizard()

        self.env["apartment.utility.rate"].create({
            "billing_year": 2026,
            "billing_month": BillingMonth.AUGUST,
            "electricity_unit_price": 0.30,
            "water_unit_price": 1.50,
        })
        reading = self.env["apartment.meter.reading"].create({
            "room_id": self.room.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.AUGUST,
            "electricity_curr": 550.0,  # 50 * 0.30 = 15.0
            "water_curr": 24.0,         # 4 * 1.50 = 6.0
        })

        draft_inv = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.tenant.id,
        })
        action = draft_inv.action_open_add_apartment_lines_wizard()
        self.assertEqual(action["res_model"], "apartment.add.invoice.lines.wizard")

        wiz_model = self.env["apartment.add.invoice.lines.wizard"].with_context(action["context"])
        wiz = wiz_model.create({
            "billing_year": 2026,
            "billing_month": BillingMonth.AUGUST,
        })
        self.assertEqual(wiz.lease_id, self.lease)

        # Draft reading blocks utility line creation
        with self.assertRaises(UserError):
            wiz.action_add_lines()

        reading.action_confirm()
        wiz.action_add_lines()

        self.assertEqual(draft_inv.apartment_lease_id, self.lease)
        self.assertEqual(draft_inv.apartment_room_id, self.room)
        self.assertEqual(draft_inv.apartment_billing_period, "2026-08")
        self.assertEqual(len(draft_inv.invoice_line_ids), 3)
        self.assertAlmostEqual(draft_inv.amount_total, 1021.0, places=2)
        self.assertEqual(reading.state, MeterReadingState.BILLED)
        self.assertEqual(reading.invoice_id, draft_inv)

        # Replace lines with rent-only for September (without needing a reading)
        sept_wiz = wiz_model.create({
            "billing_year": 2026,
            "billing_month": BillingMonth.SEPTEMBER,
            "include_rent": True,
            "include_utilities": False,
            "replace_existing_lines": True,
        })
        sept_wiz.action_add_lines()
        self.assertEqual(len(draft_inv.invoice_line_ids), 1)
        self.assertAlmostEqual(draft_inv.amount_total, 1000.0, places=2)
        self.assertEqual(draft_inv.apartment_billing_period, "2026-09")
