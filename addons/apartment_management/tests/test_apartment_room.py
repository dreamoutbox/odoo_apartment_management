from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from ..models.enums.room_state import RoomState
from ..models.enums.room_type import RoomType


@tagged("post_install", "-at_install")
class TestApartmentRoom(TransactionCase):
    """Tests for apartment.room constraints and role-based ACLs."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.staff_user = cls.env["res.users"].create({
            "name": "Apartment Staff Tester",
            "login": "apt_staff_room_test",
            "email": "apt_staff_room@example.com",
            "groups_id": [(6, 0, [cls.env.ref("apartment_management.group_apartment_staff").id])],
        })
        cls.admin_user = cls.env["res.users"].create({
            "name": "Apartment Admin Tester",
            "login": "apt_admin_room_test",
            "email": "apt_admin_room@example.com",
            "groups_id": [(6, 0, [cls.env.ref("apartment_management.group_apartment_admin").id])],
        })

    def test_room_creation_defaults(self):
        """Creating a room sets default state and currency cleanly."""
        room = self.env["apartment.room"].create({
            "code": "A-101",
            "name": "Room 101",
            "floor": "1",
            "room_type": RoomType.ONE_BEDROOM,
            "monthly_rent": 650.0,
        })
        self.assertEqual(room.state, RoomState.AVAILABLE)
        self.assertEqual(room.currency_id, self.env.company.currency_id)

    def test_unique_room_code_constraint(self):
        """Duplicate room codes must raise IntegrityError."""
        self.env["apartment.room"].create({
            "code": "A-102",
            "name": "Room 102",
            "monthly_rent": 500.0,
        })
        with mute_logger("odoo.sql_db"), self.cr.savepoint(), self.assertRaises(IntegrityError):
            self.env["apartment.room"].create({
                "code": "A-102",
                "name": "Room 102 Duplicate",
                "monthly_rent": 550.0,
            })

    def test_negative_rent_rejected(self):
        """Negative monthly rent violates SQL CHECK constraint."""
        with mute_logger("odoo.sql_db"), self.cr.savepoint(), self.assertRaises(IntegrityError):
            self.env["apartment.room"].create({
                "code": "A-103",
                "name": "Room 103",
                "monthly_rent": -100.0,
            })

    def test_staff_vs_admin_room_acl(self):
        """Staff can create/write rooms but only admins can delete rooms."""
        room_as_staff = self.env["apartment.room"].with_user(self.staff_user).create({
            "code": "A-104",
            "name": "Room 104",
            "monthly_rent": 700.0,
        })
        room_as_staff.write({"name": "Room 104 Updated"})
        with self.assertRaises(AccessError):
            room_as_staff.unlink()

        room_as_staff.with_user(self.admin_user).unlink()
        self.assertFalse(room_as_staff.exists())

    def test_bulk_create_rooms_wizard(self):
        """Bulk wizard creates numbered/padded rooms, handles duplicates, and rejects bad counts."""
        wizard = self.env["apartment.bulk.create.rooms.wizard"].create({
            "code_prefix": "BULK-",
            "name_prefix": "Room B-",
            "floor": "2",
            "start_number": 1,
            "room_count": 3,
            "number_padding": 3,
            "room_type": RoomType.ONE_BEDROOM,
            "monthly_rent": 750.0,
        })
        self.assertEqual(wizard.preview_codes, "BULK-001, BULK-002, BULK-003")

        action = wizard.action_create_rooms()
        created = self.env["apartment.room"].search(action["domain"], order="code asc")
        self.assertEqual(created.mapped("code"), ["BULK-001", "BULK-002", "BULK-003"])
        self.assertEqual(created.mapped("name"), ["Room B-001", "Room B-002", "Room B-003"])
        self.assertEqual(created.mapped("monthly_rent"), [750.0, 750.0, 750.0])

        # Overlapping batch with skip_existing=True creates only missing codes
        overlap_wiz = self.env["apartment.bulk.create.rooms.wizard"].create({
            "code_prefix": "BULK-",
            "name_prefix": "Room B-",
            "start_number": 2,
            "room_count": 3,
            "number_padding": 3,
            "monthly_rent": 750.0,
            "skip_existing": True,
        })
        overlap_action = overlap_wiz.action_create_rooms()
        extra = self.env["apartment.room"].search(overlap_action["domain"])
        self.assertEqual(extra.mapped("code"), ["BULK-004"])

        # Overlapping batch with skip_existing=False raises UserError
        strict_wiz = self.env["apartment.bulk.create.rooms.wizard"].create({
            "code_prefix": "BULK-",
            "start_number": 1,
            "room_count": 2,
            "number_padding": 3,
            "skip_existing": False,
        })
        with self.assertRaises(UserError):
            strict_wiz.action_create_rooms()

        # Invalid room count raises UserError
        bad_count = self.env["apartment.bulk.create.rooms.wizard"].create({
            "code_prefix": "BAD-",
            "start_number": 1,
            "room_count": 0,
        })
        with self.assertRaises(UserError):
            bad_count.action_create_rooms()
