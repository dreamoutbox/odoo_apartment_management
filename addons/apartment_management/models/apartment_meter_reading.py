from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .enums.billing_month import BillingMonth
from .enums.lease_state import LeaseState
from .enums.meter_reading_state import MeterReadingState
from .helpers.utility_pricing import month_date_bounds, resolve_monthly_unit_prices

_LOCKED_AFTER_CONFIRM_FIELDS = {
    "room_id",
    "billing_year",
    "billing_month",
    "electricity_prev",
    "electricity_curr",
    "water_prev",
    "water_curr",
    "electricity_unit_price",
    "water_unit_price",
    "utility_rate_id",
}


class ApartmentMeterReading(models.Model):
    """Monthly electricity and water meter readings and fee calculation per room.

    Example:
        reading = env["apartment.meter.reading"].create({
            "room_id": room.id,
            "billing_year": 2026,
            "billing_month": "03",
            "electricity_curr": 1150.0,
            "water_curr": 45.0,
        })
    """

    _name = "apartment.meter.reading"
    _description = "Monthly Room Utility Meter Reading"
    _inherit = ["mail.thread"]
    _order = "billing_year desc, billing_month desc, room_id"

    name = fields.Char(
        string="Reference",
        compute="_compute_name",
        store=True,
    )
    room_id = fields.Many2one(
        comodel_name="apartment.room",
        string="Room",
        required=True,
        ondelete="restrict",
        tracking=True,
    )
    lease_id = fields.Many2one(
        comodel_name="apartment.lease",
        string="Lease Contract",
        ondelete="set null",
        tracking=True,
    )
    billing_year = fields.Integer(
        string="Billing Year",
        required=True,
        default=lambda self: fields.Date.context_today(self).year,
        tracking=True,
    )
    billing_month = fields.Selection(
        selection=BillingMonth.choices(),
        string="Billing Month",
        required=True,
        default=lambda self: f"{fields.Date.context_today(self).month:02d}",
        tracking=True,
    )
    reading_date = fields.Date(
        string="Reading Date",
        required=True,
        default=fields.Date.context_today,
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
    electricity_prev = fields.Float(
        string="Previous Electricity (kWh)",
        digits=(12, 2),
        default=0.0,
    )
    electricity_curr = fields.Float(
        string="Current Electricity (kWh)",
        digits=(12, 2),
        default=0.0,
    )
    electricity_usage = fields.Float(
        string="Electricity Usage (kWh)",
        digits=(12, 2),
        compute="_compute_usage_and_fees",
        store=True,
    )
    water_prev = fields.Float(
        string="Previous Water (m3)",
        digits=(12, 2),
        default=0.0,
    )
    water_curr = fields.Float(
        string="Current Water (m3)",
        digits=(12, 2),
        default=0.0,
    )
    water_usage = fields.Float(
        string="Water Usage (m3)",
        digits=(12, 2),
        compute="_compute_usage_and_fees",
        store=True,
    )
    utility_rate_id = fields.Many2one(
        comodel_name="apartment.utility.rate",
        string="Monthly Rate Override",
        ondelete="set null",
    )
    electricity_unit_price = fields.Float(
        string="Electricity Price / Unit",
        digits=(12, 4),
        default=0.0,
    )
    water_unit_price = fields.Float(
        string="Water Price / Unit",
        digits=(12, 4),
        default=0.0,
    )
    electricity_fee = fields.Monetary(
        string="Electricity Fee",
        currency_field="currency_id",
        compute="_compute_usage_and_fees",
        store=True,
    )
    water_fee = fields.Monetary(
        string="Water Fee",
        currency_field="currency_id",
        compute="_compute_usage_and_fees",
        store=True,
    )
    total_utility_fee = fields.Monetary(
        string="Total Utility Fee",
        currency_field="currency_id",
        compute="_compute_usage_and_fees",
        store=True,
    )
    state = fields.Selection(
        selection=MeterReadingState.choices(),
        string="Status",
        default=MeterReadingState.DRAFT,
        required=True,
        tracking=True,
    )
    invoice_id = fields.Many2one(
        comodel_name="account.move",
        string="Bill / Invoice",
        readonly=True,
        copy=False,
        ondelete="set null",
    )
    notes = fields.Text(string="Notes")

    _sql_constraints = [
        (
            "unique_room_monthly_reading",
            "unique(room_id, billing_year, billing_month)",
            "Only one meter reading record can exist per room, year, and month.",
        ),
        (
            "non_negative_meter_readings",
            "CHECK(electricity_prev >= 0 AND electricity_curr >= 0 "
            "AND water_prev >= 0 AND water_curr >= 0)",
            "Meter readings cannot be negative.",
        ),
        (
            "non_negative_reading_prices",
            "CHECK(electricity_unit_price >= 0 AND water_unit_price >= 0)",
            "Unit prices cannot be negative.",
        ),
    ]

    @api.depends("room_id.code", "billing_year", "billing_month")
    def _compute_name(self):
        """Compute readable reference combining room code and YYYY-MM period."""
        for reading in self:
            if reading.room_id and reading.billing_year and reading.billing_month:
                reading.name = (
                    f"{reading.room_id.code} ({reading.billing_year:04d}-{reading.billing_month})"
                )
            else:
                reading.name = "New Reading"

    @api.depends(
        "electricity_prev",
        "electricity_curr",
        "water_prev",
        "water_curr",
        "electricity_unit_price",
        "water_unit_price",
    )
    def _compute_usage_and_fees(self):
        """Compute electricity and water usages and monetary utility fees."""
        for reading in self:
            elec_usage = max(0.0, (reading.electricity_curr or 0.0) - (reading.electricity_prev or 0.0))
            water_usage = max(0.0, (reading.water_curr or 0.0) - (reading.water_prev or 0.0))
            elec_fee = elec_usage * (reading.electricity_unit_price or 0.0)
            water_fee = water_usage * (reading.water_unit_price or 0.0)
            reading.electricity_usage = elec_usage
            reading.water_usage = water_usage
            reading.electricity_fee = elec_fee
            reading.water_fee = water_fee
            reading.total_utility_fee = elec_fee + water_fee

    @api.onchange("room_id", "billing_year", "billing_month")
    def _onchange_room_or_period(self):
        """Pre-fill previous meter readings, active lease, and period unit prices."""
        if not self.billing_year or not self.billing_month:
            return
        elec_price, water_price, rate = resolve_monthly_unit_prices(
            self.env, self.billing_year, self.billing_month
        )
        self.electricity_unit_price = elec_price
        self.water_unit_price = water_price
        self.utility_rate_id = rate

        if not self.room_id:
            return
        prev_elec, prev_water = self._get_previous_meter_values(
            self.room_id, self.billing_year, self.billing_month
        )
        self.electricity_prev = prev_elec
        self.water_prev = prev_water
        if not self.lease_id:
            self.lease_id = self._find_matching_lease(
                self.room_id, self.billing_year, self.billing_month
            )

    def _get_previous_meter_values(self, room, billing_year: int, billing_month: str) -> tuple[float, float]:
        """Return prior month current readings for ``room``, or initial meters if none exist."""
        prior = self.search(
            [
                ("room_id", "=", room.id),
                "|",
                ("billing_year", "<", billing_year),
                "&",
                ("billing_year", "=", billing_year),
                ("billing_month", "<", billing_month),
            ],
            order="billing_year desc, billing_month desc",
            limit=1,
        )
        if prior:
            return prior.electricity_curr, prior.water_curr
        return room.initial_electricity_meter, room.initial_water_meter

    def _find_matching_lease(self, room, billing_year: int, billing_month: str):
        """Find an active lease for ``room`` overlapping the billing month."""
        period_start, period_end = month_date_bounds(billing_year, billing_month)
        return self.env["apartment.lease"].search(
            [
                ("room_id", "=", room.id),
                ("state", "=", LeaseState.ACTIVE),
                ("start_date", "<=", period_end),
                ("effective_end_date", ">=", period_start),
            ],
            limit=1,
        )

    @api.model_create_multi
    def create(self, vals_list):
        """Auto-fill previous meters, matching lease, and unit prices when omitted."""
        today = fields.Date.context_today(self)
        room_model = self.env["apartment.room"]
        for vals in vals_list:
            year = vals.setdefault("billing_year", today.year)
            month = vals.setdefault("billing_month", f"{today.month:02d}")
            room_id = vals.get("room_id")
            if room_id:
                room = room_model.browse(room_id)
                if "electricity_prev" not in vals or "water_prev" not in vals:
                    prev_elec, prev_water = self._get_previous_meter_values(room, year, month)
                    vals.setdefault("electricity_prev", prev_elec)
                    vals.setdefault("water_prev", prev_water)
                if not vals.get("lease_id"):
                    lease = self._find_matching_lease(room, year, month)
                    if lease:
                        vals["lease_id"] = lease.id
            elec_price, water_price, rate = resolve_monthly_unit_prices(self.env, year, month)
            vals.setdefault("electricity_unit_price", elec_price)
            vals.setdefault("water_unit_price", water_price)
            if rate and "utility_rate_id" not in vals:
                vals["utility_rate_id"] = rate.id
        return super().create(vals_list)

    def write(self, vals):
        """Guard confirmed/billed readings from mutations unless unlocked for billing."""
        if not self.env.context.get("_allow_billing_state_update"):
            locked_keys = _LOCKED_AFTER_CONFIRM_FIELDS & set(vals.keys())
            if locked_keys:
                non_draft = self.filtered(lambda r: r.state != MeterReadingState.DRAFT)
                if non_draft:
                    raise UserError(
                        _("Confirmed or billed meter readings cannot be modified. Reset to Draft first.")
                    )
        return super().write(vals)

    def _apply_resolved_unit_prices(self):
        """Refresh unit prices on draft readings from monthly rate or Settings defaults."""
        for reading in self:
            if reading.state != MeterReadingState.DRAFT:
                continue
            elec_price, water_price, rate = resolve_monthly_unit_prices(
                self.env, reading.billing_year, reading.billing_month
            )
            reading.write({
                "electricity_unit_price": elec_price,
                "water_unit_price": water_price,
                "utility_rate_id": rate.id if rate else False,
            })

    @api.constrains("electricity_prev", "electricity_curr", "water_prev", "water_curr")
    def _check_meter_progression(self):
        """Ensure current meter readings are never lower than previous readings."""
        for reading in self:
            if reading.electricity_curr < reading.electricity_prev:
                raise ValidationError(
                    _("Current electricity reading cannot be less than previous reading.")
                )
            if reading.water_curr < reading.water_prev:
                raise ValidationError(
                    _("Current water reading cannot be less than previous reading.")
                )

    @api.constrains("billing_year")
    def _check_billing_year(self):
        """Ensure billing_year falls within a sensible calendar range."""
        for reading in self:
            if reading.billing_year < 2000 or reading.billing_year > 2100:
                raise ValidationError(_("Billing Year must be between 2000 and 2100."))

    def action_confirm(self):
        """Freeze resolved unit prices and mark reading ready for billing."""
        for reading in self:
            if reading.state != MeterReadingState.DRAFT:
                raise UserError(_("Only draft meter readings can be confirmed."))
            reading._apply_resolved_unit_prices()
            reading.state = MeterReadingState.CONFIRMED

    def action_reset_draft(self):
        """Return confirmed unbilled readings to draft for corrections."""
        for reading in self:
            if reading.state == MeterReadingState.BILLED:
                raise UserError(_("Billed meter readings cannot be reset unless their invoice is cancelled."))
            if reading.state != MeterReadingState.CONFIRMED:
                raise UserError(_("Only confirmed meter readings can be reset to draft."))
            reading.state = MeterReadingState.DRAFT
