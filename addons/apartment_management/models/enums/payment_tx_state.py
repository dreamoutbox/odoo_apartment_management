from .selection_enum import SelectionEnum


class PaymentTxState(SelectionEnum):
    """Summary status of online payment transactions linked to an apartment invoice.

    Example:
        state = fields.Selection(PaymentTxState.choices(), default=PaymentTxState.NONE)
    """

    NONE = "none"
    DRAFT = "draft"
    PENDING = "pending"
    AUTHORIZED = "authorized"
    DONE = "done"
    CANCEL = "cancel"
    ERROR = "error"


PaymentTxState._labels = {
    PaymentTxState.NONE: "No Online Payment",
    PaymentTxState.DRAFT: "Draft",
    PaymentTxState.PENDING: "Pending",
    PaymentTxState.AUTHORIZED: "Authorized",
    PaymentTxState.DONE: "Confirmed",
    PaymentTxState.CANCEL: "Cancelled",
    PaymentTxState.ERROR: "Error",
}
