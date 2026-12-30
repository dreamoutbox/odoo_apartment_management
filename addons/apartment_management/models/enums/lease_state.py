from .selection_enum import SelectionEnum


class LeaseState(SelectionEnum):
    """Lifecycle states for an apartment lease contract.

    Example:
        state = fields.Selection(LeaseState.choices(), default=LeaseState.DRAFT)
    """

    DRAFT = "draft"
    ACTIVE = "active"
    EXPIRED = "expired"
    TERMINATED = "terminated"
    CANCELLED = "cancelled"


LeaseState._labels = {
    LeaseState.DRAFT: "Draft",
    LeaseState.ACTIVE: "Active",
    LeaseState.EXPIRED: "Expired",
    LeaseState.TERMINATED: "Terminated",
    LeaseState.CANCELLED: "Cancelled",
}
