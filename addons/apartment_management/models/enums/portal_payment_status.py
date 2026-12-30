from enum import StrEnum


class PortalPaymentStatus(StrEnum):
    """Filter and badge status keys for the tenant /my/apartment/payments portal view."""

    ALL = "all"
    DONE = "done"
    PENDING = "pending"
    FAILED = "failed"
