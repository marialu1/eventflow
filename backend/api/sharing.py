"""
Event Sharing API Endpoints - Generate and access shareable event portals
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Event, Task, Guest
from datetime import datetime
from typing import Optional
from backend.telegram_service import get_event_notifier

router = APIRouter()


@router.post("/events/{event_id}/generate-share-link")
def generate_share_link(event_id: int, regenerate: bool = False, db: Session = Depends(get_db)):
    """
    Generate a shareable link for an event.

    Args:
        event_id: The event ID
        regenerate: If True, generate a new token even if one exists

    Returns:
        share_token: The unique token for accessing this event
        share_url: The full URL to access the event portal
    """
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Generate token if it doesn't exist or regenerate is requested
    if not event.share_token or regenerate:
        event.share_token = Event.generate_share_token()
        event.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(event)

    # Generate full portal URL with token
    portal_url = f"http://localhost:7861/?token={event.share_token}"

    # Generate Telegram bot deep link with token
    # Format: https://t.me/bot_username?start=TOKEN
    # The bot will receive "/start TOKEN" when user clicks this link
    telegram_bot_username = "eventflow_messenger_bot"  # Your bot username
    telegram_deep_link = f"https://t.me/{telegram_bot_username}?start={event.share_token}"

    # Send Telegram notification (only for new generation, not retrieval)
    if regenerate or not event.share_token:
        try:
            notifier = get_event_notifier()
            notifier.notify_share_link_generated(event, portal_url)
        except Exception as e:
            print(f"Failed to send Telegram notification: {e}")

    return {
        "event_id": event_id,
        "event_name": event.name,
        "share_token": event.share_token,
        "share_url": f"/event/{event.share_token}",  # API endpoint
        "portal_url": portal_url,  # Direct web portal link
        "telegram_link": telegram_deep_link,  # Telegram bot deep link
        "message": "Share link generated successfully" if regenerate else "Share link retrieved",
        "regenerated": regenerate
    }


@router.get("/events/share/{share_token}")
def get_event_by_share_token(share_token: str, db: Session = Depends(get_db)):
    """
    Get event details by share token.

    This endpoint returns all information needed to display the shared event portal:
    - Event details
    - Event validation status
    - Task list with completion status
    - Guest list with RSVP status

    Access is read-only for shared links.
    """
    event = db.query(Event).filter(Event.share_token == share_token).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found or invalid share link")

    # Get event validation status
    from event_validation import get_event_validator
    validator = get_event_validator(db)
    validation_result = validator.validate_event(event.id)

    # Get tasks
    tasks = db.query(Task).filter(Task.event_id == event.id).all()
    tasks_data = [
        {
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "category": task.category,
            "status": task.status,
            "priority": task.priority,
            "due_date": task.due_date,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None
        }
        for task in tasks
    ]

    # Get guests (limited info for privacy)
    guests = db.query(Guest).filter(Guest.event_id == event.id).all()
    guests_data = {
        "total": len(guests),
        "confirmed": sum(1 for g in guests if g.rsvp_status == "confirmed"),
        "declined": sum(1 for g in guests if g.rsvp_status == "declined"),
        "pending": sum(1 for g in guests if g.rsvp_status == "pending")
    }

    return {
        "event": {
            "id": event.id,
            "name": event.name,
            "event_date": event.event_date,
            "venue_name": event.venue_name,
            "event_type": event.event_type,
            "status": event.status,
            "created_at": event.created_at.isoformat(),
            "updated_at": event.updated_at.isoformat()
        },
        "validation": {
            "is_ready": validation_result.get("is_ready"),
            "summary": validation_result.get("summary"),
            "blockers_count": len(validation_result.get("blockers", [])),
            "warnings_count": len(validation_result.get("warnings", [])),
            "last_validated": validation_result.get("validation_timestamp")
        },
        "tasks": {
            "total": len(tasks_data),
            "completed": sum(1 for t in tasks_data if t["status"] == "completed"),
            "items": tasks_data
        },
        "guests": guests_data,
        "access_type": "read_only"
    }


@router.delete("/events/{event_id}/share-link")
def revoke_share_link(event_id: int, db: Session = Depends(get_db)):
    """
    Revoke/delete the share link for an event.

    This will invalidate any previously shared links.
    """
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    if not event.share_token:
        return {
            "event_id": event_id,
            "message": "No active share link found",
            "revoked": False
        }

    old_token = event.share_token
    event.share_token = None
    event.updated_at = datetime.utcnow()
    db.commit()

    return {
        "event_id": event_id,
        "message": "Share link revoked successfully",
        "revoked": True,
        "old_token": old_token
    }
