"""
Client Collaboration API - Client profiles, requests, and AI-powered inbox
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Event, ClientProfile, ClientRequest, Task, EventVendor, Guest
from datetime import datetime
from typing import Optional, List
import json

router = APIRouter()


# =============================================================================
# CLIENT PROFILE ENDPOINTS
# =============================================================================

@router.post("/events/{event_id}/client-profile")
def create_or_update_client_profile(
    event_id: int,
    profile_data: dict,
    db: Session = Depends(get_db)
):
    """
    Create or update client profile for an event.

    This is the bride/client's vision board, preferences, and requirements.

    Body should contain any of:
    - client_name, client_email, client_phone
    - event_vision, style_preferences
    - must_haves, nice_to_haves, deal_breakers
    - budget_min, budget_max, guest_count_target
    - accessibility_requirements, inspiration_links, pinterest_board
    - preferred_contact_method, timezone, language
    """
    client_name = profile_data.get("client_name")
    client_email = profile_data.get("client_email")
    client_phone = profile_data.get("client_phone")
    event_vision = profile_data.get("event_vision")
    style_preferences = profile_data.get("style_preferences")
    must_haves = profile_data.get("must_haves")
    nice_to_haves = profile_data.get("nice_to_haves")
    deal_breakers = profile_data.get("deal_breakers")
    budget_min = profile_data.get("budget_min")
    budget_max = profile_data.get("budget_max")
    guest_count_target = profile_data.get("guest_count_target")
    accessibility_requirements = profile_data.get("accessibility_requirements")
    inspiration_links = profile_data.get("inspiration_links")
    pinterest_board = profile_data.get("pinterest_board")
    preferred_contact_method = profile_data.get("preferred_contact_method", "email")
    timezone = profile_data.get("timezone")
    language = profile_data.get("language", "en")
    # Check event exists
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Check if profile exists
    profile = db.query(ClientProfile).filter(ClientProfile.event_id == event_id).first()

    if profile:
        # Update existing profile
        if client_name is not None:
            profile.client_name = client_name
        if client_email is not None:
            profile.client_email = client_email
        if client_phone is not None:
            profile.client_phone = client_phone
        if event_vision is not None:
            profile.event_vision = event_vision
        if style_preferences is not None:
            profile.style_preferences = style_preferences
        if must_haves is not None:
            profile.must_haves = must_haves
        if nice_to_haves is not None:
            profile.nice_to_haves = nice_to_haves
        if deal_breakers is not None:
            profile.deal_breakers = deal_breakers
        if budget_min is not None:
            profile.budget_min = budget_min
        if budget_max is not None:
            profile.budget_max = budget_max
        if guest_count_target is not None:
            profile.guest_count_target = guest_count_target
        if accessibility_requirements is not None:
            profile.accessibility_requirements = accessibility_requirements
        if inspiration_links is not None:
            profile.inspiration_links = inspiration_links
        if pinterest_board is not None:
            profile.pinterest_board = pinterest_board
        if preferred_contact_method is not None:
            profile.preferred_contact_method = preferred_contact_method
        if timezone is not None:
            profile.timezone = timezone
        if language is not None:
            profile.language = language

        profile.updated_at = datetime.utcnow()
    else:
        # Create new profile
        profile = ClientProfile(
            event_id=event_id,
            client_name=client_name,
            client_email=client_email,
            client_phone=client_phone,
            event_vision=event_vision,
            style_preferences=style_preferences,
            must_haves=must_haves,
            nice_to_haves=nice_to_haves,
            deal_breakers=deal_breakers,
            budget_min=budget_min,
            budget_max=budget_max,
            guest_count_target=guest_count_target,
            accessibility_requirements=accessibility_requirements,
            inspiration_links=inspiration_links,
            pinterest_board=pinterest_board,
            preferred_contact_method=preferred_contact_method,
            timezone=timezone,
            language=language
        )
        db.add(profile)

    db.commit()
    db.refresh(profile)

    return {
        "id": profile.id,
        "event_id": profile.event_id,
        "client_name": profile.client_name,
        "event_vision": profile.event_vision,
        "budget_range": {
            "min": profile.budget_min,
            "max": profile.budget_max
        } if profile.budget_min or profile.budget_max else None,
        "created_at": profile.created_at.isoformat(),
        "updated_at": profile.updated_at.isoformat()
    }


@router.get("/events/{event_id}/client-profile")
def get_client_profile(event_id: int, db: Session = Depends(get_db)):
    """Get client profile for an event."""
    profile = db.query(ClientProfile).filter(ClientProfile.event_id == event_id).first()

    if not profile:
        raise HTTPException(status_code=404, detail="Client profile not found")

    return {
        "id": profile.id,
        "event_id": profile.event_id,
        "client_name": profile.client_name,
        "client_email": profile.client_email,
        "client_phone": profile.client_phone,
        "event_vision": profile.event_vision,
        "style_preferences": profile.style_preferences,
        "must_haves": profile.must_haves,
        "nice_to_haves": profile.nice_to_haves,
        "deal_breakers": profile.deal_breakers,
        "budget": {
            "min": profile.budget_min / 100 if profile.budget_min else None,
            "max": profile.budget_max / 100 if profile.budget_max else None
        },
        "guest_count_target": profile.guest_count_target,
        "accessibility_requirements": profile.accessibility_requirements,
        "inspiration_links": json.loads(profile.inspiration_links) if profile.inspiration_links else [],
        "pinterest_board": profile.pinterest_board,
        "preferred_contact_method": profile.preferred_contact_method,
        "timezone": profile.timezone,
        "language": profile.language,
        "created_at": profile.created_at.isoformat(),
        "updated_at": profile.updated_at.isoformat()
    }


# =============================================================================
# CLIENT REQUESTS ENDPOINTS
# =============================================================================

@router.post("/events/{event_id}/client-requests")
def create_client_request(
    event_id: int,
    request_data: dict,
    db: Session = Depends(get_db)
):
    """
    Create a new client request.

    Required fields in body:
    - title: str
    - request_type: str (vendor, guest, task, preference, question, general)

    Optional fields:
    - description: str
    - original_message: str
    - structured_data: dict
    - priority: str (low, medium, high, urgent)
    - auto_resolvable: bool
    - resolution_condition: dict

    Auto-resolution conditions examples:
    - {"type": "vendor_booked", "vendor_type": "photographer"}
    - {"type": "task_created", "title_contains": "flowers"}
    - {"type": "guest_added", "email": "john@example.com"}
    - {"type": "profile_updated", "field": "event_vision"}
    """
    # Check event exists
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Extract fields
    title = request_data.get("title")
    request_type = request_data.get("request_type")

    if not title or not request_type:
        raise HTTPException(status_code=400, detail="title and request_type are required")

    description = request_data.get("description")
    original_message = request_data.get("original_message")
    structured_data = request_data.get("structured_data")
    priority = request_data.get("priority", "medium")
    auto_resolvable = request_data.get("auto_resolvable", False)
    resolution_condition = request_data.get("resolution_condition")

    request = ClientRequest(
        event_id=event_id,
        request_type=request_type,
        title=title,
        description=description,
        original_message=original_message,
        structured_data=json.dumps(structured_data) if structured_data else None,
        priority=priority,
        auto_resolvable=auto_resolvable,
        resolution_condition=json.dumps(resolution_condition) if resolution_condition else None
    )

    db.add(request)
    db.commit()
    db.refresh(request)

    return {
        "id": request.id,
        "event_id": request.event_id,
        "request_type": request.request_type,
        "title": request.title,
        "description": request.description,
        "status": request.status,
        "priority": request.priority,
        "auto_resolvable": request.auto_resolvable,
        "created_at": request.created_at.isoformat()
    }


@router.get("/events/{event_id}/client-requests")
def list_client_requests(
    event_id: int,
    status: Optional[str] = None,
    request_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List all client requests for an event.

    Filter by status (pending, in_progress, auto_resolved, manually_resolved, rejected)
    Filter by type (vendor, guest, task, preference, question, general)
    """
    query = db.query(ClientRequest).filter(ClientRequest.event_id == event_id)

    if status:
        query = query.filter(ClientRequest.status == status)

    if request_type:
        query = query.filter(ClientRequest.request_type == request_type)

    requests = query.order_by(ClientRequest.created_at.desc()).all()

    return [
        {
            "id": req.id,
            "request_type": req.request_type,
            "title": req.title,
            "description": req.description,
            "status": req.status,
            "priority": req.priority,
            "auto_resolvable": req.auto_resolvable,
            "auto_resolved_at": req.auto_resolved_at.isoformat() if req.auto_resolved_at else None,
            "auto_resolved_by": req.auto_resolved_by,
            "resolved_at": req.resolved_at.isoformat() if req.resolved_at else None,
            "planner_response": req.planner_response,
            "linked_task_id": req.linked_task_id,
            "linked_vendor_id": req.linked_vendor_id,
            "linked_guest_id": req.linked_guest_id,
            "created_at": req.created_at.isoformat()
        }
        for req in requests
    ]


@router.get("/client-requests/{request_id}")
def get_client_request(request_id: int, db: Session = Depends(get_db)):
    """Get a specific client request with full details."""
    request = db.query(ClientRequest).filter(ClientRequest.id == request_id).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    return {
        "id": request.id,
        "event_id": request.event_id,
        "request_type": request.request_type,
        "title": request.title,
        "description": request.description,
        "original_message": request.original_message,
        "structured_data": json.loads(request.structured_data) if request.structured_data else None,
        "status": request.status,
        "priority": request.priority,
        "auto_resolvable": request.auto_resolvable,
        "resolution_condition": json.loads(request.resolution_condition) if request.resolution_condition else None,
        "auto_resolved_at": request.auto_resolved_at.isoformat() if request.auto_resolved_at else None,
        "auto_resolved_by": request.auto_resolved_by,
        "resolved_by_planner": request.resolved_by_planner,
        "resolved_at": request.resolved_at.isoformat() if request.resolved_at else None,
        "resolution_notes": request.resolution_notes,
        "planner_response": request.planner_response,
        "linked_task_id": request.linked_task_id,
        "linked_vendor_id": request.linked_vendor_id,
        "linked_guest_id": request.linked_guest_id,
        "created_at": request.created_at.isoformat(),
        "updated_at": request.updated_at.isoformat()
    }


@router.post("/client-requests/{request_id}/check-auto-resolution")
def check_auto_resolution(request_id: int, db: Session = Depends(get_db)):
    """
    Manually trigger auto-resolution check for a request.

    Normally this runs automatically when related entities are created/updated.
    """
    request = db.query(ClientRequest).filter(ClientRequest.id == request_id).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    was_resolved = request.check_auto_resolution(db)

    if was_resolved:
        db.commit()
        db.refresh(request)

        return {
            "resolved": True,
            "message": "Request auto-resolved successfully",
            "status": request.status,
            "auto_resolved_by": request.auto_resolved_by,
            "auto_resolved_at": request.auto_resolved_at.isoformat()
        }
    else:
        return {
            "resolved": False,
            "message": "Conditions not yet met for auto-resolution",
            "status": request.status
        }


@router.post("/events/{event_id}/client-requests/check-all-auto-resolutions")
def check_all_auto_resolutions(event_id: int, db: Session = Depends(get_db)):
    """
    Check auto-resolution for ALL pending requests in an event.

    Useful to run after bulk operations (e.g., after importing guests or booking vendors).
    """
    requests = db.query(ClientRequest).filter(
        ClientRequest.event_id == event_id,
        ClientRequest.status == "pending",
        ClientRequest.auto_resolvable == True
    ).all()

    resolved_count = 0

    for request in requests:
        if request.check_auto_resolution(db):
            resolved_count += 1

    db.commit()

    return {
        "event_id": event_id,
        "total_checked": len(requests),
        "resolved_count": resolved_count,
        "message": f"Auto-resolved {resolved_count}/{len(requests)} pending requests"
    }


@router.put("/client-requests/{request_id}/resolve")
def manually_resolve_request(
    request_id: int,
    planner_name: str,
    planner_response: Optional[str] = None,
    resolution_notes: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Manually resolve a client request (by planner).

    Used when planner takes action on a request that can't be auto-resolved.
    """
    request = db.query(ClientRequest).filter(ClientRequest.id == request_id).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    if request.status in ["auto_resolved", "manually_resolved"]:
        raise HTTPException(status_code=400, detail="Request already resolved")

    request.status = "manually_resolved"
    request.resolved_by_planner = planner_name
    request.resolved_at = datetime.utcnow()
    request.planner_response = planner_response
    request.resolution_notes = resolution_notes

    db.commit()
    db.refresh(request)

    return {
        "id": request.id,
        "status": request.status,
        "resolved_by_planner": request.resolved_by_planner,
        "resolved_at": request.resolved_at.isoformat(),
        "planner_response": request.planner_response,
        "message": "Request resolved by planner"
    }


@router.put("/client-requests/{request_id}/reject")
def reject_request(
    request_id: int,
    planner_name: str,
    rejection_reason: str,
    db: Session = Depends(get_db)
):
    """
    Reject a client request (by planner).

    Used when a request cannot be fulfilled or is not appropriate.
    """
    request = db.query(ClientRequest).filter(ClientRequest.id == request_id).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    if request.status in ["auto_resolved", "manually_resolved", "rejected"]:
        raise HTTPException(status_code=400, detail="Request already resolved or rejected")

    request.status = "rejected"
    request.resolved_by_planner = planner_name
    request.resolved_at = datetime.utcnow()
    request.planner_response = rejection_reason

    db.commit()
    db.refresh(request)

    return {
        "id": request.id,
        "status": request.status,
        "resolved_by_planner": request.resolved_by_planner,
        "planner_response": request.planner_response,
        "message": "Request rejected"
    }


# =============================================================================
# PLANNER INBOX
# =============================================================================

@router.get("/planner/client-requests")
def get_planner_inbox(
    event_id: Optional[int] = None,
    status: Optional[str] = "pending",
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """
    Get planner's inbox of client requests.

    Shows pending requests across all events (or filtered by event).
    Sorted by priority and creation date.
    """
    query = db.query(ClientRequest)

    if event_id:
        query = query.filter(ClientRequest.event_id == event_id)

    if status:
        query = query.filter(ClientRequest.status == status)

    # Sort: urgent first, then by creation date
    requests = query.order_by(
        ClientRequest.priority.desc(),
        ClientRequest.created_at.desc()
    ).limit(limit).all()

    return {
        "total": len(requests),
        "requests": [
            {
                "id": req.id,
                "event_id": req.event_id,
                "event_name": req.event.name if req.event else None,
                "request_type": req.request_type,
                "title": req.title,
                "description": req.description,
                "priority": req.priority,
                "status": req.status,
                "auto_resolvable": req.auto_resolvable,
                "created_at": req.created_at.isoformat(),
                "client_name": req.event.client_profile.client_name if req.event.client_profile else None
            }
            for req in requests
        ]
    }


@router.get("/planner/client-requests/stats")
def get_inbox_stats(db: Session = Depends(get_db)):
    """
    Get statistics about planner inbox.

    Returns counts by status, priority, and type.
    """
    all_requests = db.query(ClientRequest).all()

    stats = {
        "total": len(all_requests),
        "by_status": {
            "pending": sum(1 for r in all_requests if r.status == "pending"),
            "in_progress": sum(1 for r in all_requests if r.status == "in_progress"),
            "auto_resolved": sum(1 for r in all_requests if r.status == "auto_resolved"),
            "manually_resolved": sum(1 for r in all_requests if r.status == "manually_resolved"),
            "rejected": sum(1 for r in all_requests if r.status == "rejected")
        },
        "by_priority": {
            "urgent": sum(1 for r in all_requests if r.priority == "urgent" and r.status == "pending"),
            "high": sum(1 for r in all_requests if r.priority == "high" and r.status == "pending"),
            "medium": sum(1 for r in all_requests if r.priority == "medium" and r.status == "pending"),
            "low": sum(1 for r in all_requests if r.priority == "low" and r.status == "pending")
        },
        "by_type": {
            "vendor": sum(1 for r in all_requests if r.request_type == "vendor" and r.status == "pending"),
            "guest": sum(1 for r in all_requests if r.request_type == "guest" and r.status == "pending"),
            "task": sum(1 for r in all_requests if r.request_type == "task" and r.status == "pending"),
            "preference": sum(1 for r in all_requests if r.request_type == "preference" and r.status == "pending"),
            "question": sum(1 for r in all_requests if r.request_type == "question" and r.status == "pending")
        },
        "auto_resolvable_pending": sum(1 for r in all_requests if r.auto_resolvable and r.status == "pending")
    }

    return stats
