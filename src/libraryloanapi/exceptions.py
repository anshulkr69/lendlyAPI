class DomainError(Exception):
    """Base class for all business-rule failures."""

class NotFoundError(DomainError):
    pass

class ConflictError(DomainError):
    pass

class RuleViolation(DomainError):
    pass