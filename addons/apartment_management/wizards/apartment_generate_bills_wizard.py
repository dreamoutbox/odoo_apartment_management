from odoo import _, fields, models
from odoo.exceptions import UserError

from ..models.enums.billing_month import BillingMonth
from ..models.enums.lease_state import LeaseState
from ..models.helpers.utility_pricing import month_date_bounds


class ApartmentGenerateBillsWizard(models.TransientModel):
    """Batch wizard to generate monthly rent and utility invoices for active leases.

    Example:
        wiz = env["apartment.generate.bills.wizard"].create({
            "billing_year": 2026,
            "billing_month": "03",
            "auto_post": True,
        })
        wiz.action_generate_bills()
    """

    _name = "apartment.generate.bills.wizard"
    _description = "Generate Monthly Apartment Bills"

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
    lease_ids = fields.Many2many(
        comodel_name="apartment.lease",
        string="Leases (Optional)",
        domain=[("state", "=", LeaseState.ACTIVE)],
        help="Leave empty to generate bills for all active leases overlapping the selected month.",
    )
    auto_post = fields.Boolean(
        string="Post Invoices Immediately",
        default=False,
    )
    include_without_reading = fields.Boolean(
        string="Allow Rent-Only Without Meter Reading",
        default=False,
    )

    def _find_target_leases(self):
        """Return explicit leases or all active leases overlapping the selected billing period."""
        if self.lease_ids:
            return self.lease_ids
        period_start, period_end = month_date_bounds(self.billing_year, self.billing_month)
        return self.env["apartment.lease"].search([
            ("state", "=", LeaseState.ACTIVE),
            ("start_date", "<=", period_end),
            ("effective_end_date", ">=", period_start),
        ])

    def action_generate_bills(self):
        """Create monthly invoices for eligible leases and return a list/form view action."""
        self.ensure_one()
        target_leases = self._find_target_leases()
        if not target_leases:
            raise UserError(_("No active leases found for %04d-%s.", self.billing_year, self.billing_month))

        move_model = self.env["account.move"]
        created_bills = move_model
        for lease in target_leases:
            already_billed = move_model.search_count([
                ("apartment_lease_id", "=", lease.id),
                ("apartment_billing_year", "=", self.billing_year),
                ("apartment_billing_month", "=", self.billing_month),
                ("state", "!=", "cancel"),
            ])
            if already_billed:
                continue
            created_bills |= lease.create_monthly_bill(
                billing_year=self.billing_year,
                billing_month=self.billing_month,
                auto_post=self.auto_post,
                include_without_reading=self.include_without_reading,
            )

        if not created_bills:
            raise UserError(
                _("All matching active leases already have bills for %04d-%s.",
                  self.billing_year, self.billing_month)
            )

        return {
            "type": "ir.actions.act_window",
            "name": _("Generated Apartment Bills"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("id", "in", created_bills.ids)],
        }
