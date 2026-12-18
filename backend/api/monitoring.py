"""Monitoring API - Status changes, queues, and system health."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import List, Optional
from datetime import datetime

from backend import models
from backend.database import get_db

router = APIRouter(prefix="/status-changes", tags=["Monitoring"])


@router.get("/")
def get_status_changes(
    limit: int = Query(50, ge=1, le=500),
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    Get recent status changes.

    Useful for audit logs and monitoring what's happening in the system.
    """
    query = db.query(models.StatusChange)

    # Filter by entity type if specified
    if entity_type:
        query = query.filter(models.StatusChange.entity_type == entity_type)

    # Filter by entity ID if specified
    if entity_id:
        query = query.filter(models.StatusChange.entity_id == entity_id)

    # Order by most recent first
    query = query.order_by(desc(models.StatusChange.changed_at))

    # Limit results
    changes = query.limit(limit).all()

    return [
        {
            "id": change.id,
            "entity_type": change.entity_type,
            "entity_id": change.entity_id,
            "field_name": change.field_name,
            "old_value": change.old_value,
            "new_value": change.new_value,
            "changed_by": change.changed_by,
            "change_source": change.change_source,
            "changed_at": change.changed_at.isoformat(),
            "notes": change.notes
        }
        for change in changes
    ]


@router.post("/")
def log_status_change(
    entity_type: str,
    entity_id: int,
    field_name: str,
    old_value: Optional[str],
    new_value: str,
    changed_by: Optional[str] = None,
    change_source: Optional[str] = "api",
    notes: Optional[str] = None,
    related_event_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    Manually log a status change.

    Useful for tracking changes from external systems or custom workflows.
    """
    change = models.StatusChange(
        entity_type=entity_type,
        entity_id=entity_id,
        field_name=field_name,
        old_value=old_value,
        new_value=new_value,
        changed_by=changed_by,
        change_source=change_source,
        notes=notes,
        related_event_id=related_event_id
    )

    db.add(change)
    db.commit()
    db.refresh(change)

    return {
        "id": change.id,
        "entity_type": change.entity_type,
        "entity_id": change.entity_id,
        "field_name": change.field_name,
        "old_value": change.old_value,
        "new_value": change.new_value,
        "changed_by": change.changed_by,
        "change_source": change.change_source,
        "changed_at": change.changed_at.isoformat()
    }
