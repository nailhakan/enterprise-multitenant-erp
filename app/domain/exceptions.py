class DomainException(Exception):
    """Base exception for all enterprise domain exceptions."""
    def __init__(self, message: str, code: str = "DOMAIN_ERROR"):
        super().__init__(message)
        self.message = message
        self.code = code


class EntityNotFoundError(DomainException):
    """Exception raised when a requested domain entity is not found."""
    def __init__(self, entity_name: str, identifier: str):
        super().__init__(
            message=f"{entity_name} with identifier '{identifier}' was not found.",
            code="ENTITY_NOT_FOUND"
        )


class TenantNotFoundError(DomainException):
    """Exception raised when the requested tenant schema does not exist."""
    def __init__(self, tenant_id: str):
        super().__init__(
            message=f"Tenant '{tenant_id}' was not found or is inactive.",
            code="TENANT_NOT_FOUND"
        )


class TenantSuspendedError(DomainException):
    """Exception raised when a tenant has been suspended due to billing or violation."""
    def __init__(self, tenant_id: str):
        super().__init__(
            message=f"Tenant '{tenant_id}' is currently suspended.",
            code="TENANT_SUSPENDED"
        )


class InvalidCredentialsError(DomainException):
    """Exception raised during failed authentication attempts."""
    def __init__(self):
        super().__init__(
            message="Invalid username, email, or password credentials.",
            code="INVALID_CREDENTIALS"
        )


class PermissionDeniedError(DomainException):
    """Exception raised when a user lacks required permissions."""
    def __init__(self, permission: str):
        super().__init__(
            message=f"Access denied. Missing required permission: {permission}",
            code="PERMISSION_DENIED"
        )
