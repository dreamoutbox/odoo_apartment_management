from odoo import fields, models

from .enums.meter_reading_state import MeterReadingState
from .helpers.utility_pricing import (
    DEFAULT_DUE_DAYS_FALLBACK,
    PARAM_DEFAULT_DUE_DAYS,
    PARAM_DEFAULT_ELECTRICITY_PRICE,
    PARAM_DEFAULT_WATER_PRICE,
    PARAM_ELECTRICITY_PRODUCT_ID,
    PARAM_RENT_PRODUCT_ID,
    PARAM_WATER_PRODUCT_ID,
)


class ResConfigSettings(models.TransientModel):
    """Apartment Management configuration fields in Settings > Apartment.

    Example:
        settings = env["res.config.settings"].create({"apartment_default_electricity_unit_price": 0.25})
        settings.execute()
    """

    _inherit = "res.config.settings"

    apartment_default_electricity_unit_price = fields.Float(
        string="Default Electricity Price / Unit",
        digits=(12, 4),
        config_parameter=PARAM_DEFAULT_ELECTRICITY_PRICE,
    )
    apartment_default_water_unit_price = fields.Float(
        string="Default Water Price / Unit",
        digits=(12, 4),
        config_parameter=PARAM_DEFAULT_WATER_PRICE,
    )
    apartment_default_due_days = fields.Integer(
        string="Default Invoice Due Days",
        default=DEFAULT_DUE_DAYS_FALLBACK,
        config_parameter=PARAM_DEFAULT_DUE_DAYS,
    )
    apartment_rent_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Room Rent Product",
        domain=[("type", "=", "service")],
        config_parameter=PARAM_RENT_PRODUCT_ID,
    )
    apartment_electricity_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Electricity Fee Product",
        domain=[("type", "=", "service")],
        config_parameter=PARAM_ELECTRICITY_PRODUCT_ID,
    )
    apartment_water_product_id = fields.Many2one(
        comodel_name="product.product",
        string="Water Fee Product",
        domain=[("type", "=", "service")],
        config_parameter=PARAM_WATER_PRODUCT_ID,
    )

    def set_values(self):
        """Persist settings and refresh draft meter readings without monthly overrides."""
        super().set_values()
        draft_readings = self.env["apartment.meter.reading"].search([
            ("state", "=", MeterReadingState.DRAFT),
            ("utility_rate_id", "=", False),
        ])
        if draft_readings:
            draft_readings._apply_resolved_unit_prices()
