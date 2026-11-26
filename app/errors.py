"""Exceptions raised by the tracker's services."""


class TrackerError(Exception):
    """Base class for all tracker errors."""


class ValidationError(TrackerError):
    """Input is missing or malformed (e.g., an intake with no source)."""


class NotFound(TrackerError):
    """The requested request or item does not exist."""


class AccessDenied(TrackerError):
    """The actor is not authorized (NFR-1, FR-8). Always logged."""


class AuthorityViolation(TrackerError):
    """An action would cross the human-authority boundary (FR-6, NFR-7, NFR-8)."""


class StaleState(TrackerError):
    """The item changed since the reviewer loaded it; resubmit against current state."""
