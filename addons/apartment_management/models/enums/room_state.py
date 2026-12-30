from .selection_enum import SelectionEnum


class RoomState(SelectionEnum):
    """Lifecycle states for an apartment room.

    Example:
        state = fields.Selection(RoomState.choices(), default=RoomState.AVAILABLE)
    """

    AVAILABLE = "available"
    OCCUPIED = "occupied"
    MAINTENANCE = "maintenance"


RoomState._labels = {
    RoomState.AVAILABLE: "Available",
    RoomState.OCCUPIED: "Occupied",
    RoomState.MAINTENANCE: "Maintenance",
}
