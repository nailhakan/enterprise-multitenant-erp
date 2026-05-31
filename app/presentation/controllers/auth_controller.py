from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.application.dtos.schemas import LoginRequest, TokenResponse
from app.infrastructure.database import get_db_session
from app.infrastructure.security import verify_password, create_access_token
from app.domain.entities.global_models import GlobalUser, TenantUserMapping

router = APIRouter(prefix="/auth", tags=["Global Authentication"])

@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Authenticates global users against global credentials,
    resolves their active tenant workspace, and issues a JWT access token.
    """
    # 1. Look up global user
    stmt = select(GlobalUser).where(GlobalUser.email == str(payload.email))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your global user account has been suspended."
        )

    # 2. Resolve mapped tenant(s)
    mapping_stmt = select(TenantUserMapping).where(TenantUserMapping.global_user_id == user.id)
    mapping_result = await db.execute(mapping_stmt)
    mappings = mapping_result.scalars().all()

    if not mappings:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is active but not mapped to any tenant workspace. Please contact system support."
        )

    # Resolve primary or first workspace mapping
    primary_mapping = next((m for m in mappings if m.is_primary), mappings[0])
    
    # 3. Generate JWT containing global user identifier
    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email}
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        tenant_id=primary_mapping.tenant_id
    )
