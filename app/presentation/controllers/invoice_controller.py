from typing import List
from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, select
import uuid

from app.application.dtos.schemas import InvoiceCreate, InvoiceResponse
from app.infrastructure.database import get_db_session
from app.infrastructure.repositories.sql_repositories import InvoiceRepository
from app.presentation.dependencies import RequiresPermission
from app.domain.entities.tenant_models import Invoice

router = APIRouter(prefix="/invoices", tags=["ERP Invoices"])

@router.post(
    "",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RequiresPermission("invoice:create"))]
)
async def create_invoice(
    payload: InvoiceCreate,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Creates a new ERP Invoice record inside the tenant's isolated schema.
    Requires 'invoice:create' permission.
    """
    repo = InvoiceRepository(db)
    invoice = await repo.create(
        customer_id=payload.customer_id,
        invoice_number=payload.invoice_number,
        amount=payload.amount,
        currency=payload.currency,
        issue_date=payload.issue_date,
        due_date=payload.due_date
    )
    return invoice


@router.get(
    "/customer/{customer_id}",
    response_model=List[InvoiceResponse],
    dependencies=[Depends(RequiresPermission("invoice:read"))]
)
async def list_customer_invoices(
    customer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Lists all invoices for a given customer inside the tenant's isolated schema.
    Requires 'invoice:read' permission.
    """
    repo = InvoiceRepository(db)
    invoices = await repo.list_by_customer(customer_id)
    return invoices


@router.delete(
    "/{invoice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(RequiresPermission("invoice:delete"))]
)
async def delete_invoice(
    invoice_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Deletes an invoice from the tenant's isolated schema.
    Requires 'invoice:delete' permission.
    Triggers the audit log tracker to register deletion.
    """
    stmt = select(Invoice).where(Invoice.id == invoice_id)
    result = await db.execute(stmt)
    invoice = result.scalar_one_or_none()

    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found."
        )

    await db.delete(invoice)
    await db.commit()
