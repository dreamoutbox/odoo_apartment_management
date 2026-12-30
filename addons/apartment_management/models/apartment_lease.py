from datetime import timedelta

from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .enums.lease_state import LeaseState
from .enums.meter_reading_state import MeterReadingState
from .enums.room_state import RoomState
from .helpers.billing_lines import build_apartment_invoice_lines
from .helpers.utility_pricing import get_default_due_days


class ApartmentLease(models.Model):
    """Tenant lease contract tied to a room with non-overlapping date enforcement.

    Example:
        lease = env["apartment.lease"].create({
            "room_id": room.id,
            "tenant_id": partner.id,
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "monthly_rent": 500.0,
        })
    """

    _name = "apartment.lease"
    _description = "Apartment Lease Contract"
    _inherit = ["mail.thread"]
    _order = "start_date desc, id desc"

    name = fields.Char(
        string="Lease Reference",
        required=True,
        readonly=True,
        copy=False,
        default="New",
        tracking=True,
    )
    room_id = fields.Many2one(
        comodel_name="apartment.room",
        string="Room",
        required=True,
        ondelete="restrict",
        tracking=True,
    )
    tenant_id = fields.Many2one(
        comodel_name="res.partner",
        string="Tenant",
        required=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        related="room_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        string="Currency",
        related="room_id.currency_id",
        readonly=True,
    )
    start_date = fields.Date(
        string="Start Date",
        required=True,
        tracking=True,
    )
    end_date = fields.Date(
        string="End Date",
        required=True,
        tracking=True,
    )
    termination_date = fields.Date(
        string="Early Termination Date",
        tracking=True,
    )
    effective_end_date = fields.Date(
        string="Effective End Date",
        compute="_compute_effective_end_date",
        store=True,
    )
    monthly_rent = fields.Monetary(
        string="Monthly Rent",
        currency_field="currency_id",
        required=True,
        tracking=True,
    )
    deposit_amount = fields.Monetary(
        string="Security Deposit",
        currency_field="currency_id",
        default=0.0,
    )
    state = fields.Selection(
        selection=LeaseState.choices(),
        string="Status",
        default=LeaseState.DRAFT,
        required=True,
        tracking=True,
    )
    invoice_ids = fields.One2many(
        comodel_name="account.move",
        inverse_name="apartment_lease_id",
        string="Bills",
    )
    invoice_count = fields.Integer(
        string="Bill Count",
        compute="_compute_invoice_count",
    )
    payment_transaction_count = fields.Integer(
        string="Online Payment Count",
        compute="_compute_payment_transaction_count",
    )
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        ("non_negative_lease_rent", "CHECK(monthly_rent >= 0)", "Monthly rent cannot be negative."),
        ("non_negative_deposit", "CHECK(deposit_amount >= 0)", "Security deposit cannot be negative."),
    ]

    @api.depends("end_date", "termination_date")
    def _compute_effective_end_date(self):
        """Use termination_date when early-terminated so freed dates can be re-leased."""
        for lease in self:
            lease.effective_end_date = lease.termination_date or lease.end_date

    @api.onchange("room_id")
    def _onchange_room_id(self):
        """Default lease rent from the selected room's current monthly rate."""
        if self.room_id and not self.monthly_rent:
            self.monthly_rent = self.room_id.monthly_rent

    @api.model_create_multi
    def create(self, vals_list):
        """Assign sequence reference numbers and default rent from room when omitted."""
        seq = self.env["ir.sequence"]
        room_model = self.env["apartment.room"]
        for vals in vals_list:
            if not vals.get("name") or vals.get("name") == "New":
                vals["name"] = seq.next_by_code("apartment.lease") or "New"
            if "monthly_rent" not in vals and vals.get("room_id"):
                room = room_model.browse(vals["room_id"])
                vals["monthly_rent"] = room.monthly_rent
        records = super().create(vals_list)
        records._sync_room_occupancy()
        return records

    @api.constrains("start_date", "end_date", "termination_date")
    def _check_dates(self):
        """Ensure lease end date and optional termination date form valid chronological bounds."""
        for lease in self:
            if lease.start_date and lease.end_date and lease.end_date < lease.start_date:
                raise ValidationError(_("Lease End Date must be on or after Start Date."))
            if lease.termination_date:
                if lease.termination_date < lease.start_date or lease.termination_date > lease.end_date:
                    raise ValidationError(
                        _("Early Termination Date must fall between Start Date and End Date.")
                    )

    @api.constrains("room_id", "start_date", "end_date", "termination_date", "state")
    def _check_no_overlapping_leases(self):
        """Prevent overlapping non-cancelled lease intervals for the same apartment room."""
        for lease in self:
            if lease.state == LeaseState.CANCELLED:
                continue
            if not lease.room_id or not lease.start_date or not lease.effective_end_date:
                continue
            conflicts = self.search([
                ("id", "!=", lease.id),
                ("room_id", "=", lease.room_id.id),
                ("state", "!=", LeaseState.CANCELLED),
                ("start_date", "<=", lease.effective_end_date),
                ("effective_end_date", ">=", lease.start_date),
            ], limit=1)
            if conflicts:
                conflict = conflicts[0]
                raise ValidationError(
                    _(
                        "Lease %(lease)s for room %(room)s overlaps with %(conflict)s "
                        "(%(c_start)s to %(c_end)s).",
                        lease=lease.name,
                        room=lease.room_id.code,
                        conflict=conflict.name,
                        c_start=conflict.start_date,
                        c_end=conflict.effective_end_date,
                    )
                )

    def action_activate(self):
        """Move draft leases into active state unless their room is under maintenance."""
        for lease in self:
            if lease.state != LeaseState.DRAFT:
                raise UserError(_("Only draft leases can be activated."))
            if lease.room_id.state == RoomState.MAINTENANCE:
                raise UserError(
                    _("Cannot activate lease %(lease)s while room %(room)s is in maintenance.",
                      lease=lease.name, room=lease.room_id.code)
                )
            lease.state = LeaseState.ACTIVE
        self._sync_room_occupancy()

    def action_terminate(self):
        """Terminate an active lease early, clamping default termination date inside lease bounds."""
        today = fields.Date.context_today(self)
        for lease in self:
            if lease.state != LeaseState.ACTIVE:
                raise UserError(_("Only active leases can be terminated."))
            if not lease.termination_date:
                clamped = min(max(today, lease.start_date), lease.end_date)
                lease.termination_date = clamped
            lease.state = LeaseState.TERMINATED
        self._sync_room_occupancy()

    def action_cancel(self):
        """Cancel draft or active leases and release any occupied room status."""
        for lease in self:
            if lease.state not in (LeaseState.DRAFT, LeaseState.ACTIVE):
                raise UserError(_("Only draft or active leases can be cancelled."))
            lease.state = LeaseState.CANCELLED
        self._sync_room_occupancy()

    def action_reset_draft(self):
        """Re-open a cancelled lease as draft, re-running overlap checks via write."""
        for lease in self:
            if lease.state != LeaseState.CANCELLED:
                raise UserError(_("Only cancelled leases can be reset to draft."))
            lease.state = LeaseState.DRAFT

    def _sync_room_occupancy(self):
        """Keep room occupancy synced with active leases without overriding maintenance status."""
        for room in self.mapped("room_id"):
            if room.state == RoomState.MAINTENANCE:
                continue
            has_active = bool(self.search_count([
                ("room_id", "=", room.id),
                ("state", "=", LeaseState.ACTIVE),
            ]))
            target_state = RoomState.OCCUPIED if has_active else RoomState.AVAILABLE
            if room.state != target_state:
                room.state = target_state

    @api.depends("invoice_ids")
    def _compute_invoice_count(self):
        """Count bills linked to this lease contract."""
        for lease in self:
            lease.invoice_count = len(lease.invoice_ids)

    def action_view_invoices(self):
        """Open apartment customer invoices associated with this lease."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Apartment Bills"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("apartment_lease_id", "=", self.id)],
            "context": {"default_apartment_lease_id": self.id},
        }

    @api.depends("invoice_ids.transaction_ids")
    def _compute_payment_transaction_count(self):
        """Count online payment transactions tied to this lease's invoices."""
        for lease in self:
            lease.payment_transaction_count = len(lease.invoice_ids.mapped("transaction_ids"))

    def action_view_payment_transactions(self):
        """Open payment.transaction records associated with this lease's bills."""
        self.ensure_one()
        tx_ids = self.invoice_ids.mapped("transaction_ids").ids
        return {
            "type": "ir.actions.act_window",
            "name": _("Online Payments"),
            "res_model": "payment.transaction",
            "view_mode": "list,form",
            "domain": [("id", "in", tx_ids)],
        }

    def action_open_generate_bill_wizard(self):
        """Launch the Generate Monthly Bills wizard pre-selected for this lease."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Generate Monthly Bill"),
            "res_model": "apartment.generate.bills.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_lease_ids": [Command.set([self.id])]},
        }

    def create_monthly_bill(
        self,
        billing_year: int,
        billing_month: str,
        auto_post: bool = False,
        include_without_reading: bool = False,
    ):
        """Generate a monthly account.move invoice with rent, electricity, and water lines.

        :param int billing_year: Calendar billing year.
        :param str billing_month: Two-digit BillingMonth value (``"01"``..``"12"``).
        :param bool auto_post: Post the generated invoice immediately when True.
        :param bool include_without_reading: Allow rent-only bill if no reading exists.
        :return: Created ``account.move`` record.
        """
        self.ensure_one()
        if self.state != LeaseState.ACTIVE:
            raise UserError(_("Only active leases can be billed (lease %s).", self.name))

        period_label = f"{billing_year:04d}-{billing_month}"
        existing = self.env["account.move"].search([
            ("apartment_lease_id", "=", self.id),
            ("apartment_billing_year", "=", billing_year),
            ("apartment_billing_month", "=", billing_month),
            ("state", "!=", "cancel"),
        ], limit=1)
        if existing:
            raise UserError(
                _("Lease %(lease)s already has an active bill for %(period)s.",
                  lease=self.name, period=period_label)
            )

        reading = self.env["apartment.meter.reading"].search([
            ("room_id", "=", self.room_id.id),
            ("billing_year", "=", billing_year),
            ("billing_month", "=", billing_month),
        ], limit=1)
        if reading and reading.state == MeterReadingState.DRAFT:
            raise UserError(
                _("Meter reading %(reading)s must be confirmed before generating a bill.",
                  reading=reading.name)
            )
        if not reading and not include_without_reading:
            raise UserError(
                _("No confirmed meter reading found for room %(room)s in %(period)s.",
                  room=self.room_id.code, period=period_label)
            )

        due_days = get_default_due_days(self.env)
        invoice_date = fields.Date.context_today(self)
        due_date = invoice_date + timedelta(days=due_days)

        lines = build_apartment_invoice_lines(
            self.env,
            self,
            billing_year=billing_year,
            billing_month=billing_month,
            reading=reading,
            include_rent=True,
            include_utilities=True,
        )

        invoice = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.tenant_id.id,
            "invoice_date": invoice_date,
            "invoice_date_due": due_date,
            "invoice_origin": self.name,
            "apartment_lease_id": self.id,
            "apartment_room_id": self.room_id.id,
            "apartment_meter_reading_id": reading.id if reading else False,
            "apartment_billing_year": billing_year,
            "apartment_billing_month": billing_month,
            "invoice_line_ids": lines,
        })
        if reading:
            reading.with_context(_allow_billing_state_update=True).write({
                "invoice_id": invoice.id,
                "state": MeterReadingState.BILLED,
            })
        if auto_post:
            invoice.action_post()
        return invoice
