import uuid
import contextvars
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.global_models import AuditLog
from app.infrastructure.database import tenant_context, async_session_factory

# Context variable to hold the ID of the authenticated user making the changes
user_id_context: contextvars.ContextVar[Optional[uuid.UUID]] = contextvars.ContextVar("user_id_context", default=None)

def get_serializable_value(val: Any) -> Any:
    """Helper to convert database types (UUID, datetime, Decimal) to JSON serializable objects."""
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, datetime):
        return val.isoformat()
    if hasattr(val, "amount"):  # For Money Value Objects if they slip through
        return str(val.amount)
    from decimal import Decimal
    if isinstance(val, Decimal):
        return float(val)
    return val

class AuditEventTracker:
    @staticmethod
    def register_listeners():
        """Registers the audit listeners on the SQLAlchemy Session class level."""
        event.listen(Session, "before_flush", AuditEventTracker.before_flush)
        event.listen(Session, "after_commit", AuditEventTracker.after_commit)

    @staticmethod
    def before_flush(session: Session, flush_context, instances):
        """Inspects session changes before flushing to database to build audit records."""
        # Avoid auditing AuditLog table itself to prevent infinite recursive logging loop
        pending_logs: List[Dict[str, Any]] = session.info.setdefault("pending_audit_logs", [])

        # Process Inserts
        for obj in session.new:
            if isinstance(obj, AuditLog):
                continue
            
            state = inspect(obj)
            table_name = state.mapper.persist_selectable.name
            
            new_values = {}
            for attr in state.mapper.column_attrs:
                val = getattr(obj, attr.key)
                # Ignore fields with no set value or default values that aren't loaded yet
                if val is not None:
                    new_values[attr.key] = get_serializable_value(val)

            pending_logs.append({
                "table_name": table_name,
                "action": "INSERT",
                "old_values": None,
                "new_values": new_values
            })

        # Process Updates
        for obj in session.dirty:
            if isinstance(obj, AuditLog):
                continue
            
            state = inspect(obj)
            table_name = state.mapper.persist_selectable.name
            
            old_values = {}
            new_values = {}
            
            for attr in state.mapper.column_attrs:
                history = state.get_history(attr)
                if history.has_changes():
                    # get_history returns (added, unchanged, deleted) lists
                    old_val = history.deleted[0] if history.deleted else None
                    new_val = history.added[0] if history.added else getattr(obj, attr.key)
                    
                    old_values[attr.key] = get_serializable_value(old_val)
                    new_values[attr.key] = get_serializable_value(new_val)

            if old_values or new_values:
                pending_logs.append({
                    "table_name": table_name,
                    "action": "UPDATE",
                    "old_values": old_values,
                    "new_values": new_values
                })

        # Process Deletes
        for obj in session.deleted:
            if isinstance(obj, AuditLog):
                continue
            
            state = inspect(obj)
            table_name = state.mapper.persist_selectable.name
            
            old_values = {}
            for attr in state.mapper.column_attrs:
                # Retrieve the state before deletion
                val = state.committed_state.get(attr.key, getattr(obj, attr.key))
                old_values[attr.key] = get_serializable_value(val)

            pending_logs.append({
                "table_name": table_name,
                "action": "DELETE",
                "old_values": old_values,
                "new_values": None
            })

    @staticmethod
    def after_commit(session: Session):
        """Triggers asynchronous write after transaction successfully commits."""
        pending_logs = session.info.pop("pending_audit_logs", [])
        if not pending_logs:
            return

        # Fetch current metadata contexts
        schema_name = tenant_context.get()
        user_id = user_id_context.get()

        # In a production system, we write the audit logs asynchronously.
        # We spawn a non-blocking background task or use an async worker to write the logs.
        # Here we write an async helper that runs in the background.
        import asyncio
        asyncio.create_task(
            AuditEventTracker.persist_audit_logs(
                logs=pending_logs,
                schema_name=schema_name,
                user_id=user_id
            )
        )

    @staticmethod
    async def persist_audit_logs(logs: List[Dict[str, Any]], schema_name: str, user_id: Optional[uuid.UUID]):
        """Persists audit log records into the central public.audit_logs table asynchronously."""
        async with async_session_factory() as session:
            # Audit log table is in the public schema, so we target it.
            await session.execute(text("SET search_path TO public"))
            
            # Resolve tenant ID from schema name if possible
            tenant_id = None
            if schema_name.startswith("tenant_"):
                # Extract UUID hex
                try:
                    tenant_uuid_str = schema_name.split("_")[1]
                    tenant_id = uuid.UUID(tenant_uuid_str)
                except Exception:
                    pass

            db_logs = []
            for log_data in logs:
                db_log = AuditLog(
                    tenant_id=tenant_id,
                    schema_name=schema_name,
                    table_name=log_data["table_name"],
                    action=log_data["action"],
                    old_values=log_data["old_values"],
                    new_values=log_data["new_values"],
                    user_id=user_id,
                    timestamp=datetime.now(timezone.utc)
                )
                db_logs.append(db_log)

            session.add_all(db_logs)
            await session.commit()
