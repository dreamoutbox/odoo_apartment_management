from odoo import _, api, fields, models

from .enums.lease_state import LeaseState
from .enums.room_state import RoomState
from .enums.room_type import RoomType


class ApartmentRoom(models.Model):
    """Rentable apartment unit with baseline meter readings and pricing.

    Example:
        room = env["apartment.room"].create({"code": "A-101", "name": "Room 101", "monthly_rent": 500.0})
    """

    _name = "apartment.room"
    _description = "Apartment Room"
    _inherit = ["mail.thread"]
    _order = "code"

    code = fields.Char(
        string="Room Code",
        required=True,
        copy=False,
        tracking=True,
    )
    name = fields.Char(
        string="Room Name",
        required=True,
        tracking=True,
    )
    floor = fields.Char(string="Floor")
    room_type = fields.Selection(
        selection=RoomType.choices(),
        string="Room Type",
        default=RoomType.STUDIO,
        required=True,
        tracking=True,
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
        tracking=True,
    )
    state = fields.Selection(
        selection=RoomState.choices(),
        string="Status",
        default=RoomState.AVAILABLE,
        required=True,
        tracking=True,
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
    lease_ids = fields.One2many(
        comodel_name="apartment.lease",
        inverse_name="room_id",
        string="Leases",
    )
    lease_count = fields.Integer(
        string="Lease Count",
        compute="_compute_lease_summary",
    )
    active_lease_id = fields.Many2one(
        comodel_name="apartment.lease",
        string="Active Lease",
        compute="_compute_lease_summary",
    )
    invoice_ids = fields.One2many(
        comodel_name="account.move",
        inverse_name="apartment_room_id",
        string="Bills",
    )
    invoice_count = fields.Integer(
        string="Bill Count",
        compute="_compute_invoice_count",
    )
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        ("unique_room_code", "unique(code)", "Room code must be unique."),
        ("non_negative_rent", "CHECK(monthly_rent >= 0)", "Monthly rent cannot be negative."),
        (
            "non_negative_initial_elec",
            "CHECK(initial_electricity_meter >= 0)",
            "Initial electricity meter reading cannot be negative.",
        ),
        (
            "non_negative_initial_water",
            "CHECK(initial_water_meter >= 0)",
            "Initial water meter reading cannot be negative.",
        ),
    ]

    @api.depends("lease_ids.state")
    def _compute_lease_summary(self):
        """Compute total lease count and link the currently active lease if any."""
        for room in self:
            room.lease_count = len(room.lease_ids)
            active = room.lease_ids.filtered(lambda l: l.state == LeaseState.ACTIVE)
            room.active_lease_id = active[:1]

    def action_view_leases(self):
        """Open lease contracts belonging to this room."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Leases",
            "res_model": "apartment.lease",
            "view_mode": "list,form",
            "domain": [("room_id", "=", self.id)],
            "context": {"default_room_id": self.id},
        }

    @api.depends("invoice_ids")
    def _compute_invoice_count(self):
        """Count customer invoices linked to this room."""
        for room in self:
            room.invoice_count = len(room.invoice_ids)

    def action_view_invoices(self):
        """Open apartment bills belonging to this room."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Apartment Bills"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("apartment_room_id", "=", self.id)],
            "context": {"default_apartment_room_id": self.id},
        }
