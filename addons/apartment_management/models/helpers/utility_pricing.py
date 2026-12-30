from calendar import monthrange
from datetime import date

PARAM_DEFAULT_ELECTRICITY_PRICE = "apartment_management.default_electricity_unit_price"
PARAM_DEFAULT_WATER_PRICE = "apartment_management.default_water_unit_price"
PARAM_DEFAULT_DUE_DAYS = "apartment_management.default_due_days"
PARAM_RENT_PRODUCT_ID = "apartment_management.rent_product_id"
PARAM_ELECTRICITY_PRODUCT_ID = "apartment_management.electricity_product_id"
PARAM_WATER_PRODUCT_ID = "apartment_management.water_product_id"

DEFAULT_DUE_DAYS_FALLBACK = 7


def _read_float_param(env, key: str, default: float = 0.0) -> float:
    """Read a floating-point ir.config_parameter value with safe fallback."""
    raw = env["ir.config_parameter"].sudo().get_param(key)
    if not raw:
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def get_default_utility_prices(env) -> tuple[float, float]:
    """Return ``(electricity_unit_price, water_unit_price)`` configured in Settings."""
    elec = _read_float_param(env, PARAM_DEFAULT_ELECTRICITY_PRICE, 0.0)
    water = _read_float_param(env, PARAM_DEFAULT_WATER_PRICE, 0.0)
    return elec, water


def get_default_due_days(env) -> int:
    """Return default invoice due days from Settings, clamped to non-negative ints."""
    raw = env["ir.config_parameter"].sudo().get_param(PARAM_DEFAULT_DUE_DAYS)
    if not raw:
        return DEFAULT_DUE_DAYS_FALLBACK
    try:
        return max(0, int(raw))
    except (TypeError, ValueError):
        return DEFAULT_DUE_DAYS_FALLBACK


def _resolve_product(env, param_key: str, fallback_xmlid: str):
    """Resolve a configured product.product by ir.config_parameter ID or seeded XML ID."""
    raw = env["ir.config_parameter"].sudo().get_param(param_key)
    if raw:
        try:
            product = env["product.product"].browse(int(raw)).exists()
            if product:
                return product
        except (TypeError, ValueError):
            pass
    return env.ref(fallback_xmlid)


def get_billing_products(env) -> dict:
    """Return service products dict with keys ``rent``, ``electricity``, and ``water``."""
    return {
        "rent": _resolve_product(env, PARAM_RENT_PRODUCT_ID, "apartment_management.product_room_rent"),
        "electricity": _resolve_product(
            env, PARAM_ELECTRICITY_PRODUCT_ID, "apartment_management.product_electricity_fee"
        ),
        "water": _resolve_product(env, PARAM_WATER_PRODUCT_ID, "apartment_management.product_water_fee"),
    }


def resolve_monthly_unit_prices(env, billing_year: int, billing_month: str):
    """Return ``(elec_price, water_price, rate_record)`` prioritizing monthly rate over defaults."""
    rate = env["apartment.utility.rate"].search(
        [("billing_year", "=", billing_year), ("billing_month", "=", billing_month)],
        limit=1,
    )
    if rate:
        return rate.electricity_unit_price, rate.water_unit_price, rate
    default_elec, default_water = get_default_utility_prices(env)
    return default_elec, default_water, env["apartment.utility.rate"]


def month_date_bounds(billing_year: int, billing_month: str) -> tuple[date, date]:
    """Return ``(first_day, last_day)`` dates for a given ``(billing_year, billing_month)``."""
    month_num = int(billing_month)
    _, last_day = monthrange(billing_year, month_num)
    return date(billing_year, month_num, 1), date(billing_year, month_num, last_day)
