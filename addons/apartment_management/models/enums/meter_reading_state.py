from .selection_enum import SelectionEnum


class MeterReadingState(SelectionEnum):
    """Lifecycle states for a monthly utility meter reading record.

    Example:
        state = fields.Selection(MeterReadingState.choices(), default=MeterReadingState.DRAFT)
    """

    DRAFT = "draft"
    CONFIRMED = "confirmed"
    BILLED = "billed"


MeterReadingState._labels = {
    MeterReadingState.DRAFT: "Draft",
    MeterReadingState.CONFIRMED: "Confirmed",
    MeterReadingState.BILLED: "Billed",
}
