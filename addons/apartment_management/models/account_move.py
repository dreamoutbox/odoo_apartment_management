from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .enums.billing_month import BillingMonth
from .enums.meter_reading_state import MeterReadingState
from .enums.payment_tx_state import PaymentTxState


class AccountMove(models.Model):
    """Extend customer invoices to link apartment leases, rooms, and monthly meter readings.

    Example:
        bills = env["account.move"].search([("apartment_lease_id", "=", lease.id)])
    """

    _inherit = "account.move"

    apartment_lease_id = fields.Many2one(
        comodel_name="apartment.lease",
        string="Apartment Lease",
        index=True,
        copy=False,
        ondelete="set null",
    )
    apartment_room_id = fields.Many2one(
        comodel_name="apartment.room",
        string="Apartment Room",
        index=True,
        copy=False,
        ondelete="set null",
    )
    apartment_meter_reading_id = fields.Many2one(
        comodel_name="apartment.meter.reading",
        string="Meter Reading",
        copy=False,
        ondelete="set null",
    )
    apartment_billing_year = fields.Integer(
        string="Billing Year",
        copy=False,
    )
    apartment_billing_month = fields.Selection(
        selection=BillingMonth.choices(),
        string="Billing Month",
        copy=False,
    )
    apartment_billing_period = fields.Char(
        string="Billing Period",
        compute="_compute_apartment_billing_period",
        store=True,
    )
    apartment_payment_tx_state = fields.Selection(
        selection=PaymentTxState.choices(),
        string="Online Payment Status",
        compute="_compute_apartment_payment_tx_state",
    )

    @api.depends("apartment_billing_year", "apartment_billing_month")
    def _compute_apartment_billing_period(self):
        """Compute YYYY-MM label for apartment invoices."""
        for move in self:
            if move.apartment_billing_year and move.apartment_billing_month:
                move.apartment_billing_period = (
                    f"{move.apartment_billing_year:04d}-{move.apartment_billing_month}"
                )
            else:
                move.apartment_billing_period = ""

    @api.constrains("apartment_lease_id", "apartment_billing_year", "apartment_billing_month", "state")
    def _check_unique_apartment_monthly_bill(self):
        """Block duplicate non-cancelled invoices for the same lease and billing month."""
        for move in self:
            if (
                not move.apartment_lease_id
                or not move.apartment_billing_year
                or not move.apartment_billing_month
                or move.state == "cancel"
            ):
                continue
            duplicate = self.search([
                ("id", "!=", move.id),
                ("apartment_lease_id", "=", move.apartment_lease_id.id),
                ("apartment_billing_year", "=", move.apartment_billing_year),
                ("apartment_billing_month", "=", move.apartment_billing_month),
                ("state", "!=", "cancel"),
            ], limit=1)
            if duplicate:
                raise ValidationError(
                    _(
                        "Lease %(lease)s already has an active bill (%(bill)s) for %(period)s.",
                        lease=move.apartment_lease_id.name,
                        bill=duplicate.name or duplicate.id,
                        period=f"{move.apartment_billing_year:04d}-{move.apartment_billing_month}",
                    )
                )

    def button_cancel(self):
        """Release linked meter reading back to confirmed when cancelling an apartment bill."""
        result = super().button_cancel()
        readings = self.mapped("apartment_meter_reading_id").filtered(
            lambda r: r.invoice_id in self
        )
        if readings:
            readings.with_context(_allow_billing_state_update=True).write({
                "invoice_id": False,
                "state": MeterReadingState.CONFIRMED,
            })
        return result

    @api.depends("transaction_ids.state", "transaction_ids.last_state_change")
    def _compute_apartment_payment_tx_state(self):
        """Expose the latest payment.transaction state on apartment bills."""
        for move in self:
            last_tx = move.get_portal_last_transaction()
            if last_tx and last_tx.state in PaymentTxState._value2member_map_:
                move.apartment_payment_tx_state = last_tx.state
            else:
                move.apartment_payment_tx_state = PaymentTxState.NONE

    def action_open_portal_bill(self):
        """Open the tenant portal view for this apartment bill."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": self.get_portal_url(),
            "target": "self",
        }

    def action_open_add_apartment_lines_wizard(self):
        """Launch the wizard to populate apartment rent & utility lines on a draft invoice."""
        self.ensure_one()
        if self.move_type != "out_invoice" or self.state != "draft":
            raise UserError(_("Apartment bill lines can only be added to draft customer invoices."))
        if not self.partner_id:
            raise UserError(_("Please select a Customer first before adding apartment bill lines."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Add Apartment Bill Lines"),
            "res_model": "apartment.add.invoice.lines.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_move_id": self.id},
        }
