from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .enums.billing_month import BillingMonth
from .enums.meter_reading_state import MeterReadingState
from .helpers.utility_pricing import get_default_utility_prices


def _default_year(env) -> int:
    """Return current year in context timezone."""
    return fields.Date.context_today(env.user).year


def _default_month(env) -> str:
    """Return current two-digit month in context timezone."""
    return f"{fields.Date.context_today(env.user).month:02d}"


class ApartmentUtilityRate(models.Model):
    """Custom monthly electricity and water unit prices overriding Settings defaults.

    Example:
        rate = env["apartment.utility.rate"].create({
            "billing_year": 2026,
            "billing_month": "03",
            "electricity_unit_price": 0.30,
            "water_unit_price": 1.50,
        })
    """

    _name = "apartment.utility.rate"
    _description = "Monthly Utility Rate"
    _order = "billing_year desc, billing_month desc"
    _rec_name = "period_label"

    billing_year = fields.Integer(
        string="Billing Year",
        required=True,
        default=lambda self: _default_year(self.env),
    )
    billing_month = fields.Selection(
        selection=BillingMonth.choices(),
        string="Billing Month",
        required=True,
        default=lambda self: _default_month(self.env),
    )
    period_label = fields.Char(
        string="Billing Period",
        compute="_compute_period_label",
        store=True,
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
    electricity_unit_price = fields.Float(
        string="Electricity Price / Unit",
        digits=(12, 4),
        required=True,
        default=lambda self: get_default_utility_prices(self.env)[0],
    )
    water_unit_price = fields.Float(
        string="Water Price / Unit",
        digits=(12, 4),
        required=True,
        default=lambda self: get_default_utility_prices(self.env)[1],
    )
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        (
            "unique_billing_period_rate",
            "unique(billing_year, billing_month)",
            "Only one custom utility rate record can exist per month and year.",
        ),
        (
            "non_negative_utility_prices",
            "CHECK(electricity_unit_price >= 0 AND water_unit_price >= 0)",
            "Utility unit prices cannot be negative.",
        ),
    ]

    @api.depends("billing_year", "billing_month")
    def _compute_period_label(self):
        """Build sortable YYYY-MM display label."""
        for rate in self:
            if rate.billing_year and rate.billing_month:
                rate.period_label = f"{rate.billing_year:04d}-{rate.billing_month}"
            else:
                rate.period_label = ""

    @api.constrains("billing_year")
    def _check_billing_year(self):
        """Ensure billing_year falls within a sensible calendar range."""
        for rate in self:
            if rate.billing_year < 2000 or rate.billing_year > 2100:
                raise ValidationError(_("Billing Year must be between 2000 and 2100."))

    @api.model_create_multi
    def create(self, vals_list):
        """Propagate newly created monthly rates to draft readings of the same period."""
        rates = super().create(vals_list)
        rates._sync_draft_meter_readings()
        return rates

    def write(self, vals):
        """Propagate updated monthly rates to draft readings without touching confirmed ones."""
        result = super().write(vals)
        self._sync_draft_meter_readings()
        return result

    def _sync_draft_meter_readings(self):
        """Update unit prices on DRAFT meter readings matching each rate's month/year."""
        reading_model = self.env["apartment.meter.reading"]
        for rate in self:
            drafts = reading_model.search([
                ("billing_year", "=", rate.billing_year),
                ("billing_month", "=", rate.billing_month),
                ("state", "=", MeterReadingState.DRAFT),
            ])
            if drafts:
                drafts._apply_resolved_unit_prices()
