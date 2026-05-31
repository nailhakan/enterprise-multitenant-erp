import uuid
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.infrastructure.database import get_db_session
from app.infrastructure.services.auditor import user_id_context
from app.infrastructure.security import decode_access_token
from app.domain.entities.global_models import TenantUserMapping, GlobalUser
from app.domain.entities.tenant_models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/v1/auth/login")

async def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db_session)
) -> User:
    """
    FastAPI dependency that extracts the JWT, resolves the global user,
    verifies tenant mapping, sets the audit user context, and loads the tenant-scoped user.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
        
    global_user_id_str: str = payload.get("sub")
    if not global_user_id_str:
        raise credentials_exception
        
    try:
        global_user_id = uuid.UUID(global_user_id_str)
    except ValueError:
        raise credentials_exception

    # Get active tenant ID attached to request state by TenantMiddleware
    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Request is missing active tenant context."
        )

    # 1. Verify global user is mapped to this tenant
    mapping_stmt = select(TenantUserMapping).where(
        TenantUserMapping.global_user_id == global_user_id,
        TenantUserMapping.tenant_id == tenant_id
    )
    mapping_result = await db.execute(mapping_stmt)
    mapping = mapping_result.scalar_one_or_none()
    
    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this tenant workspace."
        )

    # 2. Fetch the tenant-scoped user record with Role and Permissions preloaded
    user_stmt = select(User).where(User.id == mapping.tenant_scoped_user_id)
    user_result = await db.execute(user_stmt)
    user = user_result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant-scoped user profile not found."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated in this tenant workspace."
        )

    # 3. Set the audit user ID context variable for database change tracking
    user_id_context.set(user.id)

    return user


class RequiresPermission:
    """FastAPI authorization guard evaluating granular permission strings."""
    def __init__(self, permission_code: str):
        self.permission_code = permission_code

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        # Load user role permissions
        user_permissions = [p.code for p in current_user.role.permissions]
        
        if self.permission_code not in user_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Missing required permission: {self.permission_code}"
            )
            
        return current_user
