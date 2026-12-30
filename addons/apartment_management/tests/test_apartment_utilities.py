from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from ..models.enums.billing_month import BillingMonth
from ..models.enums.meter_reading_state import MeterReadingState


@tagged("post_install", "-at_install")
class TestApartmentUtilities(TransactionCase):
    """Tests for utility settings, monthly custom rates, meter readings, and snapshots."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.room = cls.env["apartment.room"].create({
            "code": "U-201",
            "name": "Utility Room 201",
            "monthly_rent": 600.0,
            "initial_electricity_meter": 100.0,
            "initial_water_meter": 10.0,
        })
        cls.tenant = cls.env["res.partner"].create({
            "name": "Utility Tenant",
            "email": "utility_tenant@example.com",
        })
        cls.lease = cls.env["apartment.lease"].create({
            "room_id": cls.room.id,
            "tenant_id": cls.tenant.id,
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
        })
        cls.lease.action_activate()

    def _save_default_prices(self, electricity_price: float, water_price: float, due_days: int = 7):
        settings = self.env["res.config.settings"].create({
            "apartment_default_electricity_unit_price": electricity_price,
            "apartment_default_water_unit_price": water_price,
            "apartment_default_due_days": due_days,
        })
        settings.execute()

    def test_defaults_monthly_override_and_snapshot_lock(self):
        """Readings use Settings defaults unless overridden, and confirm locks snapshot prices."""
        self._save_default_prices(electricity_price=0.20, water_price=1.00)

        jan_reading = self.env["apartment.meter.reading"].create({
            "room_id": self.room.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.JANUARY,
            "electricity_curr": 150.0,
            "water_curr": 18.0,
        })
        # Initial meters carried over automatically
        self.assertEqual(jan_reading.electricity_prev, 100.0)
        self.assertEqual(jan_reading.water_prev, 10.0)
        self.assertEqual(jan_reading.electricity_usage, 50.0)
        self.assertEqual(jan_reading.water_usage, 8.0)
        self.assertAlmostEqual(jan_reading.electricity_fee, 10.0, places=2)
        self.assertAlmostEqual(jan_reading.water_fee, 8.0, places=2)
        self.assertAlmostEqual(jan_reading.total_utility_fee, 18.0, places=2)
        self.assertEqual(jan_reading.lease_id, self.lease)

        # Confirm January reading -> locks prices
        jan_reading.action_confirm()
        self.assertEqual(jan_reading.state, MeterReadingState.CONFIRMED)

        # Updating Settings afterwards must not alter confirmed January reading
        self._save_default_prices(electricity_price=0.40, water_price=2.00)
        self.assertAlmostEqual(jan_reading.electricity_unit_price, 0.20, places=4)
        self.assertAlmostEqual(jan_reading.total_utility_fee, 18.0, places=2)

        # Confirmed reading refuses edits until reset to draft
        with self.assertRaises(UserError):
            jan_reading.write({"electricity_curr": 200.0})

        # Create February draft reading -> carries over Jan curr readings & uses updated Settings
        feb_reading = self.env["apartment.meter.reading"].create({
            "room_id": self.room.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.FEBRUARY,
            "electricity_curr": 210.0,
            "water_curr": 23.0,
        })
        self.assertEqual(feb_reading.electricity_prev, 150.0)
        self.assertEqual(feb_reading.water_prev, 18.0)
        self.assertEqual(feb_reading.electricity_usage, 60.0)
        self.assertEqual(feb_reading.water_usage, 5.0)
        self.assertAlmostEqual(feb_reading.electricity_unit_price, 0.40, places=4)

        # Custom monthly utility rate overrides defaults and refreshes DRAFT reading automatically
        feb_rate = self.env["apartment.utility.rate"].create({
            "billing_year": 2026,
            "billing_month": BillingMonth.FEBRUARY,
            "electricity_unit_price": 0.50,
            "water_unit_price": 3.00,
        })
        self.assertEqual(feb_reading.utility_rate_id, feb_rate)
        self.assertAlmostEqual(feb_reading.electricity_fee, 30.0, places=2)
        self.assertAlmostEqual(feb_reading.water_fee, 15.0, places=2)
        self.assertAlmostEqual(feb_reading.total_utility_fee, 45.0, places=2)

        # Changing Feb rate still must NOT touch confirmed Jan reading
        self.assertAlmostEqual(jan_reading.total_utility_fee, 18.0, places=2)

    def test_reading_validation_and_uniqueness(self):
        """Reject backwards meter readings and duplicate (room, year, month) entries."""
        with self.assertRaises(ValidationError):
            self.env["apartment.meter.reading"].create({
                "room_id": self.room.id,
                "billing_year": 2026,
                "billing_month": BillingMonth.MARCH,
                "electricity_prev": 200.0,
                "electricity_curr": 150.0,
                "water_prev": 20.0,
                "water_curr": 25.0,
            })

        self.env["apartment.meter.reading"].create({
            "room_id": self.room.id,
            "billing_year": 2026,
            "billing_month": BillingMonth.MARCH,
            "electricity_curr": 250.0,
            "water_curr": 30.0,
        })
        with mute_logger("odoo.sql_db"), self.cr.savepoint(), self.assertRaises(IntegrityError):
            self.env["apartment.meter.reading"].create({
                "room_id": self.room.id,
                "billing_year": 2026,
                "billing_month": BillingMonth.MARCH,
                "electricity_curr": 260.0,
                "water_curr": 31.0,
            })
