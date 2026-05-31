import uuid
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.repositories import (
    ITenantRepository,
    IUserRepository,
    ICustomerRepository,
    IInvoiceRepository
)
from app.domain.entities.global_models import Tenant
from app.domain.entities.tenant_models import User, Customer, Invoice

class TenantRepository(ITenantRepository):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, tenant_id: uuid.UUID) -> Optional[Tenant]:
        # Using select qualified explicitly for public schema since it is a global entity
        stmt = select(Tenant).where(Tenant.id == tenant_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_schema_name(self, schema_name: str) -> Optional[Tenant]:
        stmt = select(Tenant).where(Tenant.schema_name == schema_name)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, name: str, schema_name: str, subscription_tier: str) -> Tenant:
        tenant = Tenant(
            name=name,
            schema_name=schema_name,
            status="provisioning",
            subscription_tier=subscription_tier
        )
        self.db.add(tenant)
        await self.db.flush()
        return tenant


class UserRepository(IUserRepository):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, email: str, name: str, role_id: uuid.UUID) -> User:
        user = User(
            email=email,
            name=name,
            role_id=role_id,
            is_active=True
        )
        self.db.add(user)
        await self.db.flush()
        return user


class CustomerRepository(ICustomerRepository):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, customer_id: uuid.UUID) -> Optional[Customer]:
        stmt = select(Customer).where(Customer.id == customer_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, name: str, email: str, company: Optional[str], phone: Optional[str]) -> Customer:
        customer = Customer(
            name=name,
            email=email,
            company=company,
            phone=phone,
            status="active"
        )
        self.db.add(customer)
        await self.db.flush()
        return customer

    async def list_all(self) -> List[Customer]:
        stmt = select(Customer).order_by(Customer.name)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())


class InvoiceRepository(IInvoiceRepository):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, invoice_id: uuid.UUID) -> Optional[Invoice]:
        stmt = select(Invoice).where(Invoice.id == invoice_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, customer_id: uuid.UUID, invoice_number: str, amount: float, currency: str, issue_date: datetime, due_date: datetime) -> Invoice:
        invoice = Invoice(
            customer_id=customer_id,
            invoice_number=invoice_number,
            amount=amount,
            currency=currency,
            issue_date=issue_date,
            due_date=due_date,
            status="draft"
        )
        self.db.add(invoice)
        await self.db.flush()
        return invoice

    async def list_by_customer(self, customer_id: uuid.UUID) -> List[Invoice]:
        stmt = select(Invoice).where(Invoice.customer_id == customer_id).order_by(Invoice.issue_date.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
