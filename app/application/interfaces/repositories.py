from abc import ABC, abstractmethod
from typing import List, Optional
import uuid

from app.domain.entities.global_models import Tenant, GlobalUser, TenantUserMapping, AuditLog
from app.domain.entities.tenant_models import User, Customer, Invoice

class ITenantRepository(ABC):
    @abstractmethod
    async def get_by_id(self, tenant_id: uuid.UUID) -> Optional[Tenant]:
        pass

    @abstractmethod
    async def get_by_schema_name(self, schema_name: str) -> Optional[Tenant]:
        pass

    @abstractmethod
    async def create(self, name: str, schema_name: str, subscription_tier: str) -> Tenant:
        pass


class IUserRepository(ABC):
    @abstractmethod
    async def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        pass

    @abstractmethod
    async def get_by_email(self, email: str) -> Optional[User]:
        pass

    @abstractmethod
    async def create(self, email: str, name: str, role_id: uuid.UUID) -> User:
        pass


class ICustomerRepository(ABC):
    @abstractmethod
    async def get_by_id(self, customer_id: uuid.UUID) -> Optional[Customer]:
        pass

    @abstractmethod
    async def create(self, name: str, email: str, company: Optional[str], phone: Optional[str]) -> Customer:
        pass

    @abstractmethod
    async def list_all(self) -> List[Customer]:
        pass


class IInvoiceRepository(ABC):
    @abstractmethod
    async def get_by_id(self, invoice_id: uuid.UUID) -> Optional[Invoice]:
        pass

    @abstractmethod
    async def create(self, customer_id: uuid.UUID, invoice_number: str, amount: float, currency: str, issue_date: str, due_date: str) -> Invoice:
        pass

    @abstractmethod
    async def list_by_customer(self, customer_id: uuid.UUID) -> List[Invoice]:
        pass
