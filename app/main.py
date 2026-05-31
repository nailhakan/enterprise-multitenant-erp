from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Depends, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.infrastructure.database import init_global_database, get_db_session
from app.infrastructure.services.auditor import AuditEventTracker
from app.presentation.middlewares.tenant import TenantMiddleware
from app.presentation.controllers import (
    tenant_controller,
    auth_controller,
    customer_controller,
    invoice_controller
)

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("app.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle context manager managing application startup and shutdown events."""
    logger.info("Initializing application startup...")
    
    # 1. Register SQLAlchemy session change event listeners for auditing
    AuditEventTracker.register_listeners()
    logger.info("Immutable Transactional Audit Engine registered successfully.")

    # 2. Automatically create global tables in the public schema on startup
    try:
        await init_global_database()
        logger.info("Global schema and metadata tables successfully initialized.")
    except Exception as e:
        logger.critical(f"Database initialization failed: {e}", exc_info=True)
        raise e

    yield
    logger.info("Application shutting down...")

app = FastAPI(
    title="Enterprise Multi-Tenant ERP & CRM API Core",
    description="Clean Architecture implementation of a strict 'Separate Schema per Tenant' multi-tenant model in FastAPI and PostgreSQL.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Policy configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register the Tenant Resolution Middleware
app.add_middleware(TenantMiddleware)

# Root level endpoint
@app.get("/", tags=["Health"])
async def root():
    return {
        "service": "Enterprise Multi-Tenant ERP/CRM Core Engine",
        "documentation": "/docs",
        "status": "healthy"
    }

# Global Health Check endpoint (doesn't require Tenant context)
@app.get("/api/v1/global-health", tags=["Health"])
async def global_health_check(db: AsyncSession = Depends(get_db_session)):
    """Verifies connection to PostgreSQL database instance."""
    try:
        await db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "environment": settings.ENVIRONMENT
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "error": str(e)}
        )

# Register Application Controllers
app.include_router(tenant_controller.router, prefix="/api/v1")
app.include_router(auth_controller.router, prefix="/api/v1")
app.include_router(customer_controller.router, prefix="/api/v1")
app.include_router(invoice_controller.router, prefix="/api/v1")
