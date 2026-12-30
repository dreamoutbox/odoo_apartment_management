from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.enums.lease_state import LeaseState
from ..models.enums.room_state import RoomState


@tagged("post_install", "-at_install")
class TestApartmentLease(TransactionCase):
    """Tests for apartment.lease non-overlap rules, lifecycle transitions, and room sync."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.room_a = cls.env["apartment.room"].create({
            "code": "L-101",
            "name": "Lease Room 101",
            "monthly_rent": 800.0,
        })
        cls.room_b = cls.env["apartment.room"].create({
            "code": "L-102",
            "name": "Lease Room 102",
            "monthly_rent": 900.0,
        })
        cls.tenant_one = cls.env["res.partner"].create({
            "name": "Tenant One",
            "email": "tenant1@example.com",
        })
        cls.tenant_two = cls.env["res.partner"].create({
            "name": "Tenant Two",
            "email": "tenant2@example.com",
        })

    def _create_lease(self, room, tenant, start, end, **extra):
        vals = {
            "room_id": room.id,
            "tenant_id": tenant.id,
            "start_date": start,
            "end_date": end,
        }
        vals.update(extra)
        return self.env["apartment.lease"].create(vals)

    def test_overlap_detection_modes(self):
        """Partial overlap, full containment, exact collision, and write overlap all fail."""
        base_lease = self._create_lease(
            self.room_a, self.tenant_one, date(2026, 2, 1), date(2026, 5, 31)
        )
        self.assertTrue(base_lease.name.startswith("LEASE/"))
        self.assertEqual(base_lease.monthly_rent, 800.0)

        # Exact collision
        with self.assertRaises(ValidationError):
            self._create_lease(self.room_a, self.tenant_two, date(2026, 2, 1), date(2026, 5, 31))

        # Partial overlap (starts before, ends inside)
        with self.assertRaises(ValidationError):
            self._create_lease(self.room_a, self.tenant_two, date(2026, 1, 15), date(2026, 2, 1))

        # Partial overlap (starts inside, ends after)
        with self.assertRaises(ValidationError):
            self._create_lease(self.room_a, self.tenant_two, date(2026, 5, 31), date(2026, 6, 30))

        # Full containment
        with self.assertRaises(ValidationError):
            self._create_lease(self.room_a, self.tenant_two, date(2026, 3, 1), date(2026, 4, 30))

        # Different room same dates succeeds
        other_room_lease = self._create_lease(
            self.room_b, self.tenant_two, date(2026, 2, 1), date(2026, 5, 31)
        )
        self.assertTrue(other_room_lease.exists())

        # Adjacent dates on same room succeed
        next_lease = self._create_lease(
            self.room_a, self.tenant_two, date(2026, 6, 1), date(2026, 12, 31)
        )
        self.assertTrue(next_lease.exists())

        # Editing non-overlapping lease to overlap raises ValidationError
        with self.assertRaises(ValidationError):
            next_lease.write({"start_date": date(2026, 5, 15)})

    def test_cancelled_and_early_terminated_reuse(self):
        """Cancelled leases and post-termination dates allow new leases on the same room."""
        lease1 = self._create_lease(
            self.room_a, self.tenant_one, date(2026, 1, 1), date(2026, 6, 30)
        )
        lease1.action_activate()
        self.assertEqual(self.room_a.state, RoomState.OCCUPIED)

        # Terminate early on Feb 15
        lease1.write({"termination_date": date(2026, 2, 15)})
        lease1.action_terminate()
        self.assertEqual(lease1.state, LeaseState.TERMINATED)
        self.assertEqual(self.room_a.state, RoomState.AVAILABLE)

        # Before Feb 16 still collides
        with self.assertRaises(ValidationError):
            self._create_lease(self.room_a, self.tenant_two, date(2026, 2, 15), date(2026, 4, 30))

        # Starting Feb 16 succeeds
        lease2 = self._create_lease(
            self.room_a, self.tenant_two, date(2026, 2, 16), date(2026, 4, 30)
        )
        lease2.action_cancel()
        self.assertEqual(lease2.state, LeaseState.CANCELLED)

        # Cancelled slot can be booked again, but resetting cancelled lease back to draft fails
        lease3 = self._create_lease(
            self.room_a, self.tenant_one, date(2026, 2, 16), date(2026, 4, 30)
        )
        self.assertTrue(lease3.exists())
        with self.assertRaises(ValidationError):
            lease2.action_reset_draft()

    def test_maintenance_room_blocks_activation(self):
        """Leases cannot be activated if the target room is in maintenance."""
        self.room_b.state = RoomState.MAINTENANCE
        lease = self._create_lease(
            self.room_b, self.tenant_one, date(2026, 1, 1), date(2026, 3, 31)
        )
        with self.assertRaises(UserError):
            lease.action_activate()
