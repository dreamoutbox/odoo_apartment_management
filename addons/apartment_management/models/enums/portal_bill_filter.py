from enum import StrEnum


class PortalBillFilter(StrEnum):
    """Filter keys for the tenant /my/apartment/bills portal view."""

    ALL = "all"
    UNPAID = "unpaid"
    PAID = "paid"
