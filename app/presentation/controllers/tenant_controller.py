import uuid
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.application.dtos.schemas import TenantSignupRequest, TenantSignupResponse
from app.infrastructure.database import get_db_session, engine, async_session_factory
from app.infrastructure.security import hash_password
from app.infrastructure.services.provisioner import TenantProvisioner
from app.domain.entities.global_models import Tenant, GlobalUser

router = APIRouter(prefix="/tenants", tags=["Tenants Management"])

@router.post("/signup", response_model=TenantSignupResponse, status_code=status.HTTP_201_CREATED)
async def signup_tenant(
    payload: TenantSignupRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Saves new Tenant metadata to the public schema, hashes admin passwords,
    and initiates the dynamic PostgreSQL schema-provisioning pipeline in the background.
    """
    # 1. Check if email already exists globally
    stmt = select(GlobalUser).where(GlobalUser.email == str(payload.admin_email))
    result = await db.execute(stmt)
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An administrator with this email is already registered globally."
        )

    # 2. Insert tenant registration metadata into global registry
    tenant_id = uuid.uuid4()
    schema_name = f"tenant_{tenant_id.hex}"

    new_tenant = Tenant(
        id=tenant_id,
        name=payload.company_name,
        schema_name=schema_name,
        status="provisioning",
        subscription_tier=payload.subscription_tier
    )
    db.add(new_tenant)

    # 3. Create global user account
    global_user = GlobalUser(
        email=str(payload.admin_email),
        password_hash=hash_password(payload.admin_password),
        is_active=True,
        is_superadmin=False
    )
    db.add(global_user)
    
    # Flush changes to assign IDs to models
    await db.flush()

    # Copy identifiers to execute provisioning task in background
    global_user_id = global_user.id

    # Commit the global entries before starting background task
    await db.commit()

    # 4. Asynchronously provision schema in a non-blocking background task
    provisioner = TenantProvisioner(engine=engine, session_factory=async_session_factory)
    background_tasks.add_task(
        provisioner.provision_tenant,
        tenant_id=tenant_id,
        admin_email=str(payload.admin_email),
        admin_name=payload.admin_name,
        global_user_id=global_user_id
    )

    return TenantSignupResponse(
        tenant_id=tenant_id,
        schema_name=schema_name,
        company_name=payload.company_name,
        admin_email=str(payload.admin_email),
        message="Workspace registration initiated. System is provisioning your isolated database schema in the background."
    )
