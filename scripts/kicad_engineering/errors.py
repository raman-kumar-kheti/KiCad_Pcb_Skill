class EngineeringError(Exception):
    """An actionable failure, never a simulated success."""
    code = "engineering_error"


class Unsupported(EngineeringError):
    code = "unsupported"


class Conflict(EngineeringError):
    code = "conflict"


class VerificationError(EngineeringError):
    code = "verification_failed"
