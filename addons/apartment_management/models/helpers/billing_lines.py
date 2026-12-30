from odoo import Command

from .utility_pricing import get_billing_products


def build_apartment_invoice_lines(
    env,
    lease,
    billing_year: int,
    billing_month: str,
    reading=None,
    include_rent: bool = True,
    include_utilities: bool = True,
) -> list:
    """Build Odoo Command.create line tuples for apartment rent, electricity, and water.

    :param env: Odoo Environment used to resolve configured billing products.
    :param lease: Target ``apartment.lease`` record.
    :param int billing_year: Calendar billing year.
    :param str billing_month: Two-digit BillingMonth value (``"01"``..``"12"``).
    :param reading: Optional ``apartment.meter.reading`` record for utility fees.
    :param bool include_rent: Include monthly room rent line when True.
    :param bool include_utilities: Include electricity and water lines when True and reading set.
    :return: List of ``Command.create(...)`` operations for ``account.move.invoice_line_ids``.
    """
    products = get_billing_products(env)
    period_label = f"{billing_year:04d}-{billing_month}"
    lines = []

    if include_rent:
        lines.append(Command.create({
            "product_id": products["rent"].id,
            "name": f"Room Rent - {lease.room_id.code} ({period_label})",
            "quantity": 1.0,
            "price_unit": lease.monthly_rent,
        }))

    if include_utilities and reading:
        lines.append(Command.create({
            "product_id": products["electricity"].id,
            "name": (
                f"Electricity ({reading.electricity_prev:.2f} -> "
                f"{reading.electricity_curr:.2f} kWh) - {period_label}"
            ),
            "quantity": reading.electricity_usage,
            "price_unit": reading.electricity_unit_price,
        }))
        lines.append(Command.create({
            "product_id": products["water"].id,
            "name": (
                f"Water ({reading.water_prev:.2f} -> "
                f"{reading.water_curr:.2f} m3) - {period_label}"
            ),
            "quantity": reading.water_usage,
            "price_unit": reading.water_unit_price,
        }))

    return lines
