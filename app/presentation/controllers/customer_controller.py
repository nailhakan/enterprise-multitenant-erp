from typing import List
from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.application.dtos.schemas import CustomerCreate, CustomerResponse
from app.infrastructure.database import get_db_session
from app.infrastructure.repositories.sql_repositories import CustomerRepository
from app.presentation.dependencies import RequiresPermission
from app.domain.entities.tenant_models import User

router = APIRouter(prefix="/customers", tags=["CRM Customers"])

@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RequiresPermission("customer:create"))]
)
async def create_customer(
    payload: CustomerCreate,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Creates a new CRM Customer record inside the tenant's isolated schema.
    Requires 'customer:create' permission.
    """
    repo = CustomerRepository(db)
    customer = await repo.create(
        name=payload.name,
        email=payload.email,
        company=payload.company,
        phone=payload.phone
    )
    return customer


@router.get(
    "",
    response_model=List[CustomerResponse],
    dependencies=[Depends(RequiresPermission("customer:read"))]
)
async def list_customers(
    db: AsyncSession = Depends(get_db_session)
):
    """
    Retrieves all CRM Customer records scoped to the tenant's isolated schema.
    Requires 'customer:read' permission.
    """
    repo = CustomerRepository(db)
    customers = await repo.list_all()
    return customers
