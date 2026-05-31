import uuid
from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from sqlalchemy import select

from app.infrastructure.database import tenant_context, async_session_factory
from app.domain.entities.global_models import Tenant

class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        # Define endpoints that do not require tenant scoping (global space)
        global_prefixes = [
            "/docs",
            "/redoc",
            "/openapi.json",
            "/api/v1/tenants/signup",
            "/api/v1/auth/login",
            "/api/v1/global-health"
        ]
        
        path = request.url.path
        if any(path.startswith(prefix) for prefix in global_prefixes):
            # Global space uses the 'public' schema
            token = tenant_context.set("public")
            try:
                return await call_next(request)
            finally:
                tenant_context.reset(token)

        # Extract tenant identifier from headers (e.g. "X-Tenant-ID")
        # In a real enterprise app, you could also extract this from a JWT claim.
        tenant_id_str = request.headers.get("X-Tenant-ID")

        if not tenant_id_str:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "detail": "Missing X-Tenant-ID header.",
                    "code": "MISSING_TENANT_HEADER"
                }
            )

        # Validate UUID format
        try:
            tenant_uuid = uuid.UUID(tenant_id_str)
        except ValueError:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "detail": "X-Tenant-ID must be a valid UUID.",
                    "code": "INVALID_TENANT_ID_FORMAT"
                }
            )

        # Query public.tenants to verify schema routing key
        async with async_session_factory() as session:
            # We explicitly qualify Tenant or query it since it is in the public schema
            stmt = select(Tenant).where(Tenant.id == tenant_uuid)
            result = await session.execute(stmt)
            tenant = result.scalar_one_or_none()

            if not tenant:
                return JSONResponse(
                    status_code=status.HTTP_404_NOT_FOUND,
                    content={
                        "detail": "Tenant not found or has been deleted.",
                        "code": "TENANT_NOT_FOUND"
                    }
                )

            if tenant.status == "suspended":
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={
                        "detail": "Tenant subscription has been suspended.",
                        "code": "TENANT_SUSPENDED"
                    }
                )

            if tenant.status == "provisioning":
                return JSONResponse(
                    status_code=status.HTTP_423_LOCKED,
                    content={
                        "detail": "Tenant space is currently being provisioned. Please try again in a few moments.",
                        "code": "TENANT_PROVISIONING"
                    }
                )

            schema_name = tenant.schema_name

        # Route connection schema context for all DB queries during this HTTP request
        token = tenant_context.set(schema_name)
        
        # Attach tenant info directly to request state so downstream dependencies can access it
        request.state.tenant_id = tenant.id
        request.state.tenant_schema = schema_name
        request.state.tenant_name = tenant.name

        try:
            response = await call_next(request)
            return response
        finally:
            tenant_context.reset(token)
