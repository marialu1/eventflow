"""
Event Validation API Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.event_validation import get_event_validator
from backend.models import Event
from datetime import datetime

router = APIRouter()


@router.get("/events/{event_id}/validate")
def validate_event(event_id: int, db: Session = Depends(get_db)):
    """
    Validate an event against all completion conditions.

    Returns detailed validation report including:
    - Overall readiness status
    - Individual check results
    - Blockers (critical issues)
    - Warnings (non-critical issues)
    - Actionable suggestions
    """
    validator = get_event_validator(db)
    result = validator.validate_event(event_id)

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    return result


@router.post("/events/{event_id}/auto-update-status")
def auto_update_event_status(event_id: int, db: Session = Depends(get_db)):
    """
    Automatically update event status based on validation results.

    Status transitions:
    - planning -> ready (when all blockers resolved)
    - ready -> in_progress (manual or on event day)
    - in_progress -> completed (manual or after event)
    """
    validator = get_event_validator(db)
    result = validator.validate_event(event_id)

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    event = db.query(Event).filter(Event.id == event_id).first()

    old_status = event.status
    new_status = result["suggested_status"]

    # Only auto-transition from planning to ready
    if old_status == "planning" and result["is_ready"]:
        event.status = "ready"
        db.commit()
        db.refresh(event)

        return {
            "event_id": event_id,
            "status_changed": True,
            "old_status": old_status,
            "new_status": "ready",
            "message": " Event is now ready! All validation checks passed.",
            "validation_result": result
        }

    # Don't auto-revert from ready to planning
    elif old_status == "ready" and not result["is_ready"]:
        return {
            "event_id": event_id,
            "status_changed": False,
            "current_status": old_status,
            "message": " Event is marked as ready but validation failed. Manual review recommended.",
            "validation_result": result
        }

    return {
        "event_id": event_id,
        "status_changed": False,
        "current_status": event.status,
        "message": f"No status change needed. Current: {event.status}",
        "validation_result": result
    }


@router.get("/events/{event_id}/readiness-summary")
def get_readiness_summary(event_id: int, db: Session = Depends(get_db)):
    """
    Get a simplified readiness summary for quick checks.

    Returns:
    - is_ready: bool
    - blockers_count: int
    - warnings_count: int
    - completion_percentage: float
    """
    validator = get_event_validator(db)
    result = validator.validate_event(event_id)

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    # Calculate overall completion
    passed_checks = sum(1 for check in result["checks"] if check["passed"])
    total_checks = len(result["checks"])
    completion_pct = (passed_checks / total_checks * 100) if total_checks > 0 else 0

    return {
        "event_id": event_id,
        "event_name": result["event_name"],
        "is_ready": result["is_ready"],
        "current_status": result["current_status"],
        "blockers_count": len(result["blockers"]),
        "warnings_count": len(result["warnings"]),
        "completion_percentage": round(completion_pct, 1),
        "summary": result["summary"],
        "last_validated": result["validation_timestamp"]
    }


@router.put("/events/{event_id}/validation-settings")
def update_validation_settings(
    event_id: int,
    validation_enabled: bool = None,
    min_task_completion_pct: int = None,
    min_critical_tasks_pct: int = None,
    min_rsvp_response_pct: int = None,
    require_all_vendors_confirmed: bool = None,
    db: Session = Depends(get_db)
):
    """
    Update validation settings for an event.

    Allows customizing the validation thresholds per event.
    """
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    updates = {}

    if validation_enabled is not None:
        event.validation_enabled = validation_enabled
        updates["validation_enabled"] = validation_enabled

    if min_task_completion_pct is not None:
        if not (0 <= min_task_completion_pct <= 100):
            raise HTTPException(status_code=400, detail="min_task_completion_pct must be between 0 and 100")
        event.min_task_completion_pct = min_task_completion_pct
        updates["min_task_completion_pct"] = min_task_completion_pct

    if min_critical_tasks_pct is not None:
        if not (0 <= min_critical_tasks_pct <= 100):
            raise HTTPException(status_code=400, detail="min_critical_tasks_pct must be between 0 and 100")
        event.min_critical_tasks_pct = min_critical_tasks_pct
        updates["min_critical_tasks_pct"] = min_critical_tasks_pct

    if min_rsvp_response_pct is not None:
        if not (0 <= min_rsvp_response_pct <= 100):
            raise HTTPException(status_code=400, detail="min_rsvp_response_pct must be between 0 and 100")
        event.min_rsvp_response_pct = min_rsvp_response_pct
        updates["min_rsvp_response_pct"] = min_rsvp_response_pct

    if require_all_vendors_confirmed is not None:
        event.require_all_vendors_confirmed = require_all_vendors_confirmed
        updates["require_all_vendors_confirmed"] = require_all_vendors_confirmed

    event.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(event)

    return {
        "event_id": event_id,
        "message": "Validation settings updated successfully",
        "updates": updates,
        "current_settings": {
            "validation_enabled": event.validation_enabled,
            "min_task_completion_pct": event.min_task_completion_pct,
            "min_critical_tasks_pct": event.min_critical_tasks_pct,
            "min_rsvp_response_pct": event.min_rsvp_response_pct,
            "require_all_vendors_confirmed": event.require_all_vendors_confirmed
        }
    }
