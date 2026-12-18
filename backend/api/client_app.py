"""Client App - Token-based marketplace and client dashboard."""
from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional
import secrets
from datetime import datetime
import logging

from backend.database import get_db
from backend import models

# Setup
router = APIRouter(prefix="/client", tags=["Client App"])
templates = Jinja2Templates(directory="frontend/templates")
logger = logging.getLogger(__name__)


def generate_access_token():
    """Generate a secure unique access token for client."""
    return secrets.token_urlsafe(32)


def get_lead_by_token(token: str, db: Session) -> Optional[models.Lead]:
    """Get lead by access token."""
    return db.query(models.Lead).filter(models.Lead.access_token == token).first()


# ============================================================================
# CLIENT LANDING PAGE - MARKETPLACE
# ============================================================================

@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
async def client_landing(request: Request, db: Session = Depends(get_db)):
    """Client landing page - Browse planners marketplace."""

    # Get all planners with public profiles
    planners = db.query(models.Planner).filter(
        models.Planner.is_active == True
    ).order_by(desc(models.Planner.created_at)).limit(50).all()

    # Count total planners for display
    total_planners = db.query(models.Planner).filter(models.Planner.is_active == True).count()

    return templates.TemplateResponse(
        "client/landing.html",
        {
            "request": request,
            "planners": planners,
            "total_planners": total_planners
        }
    )


@router.get("/planner/{planner_id}", response_class=HTMLResponse)
async def planner_profile(request: Request, planner_id: int, db: Session = Depends(get_db)):
    """View planner profile (for clients)."""

    planner = db.query(models.Planner).filter(
        models.Planner.id == planner_id,
        models.Planner.is_active == True
    ).first()

    if not planner:
        raise HTTPException(status_code=404, detail="Planner not found")

    # Get recent events (anonymized - no client details)
    recent_events = db.query(models.Event).filter(
        models.Event.planner_id == planner_id
    ).order_by(desc(models.Event.created_at)).limit(6).all()

    return templates.TemplateResponse(
        "client/planner_profile.html",
        {
            "request": request,
            "planner": planner,
            "recent_events": recent_events
        }
    )


# ============================================================================
# REQUEST MEETING API
# ============================================================================

@router.post("/api/request-meeting")
async def request_meeting(
    request: Request,
    planner_id: int = Form(...),
    client_name: str = Form(...),
    client_email: str = Form(...),
    client_phone: Optional[str] = Form(None),
    contact_preference: str = Form("email"),  # email or sms - how client wants to receive link
    event_type: str = Form(...),
    event_date_approx: Optional[str] = Form(None),
    guest_count_approx: Optional[str] = Form(None),  # Accept as string, convert below
    location: Optional[str] = Form(None),
    budget_range: Optional[str] = Form(None),
    message: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Create a lead (meeting request) and return access token for client app.

    This is the core flow:
    1. Client fills form on planner profile
    2. Lead is created with auto-generated token
    3. Client gets redirected to /client/app/{token}
    """

    try:
        # Convert empty string to None for numeric fields
        guest_count_int = None
        if guest_count_approx and guest_count_approx.strip():
            try:
                guest_count_int = int(guest_count_approx)
            except ValueError:
                pass  # Keep as None if conversion fails
        # Validate planner exists
        planner = db.query(models.Planner).filter(
            models.Planner.id == planner_id,
            models.Planner.is_active == True
        ).first()

        if not planner:
            return JSONResponse({
                "success": False,
                "error": "Planner não encontrado"
            }, status_code=404)

        # Check if client already has a lead with this planner
        existing_lead = db.query(models.Lead).filter(
            models.Lead.planner_id == planner_id,
            models.Lead.client_email == client_email
        ).first()

        if existing_lead:
            # Return existing token
            return JSONResponse({
                "success": True,
                "message": "Já tens um pedido com esta planner!",
                "token": existing_lead.access_token,
                "lead_id": existing_lead.id,
                "contact_preference": existing_lead.contact_preference or "email",  # Return stored preference
                "existing": True
            })

        # Generate unique access token
        access_token = generate_access_token()

        # Create new lead
        new_lead = models.Lead(
            planner_id=planner_id,
            client_name=client_name,
            client_email=client_email,
            client_phone=client_phone,
            contact_preference=contact_preference,  # email or sms
            event_type=event_type,
            event_date_approx=event_date_approx,
            guest_count_approx=guest_count_int,  # Use converted int value
            location=location,
            budget_range=budget_range,
            message=message,
            status='new',
            source='marketplace',
            access_token=access_token,
            first_contact_date=datetime.utcnow(),
            last_activity_date=datetime.utcnow()
        )

        db.add(new_lead)
        db.commit()
        db.refresh(new_lead)

        logger.info(f"New lead created: {new_lead.id} for planner {planner_id}")

        return JSONResponse({
            "success": True,
            "message": "Pedido enviado com sucesso!",
            "token": access_token,
            "lead_id": new_lead.id,
            "contact_preference": contact_preference,  # Return preference for custom success message
            "existing": False
        })

    except Exception as e:
        db.rollback()
        logger.error(f"Error creating lead: {e}")
        return JSONResponse({
            "success": False,
            "error": str(e)
        }, status_code=500)


# ============================================================================
# CLIENT DASHBOARD (TOKEN-BASED)
# ============================================================================

@router.get("/app/{token}", response_class=HTMLResponse)
async def client_dashboard(request: Request, token: str, db: Session = Depends(get_db)):
    """
    Client dashboard - access via unique token (no password needed!).

    Shows:
    - Lead status
    - Meetings scheduled
    - Messages from planner
    - Project details (if converted)
    """

    lead = get_lead_by_token(token, db)

    if not lead:
        return templates.TemplateResponse(
            "client/invalid_token.html",
            {"request": request},
            status_code=404
        )

    # Get planner info
    planner = lead.planner

    # Get meetings for this lead
    meetings = db.query(models.Meeting).filter(
        models.Meeting.lead_id == lead.id
    ).order_by(desc(models.Meeting.meeting_date)).all()

    # Get project if converted
    project = None
    if lead.converted_to_project_id:
        project = db.query(models.Event).filter(
            models.Event.id == lead.converted_to_project_id
        ).first()

    # Update last activity
    lead.last_activity_date = datetime.utcnow()
    db.commit()

    return templates.TemplateResponse(
        "client/dashboard.html",
        {
            "request": request,
            "lead": lead,
            "planner": planner,
            "meetings": meetings,
            "project": project,
            "token": token
        }
    )


@router.get("/app/{token}/refresh", response_class=JSONResponse)
async def client_dashboard_data(token: str, db: Session = Depends(get_db)):
    """API to refresh client dashboard data (for AJAX updates)."""

    lead = get_lead_by_token(token, db)

    if not lead:
        return JSONResponse({"success": False, "error": "Invalid token"}, status_code=404)

    # Get updated meetings
    meetings = db.query(models.Meeting).filter(
        models.Meeting.lead_id == lead.id
    ).order_by(desc(models.Meeting.meeting_date)).all()

    return JSONResponse({
        "success": True,
        "lead": {
            "id": lead.id,
            "status": lead.status,
            "client_name": lead.client_name,
            "event_type": lead.event_type,
            "converted": lead.converted_to_project_id is not None
        },
        "meetings_count": len(meetings),
        "planner_name": lead.planner.name
    })
