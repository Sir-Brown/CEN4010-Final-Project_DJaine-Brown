"""Injectable clock so overdue behavior can be tested deterministically."""
from datetime import date, datetime

_frozen = None


def freeze(dt: datetime) -> None:
    global _frozen
    _frozen = dt


def unfreeze() -> None:
    global _frozen
    _frozen = None


def now() -> datetime:
    return _frozen or datetime.now().replace(microsecond=0)


def today() -> date:
    return now().date()
