from .selection_enum import SelectionEnum


class RoomType(SelectionEnum):
    """Room layout categories for apartment rooms.

    Example:
        room_type = fields.Selection(RoomType.choices(), default=RoomType.STUDIO)
    """

    STUDIO = "studio"
    ONE_BEDROOM = "one_bedroom"
    TWO_BEDROOM = "two_bedroom"
    OTHER = "other"


RoomType._labels = {
    RoomType.STUDIO: "Studio",
    RoomType.ONE_BEDROOM: "1 Bedroom",
    RoomType.TWO_BEDROOM: "2 Bedroom",
    RoomType.OTHER: "Other",
}
