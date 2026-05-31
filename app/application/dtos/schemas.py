import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field

# --- Tenant & Signup DTOs ---
class TenantSignupRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=255, description="Full legal name of the organization")
    admin_name: str = Field(..., min_length=2, max_length=255, description="Name of the tenant administrator")
    admin_email: EmailStr = Field(..., description="Administrator's email address (used for global login)")
    admin_password: str = Field(..., min_length=8, description="Strong password for global login authentication")
    subscription_tier: str = Field(default="free", description="Subscription tier (free, professional, enterprise)")


class TenantSignupResponse(BaseModel):
    tenant_id: uuid.UUID
    schema_name: str
    company_name: str
    admin_email: str
    message: str


# --- Authentication DTOs ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: Optional[uuid.UUID] = None


# --- Permission & Role DTOs ---
class PermissionSchema(BaseModel):
    id: uuid.UUID
    name: str
    code: str
    description: Optional[str] = None

    class Config:
        from_attributes = True


class RoleSchema(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    permissions: List[PermissionSchema]

    class Config:
        from_attributes = True


# --- User DTOs ---
class UserResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    name: str
    is_active: bool
    role: RoleSchema

    class Config:
        from_attributes = True


# --- Customer (CRM) DTOs ---
class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    company: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)


class CustomerResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    company: Optional[str] = None
    phone: Optional[str] = None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# --- Invoice (ERP) DTOs ---
class InvoiceCreate(BaseModel):
    customer_id: uuid.UUID
    invoice_number: str = Field(..., min_length=3, max_length=100)
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    currency: str = Field("USD", min_length=3, max_length=3)
    issue_date: datetime
    due_date: datetime


class InvoiceResponse(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    invoice_number: str
    amount: Decimal
    currency: str
    status: str
    issue_date: datetime
    due_date: datetime
    created_at: datetime

    class Config:
        from_attributes = True
