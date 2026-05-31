import uuid
import logging
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.domain.entities.base import Base
from app.domain.entities.global_models import Tenant, TenantUserMapping
from app.domain.entities.tenant_models import Role, Permission, User

logger = logging.getLogger(__name__)

class TenantProvisioner:
    def __init__(self, engine: AsyncEngine, session_factory: async_sessionmaker[AsyncSession]):
        self.engine = engine
        self.session_factory = session_factory

    async def provision_tenant(self, tenant_id: uuid.UUID, admin_email: str, admin_name: str, global_user_id: uuid.UUID) -> str:
        """
        Asynchronously provisions a new isolated schema for a tenant,
        generates operational tables, seeds default roles/permissions,
        and creates the tenant's admin user and mapping.
        """
        schema_name = f"tenant_{tenant_id.hex}"
        logger.info(f"Provisioning schema '{schema_name}' for tenant {tenant_id}...")

        # 1. Create schema and operational tables
        async with self.engine.begin() as conn:
            # Create schema
            await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
            
            # Configure search_path to build tables inside the schema
            await conn.execute(text(f"SET search_path TO {schema_name}"))
            
            # Filter metadata to select only tenant-scoped tables (schema is None in Python models)
            tenant_tables = [
                table for table in Base.metadata.sorted_tables 
                if table.schema is None
            ]
            
            # Execute DDL programmatically for tenant tables
            await conn.run_sync(lambda sync_conn: Base.metadata.create_all(sync_conn, tables=tenant_tables))
            logger.info(f"Operational tables created inside schema '{schema_name}' successfully.")

        # 2. Seed default roles/permissions, admin user, and mapping
        async with self.session_factory() as session:
            # Set connection search_path for seeding
            await session.execute(text(f"SET search_path TO {schema_name}, public"))
            
            # Seed permissions
            permissions_list = [
                Permission(name="Create Invoice", code="invoice:create", description="Ability to create invoices"),
                Permission(name="Read Invoice", code="invoice:read", description="Ability to view invoices"),
                Permission(name="Update Invoice", code="invoice:update", description="Ability to edit invoices"),
                Permission(name="Delete Invoice", code="invoice:delete", description="Ability to delete invoices"),
                Permission(name="Create Customer", code="customer:create", description="Ability to add customers"),
                Permission(name="Read Customer", code="customer:read", description="Ability to view customer records"),
                Permission(name="Update Customer", code="customer:update", description="Ability to edit customer records"),
                Permission(name="Delete Customer", code="customer:delete", description="Ability to delete customer records"),
            ]
            session.add_all(permissions_list)
            await session.flush()

            # Seed Admin and User roles
            admin_role = Role(
                name="Admin",
                description="Administrator role with full control over the tenant resources",
                permissions=permissions_list  # Admin gets all permissions
            )
            
            user_role = Role(
                name="User",
                description="Standard user role with read-only access",
                # Standard users get read permissions
                permissions=[p for p in permissions_list if p.code in ("invoice:read", "customer:read")]
            )
            session.add_all([admin_role, user_role])
            await session.flush()

            # Create tenant-scoped administrator user
            tenant_admin = User(
                email=admin_email,
                name=admin_name,
                role_id=admin_role.id,
                is_active=True
            )
            session.add(tenant_admin)
            await session.flush()

            # 3. Register global mapping and update tenant status in global context
            # We explicitly target the public tables for this stage
            stmt = select(Tenant).where(Tenant.id == tenant_id)
            result = await session.execute(stmt)
            tenant = result.scalar_one()
            tenant.status = "active"

            mapping = TenantUserMapping(
                global_user_id=global_user_id,
                tenant_id=tenant_id,
                tenant_scoped_user_id=tenant_admin.id,
                is_primary=True
            )
            session.add(mapping)

            await session.commit()
            logger.info(f"Tenant {tenant_id} fully provisioned and activated.")

        return schema_name
