from enum import StrEnum


class SelectionEnum(StrEnum):
    """Base StrEnum providing Odoo Selection (value, label) tuples.

    Subclasses define a class-level ``_labels`` dict mapping each enum value
    to its human-readable label.

    Example:
        class RoomState(SelectionEnum):
            AVAILABLE = "available"
            _labels = {"available": "Available"}
        RoomState.choices()  # [("available", "Available")]
    """

    @classmethod
    def choices(cls) -> list[tuple[str, str]]:
        """Return ordered ``(value, label)`` pairs for an Odoo Selection field."""
        labels = getattr(cls, "_labels", {})
        return [(member.value, labels.get(member.value, member.name.replace("_", " ").title())) for member in cls]

    @classmethod
    def label_for(cls, value: str | None) -> str:
        """Return the human-readable label for ``value``, or an empty string if unset."""
        if not value:
            return ""
        labels = getattr(cls, "_labels", {})
        return labels.get(value, str(value))
