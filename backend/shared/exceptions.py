"""Custom exceptions for the system."""
from typing import Optional


class ControlledAIException(Exception):
    """Base exception for controlled AI system."""
    pass


class SAPReadOnlyException(ControlledAIException):
    """Raised when attempting to write to SAP."""
    def __init__(self, message: str = "SAP integration is read-only. Write operations are not allowed."):
        self.message = message
        super().__init__(self.message)


class ApprovalRequiredException(ControlledAIException):
    """Raised when attempting to execute without approval."""
    def __init__(self, message: str = "Human approval is required before executing this action."):
        self.message = message
        super().__init__(self.message)


class SAPUnavailableException(ControlledAIException):
    """Raised when SAP is unavailable."""
    def __init__(self, message: str = "SAP service is currently unavailable."):
        self.message = message
        super().__init__(self.message)


class LowConfidenceException(ControlledAIException):
    """Raised when confidence is too low for execution."""
    def __init__(self, confidence: float, threshold: float):
        self.confidence = confidence
        self.threshold = threshold
        self.message = f"Confidence {confidence} is below threshold {threshold}. Action cannot be executed."
        super().__init__(self.message)


class AmbiguousIntentException(ControlledAIException):
    """Raised when intent cannot be determined."""
    def __init__(self, message: str = "Customer intent is ambiguous and requires human clarification."):
        self.message = message
        super().__init__(self.message)


class HostileInputException(ControlledAIException):
    """Raised when hostile or aggressive input is detected."""
    def __init__(self, message: str = "Hostile or aggressive input detected. Escalating to human."):
        self.message = message
        super().__init__(self.message)


class IncompleteDataException(ControlledAIException):
    """Raised when required data is incomplete."""
    def __init__(self, missing_fields: list):
        self.missing_fields = missing_fields
        self.message = f"Incomplete data. Missing fields: {', '.join(missing_fields)}"
        super().__init__(self.message)


class ConflictingDataException(ControlledAIException):
    """Raised when data conflicts are detected."""
    def __init__(self, conflicts: dict):
        self.conflicts = conflicts
        self.message = f"Data conflicts detected: {conflicts}"
        super().__init__(self.message)
