# Enterprise Multi-Tenant ERP & CRM Core Architecture

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0%2B-green.svg)](https://fastapi.tiangolo.com/)
[![SQLAlchemy 2.0](https://img.shields.io/badge/SQLAlchemy-2.0%2B-red.svg)](https://www.sqlalchemy.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%2B-blue.svg)](https://www.postgresql.org/)
[![Architecture](https://img.shields.io/badge/Architecture-Clean%20%2F%20DDD-orange.svg)](#)

An enterprise-grade, high-performance backend architecture demonstrating the **Separate Schema per Tenant** isolation model. This design shatters typical "student project" paradigms by employing industrial-strength patterns, Domain-Driven Design (DDD), clean routing, automated background schema provisioning, immutable transaction audit trails, and strict role-based access control (RBAC).

---

## 🏛️ High-Level System Architecture

The project is structured strictly according to Clean Architecture layers to isolate core business domains from infrastructure and frameworks.

```text
                                Presentation Layer (API & Routing)
                                  ├─ Middleware (Tenant Swapper)
                                  ├─ Route Controllers (ERP/CRM Endpoints)
                                  └─ Dependency Injection Guards (RBAC Auth)
                                                  │
                                                  ▼
                                 Application Layer (Use Cases & DTOs)
                                  ├─ Request/Response DTOs (Pydantic)
                                  └─ Core Interfaces & Repository Contracts
                                                  │
                                                  ▼
                                   Domain Layer (Core Business Rules)
                                  ├─ Enterprise Entities (Models)
                                  ├─ Value Objects (Email, Money)
                                  └─ Custom Domain Exceptions
                                                  │
                                                  ▼
                              Infrastructure Layer (Persistence & Adapters)
                                  ├─ Database Session Router (search_path context)
                                  ├─ Concrete SQL Repositories
                                  ├─ Schema Provisioner Service (Dynamic DDL)
                                  └─ Transactional Audit Log Engine (SQLAlchemy Listeners)
```

---

## 📂 Repository Topology

The physical project directory aligns 1:1 with clean architecture boundaries:

```text
├── docker-compose.yml          # Multicontainer orchestration (FastAPI + PostgreSQL)
├── Dockerfile                  # Multi-stage production-ready Dockerfile (non-root)
├── .env.example                # Template for environment variables
├── requirements.txt            # Python dependencies (FastAPI, SQLAlchemy, asyncpg, etc.)
└── app/
    ├── __init__.py
    ├── config.py               # Enterprise configurations (Pydantic settings)
    ├── main.py                 # FastAPI application initialization & event registrations
    ├── domain/                 # Domain/Core Layer (Enterprise Business Rules)
    │   ├── __init__.py
    │   ├── exceptions.py       # Custom domain/enterprise exceptions
    │   ├── value_objects.py    # Immutable domain value objects (e.g. Email, Money)
    │   └── entities/           # Core models
    │       ├── __init__.py
    │       ├── base.py         # SQLAlchemy Base and audit mixins
    │       ├── global_models.py# Tables stored in "public" schema (Tenants, GlobalUsers, Audits)
    │       └── tenant_models.py# Templates for tenant-scoped schemas (Users, Roles, Customers, Invoices)
    ├── application/            # Application Layer (Use Cases & Validation contracts)
    │   ├── __init__.py
    │   ├── dtos/               # Request/Response validation schemas (Pydantic models)
    │   │   ├── __init__.py
    │   │   └── schemas.py      # DTO schemas (TenantSignup, Invoices, Customers)
    │   └── interfaces/         # Business logic layer repository contracts
    │       ├── __init__.py
    │       └── repositories.py # Repository Interfaces (ITenantRepo, IInvoiceRepo, etc.)
    ├── infrastructure/         # Infrastructure Layer (Data, Persistence, External Adapters)
    │   ├── __init__.py
    │   ├── database.py         # Connection pool, async session routing, search_path manager
    │   ├── security.py         # Token signers and cryptographic password hashing
    │   ├── repositories/       # Concrete SQLAlchemy persistence engines
    │   │   ├── __init__.py
    │   │   └── sql_repositories.py
    │   └── services/           # Concrete infrastructure services
    │       ├── __init__.py
    │       ├── auditor.py      # SQLAlchemy state listener & async delta logger
    │       └── provisioner.py  # Asynchronous PostgreSQL schema builder & DDL seeder
    └── presentation/           # Presentation/API Layer
        ├── __init__.py
        ├── controllers/        # FastAPI API endpoint routers
        │   ├── __init__.py
        │   ├── auth_controller.py
        │   ├── customer_controller.py
        │   ├── invoice_controller.py
        │   └── tenant_controller.py
        ├── middlewares/        # HTTP interceptors
        │   ├── __init__.py
        │   └── tenant.py       # Dynamic connection tenant contextualizer
        └── dependencies.py     # Endpoint parameters resolvers (JWT extractor, RBAC Guards)
```

---

## ⚙️ Data Flow & Tenant Schema Routing

Below is the execution sequence detailing how a request is routed to a tenant's isolated PostgreSQL schema:

```text
[Client Request] ──( X-Tenant-ID: <UUID> )──> [TenantMiddleware]
                                                     │
                                                     ├─ 1. Intercepts HTTP request.
                                                     ├─ 2. Connects to `public.tenants` to validate UUID.
                                                     ├─ 3. Sets `tenant_context` ContextVar to `tenant_<hash>`.
                                                     └─ 4. Attaches tenant info to FastAPI request state.
                                                     │
                                                     ▼
                                            [FastAPI Router]
                                                     │
                                                     ├─ Inject Dependency: Depends(get_current_user)
                                                     │    └─ Verifies user token & maps user to active tenant.
                                                     ├─ Inject Dependency: Depends(RequiresPermission("invoice:delete"))
                                                     │    └─ Evaluates route permissions against role.
                                                     └─ Inject Dependency: Depends(get_db_session)
                                                          │
                                                          ▼
                                            [PostgreSQL Session]
                                                          │
                                                          ├─ Executes connection checkout statement:
                                                          │  "SET search_path TO tenant_<hash>, public;"
                                                          │
                                                          ├─ Executes DML: "SELECT * FROM customers;"
                                                          │  (Queries tenant-scoped isolated tables first!)
                                                          │
                                                          ▼
                                            [JSON Response Output]
```

---

## 🛠️ Production Setup Instructions

The entire cluster (FastAPI web server running with 4 workers and a database container preloaded with high-performance production tuning parameters) can be built and run with a single command.

### Prerequisites
- Docker & Docker Compose v2 installed.

### Step-by-Step Execution

1. **Clone & Enter the Repository:**
   ```bash
   git clone <your-repository-url>
   cd enterprise-multitenant-erp
   ```

2. **Initialize Environment Variables:**
   ```bash
   cp .env.example .env
   ```
   *(Optional: Adjust security tokens or DB credentials inside `.env`)*

3. **Spin up Infrastructure Containers:**
   ```bash
   docker compose up --build -d
   ```
   This command starts:
   - `erp_postgres_db` on port `5432` (Postgres 16 Alpine, tuned to utilize connection pooling caching, and custom memory limits).
   - `erp_fastapi_web` on port `8000` (FastAPI backend running under a secure non-root user `appuser` utilizing multi-stage docker caching).

4. **Verify Application Health:**
   ```bash
   curl http://localhost:8000/api/v1/global-health
   ```
   *Expected Response:*
   ```json
   {"status":"healthy","database":"connected","environment":"development"}
   ```

5. **Access Interactive API Docs:**
   Open [http://localhost:8000/docs](http://localhost:8000/docs) in your browser to view the OpenAPI endpoints.

---

## 💎 Technical Highlights & Architecture Rationale

### 1. Separate Schema per Tenant Isolation
Instead of relying on the standard shared-database shared-table architecture (injecting `tenant_id` filters everywhere), this project uses PostgreSQL schemas (`CREATE SCHEMA tenant_<uuid>`).
- **Maximum Data Privacy:** Standard SQL injections or logic bugs cannot bleed data across tenants since the connection context is rigidly locked inside a tenant schema.
- **Maintainability:** Schema templates are cloned. Indices, constraints, and operational triggers can be optimized per tenant over time without impacting others.
- **Performance:** Smaller indices, less table bloat, and highly focused queries.

### 2. Programmatic DDL Schema Provisioning
When a new tenant signs up, the backend handles the database schema generation on the fly:
- The controller creates the tenant registry entry in the `public` schema and triggers a non-blocking `BackgroundTasks` runner.
- The `TenantProvisioner` executes `CREATE SCHEMA tenant_<uuid>`, selects only the tenant-scoped tables from the global SQLAlchemy `Base.metadata`, and executes the SQL DDL commands programmatically using `conn.run_sync()`.
- Default operational data (Roles like `Admin`/`User`, Permission strings, and the Administrator User Profile) is automatically seeded during this execution.

### 3. Non-Blocking Transactional Audit Trail
To protect transactional actions (Audit Log) from being modified by tenant admins, all changes are written to a centralized, write-only `public.audit_logs` table.
- **SQLAlchemy Event Listeners:** We hook into `before_flush` on the SQLAlchemy session to capture exact state changes (`session.new`, `session.dirty`, `session.deleted`).
- **Dynamic Diff/Delta Computation:** By analyzing SQLAlchemy's history tracker (`attributes.get_history`), we extract modified column states and build `old_values` and `new_values` JSON payloads.
- **Decoupled Thread execution:** Once a transaction successfully commits, the audit payloads are enqueued into a background task `persist_audit_logs`. This ensures auditing does not slow down API response latency or affect transactional rollbacks.

### 4. Granular RBAC Permission Guards
Endpoint routing uses declarative FastAPI dependencies:
- Roles are mapped to multiple permissions (e.g. `invoice:delete`).
- `Depends(RequiresPermission("invoice:delete"))` acts as an API gateway. It extracts JWT claims, resolves the active tenant's context, checks the tenant-scoped user's roles, and blocks unauthorized users with a clean `403 Forbidden` response before executing any database controllers.
