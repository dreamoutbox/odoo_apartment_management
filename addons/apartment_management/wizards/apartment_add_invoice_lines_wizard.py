from datetime import timedelta

from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError

from ..models.enums.billing_month import BillingMonth
from ..models.enums.lease_state import LeaseState
from ..models.enums.meter_reading_state import MeterReadingState
from ..models.helpers.billing_lines import build_apartment_invoice_lines
from ..models.helpers.utility_pricing import get_default_due_days


class ApartmentAddInvoiceLinesWizard(models.TransientModel):
    """Wizard launched from a draft customer invoice to populate apartment rent & utility lines.

    Example:
        action = draft_move.action_open_add_apartment_lines_wizard()
    """

    _name = "apartment.add.invoice.lines.wizard"
    _description = "Add Apartment Bill Lines to Customer Invoice"

    move_id = fields.Many2one(
        comodel_name="account.move",
        string="Customer Invoice",
        required=True,
        readonly=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Customer",
        related="move_id.partner_id",
        readonly=True,
    )
    commercial_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Commercial Partner",
        related="partner_id.commercial_partner_id",
        readonly=True,
    )
    lease_id = fields.Many2one(
        comodel_name="apartment.lease",
        string="Active Lease",
        required=True,
        domain=f"[('tenant_id', 'child_of', commercial_partner_id), ('state', '=', '{LeaseState.ACTIVE}')]",
    )
    billing_year = fields.Integer(
        string="Billing Year",
        required=True,
        default=lambda self: fields.Date.context_today(self).year,
    )
    billing_month = fields.Selection(
        selection=BillingMonth.choices(),
        string="Billing Month",
        required=True,
        default=lambda self: f"{fields.Date.context_today(self).month:02d}",
    )
    include_rent = fields.Boolean(
        string="Include Monthly Rent",
        default=True,
    )
    include_utilities = fields.Boolean(
        string="Include Electricity & Water",
        default=True,
    )
    replace_existing_lines = fields.Boolean(
        string="Replace Existing Invoice Lines",
        default=False,
    )
    meter_reading_id = fields.Many2one(
        comodel_name="apartment.meter.reading",
        string="Meter Reading",
        compute="_compute_meter_reading_preview",
    )
    reading_summary = fields.Char(
        string="Utility Usage Preview",
        compute="_compute_meter_reading_preview",
    )

    @api.model
    def default_get(self, fields_list):
        """Pre-select the customer's first active lease when opened from a customer invoice."""
        res = super().default_get(fields_list)
        move_id = res.get("move_id") or self.env.context.get("default_move_id")
        if not move_id:
            return res

        move = self.env["account.move"].browse(move_id)
        if not move.exists() or not move.partner_id:
            return res

        if move.apartment_lease_id:
            res.setdefault("lease_id", move.apartment_lease_id.id)
        else:
            active_lease = self.env["apartment.lease"].search([
                ("tenant_id", "child_of", move.partner_id.commercial_partner_id.id),
                ("state", "=", LeaseState.ACTIVE),
            ], limit=1)
            if active_lease:
                res.setdefault("lease_id", active_lease.id)

        if move.apartment_billing_year:
            res.setdefault("billing_year", move.apartment_billing_year)
        if move.apartment_billing_month:
            res.setdefault("billing_month", move.apartment_billing_month)
        return res

    @api.depends("lease_id", "billing_year", "billing_month")
    def _compute_meter_reading_preview(self):
        """Locate matching meter reading and summarize its usage/state for the user."""
        reading_model = self.env["apartment.meter.reading"]
        for wizard in self:
            if not wizard.lease_id or not wizard.billing_year or not wizard.billing_month:
                wizard.meter_reading_id = False
                wizard.reading_summary = ""
                continue

            reading = reading_model.search([
                ("room_id", "=", wizard.lease_id.room_id.id),
                ("billing_year", "=", wizard.billing_year),
                ("billing_month", "=", wizard.billing_month),
            ], limit=1)
            wizard.meter_reading_id = reading
            if not reading:
                wizard.reading_summary = _("No meter reading recorded for this period.")
            elif reading.state == MeterReadingState.DRAFT:
                wizard.reading_summary = _(
                    "Draft reading (%s): confirm before adding utility lines.",
                    reading.name,
                )
            elif reading.state == MeterReadingState.BILLED and reading.invoice_id != wizard.move_id:
                wizard.reading_summary = _(
                    "Already billed on %s.",
                    reading.invoice_id.name or reading.invoice_id.id,
                )
            else:
                wizard.reading_summary = _(
                    "Confirmed: %.2f kWh + %.2f m3 (Total %.2f)",
                    reading.electricity_usage,
                    reading.water_usage,
                    reading.total_utility_fee,
                )

    def _validate_and_resolve_reading(self):
        """Validate invoice state, selected options, and return confirmed reading if requested."""
        if self.move_id.move_type != "out_invoice" or self.move_id.state != "draft":
            raise UserError(_("Apartment lines can only be added to draft customer invoices."))
        if not self.include_rent and not self.include_utilities:
            raise UserError(_("Select at least one option (Monthly Rent or Electricity & Water)."))
        if not self.include_utilities:
            return self.env["apartment.meter.reading"]

        reading = self.meter_reading_id
        period_label = f"{self.billing_year:04d}-{self.billing_month}"
        if not reading:
            raise UserError(
                _(
                    "No meter reading found for room %(room)s in %(period)s. "
                    "Uncheck 'Include Electricity & Water' to add rent only.",
                    room=self.lease_id.room_id.code,
                    period=period_label,
                )
            )
        if reading.state == MeterReadingState.DRAFT:
            raise UserError(
                _("Meter reading %(reading)s must be confirmed before adding utility lines.",
                  reading=reading.name)
            )
        if reading.state == MeterReadingState.BILLED and reading.invoice_id and reading.invoice_id != self.move_id:
            raise UserError(
                _("Meter reading %(reading)s is already billed on invoice %(inv)s.",
                  reading=reading.name, inv=reading.invoice_id.name or reading.invoice_id.id)
            )
        return reading

    def action_add_lines(self):
        """Build rent/utility invoice lines on the draft invoice and link apartment metadata."""
        self.ensure_one()
        reading = self._validate_and_resolve_reading()

        line_commands = build_apartment_invoice_lines(
            self.env,
            self.lease_id,
            billing_year=self.billing_year,
            billing_month=self.billing_month,
            reading=reading,
            include_rent=self.include_rent,
            include_utilities=self.include_utilities,
        )
        if self.replace_existing_lines:
            line_commands = [Command.clear()] + line_commands

        move_vals = {
            "invoice_line_ids": line_commands,
            "apartment_lease_id": self.lease_id.id,
            "apartment_room_id": self.lease_id.room_id.id,
            "apartment_billing_year": self.billing_year,
            "apartment_billing_month": self.billing_month,
        }
        if not self.move_id.invoice_origin:
            move_vals["invoice_origin"] = self.lease_id.name
        if reading:
            move_vals["apartment_meter_reading_id"] = reading.id
        if not self.move_id.invoice_date:
            today = fields.Date.context_today(self)
            due_days = get_default_due_days(self.env)
            move_vals["invoice_date"] = today
            if not self.move_id.invoice_date_due:
                move_vals["invoice_date_due"] = today + timedelta(days=due_days)

        self.move_id.write(move_vals)
        if reading:
            reading.with_context(_allow_billing_state_update=True).write({
                "invoice_id": self.move_id.id,
                "state": MeterReadingState.BILLED,
            })

        return {"type": "ir.actions.act_window_close"}
