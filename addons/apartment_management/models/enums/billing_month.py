from .selection_enum import SelectionEnum


class BillingMonth(SelectionEnum):
    """Calendar billing months stored as zero-padded two-digit strings for chronological sorting.

    Example:
        month = fields.Selection(BillingMonth.choices(), default=BillingMonth.JANUARY)
    """

    JANUARY = "01"
    FEBRUARY = "02"
    MARCH = "03"
    APRIL = "04"
    MAY = "05"
    JUNE = "06"
    JULY = "07"
    AUGUST = "08"
    SEPTEMBER = "09"
    OCTOBER = "10"
    NOVEMBER = "11"
    DECEMBER = "12"

    @classmethod
    def from_int(cls, month_number: int) -> "BillingMonth":
        """Convert 1..12 month integer to BillingMonth enum member."""
        return cls(f"{month_number:02d}")


BillingMonth._labels = {
    BillingMonth.JANUARY: "January",
    BillingMonth.FEBRUARY: "February",
    BillingMonth.MARCH: "March",
    BillingMonth.APRIL: "April",
    BillingMonth.MAY: "May",
    BillingMonth.JUNE: "June",
    BillingMonth.JULY: "July",
    BillingMonth.AUGUST: "August",
    BillingMonth.SEPTEMBER: "September",
    BillingMonth.OCTOBER: "October",
    BillingMonth.NOVEMBER: "November",
    BillingMonth.DECEMBER: "December",
}
