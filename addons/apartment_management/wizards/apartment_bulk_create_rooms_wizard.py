from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models.enums.room_type import RoomType

_MAX_BULK_ROOM_COUNT = 200
_MAX_NUMBER_PADDING = 6
_PREVIEW_TRUNCATE_THRESHOLD = 6


def _format_room_number(number: int, padding: int) -> str:
    """Format a room sequence number with optional zero-padding."""
    if padding > 0:
        return str(number).zfill(padding)
    return str(number)


class ApartmentBulkCreateRoomsWizard(models.TransientModel):
    """Wizard to generate multiple numbered apartment.room records in one batch.

    Example:
        wiz = env["apartment.bulk.create.rooms.wizard"].create({
            "code_prefix": "A-",
            "name_prefix": "Room A-",
            "start_number": 101,
            "room_count": 10,
            "monthly_rent": 500.0,
        })
        wiz.action_create_rooms()
    """

    _name = "apartment.bulk.create.rooms.wizard"
    _description = "Bulk Create Apartment Rooms"

    code_prefix = fields.Char(
        string="Code Prefix",
        default="",
        help="Optional prefix before each room number (e.g. 'A-' produces A-101, A-102).",
    )
    name_prefix = fields.Char(
        string="Name Prefix",
        default="Room ",
        help="Prefix for the room display name (e.g. 'Room ' produces 'Room 101').",
    )
    floor = fields.Char(string="Floor")
    start_number = fields.Integer(
        string="Start Number",
        required=True,
        default=101,
    )
    room_count = fields.Integer(
        string="Number of Rooms",
        required=True,
        default=5,
    )
    number_padding = fields.Integer(
        string="Zero Padding",
        default=0,
        help="Zero-pad room numbers to this width (e.g. 3 produces 001, 002; 0 disables padding).",
    )
    room_type = fields.Selection(
        selection=RoomType.choices(),
        string="Room Type",
        required=True,
        default=RoomType.STUDIO,
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        string="Currency",
        related="company_id.currency_id",
        readonly=True,
    )
    monthly_rent = fields.Monetary(
        string="Monthly Rent",
        currency_field="currency_id",
        required=True,
        default=0.0,
    )
    initial_electricity_meter = fields.Float(
        string="Initial Electricity Meter (kWh)",
        digits=(12, 2),
        default=0.0,
    )
    initial_water_meter = fields.Float(
        string="Initial Water Meter (m3)",
        digits=(12, 2),
        default=0.0,
    )
    skip_existing = fields.Boolean(
        string="Skip Existing Room Codes",
        default=True,
        help="When enabled, existing room codes are skipped instead of blocking the batch.",
    )
    preview_codes = fields.Char(
        string="Preview Codes",
        compute="_compute_preview_codes",
    )

    @api.depends("code_prefix", "start_number", "room_count", "number_padding")
    def _compute_preview_codes(self):
        """Show a compact preview of room codes that will be generated."""
        for wizard in self:
            if wizard.room_count < 1 or wizard.start_number < 0 or wizard.number_padding < 0:
                wizard.preview_codes = ""
                continue
            count = min(wizard.room_count, _MAX_BULK_ROOM_COUNT)
            padding = min(wizard.number_padding, _MAX_NUMBER_PADDING)
            prefix = wizard.code_prefix or ""
            codes = [
                f"{prefix}{_format_room_number(wizard.start_number + idx, padding)}"
                for idx in range(count)
            ]
            if len(codes) <= _PREVIEW_TRUNCATE_THRESHOLD:
                wizard.preview_codes = ", ".join(codes)
            else:
                wizard.preview_codes = f"{', '.join(codes[:3])}, ..., {codes[-1]} ({count} rooms)"

    def _validate_inputs(self):
        """Ensure bulk room generation bounds and non-negative numeric values are valid."""
        if self.room_count < 1 or self.room_count > _MAX_BULK_ROOM_COUNT:
            raise UserError(_("Number of Rooms must be between 1 and %d.", _MAX_BULK_ROOM_COUNT))
        if self.start_number < 0:
            raise UserError(_("Start Number cannot be negative."))
        if self.number_padding < 0 or self.number_padding > _MAX_NUMBER_PADDING:
            raise UserError(_("Zero Padding must be between 0 and %d.", _MAX_NUMBER_PADDING))
        if self.monthly_rent < 0:
            raise UserError(_("Monthly Rent cannot be negative."))
        if self.initial_electricity_meter < 0 or self.initial_water_meter < 0:
            raise UserError(_("Initial meter readings cannot be negative."))

    def _build_room_pairs(self) -> list[tuple[str, str]]:
        """Generate ordered ``(code, name)`` pairs for the configured range."""
        code_prefix = self.code_prefix or ""
        name_prefix = self.name_prefix if self.name_prefix is not False else ""
        pairs = []
        for idx in range(self.room_count):
            suffix = _format_room_number(self.start_number + idx, self.number_padding)
            code = f"{code_prefix}{suffix}".strip()
            name = f"{name_prefix}{suffix}".strip() or code
            pairs.append((code, name))
        return pairs

    def action_create_rooms(self):
        """Create rooms in bulk and open a view filtered to the newly created records."""
        self.ensure_one()
        self._validate_inputs()
        pairs = self._build_room_pairs()
        candidate_codes = [code for code, _ in pairs]

        room_model = self.env["apartment.room"]
        existing_codes = set(
            room_model.search([("code", "in", candidate_codes)]).mapped("code")
        )
        if existing_codes and not self.skip_existing:
            raise UserError(
                _("The following room codes already exist: %s", ", ".join(sorted(existing_codes)))
            )

        vals_list = [
            {
                "code": code,
                "name": name,
                "floor": self.floor,
                "room_type": self.room_type,
                "company_id": self.company_id.id,
                "monthly_rent": self.monthly_rent,
                "initial_electricity_meter": self.initial_electricity_meter,
                "initial_water_meter": self.initial_water_meter,
            }
            for code, name in pairs
            if code not in existing_codes
        ]
        if not vals_list:
            raise UserError(_("All generated room codes already exist; no new rooms were created."))

        created_rooms = room_model.create(vals_list)
        return {
            "type": "ir.actions.act_window",
            "name": _("Created Rooms"),
            "res_model": "apartment.room",
            "view_mode": "list,kanban,form",
            "domain": [("id", "in", created_rooms.ids)],
        }
