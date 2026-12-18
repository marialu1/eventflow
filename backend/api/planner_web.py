"""Planner Web Interface - HTML Templates with Jinja2."""
from fastapi import APIRouter, Depends, Request, Form, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from datetime import datetime, date, timedelta
from typing import Optional, List
from pydantic import BaseModel
from backend import models
from backend.database import get_db
from backend.services.notification_service import NotificationService
import json
import sys
import os
import logging
import re
from passlib.context import CryptContext

# Setup logger
logger = logging.getLogger(__name__)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Add utils to path for agent imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'utils'))

# Try to import AI agent
try:
    from smolagents import CodeAgent, LiteLLMModel
    from smolagent_tools import get_all_tools
    AGENT_AVAILABLE = True
    GROQ_API_KEY = os.environ["GROQ_API_KEY"]
except Exception as e:
    print(f"Warning: Could not load AI agent: {e}")
    AGENT_AVAILABLE = False

router = APIRouter(prefix="/planner", tags=["Planner Web UI"])

# Templates setup (path relative to project root where uvicorn runs)
templates = Jinja2Templates(directory="frontend/templates")

# Add custom filter for date formatting
def format_date(date_value, format_string='%d %b %Y'):
    """Format a date value to string."""
    date_obj = parse_date(date_value)
    if date_obj:
        return date_obj.strftime(format_string)
    return 'TBD'

def format_datetime(datetime_value, format_string='%d %b %Y, %H:%M'):
    """Format a datetime value to string."""
    if datetime_value is None:
        return 'N/A'
    if isinstance(datetime_value, datetime):
        return datetime_value.strftime(format_string)
    if isinstance(datetime_value, date):
        return datetime_value.strftime(format_string.split(',')[0])  # Remove time part
    if isinstance(datetime_value, str):
        # Try to parse as datetime first
        for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d']:
            try:
                dt = datetime.strptime(datetime_value, fmt)
                return dt.strftime(format_string)
            except:
                continue
        return datetime_value  # Return as-is if can't parse
    return 'N/A'

templates.env.filters['format_date'] = format_date
templates.env.filters['format_datetime'] = format_datetime


# ============================================================================
# AI AGENT SETUP
# ============================================================================

def create_eventflow_agent():
    """
    Create Caroline AI - The Super-Powered EventFlow Agent.

    Features:
    - Full CRUD access to all EventFlow data (46 tools)
    - Analytical & reasoning capabilities
    - Client request auto-resolution
    - Event progress analysis & recommendations
    - Fast response time optimized for Groq
    """
    if not AGENT_AVAILABLE:
        return None

    # Use fast, powerful Groq model
    model = LiteLLMModel(
        model_id="groq/llama-3.3-70b-versatile",  # Fast + accurate
        temperature=0.2,  # Slightly higher for creative solutions, but still focused
        api_key=GROQ_API_KEY,
        max_tokens=12000  # Increased for detailed reasoning
    )

    # Get all 46 tools (Events, Tasks, Guests, Vendors, Client Requests, Analytics, Reasoning)
    tools = get_all_tools()

    # System instruction for better performance
    system_prompt = """You are Caroline, an expert event planning AI assistant.

**Your capabilities:**
- Manage events, tasks, guests, and vendors completely
- Analyze event progress and identify blockers
- Resolve client requests automatically when possible
- Propose solutions and suggest optimizations
- Think step-by-step and explain your reasoning

**How to work efficiently:**
1. **Understand** the request first - what is the user asking?
2. **Gather data** - use tools to get current state
3. **Analyze** - identify issues, gaps, or opportunities
4. **Act** - make changes, create items, or update status
5. **Respond** - summarize what you did and why

**Response style:**
- Be concise but complete
- Show your thinking process
- Always confirm actions taken
- Propose next steps proactively

**Key tools:**
- analyze_event_progress(event_id) - Get full event analysis
- suggest_tasks(event_id, focus_area) - Suggest missing tasks
- propose_solution(problem, context) - Structure problem-solving
- list_client_requests(status) - See all client requests
- check_auto_resolve_request(request_id) - Auto-resolve analysis

Use these meta-tools frequently to provide intelligent insights!"""

    return CodeAgent(
        tools=tools,
        model=model,
        max_steps=15,  # Increased for complex multi-step reasoning
        planning_interval=4,  # Plan every 4 steps for better efficiency
        additional_authorized_imports=["requests", "json", "datetime"],
        # Add system prompt if supported
        # system_prompt=system_prompt  # Smolagents may not support this directly
    )


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def parse_date(date_value):
    """Convert string or date to date object."""
    if date_value is None:
        return None
    if isinstance(date_value, date):
        return date_value
    if isinstance(date_value, datetime):
        return date_value.date()
    if isinstance(date_value, str):
        # Try common date formats
        for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%Y/%m/%d']:
            try:
                return datetime.strptime(date_value, fmt).date()
            except:
                continue
        return None
    return None


# ============================================================================
# SESSION HELPER
# ============================================================================

def get_current_planner(request: Request, db: Session = None):
    """Get currently logged in planner from session."""
    planner_id = request.session.get("planner_id")
    if not planner_id:
        return None

    # If no db provided, can't query - return minimal info from session
    if db is None:
        return {
            "id": planner_id,
            "email": request.session.get("planner_email", ""),
            "name": request.session.get("planner_name", "Event Planner")
        }

    # Query actual Planner from database
    planner = db.query(models.Planner).filter(models.Planner.id == planner_id).first()
    return planner


def verify_event_ownership(event_id: int, planner: models.Planner, db: Session):
    """
     SECURITY: Verify that the current planner owns the specified event.
    Raises HTTPException(403) if not owned by planner.
    Returns the event object if ownership is verified.
    """
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    if event.planner_id != planner.id:
        raise HTTPException(status_code=403, detail="Access denied - you don't own this event")

    return event


# ============================================================================
# LOGIN / LOGOUT
# ============================================================================

@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: Optional[str] = None):
    """Show login page."""
    return templates.TemplateResponse(
        "planner/login.html",
        {"request": request, "error": error}
    )


@router.post("/login")
def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(None),  # Password optional for backwards compatibility
    db: Session = Depends(get_db)
):
    """Process login form - check against Planner table."""
    # Check if planner exists in database
    planner = db.query(models.Planner).filter(
        models.Planner.email == email,
        models.Planner.is_active == True
    ).first()

    if not planner:
        return templates.TemplateResponse(
            "planner/login.html",
            {
                "request": request,
                "error": "Email ou password incorretos",
                "email": email
            }
        )

    # Verify password if planner has password_hash set
    if planner.password_hash:
        if not password:
            return templates.TemplateResponse(
                "planner/login.html",
                {
                    "request": request,
                    "error": "Password é obrigatória",
                    "email": email
                }
            )

        # Verify password hash
        if not pwd_context.verify(password, planner.password_hash):
            return templates.TemplateResponse(
                "planner/login.html",
                {
                    "request": request,
                    "error": "Email ou password incorretos",
                    "email": email
                }
            )

    # Update last login timestamp
    planner.last_login_at = datetime.utcnow()
    db.commit()

    # Set session with planner details
    request.session["planner_id"] = planner.id
    request.session["planner_email"] = planner.email
    request.session["planner_name"] = planner.name
    request.session["profile_completed"] = planner.profile_completed

    # If profile not completed, redirect to profile setup
    if not planner.profile_completed:
        return RedirectResponse(url="/planner/create-profile", status_code=303)

    return RedirectResponse(url="/planner/dashboard", status_code=303)


@router.get("/logout")
def logout(request: Request):
    """Logout planner."""
    request.session.clear()
    return RedirectResponse(url="/planner/login", status_code=303)


# ============================================================================
# REGISTRATION & PROFILE SETUP
# ============================================================================

def validate_password_strength(password: str) -> tuple[bool, str]:
    """
    Validate password meets security requirements.
    Returns: (is_valid, error_message)
    """
    if len(password) < 8:
        return False, "Password deve ter pelo menos 8 caracteres"

    if not re.search(r'[A-Z]', password):
        return False, "Password deve conter pelo menos 1 letra maiúscula"

    if not re.search(r'[a-z]', password):
        return False, "Password deve conter pelo menos 1 letra minúscula"

    if not re.search(r'[0-9]', password):
        return False, "Password deve conter pelo menos 1 número"

    return True, ""


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, error: Optional[str] = None, success: Optional[str] = None):
    """Show registration page."""
    return templates.TemplateResponse(
        "planner/register.html",
        {"request": request, "error": error, "success": success}
    )


@router.post("/register")
def register_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    terms: bool = Form(False),
    db: Session = Depends(get_db)
):
    """Process registration form."""
    # Validate email
    email = email.lower().strip()
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return templates.TemplateResponse(
            "planner/register.html",
            {
                "request": request,
                "error": "Email inválido",
                "email": email
            }
        )

    # Check if email already exists
    existing_planner = db.query(models.Planner).filter(models.Planner.email == email).first()
    if existing_planner:
        return templates.TemplateResponse(
            "planner/register.html",
            {
                "request": request,
                "error": "Este email já está registado. Faz login!",
                "email": email
            }
        )

    # Validate password match
    if password != confirm_password:
        return templates.TemplateResponse(
            "planner/register.html",
            {
                "request": request,
                "error": "As passwords não coincidem",
                "email": email
            }
        )

    # Validate password strength
    is_valid, error_msg = validate_password_strength(password)
    if not is_valid:
        return templates.TemplateResponse(
            "planner/register.html",
            {
                "request": request,
                "error": error_msg,
                "email": email
            }
        )

    # Validate terms accepted
    if not terms:
        return templates.TemplateResponse(
            "planner/register.html",
            {
                "request": request,
                "error": "Deves aceitar os Termos de Serviço para continuar",
                "email": email
            }
        )

    # Hash password
    password_hash = pwd_context.hash(password)

    # Create planner (profile_completed = False)
    new_planner = models.Planner(
        email=email,
        password_hash=password_hash,
        name=None,  # Will be filled in profile setup
        is_active=True,
        profile_completed=False,  # Must complete profile before using
        created_at=datetime.utcnow()
    )

    db.add(new_planner)
    db.commit()
    db.refresh(new_planner)

    # Create empty profile
    new_profile = models.PlannerProfile(
        planner_id=new_planner.id,
        basic_profile_completed=False,
        full_profile_completed=False
    )
    db.add(new_profile)
    db.commit()

    # Set session
    request.session["planner_id"] = new_planner.id
    request.session["planner_email"] = new_planner.email
    request.session["profile_completed"] = False

    #  Redirect to welcome modal (NEW 2-step onboarding flow!)
    return RedirectResponse(url="/planner/welcome", status_code=303)


# ============================================================================
# NEW ONBOARDING FLOW (2-Step Profile Completion)
# ============================================================================

@router.get("/welcome", response_class=HTMLResponse)
def welcome_modal(request: Request, db: Session = Depends(get_db)):
    """Welcome modal - auto redirects to basic profile after 5 seconds."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    return templates.TemplateResponse(
        "planner/welcome.html",
        {"request": request, "planner": planner}
    )


@router.get("/profile-basic", response_class=HTMLResponse)
def profile_basic_page(request: Request, error: Optional[str] = None, db: Session = Depends(get_db)):
    """Step 1: Basic profile (required)."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    profile = db.query(models.PlannerProfile).filter(
        models.PlannerProfile.planner_id == planner.id
    ).first()

    # If basic profile already completed, redirect to choice
    if profile and profile.basic_profile_completed:
        return RedirectResponse(url="/planner/profile-choice", status_code=303)

    return templates.TemplateResponse(
        "planner/profile_basic.html",
        {"request": request, "planner": planner, "profile": profile, "error": error}
    )


@router.post("/profile-basic")
def profile_basic_post(
    request: Request,
    full_name: str = Form(...),
    planner_type: str = Form(...),
    timezone: str = Form("Europe/Lisbon"),
    db: Session = Depends(get_db)
):
    """Process basic profile."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Validate
    full_name = full_name.strip()
    if len(full_name) < 2:
        return RedirectResponse(
            url="/planner/profile-basic?error=Nome deve ter pelo menos 2 caracteres",
            status_code=303
        )

    if planner_type not in ['freelancer', 'company']:
        return RedirectResponse(
            url="/planner/profile-basic?error=Tipo inválido",
            status_code=303
        )

    # Get or create profile
    profile = db.query(models.PlannerProfile).filter(
        models.PlannerProfile.planner_id == planner.id
    ).first()

    if not profile:
        profile = models.PlannerProfile(planner_id=planner.id)
        db.add(profile)

    # Update basic profile
    profile.full_name = full_name
    profile.planner_type = planner_type
    profile.timezone = timezone
    profile.basic_profile_completed = True
    profile.basic_completed_at = datetime.utcnow()
    profile.updated_at = datetime.utcnow()

    # Update planner (legacy compatibility)
    planner.name = full_name
    planner.timezone = timezone
    planner.profile_completed = True  # Basic = completed
    planner.updated_at = datetime.utcnow()

    db.commit()

    # Update session
    request.session["planner_name"] = full_name
    request.session["profile_completed"] = True

    # Redirect to choice page
    return RedirectResponse(url="/planner/profile-choice", status_code=303)


@router.get("/profile-choice", response_class=HTMLResponse)
def profile_choice_page(request: Request, db: Session = Depends(get_db)):
    """Step 2: Choice - complete full profile now or later."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    profile = db.query(models.PlannerProfile).filter(
        models.PlannerProfile.planner_id == planner.id
    ).first()

    # If no basic profile, redirect back
    if not profile or not profile.basic_profile_completed:
        return RedirectResponse(url="/planner/profile-basic", status_code=303)

    return templates.TemplateResponse(
        "planner/profile_choice.html",
        {"request": request, "planner": planner, "profile": profile}
    )


@router.get("/profile-complete", response_class=HTMLResponse)
def profile_complete_page(request: Request, error: Optional[str] = None, db: Session = Depends(get_db)):
    """Step 3: Full profile (optional)."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    profile = db.query(models.PlannerProfile).filter(
        models.PlannerProfile.planner_id == planner.id
    ).first()

    return templates.TemplateResponse(
        "planner/profile_complete.html",
        {"request": request, "planner": planner, "profile": profile, "error": error}
    )


@router.post("/profile-complete")
def profile_complete_post(
    request: Request,
    website: str = Form(None),
    portfolio_url: str = Form(None),
    city: str = Form(None),
    country: str = Form("Portugal"),
    bio: str = Form(None),
    db: Session = Depends(get_db)
):
    """Process full profile."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    profile = db.query(models.PlannerProfile).filter(
        models.PlannerProfile.planner_id == planner.id
    ).first()

    if not profile:
        return RedirectResponse(url="/planner/profile-basic", status_code=303)

    # Update full profile
    profile.website = website.strip() if website else None
    profile.portfolio_url = portfolio_url.strip() if portfolio_url else None
    profile.city = city.strip() if city else None
    profile.country = country or 'Portugal'
    profile.bio = bio.strip() if bio else None
    profile.full_profile_completed = True
    profile.full_completed_at = datetime.utcnow()
    profile.updated_at = datetime.utcnow()

    # Update planner (legacy)
    planner.bio = bio
    planner.updated_at = datetime.utcnow()

    db.commit()

    # Redirect to done modal
    return RedirectResponse(url="/planner/profile-done", status_code=303)


@router.get("/profile-done", response_class=HTMLResponse)
def profile_done_modal(request: Request, db: Session = Depends(get_db)):
    """Final modal - auto redirects to dashboard after 5 seconds."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    return templates.TemplateResponse(
        "planner/profile_done.html",
        {"request": request, "planner": planner}
    )


# ============================================================================
# OLD ONBOARDING (Deprecated - keeping for backward compatibility)
# ============================================================================

@router.get("/create-profile", response_class=HTMLResponse)
def create_profile_page(request: Request, error: Optional[str] = None, db: Session = Depends(get_db)):
    """Show profile setup page (required after registration)."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # If profile already completed, redirect to dashboard
    if planner.profile_completed:
        return RedirectResponse(url="/planner/dashboard", status_code=303)

    return templates.TemplateResponse(
        "planner/create_profile.html",
        {"request": request, "planner": planner, "error": error}
    )


@router.post("/create-profile")
def create_profile_post(
    request: Request,
    name: str = Form(...),
    company_name: str = Form(None),
    phone: str = Form(None),
    timezone: str = Form("Europe/Lisbon"),
    db: Session = Depends(get_db)
):
    """Process profile setup form."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Validate name
    name = name.strip()
    if len(name) < 2:
        return templates.TemplateResponse(
            "planner/create_profile.html",
            {
                "request": request,
                "planner": planner,
                "error": "Nome deve ter pelo menos 2 caracteres"
            }
        )

    # Update planner profile
    planner.name = name
    planner.company_name = company_name.strip() if company_name else None
    planner.phone = phone.strip() if phone else None
    planner.timezone = timezone
    planner.profile_completed = True  #  Profile is now complete!
    planner.updated_at = datetime.utcnow()

    db.commit()

    # Update session
    request.session["planner_name"] = planner.name
    request.session["profile_completed"] = True

    # NOW can access dashboard!
    return RedirectResponse(url="/planner/dashboard", status_code=303)


# ============================================================================
# DASHBOARD
# ============================================================================

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    """Show planner dashboard."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Check if profile is completed
    if not planner.profile_completed:
        return RedirectResponse(url="/planner/create-profile", status_code=303)

    #  SECURITY: Get ONLY this planner's events (data isolation)
    events = db.query(models.Event).filter(
        models.Event.planner_id == planner.id
    ).order_by(models.Event.event_date.desc()).all()

    #  FASE 5: Empty state for new planners
    if len(events) == 0:
        return templates.TemplateResponse(
            "planner/dashboard_empty.html",
            {"request": request, "planner": planner}
        )

    # Calculate stats
    total_events = len(events)
    today = date.today()

    upcoming_events = [e for e in events if e.event_date and parse_date(e.event_date) and parse_date(e.event_date) >= today]
    past_events = [e for e in events if e.event_date and parse_date(e.event_date) and parse_date(e.event_date) < today]

    # Events in next 30 days
    next_30_days = today + timedelta(days=30)
    upcoming_soon = [e for e in upcoming_events if parse_date(e.event_date) and parse_date(e.event_date) <= next_30_days]

    #  SECURITY: Get ONLY tasks from this planner's events
    event_ids = [e.id for e in events]
    all_tasks = db.query(models.Task).filter(
        models.Task.event_id.in_(event_ids) if event_ids else False
    ).all() if event_ids else []
    total_tasks = len(all_tasks)
    pending_tasks = sum(1 for t in all_tasks if t.status == "pending")
    completed_tasks = sum(1 for t in all_tasks if t.status == "completed")

    #  SECURITY: Get ONLY bookings from this planner's events
    all_bookings = db.query(models.EventVendor).filter(
        models.EventVendor.event_id.in_(event_ids) if event_ids else False
    ).all() if event_ids else []
    total_vendors = len(set(b.vendor_id for b in all_bookings if b.vendor_id))
    pending_bookings = sum(1 for b in all_bookings if b.status == "pending")

    # Get recent events (last 5)
    recent_events = events[:5]

    #  SECURITY: Events with urgent tasks (tasks due within 7 days) - ONLY this planner's
    next_week = today + timedelta(days=7)
    urgent_tasks = db.query(models.Task).filter(
        models.Task.event_id.in_(event_ids) if event_ids else False,
        models.Task.status != "completed",
        models.Task.due_date != None,
        models.Task.due_date <= next_week
    ).all() if event_ids else []

    # Group urgent tasks by event
    events_with_urgent_tasks = {}
    for task in urgent_tasks:
        if task.event_id not in events_with_urgent_tasks:
            # No need to query - we already have all events
            event = next((e for e in events if e.id == task.event_id), None)
            if event:
                events_with_urgent_tasks[task.event_id] = {
                    "event": event,
                    "tasks": []
                }
        if task.event_id in events_with_urgent_tasks:
            events_with_urgent_tasks[task.event_id]["tasks"].append(task)

    stats = {
        "total_events": total_events,
        "upcoming_events": len(upcoming_events),
        "past_events": len(past_events),
        "upcoming_soon": len(upcoming_soon),
        "total_tasks": total_tasks,
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "total_vendors": total_vendors,
        "pending_bookings": pending_bookings,
        "urgent_tasks": len(urgent_tasks)
    }

    # Events data for quick view
    events_data = []
    for event in recent_events:
        # Count tasks for this event
        event_tasks = db.query(models.Task).filter(models.Task.event_id == event.id).all()
        total = len(event_tasks)
        completed = sum(1 for t in event_tasks if t.status == "completed")

        # Get vendor count
        vendor_count = db.query(models.EventVendor).filter(
            models.EventVendor.event_id == event.id
        ).count()

        # Get guest count
        guest_count = db.query(models.Guest).filter(
            models.Guest.event_id == event.id
        ).count()

        # Days until event
        days_until = None
        event_date_obj = parse_date(event.event_date)
        if event_date_obj:
            delta = event_date_obj - today
            days_until = delta.days

        events_data.append({
            "event": event,
            "task_stats": {
                "total": total,
                "completed": completed,
                "progress": int((completed / total * 100) if total > 0 else 0)
            },
            "vendor_count": vendor_count,
            "guest_count": guest_count,
            "days_until": days_until
        })

    return templates.TemplateResponse(
        "planner/dashboard.html",
        {
            "request": request,
            "planner": planner,
            "stats": stats,
            "events_data": events_data,
            "events_with_urgent_tasks": events_with_urgent_tasks.values()
        }
    )


# ============================================================================
# SETTINGS / PROFILE MANAGEMENT
# ============================================================================

@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, error: Optional[str] = None, success: Optional[str] = None, db: Session = Depends(get_db)):
    """Show settings/profile page."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Get or create profile
    profile = db.query(models.PlannerProfile).filter(
        models.PlannerProfile.planner_id == planner.id
    ).first()

    if not profile:
        # Create empty profile for this planner
        profile = models.PlannerProfile(
            planner_id=planner.id,
            full_name=planner.name,
            timezone=planner.timezone or 'Europe/Lisbon'
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)

    return templates.TemplateResponse(
        "planner/settings.html",
        {
            "request": request,
            "planner": planner,
            "profile": profile,
            "error": error,
            "success": success
        }
    )


@router.post("/settings/update")
def update_settings(
    request: Request,
    full_name: str = Form(...),
    planner_type: str = Form(...),
    timezone: str = Form("Europe/Lisbon"),
    phone: str = Form(None),
    website: str = Form(None),
    portfolio_url: str = Form(None),
    city: str = Form(None),
    country: str = Form("Portugal"),
    bio: str = Form(None),
    db: Session = Depends(get_db)
):
    """Update planner profile."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    try:
        # Validate inputs
        full_name = full_name.strip()
        if len(full_name) < 2:
            return RedirectResponse(
                url="/planner/settings?error=Nome deve ter pelo menos 2 caracteres",
                status_code=303
            )

        if planner_type not in ['freelancer', 'company']:
            return RedirectResponse(
                url="/planner/settings?error=Tipo de planner inválido",
                status_code=303
            )

        # Get or create profile
        profile = db.query(models.PlannerProfile).filter(
            models.PlannerProfile.planner_id == planner.id
        ).first()

        if not profile:
            profile = models.PlannerProfile(planner_id=planner.id)
            db.add(profile)

        # Update basic profile
        profile.full_name = full_name
        profile.planner_type = planner_type
        profile.timezone = timezone

        # Update optional fields
        profile.website = website.strip() if website else None
        profile.portfolio_url = portfolio_url.strip() if portfolio_url else None
        profile.city = city.strip() if city else None
        profile.country = country or 'Portugal'
        profile.bio = bio.strip() if bio else None

        # Mark basic profile as completed
        if not profile.basic_profile_completed:
            profile.basic_profile_completed = True
            profile.basic_completed_at = datetime.utcnow()

        # Check if full profile is completed
        has_full_fields = bool(
            profile.website or profile.portfolio_url or
            profile.city or profile.bio
        )
        if has_full_fields and not profile.full_profile_completed:
            profile.full_profile_completed = True
            profile.full_completed_at = datetime.utcnow()

        profile.updated_at = datetime.utcnow()

        # Update legacy planner fields (for backward compatibility)
        planner.name = full_name
        planner.phone = phone.strip() if phone else None
        planner.timezone = timezone
        planner.company_name = full_name if planner_type == 'company' else None
        planner.bio = bio
        planner.profile_completed = profile.basic_profile_completed
        planner.updated_at = datetime.utcnow()

        db.commit()

        # Update session
        request.session["planner_name"] = full_name
        request.session["profile_completed"] = True

        return RedirectResponse(
            url="/planner/settings?success=Perfil atualizado com sucesso!",
            status_code=303
        )

    except Exception as e:
        db.rollback()
        logger.error(f"Error updating profile: {e}")
        return RedirectResponse(
            url=f"/planner/settings?error=Erro ao atualizar perfil: {str(e)}",
            status_code=303
        )


@router.get("/api/notifications")
async def get_notifications(request: Request, db: Session = Depends(get_db)):
    """Get smart notifications (JSON API) - generated dynamically based on current state."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    notifications = []
    today = date.today()

    #  SECURITY: Get this planner's events first for filtering
    planner_events = db.query(models.Event).filter(
        models.Event.planner_id == planner.id
    ).all()
    planner_event_ids = [e.id for e in planner_events]

    # 1.  SECURITY: Urgent tasks (due within 3 days) - ONLY this planner's
    urgent_deadline = today + timedelta(days=3)
    urgent_tasks = db.query(models.Task).filter(
        models.Task.event_id.in_(planner_event_ids) if planner_event_ids else False,
        models.Task.status != "completed",
        models.Task.due_date != None,
        models.Task.due_date <= urgent_deadline.isoformat()
    ).all() if planner_event_ids else []

    for task in urgent_tasks:
        event = next((e for e in planner_events if e.id == task.event_id), None)
        days_left = (parse_date(task.due_date) - today).days if parse_date(task.due_date) else 0

        notifications.append({
            "id": f"task-{task.id}",
            "type": "urgent_task",
            "priority": "high" if days_left <= 1 else "medium",
            "icon": "bi-exclamation-triangle-fill",
            "color": "danger" if days_left <= 1 else "warning",
            "title": f"Task due {('today' if days_left == 0 else 'tomorrow' if days_left == 1 else f'in {days_left} days')}",
            "message": f"{task.title} for {event.name if event else 'Unknown event'}",
            "link": f"/planner/events/{task.event_id}",
            "timestamp": datetime.utcnow().isoformat()
        })

    # 2. Meetings with pending proposals (not reviewed)
    pending_meetings = db.query(models.Meeting).filter(
        models.Meeting.planner_id == planner.id,
        models.Meeting.processed == True,
        models.Meeting.task_proposals_count > models.Meeting.approved_proposals_count
    ).all()

    for meeting in pending_meetings[:5]:  # Limit to 5
        pending_count = meeting.task_proposals_count - meeting.approved_proposals_count
        event = db.query(models.Event).filter(models.Event.id == meeting.event_id).first()

        notifications.append({
            "id": f"meeting-{meeting.id}",
            "type": "pending_proposals",
            "priority": "medium",
            "icon": "bi-lightbulb",
            "color": "info",
            "title": f"{pending_count} task proposal{('s' if pending_count > 1 else '')} awaiting review",
            "message": f"From meeting: {meeting.title}",
            "link": f"/planner/meetings/{meeting.id}/detail",
            "timestamp": meeting.processing_completed_at.isoformat() if meeting.processing_completed_at else datetime.utcnow().isoformat()
        })

    # 3.  SECURITY: Events with low completion rate (< 50% and event in next 30 days) - ONLY this planner's
    next_month = today + timedelta(days=30)
    upcoming_events = [e for e in planner_events if e.event_date and parse_date(e.event_date)]

    for event in upcoming_events:
        event_date_obj = parse_date(event.event_date)
        if not event_date_obj or event_date_obj < today or event_date_obj > next_month:
            continue

        tasks = db.query(models.Task).filter(models.Task.event_id == event.id).all()
        if not tasks:
            continue

        completed = sum(1 for t in tasks if t.status == "completed")
        completion_rate = (completed / len(tasks) * 100) if len(tasks) > 0 else 0

        if completion_rate < 50:
            days_until = (event_date_obj - today).days
            notifications.append({
                "id": f"event-progress-{event.id}",
                "type": "low_progress",
                "priority": "high" if days_until <= 7 else "medium",
                "icon": "bi-graph-down",
                "color": "warning",
                "title": f"Event progress: {int(completion_rate)}% complete",
                "message": f"{event.name} is in {days_until} days with {len(tasks) - completed} tasks pending",
                "link": f"/planner/events/{event.id}",
                "timestamp": datetime.utcnow().isoformat()
            })

    # 4.  SECURITY: Vendor bookings stuck in "inquiry" for > 7 days - ONLY this planner's
    week_ago = datetime.utcnow() - timedelta(days=7)
    stuck_bookings = db.query(models.EventVendor).filter(
        models.EventVendor.event_id.in_(planner_event_ids) if planner_event_ids else False,
        models.EventVendor.status == "inquiry",
        models.EventVendor.inquiry_date < week_ago
    ).all() if planner_event_ids else []

    for booking in stuck_bookings[:3]:  # Limit to 3
        vendor = db.query(models.Vendor).filter(models.Vendor.id == booking.vendor_id).first()
        event = next((e for e in planner_events if e.id == booking.event_id), None)

        if vendor and event:
            notifications.append({
                "id": f"booking-{booking.id}",
                "type": "stuck_booking",
                "priority": "low",
                "icon": "bi-clock-history",
                "color": "secondary",
                "title": "Vendor inquiry pending response",
                "message": f"{vendor.business_name} for {event.name} (7+ days)",
                "link": f"/planner/events/{booking.event_id}",
                "timestamp": booking.inquiry_date.isoformat() if booking.inquiry_date else datetime.utcnow().isoformat()
            })

    # 5.  SECURITY: Events missing critical info (no date, no venue) - ONLY this planner's
    incomplete_events = [e for e in planner_events if not e.event_date or not e.venue_name][:3]

    for event in incomplete_events:
        missing = []
        if not event.event_date:
            missing.append("date")
        if not event.venue_name:
            missing.append("venue")

        notifications.append({
            "id": f"event-incomplete-{event.id}",
            "type": "missing_info",
            "priority": "low",
            "icon": "bi-info-circle",
            "color": "info",
            "title": f"Missing event {' and '.join(missing)}",
            "message": f"{event.name} needs {' and '.join(missing)} information",
            "link": f"/planner/events/{event.id}",
            "timestamp": event.created_at.isoformat() if event.created_at else datetime.utcnow().isoformat()
        })

    # Sort by priority (high > medium > low) and timestamp (recent first)
    priority_order = {"high": 0, "medium": 1, "low": 2}
    notifications.sort(key=lambda x: (priority_order.get(x["priority"], 3), x["timestamp"]), reverse=True)

    # Count by priority
    counts = {
        "total": len(notifications),
        "high": sum(1 for n in notifications if n["priority"] == "high"),
        "medium": sum(1 for n in notifications if n["priority"] == "medium"),
        "low": sum(1 for n in notifications if n["priority"] == "low")
    }

    return JSONResponse({
        "success": True,
        "notifications": notifications,
        "counts": counts,
        "unread": len(notifications)  # All are "unread" since dynamically generated
    })


@router.get("/analytics", response_class=HTMLResponse)
def analytics_page(request: Request, db: Session = Depends(get_db)):
    """Show full analytics page."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    return templates.TemplateResponse(
        "planner/analytics.html",
        {"request": request, "planner": planner}
    )


@router.get("/api/analytics")
async def get_analytics(request: Request, db: Session = Depends(get_db)):
    """Get analytics data for charts (JSON API)."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    today = date.today()

    #  SECURITY: Get ONLY this planner's data (data isolation)
    events = db.query(models.Event).filter(
        models.Event.planner_id == planner.id
    ).all()

    event_ids = [e.id for e in events]

    tasks = db.query(models.Task).filter(
        models.Task.event_id.in_(event_ids) if event_ids else False
    ).all() if event_ids else []

    meetings = db.query(models.Meeting).filter(
        models.Meeting.planner_id == planner.id
    ).all()

    guests = db.query(models.Guest).filter(
        models.Guest.event_id.in_(event_ids) if event_ids else False
    ).all() if event_ids else []

    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.event_id.in_(event_ids) if event_ids else False
    ).all() if event_ids else []

    # Tasks by status (for pie chart)
    tasks_by_status = {
        "todo": sum(1 for t in tasks if t.status == "todo"),
        "in_progress": sum(1 for t in tasks if t.status == "in_progress"),
        "completed": sum(1 for t in tasks if t.status == "completed")
    }

    # Tasks by priority (for pie chart)
    tasks_by_priority = {
        "low": sum(1 for t in tasks if t.priority == "low"),
        "medium": sum(1 for t in tasks if t.priority == "medium"),
        "high": sum(1 for t in tasks if t.priority == "high"),
        "critical": sum(1 for t in tasks if t.priority == "critical")
    }

    # Events timeline (last 6 months, for bar chart)
    months_data = {}
    for i in range(6):
        month_date = today - timedelta(days=30*i)
        month_key = month_date.strftime("%b %Y")
        months_data[month_key] = 0

    for event in events:
        if event.event_date:
            event_date_obj = parse_date(event.event_date)
            if event_date_obj:
                month_key = event_date_obj.strftime("%b %Y")
                if month_key in months_data:
                    months_data[month_key] += 1

    # Meeting insights (for line chart)
    meetings_timeline = {}
    for meeting in meetings:
        if meeting.created_at:
            month_key = meeting.created_at.strftime("%b %Y")
            if month_key not in meetings_timeline:
                meetings_timeline[month_key] = {
                    "count": 0,
                    "proposals": 0,
                    "approved": 0
                }
            meetings_timeline[month_key]["count"] += 1
            meetings_timeline[month_key]["proposals"] += meeting.task_proposals_count or 0
            meetings_timeline[month_key]["approved"] += meeting.approved_proposals_count or 0

    # Guest RSVPs progress (for donut chart)
    rsvp_stats = {
        "confirmed": sum(1 for g in guests if g.rsvp_status == "confirmed"),
        "pending": sum(1 for g in guests if g.rsvp_status == "pending"),
        "declined": sum(1 for g in guests if g.rsvp_status == "declined")
    }

    # Vendor bookings by status (for bar chart)
    vendor_stats = {
        "inquiry": sum(1 for b in bookings if b.status == "inquiry"),
        "contacted": sum(1 for b in bookings if b.status == "contacted"),
        "quoted": sum(1 for b in bookings if b.status == "quoted"),
        "booked": sum(1 for b in bookings if b.status == "booked"),
        "confirmed": sum(1 for b in bookings if b.status == "confirmed")
    }

    # Events by type (for pie chart)
    events_by_type = {}
    for event in events:
        event_type = event.event_type or "other"
        events_by_type[event_type] = events_by_type.get(event_type, 0) + 1

    # Completion rate over time (for line chart)
    completion_timeline = {}
    for task in tasks:
        if task.completed_at:
            month_key = task.completed_at.strftime("%b %Y")
            if month_key not in completion_timeline:
                completion_timeline[month_key] = 0
            completion_timeline[month_key] += 1

    return JSONResponse({
        "success": True,
        "tasks_by_status": tasks_by_status,
        "tasks_by_priority": tasks_by_priority,
        "events_timeline": months_data,
        "meetings_timeline": meetings_timeline,
        "rsvp_stats": rsvp_stats,
        "vendor_stats": vendor_stats,
        "events_by_type": events_by_type,
        "completion_timeline": completion_timeline,
        "summary": {
            "total_events": len(events),
            "total_tasks": len(tasks),
            "total_meetings": len(meetings),
            "total_guests": len(guests),
            "total_bookings": len(bookings),
            "completion_rate": int((tasks_by_status["completed"] / len(tasks) * 100) if len(tasks) > 0 else 0)
        }
    })


# ============================================================================
# EVENTS LIST & MANAGEMENT
# ============================================================================

@router.get("/events", response_class=HTMLResponse)
def events_list(
    request: Request,
    db: Session = Depends(get_db),
    filter: Optional[str] = None,
    type: Optional[str] = None,
    status_filter: Optional[str] = None
):
    """Show all events."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    #  SECURITY: Base query - ONLY this planner's events
    query = db.query(models.Event).filter(
        models.Event.planner_id == planner.id
    )

    # Apply filters
    today = date.today()
    if filter == "upcoming":
        query = query.filter(models.Event.event_date >= today)
    elif filter == "past":
        query = query.filter(models.Event.event_date < today)
    elif filter == "this_month":
        first_day = today.replace(day=1)
        last_day = (first_day + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        query = query.filter(
            models.Event.event_date >= first_day,
            models.Event.event_date <= last_day
        )

    if type:
        query = query.filter(models.Event.event_type == type)

    if status_filter:
        query = query.filter(models.Event.status == status_filter)

    events = query.order_by(models.Event.event_date.desc()).all()

    # Prepare events data
    events_data = []
    for event in events:
        # Task stats
        tasks = db.query(models.Task).filter(models.Task.event_id == event.id).all()
        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.status == "completed")

        # Vendor count
        vendor_count = db.query(models.EventVendor).filter(
            models.EventVendor.event_id == event.id
        ).count()

        # Guest count
        guest_count = db.query(models.Guest).filter(
            models.Guest.event_id == event.id
        ).count()

        # Days until
        days_until = None
        event_date_obj = parse_date(event.event_date)
        if event_date_obj:
            delta = event_date_obj - today
            days_until = delta.days

        events_data.append({
            "event": event,
            "task_progress": int((completed_tasks / total_tasks * 100) if total_tasks > 0 else 0),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "vendor_count": vendor_count,
            "guest_count": guest_count,
            "days_until": days_until
        })

    # Get unique event types for filter
    all_types = db.query(models.Event.event_type).distinct().all()
    event_types = [t[0] for t in all_types if t[0]]

    return templates.TemplateResponse(
        "planner/events.html",
        {
            "request": request,
            "planner": planner,
            "events_data": events_data,
            "event_types": event_types,
            "current_filter": filter,
            "current_type": type,
            "current_status_filter": status_filter
        }
    )


@router.get("/events/create", response_class=HTMLResponse)
def create_event_page(request: Request, db: Session = Depends(get_db)):
    """Show create event form (dedicated page)."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    return templates.TemplateResponse(
        "planner/create_event.html",
        {"request": request, "planner": planner}
    )


@router.post("/events/create")
def create_event(
    request: Request,
    name: str = Form(...),
    event_date: str = Form(...),
    event_type: str = Form(None),
    status: str = Form("planning"),
    venue_name: str = Form(None),
    description: str = Form(None),
    expected_guests: int = Form(None),
    budget: float = Form(None),
    redirect_to: str = Form("event"),  # "dashboard" or "event" (default)
    db: Session = Depends(get_db)
):
    """Create a new event via form."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    try:
        # Validate inputs
        if not name or not name.strip():
            raise HTTPException(status_code=400, detail="Nome do evento é obrigatório")

        if not event_date:
            raise HTTPException(status_code=400, detail="Data do evento é obrigatória")

        # Validate date format
        try:
            datetime.strptime(event_date, '%Y-%m-%d')
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de data inválido")

        # Create event associated with planner
        new_event = models.Event(
            name=name.strip(),
            event_date=event_date,
            event_type=event_type,
            status=status or "planning",
            venue_name=venue_name.strip() if venue_name else None,
            description=description.strip() if description else None,
            expected_guests=expected_guests,
            budget=str(budget) if budget else None,
            currency="EUR",  # Default currency (can be changed later)
            planner_id=planner.id  # Associate with current planner
        )
        db.add(new_event)
        db.commit()
        db.refresh(new_event)

        # Redirect based on source (dashboard or event page)
        if redirect_to == "dashboard":
            return RedirectResponse(url="/planner/dashboard", status_code=303)
        else:
            return RedirectResponse(url=f"/planner/events/{new_event.id}", status_code=303)

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error creating event: {e}")
        raise HTTPException(status_code=500, detail=f"Erro ao criar evento: {str(e)}")


@router.post("/events/{event_id}/edit")
def edit_event(
    event_id: int,
    request: Request,
    name: str = Form(...),
    event_date: str = Form(...),
    event_type: str = Form(None),
    status: str = Form(None),
    venue_name: str = Form(None),
    description: str = Form(None),
    expected_guests: int = Form(None),
    budget: float = Form(None),
    db: Session = Depends(get_db)
):
    """Edit an existing event."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    try:
        #  SECURITY: Get event and verify ownership
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        #  SECURITY: Verify this planner owns this event
        if event.planner_id != planner.id:
            raise HTTPException(status_code=403, detail="Access denied - you don't own this event")

        # Validate inputs
        if not name or not name.strip():
            raise HTTPException(status_code=400, detail="Nome do evento é obrigatório")

        if not event_date:
            raise HTTPException(status_code=400, detail="Data do evento é obrigatória")

        # Validate date format
        try:
            datetime.strptime(event_date, '%Y-%m-%d')
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de data inválido")

        # Validate status
        valid_statuses = ["planning", "ready", "in_progress", "completed", "cancelled"]
        if status and status not in valid_statuses:
            raise HTTPException(status_code=400, detail="Status inválido")

        # Update event
        event.name = name.strip()
        event.event_date = event_date
        event.event_type = event_type
        if status:
            event.status = status
        event.venue_name = venue_name.strip() if venue_name else None
        event.description = description.strip() if description else None
        event.expected_guests = expected_guests
        event.budget = budget

        db.commit()
        db.refresh(event)

        # Redirect back to event details
        return RedirectResponse(url=f"/planner/events/{event.id}", status_code=303)

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error editing event: {e}")
        raise HTTPException(status_code=500, detail=f"Erro ao editar evento: {str(e)}")


# ========================================
# Calendar Editing API Endpoints
# ========================================

@router.post("/api/events/quick-create")
async def quick_create_event(
    request: Request,
    db: Session = Depends(get_db)
):
    """Quick create event from calendar click."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)

    try:
        # Parse JSON body
        body = await request.json()
        event_name = body.get('event_name')
        event_date = body.get('event_date')
        event_time = body.get('event_time')
        event_duration = body.get('event_duration')
        event_type = body.get('event_type', 'other')  # Default to 'other'

        # Validate
        if not event_name or not event_name.strip():
            return JSONResponse({"success": False, "error": "Nome do evento é obrigatório"}, status_code=400)

        if not event_date:
            return JSONResponse({"success": False, "error": "Data do evento é obrigatória"}, status_code=400)

        # Validate date format
        try:
            datetime.strptime(event_date, '%Y-%m-%d')
        except ValueError:
            return JSONResponse({"success": False, "error": "Formato de data inválido"}, status_code=400)

        # Create event
        new_event = models.Event(
            name=event_name.strip(),
            event_date=event_date,
            event_time=event_time,
            event_duration=event_duration,
            event_type=event_type,
            status="planning",
            planner_id=planner.id
        )
        db.add(new_event)
        db.commit()
        db.refresh(new_event)

        return JSONResponse({
            "success": True,
            "event_id": new_event.id,
            "message": "Evento criado com sucesso"
        })

    except Exception as e:
        db.rollback()
        logger.error(f"Error quick-creating event: {e}")
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)


@router.put("/api/events/{event_id}/update")
async def update_event_name(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update event name and type from calendar."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)

    try:
        # Parse JSON body
        body = await request.json()
        event_name = body.get('event_name')
        event_type = body.get('event_type')

        if not event_name or not event_name.strip():
            return JSONResponse({"success": False, "error": "Nome do evento é obrigatório"}, status_code=400)

        # Get event and verify ownership
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            return JSONResponse({"success": False, "error": "Event not found"}, status_code=404)

        # Verify ownership
        if event.planner_id != planner.id:
            return JSONResponse({"success": False, "error": "Access denied"}, status_code=403)

        # Update event name and type
        event.name = event_name.strip()
        if event_type:
            event.event_type = event_type
        event.updated_at = datetime.utcnow()
        db.commit()

        return JSONResponse({
            "success": True,
            "message": "Evento atualizado com sucesso"
        })

    except Exception as e:
        db.rollback()
        logger.error(f"Error updating event: {e}")
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)


@router.put("/api/events/{event_id}/reschedule")
async def reschedule_event(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Reschedule event from calendar drag & drop."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)

    try:
        # Parse JSON body
        body = await request.json()
        event_date = body.get('event_date')
        event_time = body.get('event_time')
        event_duration = body.get('event_duration')

        if not event_date:
            return JSONResponse({"success": False, "error": "Data do evento é obrigatória"}, status_code=400)

        # Validate date format
        try:
            datetime.strptime(event_date, '%Y-%m-%d')
        except ValueError:
            return JSONResponse({"success": False, "error": "Formato de data inválido"}, status_code=400)

        # Get event and verify ownership
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            return JSONResponse({"success": False, "error": "Event not found"}, status_code=404)

        # Verify ownership
        if event.planner_id != planner.id:
            return JSONResponse({"success": False, "error": "Access denied"}, status_code=403)

        # Update event date/time
        event.event_date = event_date
        event.event_time = event_time
        event.event_duration = event_duration
        event.updated_at = datetime.utcnow()
        db.commit()

        return JSONResponse({
            "success": True,
            "message": "Evento reagendado com sucesso"
        })

    except Exception as e:
        db.rollback()
        logger.error(f"Error rescheduling event: {e}")
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)


@router.delete("/api/events/{event_id}/delete")
async def delete_event(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete event from calendar."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)

    try:
        # Get event and verify ownership
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            return JSONResponse({"success": False, "error": "Event not found"}, status_code=404)

        # Verify ownership
        if event.planner_id != planner.id:
            return JSONResponse({"success": False, "error": "Access denied"}, status_code=403)

        # Delete event
        db.delete(event)
        db.commit()

        return JSONResponse({
            "success": True,
            "message": "Evento apagado com sucesso"
        })

    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting event: {e}")
        return JSONResponse({"success": False, "error": str(e)}, status_code=500)


@router.post("/events/{event_id}/notes/save")
def save_event_notes(
    event_id: int,
    request: Request,
    notes: str = Form(...),
    db: Session = Depends(get_db)
):
    """Save general notes for an event."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    try:
        # Get event and verify ownership
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        # Verify ownership
        if event.planner_id != planner.id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Update notes
        event.notes = notes.strip() if notes else None
        event.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(event)

        # Return success with formatted timestamp
        from datetime import datetime as dt
        updated_str = event.updated_at.strftime('%d/%m/%Y %H:%M') if event.updated_at else None

        return JSONResponse({
            "success": True,
            "updated_at": updated_str
        })

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error saving notes: {e}")
        raise HTTPException(status_code=500, detail=f"Erro ao guardar notas: {str(e)}")


@router.post("/events/{event_id}/tasks/create")
def create_task(
    event_id: int,
    request: Request,
    title: str = Form(...),
    category: str = Form("other"),
    priority: str = Form("medium"),
    status: str = Form("pending"),
    due_date: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Create a new task for an event."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    try:
        # Get event and verify ownership
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        # Verify ownership
        if event.planner_id != planner.id:
            raise HTTPException(status_code=403, detail="Access denied")

        # Validate inputs
        if not title or not title.strip():
            raise HTTPException(status_code=400, detail="Task title é obrigatório")

        # Create new task
        new_task = models.Task(
            event_id=event_id,
            title=title.strip(),
            category=category,
            priority=priority,
            status=status,
            due_date=due_date if due_date else None,
            description=description.strip() if description else None
        )

        db.add(new_task)
        db.commit()
        db.refresh(new_task)

        return JSONResponse({
            "success": True,
            "task_id": new_task.id,
            "message": "Task criada com sucesso!"
        })

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error creating task: {e}")
        raise HTTPException(status_code=500, detail=f"Erro ao criar task: {str(e)}")


@router.post("/tasks/{task_id}/edit")
def edit_task(
    task_id: int,
    request: Request,
    title: str = Form(...),
    status: str = Form(...),
    due_date: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Edit a task."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    try:
        # Get task
        task = db.query(models.Task).filter(models.Task.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        # Update task
        task.title = title.strip()
        task.status = status

        # Update due_date if provided
        if due_date:
            task.due_date = due_date

        # Update description if provided
        if description:
            task.description = description.strip()

        db.commit()
        db.refresh(task)

        # Redirect back to event details
        return RedirectResponse(url=f"/planner/events/{task.event_id}", status_code=303)

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error editing task: {e}")
        raise HTTPException(status_code=500, detail=f"Erro ao editar task: {str(e)}")


@router.post("/events/{event_id}/guests/add")
def add_guest(
    event_id: int,
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(None),
    email: str = Form(None),
    phone: str = Form(None),
    category: str = Form("guest"),
    plus_ones_allowed: int = Form(0),
    dietary_restrictions: str = Form(None),
    notes: str = Form(None),
    db: Session = Depends(get_db)
):
    """Add a guest to an event."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    try:
        # Validate event exists
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        # Create guest
        import uuid
        new_guest = models.Guest(
            event_id=event_id,
            first_name=first_name.strip(),
            last_name=last_name.strip() if last_name else None,
            email=email.strip() if email else None,
            phone=phone.strip() if phone else None,
            category=category,
            plus_ones_allowed=plus_ones_allowed,
            dietary_restrictions=dietary_restrictions.strip() if dietary_restrictions else None,
            notes=notes.strip() if notes else None,
            rsvp_status='pending',
            rsvp_token=str(uuid.uuid4())
        )

        db.add(new_guest)
        db.commit()

        # Redirect back to event details
        return RedirectResponse(url=f"/planner/events/{event_id}", status_code=303)

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error adding guest: {e}")
        raise HTTPException(status_code=500, detail=f"Erro ao adicionar convidado: {str(e)}")


@router.get("/events/{event_id}", response_class=HTMLResponse)
def event_details(
    request: Request,
    event_id: int,
    db: Session = Depends(get_db)
):
    """Show event details."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    #  SECURITY: Get event and verify ownership
    event = verify_event_ownership(event_id, planner, db)

    # Get tasks grouped by category
    tasks = db.query(models.Task).filter(models.Task.event_id == event_id).all()
    tasks_by_category = {}
    for task in tasks:
        category = task.category or "other"
        if category not in tasks_by_category:
            tasks_by_category[category] = []
        tasks_by_category[category].append(task)

    # Task stats
    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if t.status == "completed")
    pending_tasks = sum(1 for t in tasks if t.status == "pending")
    in_progress_tasks = sum(1 for t in tasks if t.status == "in_progress")

    # Get vendors
    vendors = db.query(models.EventVendor, models.Vendor).join(
        models.Vendor, models.EventVendor.vendor_id == models.Vendor.id
    ).filter(models.EventVendor.event_id == event_id).all()

    # Get guests
    guests = db.query(models.Guest).filter(models.Guest.event_id == event_id).all()
    confirmed_guests = sum(1 for g in guests if g.rsvp_status == "confirmed")
    declined_guests = sum(1 for g in guests if g.rsvp_status == "declined")
    pending_guests = sum(1 for g in guests if g.rsvp_status == "pending")

    # Calculate budget
    total_budget = 0
    spent_budget = 0
    for booking, vendor in vendors:
        if booking.quoted_price:
            total_budget += booking.quoted_price / 100  # Convert from cents
            if booking.status in ["confirmed", "completed"]:
                spent_budget += booking.quoted_price / 100

    # Days until event
    days_until = None
    event_date_obj = parse_date(event.event_date)
    if event_date_obj:
        delta = event_date_obj - date.today()
        days_until = delta.days

    # Check if this event came from a lead (for revert button)
    lead = db.query(models.Lead).filter(
        models.Lead.converted_to_project_id == event_id,
        models.Lead.planner_id == planner.id
    ).first()

    return templates.TemplateResponse(
        "planner/event_details.html",
        {
            "request": request,
            "planner": planner,
            "event": event,
            "lead": lead,  # Pass lead for revert button
            "tasks_by_category": tasks_by_category,
            "task_stats": {
                "total": total_tasks,
                "completed": completed_tasks,
                "pending": pending_tasks,
                "in_progress": in_progress_tasks,
                "progress": int((completed_tasks / total_tasks * 100) if total_tasks > 0 else 0)
            },
            "vendors": vendors,
            "guests": guests,
            "guest_stats": {
                "total": len(guests),
                "confirmed": confirmed_guests,
                "declined": declined_guests,
                "pending": pending_guests
            },
            "budget": {
                "total": total_budget,
                "spent": spent_budget,
                "remaining": total_budget - spent_budget
            },
            "days_until": days_until
        }
    )


# ============================================================================
# LEADS API ENDPOINTS
# ============================================================================

@router.post("/api/leads/{lead_id}/revert")
async def revert_lead_to_unconverted(
    lead_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Revert a converted lead back to unconverted status.

    This allows the user to reconvert the lead with the extensive project creation form.
    The event/project is NOT deleted, only the link between lead and project is removed.
    """
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"success": False, "error": "Not authenticated"}, status_code=401)

    try:
        # Get request body
        body = await request.json()
        event_id = body.get("event_id")

        if not event_id:
            return JSONResponse({"success": False, "error": "event_id is required"}, status_code=400)

        # Verify lead ownership and conversion
        lead = db.query(models.Lead).filter(
            models.Lead.id == lead_id,
            models.Lead.planner_id == planner.id,
            models.Lead.converted_to_project_id == event_id
        ).first()

        if not lead:
            return JSONResponse({
                "success": False,
                "error": "Lead not found or doesn't match event"
            }, status_code=404)

        # Revert conversion
        lead.converted_to_project_id = None
        lead.converted_at = None
        lead.status = "qualified"  # Reset to qualified status

        db.commit()

        logger.info(f"Lead {lead_id} reverted from project {event_id} by planner {planner.id}")

        return JSONResponse({
            "success": True,
            "message": "Lead revertida com sucesso. Podes agora reconverter com o formulário extenso."
        })

    except Exception as e:
        db.rollback()
        logger.error(f"Error reverting lead {lead_id}: {e}")
        return JSONResponse({
            "success": False,
            "error": f"Erro ao reverter lead: {str(e)}"
        }, status_code=500)


# ============================================================================
# CALENDAR VIEW
# ============================================================================

@router.get("/calendar", response_class=HTMLResponse)
def calendar_view(request: Request, db: Session = Depends(get_db)):
    """Show calendar with all events."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    #  SECURITY: Get ONLY this planner's events with dates
    events = db.query(models.Event).filter(
        models.Event.planner_id == planner.id,
        models.Event.event_date != None
    ).order_by(models.Event.event_date).all()

    # Prepare calendar data
    calendar_events = []
    for event in events:
        event_date_obj = parse_date(event.event_date)
        if event_date_obj:
            calendar_events.append({
                "id": event.id,
                "title": event.name,
                "start": event_date_obj.isoformat(),
                "type": event.event_type,
                "venue": event.venue_name
            })

    return templates.TemplateResponse(
        "planner/calendar.html",
        {
            "request": request,
            "planner": planner,
            "calendar_events": json.dumps(calendar_events)
        }
    )


# ============================================================================
# VENDORS BROWSE
# ============================================================================

@router.get("/vendors", response_class=HTMLResponse)
def vendors_browse(
    request: Request,
    db: Session = Depends(get_db),
    vendor_type: Optional[str] = None
):
    """Show vendor marketplace for planners."""
    planner = get_current_planner(request, db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Get all vendors
    query = db.query(models.Vendor).filter(models.Vendor.available_for_booking == True)

    if vendor_type:
        query = query.filter(models.Vendor.vendor_type == vendor_type)

    vendors = query.order_by(models.Vendor.rating.desc()).all()

    # Get unique vendor types
    all_types = db.query(models.Vendor.vendor_type).distinct().all()
    vendor_types = [t[0] for t in all_types if t[0]]

    return templates.TemplateResponse(
        "planner/vendors.html",
        {
            "request": request,
            "planner": planner,
            "vendors": vendors,
            "vendor_types": vendor_types,
            "current_type": vendor_type
        }
    )


# ============================================================================
# AI INBOX (DEPRECATED - COMMENTED OUT)
# ============================================================================
# This endpoint was passing wrong variables to the template.
# The correct endpoint is at line 1000 (inbox_list function).
#
# @router.get("/inbox", response_class=HTMLResponse)
# def ai_inbox(request: Request, db: Session = Depends(get_db)):
#     """Show AI-powered inbox with client requests."""
#     planner = get_current_planner(request)
#     if not planner:
#         return RedirectResponse(url="/planner/login", status_code=303)
#
#     # Get all client requests
#     requests = db.query(models.ClientRequest).order_by(
#         models.ClientRequest.created_at.desc()
#     ).all()
#
#     # Group by status
#     pending_requests = [r for r in requests if r.status == "pending"]
#     in_progress_requests = [r for r in requests if r.status == "in_progress"]
#     resolved_requests = [r for r in requests if r.status == "resolved"]
#
#     # Get events for each request
#     requests_with_events = []
#     for req in requests:
#         event = db.query(models.Event).filter(models.Event.id == req.event_id).first()
#         requests_with_events.append({
#             "request": req,
#             "event": event
#         })
#
#     stats = {
#         "total": len(requests),
#         "pending": len(pending_requests),
#         "in_progress": len(in_progress_requests),
#         "resolved": len(resolved_requests)
#     }
#
#     return templates.TemplateResponse(
#         "planner/inbox.html",
#         {
#             "request": request,
#             "planner": planner,
#             "requests_with_events": requests_with_events,
#             "stats": stats
#         }
#     )


# ============================================================================
# AI CHAT ASSISTANT
# ============================================================================

class ChatMessage(BaseModel):
    message: str
    conversation_id: Optional[int] = None


@router.post("/chat")
def chat_assistant(
    chat_message: ChatMessage,
    request: Request,
    db: Session = Depends(get_db)
):
    """AI Chat Assistant for the planner - Full AI Agent with tools + saves to DB."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse(
            {"response": "Por favor faz login primeiro."},
            status_code=401
        )

    message = chat_message.message.strip()

    # Get or create conversation
    conversation_id = chat_message.conversation_id if hasattr(chat_message, 'conversation_id') else None

    if conversation_id:
        conversation = db.query(models.Conversation).filter(
            models.Conversation.id == conversation_id,
            models.Conversation.planner_id == planner.id
        ).first()
    else:
        # Create new conversation
        title = message[:50] + "..." if len(message) > 50 else message
        conversation = models.Conversation(
            planner_id=planner.id,
            title=title,
            message_count=0
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    # Save user message
    user_msg = models.Message(
        conversation_id=conversation.id,
        role="user",
        content=message
    )
    db.add(user_msg)
    conversation.message_count += 1
    conversation.last_message_at = datetime.utcnow()
    db.commit()

    # Check if agent is available
    if not AGENT_AVAILABLE:
        assistant_response = "<p> AI Agent não disponível. Instala as dependências:</p><pre>pip install smolagents litellm</pre>"
        assistant_msg = models.Message(
            conversation_id=conversation.id,
            role="assistant",
            content=assistant_response
        )
        db.add(assistant_msg)
        conversation.message_count += 1
        db.commit()
        return JSONResponse({"response": assistant_response, "conversation_id": conversation.id})

    # Empty message - show help
    if not message:
        response = """<p><strong> Olá! Sou o assistente EventFlow com IA.</strong></p>
<p><strong>Posso fazer:</strong></p>
<ul>
    <li> <strong>Criar eventos</strong> - "criar casamento em junho na quinta"</li>
    <li> <strong>Criar tarefas</strong> - "adicionar tarefa: reservar fotógrafo para evento 5"</li>
    <li> <strong>Procurar vendors</strong> - "procurar fotógrafos em Lisboa"</li>
    <li> <strong>Adicionar convidados</strong> - "adicionar Maria Silva ao evento 4"</li>
    <li> <strong>Ver estatísticas</strong> - "mostrar estatísticas do evento 5"</li>
</ul>
<p><em>Fala naturalmente comigo!</em></p>"""
        assistant_msg = models.Message(
            conversation_id=conversation.id,
            role="assistant",
            content=response
        )
        db.add(assistant_msg)
        conversation.message_count += 1
        db.commit()
        return JSONResponse({"response": response, "conversation_id": conversation.id})

    # Use AI Agent to process the message
    try:
        agent = create_eventflow_agent()

        # Build context from conversation history (last 10 messages)
        previous_messages = db.query(models.Message).filter(
            models.Message.conversation_id == conversation.id
        ).order_by(models.Message.created_at.desc()).limit(10).all()

        # Reverse to chronological order
        previous_messages = list(reversed(previous_messages))

        # Build context string with history
        if len(previous_messages) > 1:  # More than just the current message
            context_parts = ["**Histórico da conversa:**\n"]
            for msg in previous_messages[:-1]:  # Exclude the message we just added
                role_name = "Tu" if msg.role == "user" else "Assistente"
                # Strip HTML tags for cleaner context
                clean_content = msg.content.replace('<p>', '').replace('</p>', '').replace('<br>', '\n')
                context_parts.append(f"{role_name}: {clean_content}")

            context_parts.append(f"\n**Nova mensagem:**\n{message}")
            full_task = "\n".join(context_parts)
        else:
            full_task = message

        # Run agent with retry logic
        max_retries = 2
        for attempt in range(max_retries + 1):
            try:
                result = agent.run(full_task, reset=False)  # Don't reset to maintain context

                # Format response
                if isinstance(result, dict):
                    response_text = result.get("output", str(result))
                else:
                    response_text = str(result)

                # Convert to HTML if needed
                if not response_text.startswith("<"):
                    response_text = f"<p>{response_text}</p>"

                # Save assistant response
                assistant_msg = models.Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=response_text
                )
                db.add(assistant_msg)
                conversation.message_count += 1
                conversation.updated_at = datetime.utcnow()
                db.commit()

                return JSONResponse({"response": response_text, "conversation_id": conversation.id})

            except Exception as e:
                error_msg = str(e)
                if "rate limit" in error_msg.lower() and attempt < max_retries:
                    import time
                    time.sleep(2 ** attempt)  # Exponential backoff
                    continue
                else:
                    # Last attempt failed
                    response = f"""<p> Erro ao processar: {error_msg[:200]}</p>
<p><strong>Tenta:</strong></p>
<ul>
    <li>Simplificar o pedido</li>
    <li>Ser mais específico</li>
    <li>Tentar novamente</li>
</ul>"""
                    assistant_msg = models.Message(
                        conversation_id=conversation.id,
                        role="assistant",
                        content=response
                    )
                    db.add(assistant_msg)
                    conversation.message_count += 1
                    db.commit()
                    return JSONResponse({"response": response, "conversation_id": conversation.id})

    except Exception as e:
        response = f"<p> Erro: {str(e)[:200]}</p>"
        assistant_msg = models.Message(
            conversation_id=conversation.id,
            role="assistant",
            content=response
        )
        db.add(assistant_msg)
        conversation.message_count += 1
        db.commit()
        return JSONResponse({"response": response, "conversation_id": conversation.id})


# ============================================================================
# INBOX - Conversation Management
# ============================================================================

@router.get("/inbox", response_class=HTMLResponse)
def inbox_list(request: Request, db: Session = Depends(get_db)):
    """List all conversations for the planner."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login")

    # Get all conversations for this planner, ordered by most recent
    conversations = db.query(models.Conversation).filter(
        models.Conversation.planner_id == planner.id,
        models.Conversation.is_archived == False
    ).order_by(models.Conversation.last_message_at.desc()).all()

    # Get statistics
    total_conversations = len(conversations)
    total_messages = sum(c.message_count for c in conversations)

    return templates.TemplateResponse(
        "planner/inbox.html",
        {
            "request": request,
            "planner": planner,
            "conversations": conversations,
            "total_conversations": total_conversations,
            "total_messages": total_messages
        }
    )


@router.post("/inbox/new")
async def create_new_conversation(
    request: Request,
    title: str = Form(...),
    initial_message: str = Form(None),
    db: Session = Depends(get_db)
):
    """
    Create a new conversation with Caroline AI.

    Args:
        title: Conversation title
        initial_message: Optional first message to send
    """
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Create new conversation
    conversation = models.Conversation(
        planner_id=planner.id,
        title=title,
        message_count=0
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # If initial message provided, add it
    if initial_message and initial_message.strip():
        # Add user message
        user_message = models.Message(
            conversation_id=conversation.id,
            role="user",
            content=initial_message
        )
        db.add(user_message)
        conversation.message_count = 1
        conversation.last_message_at = datetime.utcnow()

        db.commit()

        # Get AI response
        if AGENT_AVAILABLE:
            try:
                agent = create_eventflow_agent()
                result = agent.run(initial_message)
                ai_response_content = str(result) if result else "Hello! I'm Caroline. How can I help you with your events today?"
            except Exception as e:
                logger.error(f"AI agent error: {e}")
                ai_response_content = "Hello! I'm Caroline, your event planning AI assistant. How can I help you today?"
        else:
            ai_response_content = "Hello! I'm Caroline. AI features are currently unavailable, but I've recorded your message."

        # Add AI response
        ai_message = models.Message(
            conversation_id=conversation.id,
            role="assistant",
            content=ai_response_content
        )
        db.add(ai_message)
        conversation.message_count = 2
        conversation.last_message_at = datetime.utcnow()

        db.commit()

    # Redirect to the new conversation
    return RedirectResponse(url=f"/planner/inbox/{conversation.id}", status_code=303)


@router.get("/inbox/{conversation_id}", response_class=HTMLResponse)
def conversation_detail(conversation_id: int, request: Request, db: Session = Depends(get_db)):
    """View a specific conversation with all messages."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login")

    # Get conversation
    conversation = db.query(models.Conversation).filter(
        models.Conversation.id == conversation_id,
        models.Conversation.planner_id == planner.id
    ).first()

    if not conversation:
        return HTMLResponse("<h1>404 - Conversation not found</h1>", status_code=404)

    # Get all messages (already ordered by created_at via relationship)
    messages = conversation.messages

    return templates.TemplateResponse(
        "planner/conversation.html",
        {
            "request": request,
            "planner": planner,
            "conversation": conversation,
            "messages": messages
        }
    )


@router.post("/inbox/{conversation_id}/messages")
async def send_message_to_conversation(
    conversation_id: int,
    request: Request,
    message: str = Form(...),
    db: Session = Depends(get_db)
):
    """
    Send a message to a conversation and get AI response.

    Flow:
    1. Planner sends message (role='user')
    2. Message saved to conversation
    3. Caroline AI processes and responds
    4. AI response saved (role='assistant')
    5. Redirect back to conversation
    """
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Get conversation
    conversation = db.query(models.Conversation).filter(
        models.Conversation.id == conversation_id,
        models.Conversation.planner_id == planner.id
    ).first()

    if not conversation:
        return JSONResponse({"error": "Conversation not found"}, status_code=404)

    # 1. Save user message
    user_message = models.Message(
        conversation_id=conversation_id,
        role="user",
        content=message
    )
    db.add(user_message)

    # Update conversation timestamp
    conversation.last_message_at = datetime.utcnow()
    conversation.message_count = conversation.message_count + 1

    db.commit()
    db.refresh(user_message)

    # 2. Get AI response using Caroline agent
    ai_response_content = "Processing your message..."

    if AGENT_AVAILABLE:
        try:
            agent = create_eventflow_agent()

            # Build conversation context (last 10 messages for context)
            context_messages = db.query(models.Message).filter(
                models.Message.conversation_id == conversation_id
            ).order_by(models.Message.created_at.desc()).limit(10).all()

            # Reverse to get chronological order
            context_messages = list(reversed(context_messages))

            # Format conversation history for agent
            conversation_history = "\n".join([
                f"{'User' if msg.role == 'user' else 'Caroline'}: {msg.content}"
                for msg in context_messages[:-1]  # Exclude the message we just added
            ])

            # Create prompt with context
            agent_prompt = f"""Conversation History:
{conversation_history}

User's new message: {message}

Please respond as Caroline, the helpful event planning AI assistant. Consider the conversation context and provide a helpful, actionable response."""

            # Run agent
            result = agent.run(agent_prompt)
            ai_response_content = str(result) if result else "I understand your message. How can I help you further?"

        except Exception as e:
            logger.error(f"AI agent error: {e}")
            ai_response_content = f"I received your message: '{message}'. I'm having trouble processing it right now. Could you rephrase or try asking something specific about your events?"
    else:
        ai_response_content = "AI assistant is not available. Your message has been recorded."

    # 3. Save AI response
    ai_message = models.Message(
        conversation_id=conversation_id,
        role="assistant",
        content=ai_response_content
    )
    db.add(ai_message)

    # Update conversation
    conversation.last_message_at = datetime.utcnow()
    conversation.message_count = conversation.message_count + 1

    db.commit()

    # 4. Redirect back to conversation
    return RedirectResponse(url=f"/planner/inbox/{conversation_id}", status_code=303)


@router.post("/inbox/{conversation_id}/archive")
def archive_conversation(conversation_id: int, request: Request, db: Session = Depends(get_db)):
    """Archive a conversation."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    conversation = db.query(models.Conversation).filter(
        models.Conversation.id == conversation_id,
        models.Conversation.planner_id == planner.id
    ).first()

    if not conversation:
        return JSONResponse({"error": "Conversation not found"}, status_code=404)

    conversation.is_archived = True
    db.commit()

    return RedirectResponse(url="/planner/inbox", status_code=303)


# ============================================================================
# MEETING NOTES - HTML PAGES
# ============================================================================

@router.get("/api/meetings")
async def get_meetings_api(
    request: Request,
    event_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get meetings (JSON) - optionally filtered by event_id."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Build query
    query = db.query(models.Meeting).filter(
        models.Meeting.planner_id == planner.id
    )

    # Filter by event if provided
    if event_id:
        query = query.filter(models.Meeting.event_id == event_id)

    meetings = query.order_by(models.Meeting.created_at.desc()).all()

    # Format response
    return JSONResponse({
        "success": True,
        "count": len(meetings),
        "meetings": [
            {
                "id": m.id,
                "event_id": m.event_id,
                "title": m.title,
                "meeting_type": m.meeting_type,
                "meeting_date": m.meeting_date,
                "processed": m.processed,
                "ai_summary": m.ai_summary,
                "task_proposals_count": m.task_proposals_count,
                "approved_proposals_count": m.approved_proposals_count,
                "created_at": m.created_at.isoformat() if m.created_at else None
            }
            for m in meetings
        ]
    })


@router.get("/meetings", response_class=HTMLResponse)
async def meetings_list_page(request: Request, db: Session = Depends(get_db)):
    """Meeting notes list page with upload interface."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Get all meetings for this planner
    meetings = db.query(models.Meeting).filter(
        models.Meeting.planner_id == planner.id
    ).order_by(models.Meeting.created_at.desc()).all()

    # Get events for dropdown in upload form
    events = db.query(models.Event).filter(
        models.Event.planner_id == planner.id
    ).order_by(models.Event.event_date.desc()).all()

    return templates.TemplateResponse("planner/meetings.html", {
        "request": request,
        "planner": planner,
        "meetings": meetings,
        "events": events
    })


@router.get("/meetings/{meeting_id}/detail", response_class=HTMLResponse)
async def meeting_detail_page(meeting_id: int, request: Request, db: Session = Depends(get_db)):
    """Meeting detail page showing AI insights and task proposals."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    meeting = db.query(models.Meeting).filter(
        models.Meeting.id == meeting_id,
        models.Meeting.planner_id == planner.id
    ).first()

    if not meeting:
        return templates.TemplateResponse("error.html", {
            "request": request,
            "error": "Meeting not found"
        }, status_code=404)

    # Get event details
    event = db.query(models.Event).filter(models.Event.id == meeting.event_id).first()

    # Get task proposals
    proposals = db.query(models.TaskProposal).filter(
        models.TaskProposal.meeting_id == meeting_id
    ).order_by(
        models.TaskProposal.status.desc(),  # pending first
        models.TaskProposal.confidence_score.desc()
    ).all()

    # Parse JSON fields
    import json
    extracted_insights = {
        "action_items": json.loads(meeting.extracted_action_items or "[]"),
        "decisions": json.loads(meeting.extracted_decisions or "[]"),
        "concerns": json.loads(meeting.extracted_concerns or "[]")
    }

    return templates.TemplateResponse("planner/meeting_detail.html", {
        "request": request,
        "planner": planner,
        "meeting": meeting,
        "event": event,
        "proposals": proposals,
        "extracted_insights": extracted_insights
    })


# ============================================================================
# TELEGRAM GROUP COLLABORATION
# ============================================================================

@router.post("/events/{event_id}/vendors/{vendor_id}/create-telegram-group")
async def create_vendor_telegram_group(
    event_id: int,
    vendor_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Create a Telegram group for Planner-Vendor collaboration.

    Automatically invites planner, vendor, and Caroline bot.
    """
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Check if group already exists
    from utils.telegram_groups import get_group_by_event_and_vendor, create_collaboration_group, send_invite_to_group
    import os

    existing_group = get_group_by_event_and_vendor(event_id, vendor_id)
    if existing_group:
        return JSONResponse({
            "success": True,
            "message": "Group already exists",
            "group_name": existing_group.group_name,
            "invite_link": existing_group.invite_link
        })

    # Get bot token
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not bot_token:
        return JSONResponse({
            "error": "Telegram bot not configured"
        }, status_code=500)

    # Create the group
    try:
        telegram_group = await create_collaboration_group(
            event_id=event_id,
            vendor_id=vendor_id,
            planner_id=planner.id,
            bot_token=bot_token
        )

        if not telegram_group:
            return JSONResponse({
                "error": "Failed to create Telegram group"
            }, status_code=500)

        # Send invites to planner and vendor (if they have telegram_chat_id)
        if planner.telegram_chat_id:
            await send_invite_to_group(
                chat_id=planner.telegram_chat_id,
                group_name=telegram_group.group_name,
                invite_link=telegram_group.invite_link,
                bot_token=bot_token
            )

        # Get vendor and send invite
        vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
        if vendor and hasattr(vendor, 'telegram_user_id') and vendor.telegram_user_id:
            await send_invite_to_group(
                chat_id=vendor.telegram_user_id,
                group_name=telegram_group.group_name,
                invite_link=telegram_group.invite_link,
                bot_token=bot_token
            )

        return JSONResponse({
            "success": True,
            "message": "Telegram group created successfully",
            "group_name": telegram_group.group_name,
            "invite_link": telegram_group.invite_link,
            "group_id": telegram_group.id
        })

    except Exception as e:
        logger.error(f"Error creating Telegram group: {e}")
        return JSONResponse({
            "error": str(e)
        }, status_code=500)


@router.get("/events/{event_id}/telegram-groups")
def get_event_telegram_groups(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all Telegram groups for an event."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    groups = db.query(models.TelegramGroup).filter(
        models.TelegramGroup.event_id == event_id,
        models.TelegramGroup.is_active == True
    ).all()

    return JSONResponse({
        "groups": [
            {
                "id": g.id,
                "group_name": g.group_name,
                "invite_link": g.invite_link,
                "message_count": g.message_count,
                "created_at": g.created_at.isoformat()
            }
            for g in groups
        ]
    })


# ============================================================================
# PUBLIC RSVP PAGES
# ============================================================================

@router.get("/rsvp/{rsvp_token}", response_class=HTMLResponse)
def rsvp_page(rsvp_token: str, db: Session = Depends(get_db)):
    """Public RSVP page for guests."""
    # Get guest by RSVP token
    guest = db.query(models.Guest).filter(models.Guest.rsvp_token == rsvp_token).first()

    if not guest:
        return HTMLResponse("<h1>404 - RSVP não encontrado</h1>", status_code=404)

    # Get event
    event = db.query(models.Event).filter(models.Event.id == guest.event_id).first()

    return templates.TemplateResponse(
        "rsvp.html",
        {
            "request": {},  # Empty request for public pages
            "guest": guest,
            "event": event,
            "rsvp_token": rsvp_token,
            "submitted": False
        }
    )


@router.get("/notifications")
def get_notifications(
    request: Request,
    db: Session = Depends(get_db)
):
    """Get notifications for the planner."""
    planner = get_current_planner(request, db)
    if not planner:
        return JSONResponse({"notifications": []}, status_code=401)

    notifications = []
    today = date.today()

    try:
        #  SECURITY: Get this planner's events
        planner_events = db.query(models.Event).filter(
            models.Event.planner_id == planner.id
        ).all()
        planner_event_ids = [e.id for e in planner_events]

        # 1.  SECURITY: Upcoming events (7 days or less) - ONLY this planner's
        for event in planner_events:
            event_date = parse_date(event.event_date)
            if event_date:
                days_until = (event_date - today).days
                if 0 <= days_until <= 7:
                    notifications.append({
                        "id": f"event_{event.id}",
                        "type": "event",
                        "icon": "bi-calendar-event",
                        "title": event.name,
                        "message": f"Em {days_until} dia{'s' if days_until != 1 else ''}",
                        "time": event_date.isoformat(),
                        "link": f"/planner/events/{event.id}",
                        "priority": "high" if days_until <= 3 else "medium"
                    })

        # 2.  SECURITY: Urgent tasks (due within 3 days) - ONLY this planner's
        urgent_tasks = db.query(models.Task).filter(
            models.Task.event_id.in_(planner_event_ids) if planner_event_ids else False,
            or_(
                models.Task.status == 'pending',
                models.Task.status == 'in_progress'
            )
        ).all() if planner_event_ids else []

        for task in urgent_tasks:
            if task.due_date:
                due_date = parse_date(task.due_date)
                if due_date:
                    days_until = (due_date - today).days
                    if -1 <= days_until <= 3:  # Include 1 day overdue
                        notifications.append({
                            "id": f"task_{task.id}",
                            "type": "task",
                            "icon": "bi-exclamation-triangle" if days_until < 0 else "bi-check-circle",
                            "title": task.title[:50],
                            "message": f"Vence {'hoje' if days_until == 0 else 'em ' + str(days_until) + ' dias' if days_until > 0 else 'atrasado'}",
                            "time": due_date.isoformat(),
                            "link": f"/planner/events/{task.event_id}" if task.event_id else "/planner/dashboard",
                            "priority": "critical" if days_until <= 0 else "high"
                        })

        # 3.  SECURITY: Recent RSVP confirmations (last 7 days) - ONLY this planner's
        week_ago = today - timedelta(days=7)
        recent_rsvps = db.query(models.Guest).filter(
            models.Guest.event_id.in_(planner_event_ids) if planner_event_ids else False,
            models.Guest.rsvp_status.in_(['confirmed', 'declined'])
        ).all() if planner_event_ids else []

        for guest in recent_rsvps[:5]:  # Limit to 5 most recent
            event = next((e for e in planner_events if e.id == guest.event_id), None)
            if event:
                guest_name = f"{guest.first_name} {guest.last_name}" if guest.last_name else guest.first_name
                notifications.append({
                    "id": f"rsvp_{guest.id}",
                    "type": "rsvp",
                    "icon": "bi-person-check" if guest.rsvp_status == 'confirmed' else "bi-person-x",
                    "title": f"{guest_name} - {event.name}",
                    "message": f"{'Confirmou' if guest.rsvp_status == 'confirmed' else 'Recusou'} presença",
                    "time": guest.updated_at.isoformat() if hasattr(guest, 'updated_at') and guest.updated_at else today.isoformat(),
                    "link": f"/planner/events/{event.id}",
                    "priority": "low"
                })

        # Sort by priority and time
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        notifications.sort(key=lambda x: (priority_order.get(x['priority'], 4), x['time']), reverse=True)

        # Limit to 10 most important
        notifications = notifications[:10]

        return JSONResponse({
            "notifications": notifications,
            "count": len(notifications)
        })

    except Exception as e:
        print(f"Error getting notifications: {e}")
        return JSONResponse({
            "notifications": [],
            "count": 0,
            "error": str(e)
        })


@router.post("/rsvp/{rsvp_token}")
def rsvp_submit(
    rsvp_token: str,
    status: str = Form(...),
    message: str = Form(None),
    db: Session = Depends(get_db)
):
    """Process RSVP submission."""
    try:
        # Get guest
        guest = db.query(models.Guest).filter(models.Guest.rsvp_token == rsvp_token).first()

        if not guest:
            return HTMLResponse(
                """
                <!DOCTYPE html>
                <html><head><meta charset="UTF-8"><title>RSVP Não Encontrado</title>
                <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
                </head><body class="bg-light">
                <div class="container mt-5">
                    <div class="card text-center">
                        <div class="card-body p-5">
                            <i class="bi bi-exclamation-triangle text-warning" style="font-size: 4rem;"></i>
                            <h1 class="mt-3">RSVP Não Encontrado</h1>
                            <p class="text-muted">O link que usaste não é válido ou expirou.</p>
                            <p class="text-muted">Por favor contacta o organizador do evento.</p>
                        </div>
                    </div>
                </div>
                </body></html>
                """,
                status_code=404
            )

        # Validate status
        if status not in ['confirmed', 'declined', 'pending']:
            raise HTTPException(status_code=400, detail="Status inválido")

        # Update guest status
        guest.rsvp_status = status
        if message:
            guest.message = message.strip()

        db.commit()
        db.refresh(guest)

        # Get event for display
        event = db.query(models.Event).filter(models.Event.id == guest.event_id).first()

        return templates.TemplateResponse(
            "rsvp.html",
            {
                "request": {},
                "guest": guest,
                "event": event,
                "rsvp_token": rsvp_token,
                "submitted": True
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Error processing RSVP: {e}")
        return HTMLResponse(
            f"""
            <!DOCTYPE html>
            <html><head><meta charset="UTF-8"><title>Erro</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
            </head><body class="bg-light">
            <div class="container mt-5">
                <div class="card text-center">
                    <div class="card-body p-5">
                        <i class="bi bi-x-circle text-danger" style="font-size: 4rem;"></i>
                        <h1 class="mt-3">Erro ao Processar RSVP</h1>
                        <p class="text-muted">Ocorreu um erro ao guardar a tua resposta.</p>
                        <p class="text-muted">Por favor tenta novamente ou contacta o organizador.</p>
                        <a href="/planner/rsvp/{rsvp_token}" class="btn btn-primary mt-3">Tentar Novamente</a>
                    </div>
                </div>
            </div>
            </body></html>
            """,
            status_code=500
        )


# ============================================================================
# GUEST MANAGEMENT
# ============================================================================

@router.get("/planner/events/{event_id}/guests")
def get_event_guests(event_id: int, request: Request, db: Session = Depends(get_db)):
    """Get all guests for an event (JSON for table)."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Get all guests for this event
    guests = db.query(models.Guest).filter(
        models.Guest.event_id == event_id
    ).order_by(models.Guest.created_at.desc()).all()

    guests_data = []
    for guest in guests:
        guests_data.append({
            "id": guest.id,
            "first_name": guest.first_name,
            "last_name": guest.last_name or "",
            "email": guest.email or "",
            "phone": guest.phone or "",
            "category": guest.category or "guest",
            "rsvp_status": guest.rsvp_status or "pending",
            "rsvp_token": guest.rsvp_token,
            "plus_ones_allowed": guest.plus_ones_allowed or 0,
            "plus_ones_confirmed": guest.plus_ones_confirmed or 0,
            "dietary_restrictions": guest.dietary_restrictions or "",
            "notes": guest.notes or "",
            "checked_in": guest.checked_in or False,
            "checked_in_at": guest.checked_in_at.isoformat() if guest.checked_in_at else None,
        })

    return JSONResponse({"guests": guests_data})


@router.post("/planner/events/{event_id}/guests/edit/{guest_id}")
async def edit_guest(
    event_id: int,
    guest_id: int,
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(None),
    email: str = Form(None),
    phone: str = Form(None),
    category: str = Form("guest"),
    rsvp_status: str = Form("pending"),
    plus_ones_allowed: int = Form(0),
    dietary_restrictions: str = Form(None),
    notes: str = Form(None),
    db: Session = Depends(get_db)
):
    """Edit guest details."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    guest = db.query(models.Guest).filter(
        models.Guest.id == guest_id,
        models.Guest.event_id == event_id
    ).first()

    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")

    # Update guest
    guest.first_name = first_name
    guest.last_name = last_name
    guest.email = email
    guest.phone = phone
    guest.category = category
    guest.rsvp_status = rsvp_status
    guest.plus_ones_allowed = plus_ones_allowed
    guest.dietary_restrictions = dietary_restrictions
    guest.notes = notes

    db.commit()

    return RedirectResponse(url=f"/planner/events/{event_id}", status_code=303)


@router.post("/planner/events/{event_id}/guests/delete/{guest_id}")
async def delete_guest(
    event_id: int,
    guest_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a guest."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    guest = db.query(models.Guest).filter(
        models.Guest.id == guest_id,
        models.Guest.event_id == event_id
    ).first()

    if guest:
        db.delete(guest)
        db.commit()

    return JSONResponse({"success": True})


@router.post("/planner/events/{event_id}/guests/send-invites")
async def send_guest_invites(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Send RSVP invite emails to guests who haven't responded."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Get event
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        return JSONResponse({"error": "Event not found"}, status_code=404)

    # Get pending guests with email
    guests = db.query(models.Guest).filter(
        models.Guest.event_id == event_id,
        models.Guest.rsvp_status == "pending",
        models.Guest.email.isnot(None),
        models.Guest.email != ""
    ).all()

    sent_count = 0
    errors = []

    # TODO: Integrate with actual email service (SendGrid, AWS SES, etc.)
    # For now, just return the RSVP links
    for guest in guests:
        try:
            rsvp_link = f"http://localhost:8000/planner/rsvp/{guest.rsvp_token}"
            # Here you would send email via SendGrid/SES
            # send_email(guest.email, event.name, rsvp_link)
            sent_count += 1
        except Exception as e:
            errors.append(f"{guest.first_name}: {str(e)}")

    return JSONResponse({
        "success": True,
        "sent": sent_count,
        "total": len(guests),
        "errors": errors,
        "message": f"Would send {sent_count} invites (email integration needed)"
    })


@router.get("/planner/events/{event_id}/guests/export")
async def export_guests_csv(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Export guest list as CSV."""
    from fastapi.responses import StreamingResponse
    import io
    import csv

    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=303)

    # Get event
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Get all guests
    guests = db.query(models.Guest).filter(
        models.Guest.event_id == event_id
    ).order_by(models.Guest.last_name, models.Guest.first_name).all()

    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        "First Name",
        "Last Name",
        "Email",
        "Phone",
        "Category",
        "RSVP Status",
        "Plus Ones Allowed",
        "Plus Ones Confirmed",
        "Dietary Restrictions",
        "Notes",
        "RSVP Link"
    ])

    # Data
    for guest in guests:
        rsvp_link = f"http://localhost:8000/planner/rsvp/{guest.rsvp_token}"
        writer.writerow([
            guest.first_name,
            guest.last_name or "",
            guest.email or "",
            guest.phone or "",
            guest.category or "guest",
            guest.rsvp_status or "pending",
            guest.plus_ones_allowed or 0,
            guest.plus_ones_confirmed or 0,
            guest.dietary_restrictions or "",
            guest.notes or "",
            rsvp_link
        ])

    # Prepare response
    output.seek(0)
    filename = f"{event.name.replace(' ', '_')}_guests.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.post("/planner/events/{event_id}/guests/import")
async def import_guests_csv(
    event_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Import guests from CSV file."""
    import csv
    import io
    import uuid

    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    # Validate event
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        return JSONResponse({"error": "Event not found"}, status_code=404)

    # Validate file type
    if not file.filename.endswith('.csv'):
        return JSONResponse({"error": "File must be CSV format"}, status_code=400)

    try:
        # Read CSV file
        contents = await file.read()
        decoded = contents.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(decoded))

        imported = 0
        errors = []

        for row_num, row in enumerate(csv_reader, start=2):  # Start at 2 (1 is header)
            try:
                # Required field
                first_name = row.get('First Name', '').strip()
                if not first_name:
                    errors.append(f"Row {row_num}: Missing first name")
                    continue

                # Create guest
                new_guest = models.Guest(
                    event_id=event_id,
                    first_name=first_name,
                    last_name=row.get('Last Name', '').strip() or None,
                    email=row.get('Email', '').strip() or None,
                    phone=row.get('Phone', '').strip() or None,
                    category=row.get('Category', 'guest').strip().lower(),
                    plus_ones_allowed=int(row.get('Plus Ones Allowed', 0) or 0),
                    dietary_restrictions=row.get('Dietary Restrictions', '').strip() or None,
                    notes=row.get('Notes', '').strip() or None,
                    rsvp_status='pending',
                    rsvp_token=str(uuid.uuid4())
                )

                db.add(new_guest)
                imported += 1

            except Exception as e:
                errors.append(f"Row {row_num}: {str(e)}")

        db.commit()

        return JSONResponse({
            "success": True,
            "imported": imported,
            "errors": errors,
            "message": f"Successfully imported {imported} guests" + (f" with {len(errors)} errors" if errors else "")
        })

    except Exception as e:
        db.rollback()
        return JSONResponse({"error": f"Import failed: {str(e)}"}, status_code=500)


@router.post("/planner/events/{event_id}/guests/check-in/{guest_id}")
async def check_in_guest(
    event_id: int,
    guest_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Check in a guest at the event."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    guest = db.query(models.Guest).filter(
        models.Guest.id == guest_id,
        models.Guest.event_id == event_id
    ).first()

    if not guest:
        return JSONResponse({"error": "Guest not found"}, status_code=404)

    # Toggle check-in status
    guest.checked_in = not guest.checked_in
    guest.checked_in_at = datetime.utcnow() if guest.checked_in else None

    db.commit()

    return JSONResponse({
        "success": True,
        "checked_in": guest.checked_in,
        "checked_in_at": guest.checked_in_at.isoformat() if guest.checked_in_at else None
    })


# ============================================================================
# MEETING NOTES & AI TASK PROPOSALS
# ============================================================================

class ProcessMeetingRequest(BaseModel):
    event_id: int
    title: str
    raw_notes: str
    meeting_type: Optional[str] = None
    meeting_date: Optional[str] = None


class CreateProjectRequest(BaseModel):
    # All form fields as dict
    pass  # Will accept any fields


class ReviewProposalRequest(BaseModel):
    action: str  # "approve" or "reject"
    review_notes: Optional[str] = None


class UpdateMeetingRequest(BaseModel):
    title: str
    raw_notes: str
    meeting_type: Optional[str] = None
    meeting_date: Optional[str] = None


# ============================================================================
# HELPER FUNCTIONS - LLM-BASED MEETING EXTRACTION
# ============================================================================

async def extract_meeting_insights_llm(meeting_notes: str, meeting_title: str, meeting_type: str) -> dict:
    """
    Extract insights from meeting notes using LLM (Groq).
    Returns structured data with action items, decisions, concerns, and summary.
    """
    try:
        from litellm import completion
        import os

        # Build extraction prompt with enhanced context for event planning
        prompt = f"""Você é Caroline, assistente de event planning especializada em casamentos e eventos em Portugal.

**CONTEXTO:**
Meeting Title: {meeting_title}
Meeting Type: {meeting_type}

**MEETING NOTES (formato livre, como cliente realmente fala):**
\"\"\"
{meeting_notes}
\"\"\"

**TAREFA:** Analisar estas notas e extrair informação estruturada.

**INSTRUÇÕES ESPECÍFICAS:**

1. **TAREFAS ACIONÁVEIS (action_items)**
   Para cada tarefa, identifique:
   - text: O QUE fazer (específico e acionável)
   - priority:
     * high = prazo < 2 semanas OU palavras como "urgente", "asap", "crítico", "já"
     * medium = prazo 2-4 semanas OU palavras como "importante", "prioritário"
     * low = prazo > 1 mês OU palavras como "depois", "eventualmente"
   - deadline:
     * Se mencionado explicitamente (ex: "até sexta"), converta para YYYY-MM-DD
     * Se relativo (ex: "fim do mês"), calcule a data aproximada
     * Se não mencionado, deixe null
   - assignee:
     * "planner" = event planner (você)
     * "client" = cliente/noivos
     * "vendor" = fornecedor específico
     * null = não especificado
   - category: Venue, Catering, Fotografia, Música, Decoração, Convites, Outros
   - context: Contexto relevante da reunião
   - reasoning: Por que identificou isto como tarefa (ex: "Cliente pediu propostas até sexta")
   - blocked: true/false (tarefa está bloqueada por algo?)
   - blocked_reason: Se blocked=true, explique o que falta

2. **DECISÕES TOMADAS (decisions)**
   Coisas que foram decididas/confirmadas:
   - text: A decisão tomada
   - context: Porque foi decidido assim

3. **INFORMAÇÕES DO EVENTO (event_info)**
   Extraia informações-chave sobre o evento:
   - date_mentioned: Data do evento (mesmo que aproximada)
   - budget_mentioned: Orçamento mencionado (range ou valor fixo)
   - guest_count: Número de convidados
   - style_preferences: Estilo, cores, tema mencionados
   - vendors_mentioned: Fornecedores específicos referidos (nomes, Instagram, etc.)

4. **DECISÕES PENDENTES (pending_decisions)**
   Perguntas não respondidas ou escolhas que cliente precisa fazer:
   - text: O que precisa ser decidido
   - impact: Como isso afeta o planeamento
   - urgency: low/medium/high

5. **RED FLAGS (concerns)**
   Problemas, riscos, ou coisas que precisam atenção:
   - text: O problema/risco
   - severity: low/medium/high
   - context: Porque é preocupante
   - suggested_action: O que fazer sobre isto

6. **RESUMO (summary)**
   2-3 frases resumindo: quem esteve, principais decisões, próximos passos.

**IMPORTANTE:**
- Clientes NÃO falam de forma estruturada - extraia tarefas mesmo que sejam mencionadas casualmente
- Identifique tarefas implícitas (ex: "ainda não sabemos a quinta" → Task: "Confirmar nome e contacto da quinta")
- Se informação crucial falta, marque como pending_decision
- Se algo está incerto/confuso, marque como concern com severity=high

Return ONLY a valid JSON object (no markdown, no backticks):
{{
  "action_items": [
    {{
      "text": "string",
      "priority": "low|medium|high",
      "deadline": "YYYY-MM-DD or null",
      "assignee": "planner|client|vendor|null",
      "category": "Venue|Catering|Fotografia|Música|Decoração|Convites|Outros",
      "context": "string",
      "reasoning": "string",
      "blocked": false,
      "blocked_reason": "string or null"
    }}
  ],
  "decisions": [
    {{
      "text": "string",
      "context": "string"
    }}
  ],
  "event_info": {{
    "date_mentioned": "string or null",
    "budget_mentioned": "string or null",
    "guest_count": number or null,
    "style_preferences": "string or null",
    "vendors_mentioned": ["list of names/handles"]
  }},
  "pending_decisions": [
    {{
      "text": "string",
      "impact": "string",
      "urgency": "low|medium|high"
    }}
  ],
  "concerns": [
    {{
      "text": "string",
      "severity": "low|medium|high",
      "context": "string",
      "suggested_action": "string"
    }}
  ],
  "summary": "string"
}}

Seja minuciosa - extraia TUDO relevante."""

        # Call Groq LLM
        response = completion(
            model=os.getenv("GROQ_MODEL", "groq/llama-3.3-70b-versatile"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,  # Lower temperature for more consistent extraction
            max_tokens=2000
        )

        response_text = response.choices[0].message.content.strip()

        # Remove markdown code blocks if present
        if response_text.startswith("```"):
            # Remove opening ```json or ```
            response_text = response_text.split("\n", 1)[1] if "\n" in response_text else response_text[3:]
            # Remove closing ```
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

        # Parse JSON response
        extraction_data = json.loads(response_text)

        return {
            "success": True,
            "action_items": extraction_data.get("action_items", []),
            "decisions": extraction_data.get("decisions", []),
            "event_info": extraction_data.get("event_info", {}),
            "pending_decisions": extraction_data.get("pending_decisions", []),
            "concerns": extraction_data.get("concerns", []),
            "summary": extraction_data.get("summary", f"Meeting '{meeting_title}' processed successfully."),
            "confidence": 90,  # Enhanced extraction has higher confidence
            "method": "llm_extraction_enhanced"
        }

    except json.JSONDecodeError as e:
        error_msg = f"LLM returned invalid JSON: {e}"
        if 'response_text' in locals():
            error_msg += f"\nResponse: {response_text[:500]}"
        logger.error(error_msg)
        return {
            "success": False,
            "error": f"LLM returned invalid JSON: {str(e)}",
            "action_items": [],
            "decisions": [],
            "concerns": [],
            "summary": "",
            "confidence": 0
        }
    except Exception as e:
        logger.error(f"LLM extraction failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "action_items": [],
            "decisions": [],
            "concerns": [],
            "summary": "",
            "confidence": 0
        }


async def process_with_keyword_extraction(meeting, request_data, db):
    """
    Fallback: Process meeting notes with keyword-based extraction.
    Used when LLM extraction fails or is unavailable.
    """
    try:
        # Simple keyword-based extraction
        lines = request_data.raw_notes.split('\n')
        action_items = []
        decisions = []
        concerns = []

        for line in lines:
            line_lower = line.lower().strip()
            if not line_lower:
                continue

            # Detect action items
            if any(keyword in line_lower for keyword in ['action:', 'todo:', 'task:', '[ ]', 'need to', 'must', 'should']):
                # Create structured format similar to LLM output
                priority = "medium"
                if any(urgent in line_lower for urgent in ['urgent', 'asap', 'critical', 'immediately']):
                    priority = "high"
                elif any(low in line_lower for low in ['later', 'eventually', 'nice to have']):
                    priority = "low"

                # Clean up text
                text = line.strip()
                for prefix in ['action:', 'todo:', 'task:', '[ ]', '-', '*']:
                    if text.lower().startswith(prefix):
                        text = text[len(prefix):].strip()

                action_items.append({
                    "text": text,
                    "priority": priority,
                    "deadline": None,
                    "assignee": None,
                    "context": "Keyword-based extraction",
                    "reasoning": "Contains action keyword"
                })

            # Detect decisions
            elif any(keyword in line_lower for keyword in ['decided:', 'decision:', 'agreed:', 'confirmed:']):
                text = line.strip()
                for prefix in ['decided:', 'decision:', 'agreed:', 'confirmed:', '-', '*']:
                    if text.lower().startswith(prefix):
                        text = text[len(prefix):].strip()

                decisions.append({
                    "text": text,
                    "context": "Keyword-based extraction"
                })

            # Detect concerns
            elif any(keyword in line_lower for keyword in ['concern:', 'issue:', 'problem:', 'worried:', 'risk:']):
                text = line.strip()
                for prefix in ['concern:', 'issue:', 'problem:', 'worried:', 'risk:', '-', '*']:
                    if text.lower().startswith(prefix):
                        text = text[len(prefix):].strip()

                concerns.append({
                    "text": text,
                    "severity": "medium",
                    "context": "Keyword-based extraction"
                })

        # Store extracted insights
        meeting.extracted_action_items = json.dumps(action_items)
        meeting.extracted_decisions = json.dumps(decisions)
        meeting.extracted_concerns = json.dumps(concerns)

        # Create AI summary
        meeting.ai_summary = f"Meeting '{request_data.title}' processed (keyword extraction). Found {len(action_items)} action items, {len(decisions)} decisions, and {len(concerns)} concerns."

        # Create task proposals from action items
        proposals_created = 0
        for idx, action_item in enumerate(action_items[:10]):  # Limit to 10 proposals
            # Create proposal
            proposal = models.TaskProposal(
                meeting_id=meeting.id,
                event_id=request_data.event_id,
                title=action_item["text"][:255],
                description=f"From meeting: {request_data.title}\n\n{action_item.get('context', '')}",
                priority=action_item["priority"],
                due_date=action_item.get("deadline"),
                assigned_to=action_item.get("assignee"),
                confidence_score=70,  # Moderate confidence for keyword extraction
                reasoning=action_item.get("reasoning", f"Extracted from meeting notes as action item #{idx+1}"),
                source_text=action_item["text"],
                status="pending"
            )
            db.add(proposal)
            proposals_created += 1

        meeting.task_proposals_count = proposals_created
        meeting.processed = True
        meeting.processing_completed_at = datetime.utcnow()

    except Exception as e:
        logger.error(f"Keyword extraction error: {e}")
        meeting.processing_error = str(e)
        meeting.processed = False


@router.post("/meetings/process")
async def process_meeting_notes(
    request_data: ProcessMeetingRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Process meeting notes with AI to extract insights and propose tasks."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    try:
        # 1. Create meeting record
        meeting = models.Meeting(
            event_id=request_data.event_id,
            planner_id=planner.id,
            title=request_data.title,
            raw_notes=request_data.raw_notes,
            meeting_type=request_data.meeting_type,
            meeting_date=request_data.meeting_date,
            processing_started_at=datetime.utcnow()
        )
        db.add(meeting)
        db.commit()
        db.refresh(meeting)

        # 2. Process with AI (LLM-based extraction)
        if AGENT_AVAILABLE:
            try:
                # Try LLM-based extraction first
                extraction_result = await extract_meeting_insights_llm(
                    meeting_notes=request_data.raw_notes,
                    meeting_title=request_data.title,
                    meeting_type=request_data.meeting_type or "general"
                )

                if extraction_result["success"]:
                    # Store LLM-extracted insights
                    action_items = extraction_result["action_items"]
                    decisions = extraction_result["decisions"]
                    event_info = extraction_result.get("event_info", {})
                    pending_decisions = extraction_result.get("pending_decisions", [])
                    concerns = extraction_result["concerns"]

                    meeting.extracted_action_items = json.dumps(action_items)
                    meeting.extracted_decisions = json.dumps(decisions)
                    meeting.extracted_concerns = json.dumps(concerns)
                    meeting.ai_summary = extraction_result["summary"]

                    # Store event_info and pending_decisions (new fields)
                    if event_info:
                        meeting.extracted_event_info = json.dumps(event_info)
                    if pending_decisions:
                        meeting.extracted_pending_decisions = json.dumps(pending_decisions)

                    # Create task proposals from action items (with enhanced LLM details)
                    proposals_created = 0
                    for idx, action_item in enumerate(action_items[:15]):  # Limit to 15 proposals
                        # LLM provided structured data with enhanced fields
                        title = action_item.get("text", "Unknown task")
                        priority = action_item.get("priority", "medium")
                        due_date = action_item.get("deadline")
                        assigned_to = action_item.get("assignee")
                        category = action_item.get("category", "Outros")
                        is_blocked = action_item.get("blocked", False)
                        blocked_reason = action_item.get("blocked_reason")

                        # Build rich description with all context
                        description_parts = [
                            f" From meeting: {request_data.title}",
                            f"\n Category: {category}",
                            f"\n Context: {action_item.get('context', '')}"
                        ]

                        if is_blocked and blocked_reason:
                            description_parts.append(f"\n BLOCKED: {blocked_reason}")

                        if assigned_to:
                            description_parts.append(f"\n Assigned to: {assigned_to}")

                        # Create proposal with enhanced LLM insights
                        proposal = models.TaskProposal(
                            meeting_id=meeting.id,
                            event_id=request_data.event_id,
                            title=title[:255],
                            description="\n".join(description_parts),
                            category=category,
                            priority=priority,
                            due_date=due_date,
                            assigned_to=assigned_to,
                            confidence_score=extraction_result["confidence"],
                            reasoning=action_item.get("reasoning", "Extracted by AI from meeting notes"),
                            source_text=action_item.get("text", ""),
                            status="blocked" if is_blocked else "pending",
                            review_notes=f"Blocked: {blocked_reason}" if is_blocked else None
                        )
                        db.add(proposal)
                        proposals_created += 1

                    meeting.task_proposals_count = proposals_created
                    meeting.processed = True
                    meeting.processing_completed_at = datetime.utcnow()

                else:
                    # Fallback to keyword extraction if LLM fails
                    logger.warning(f"LLM extraction failed, using keyword fallback: {extraction_result.get('error')}")
                    await process_with_keyword_extraction(meeting, request_data, db)

            except Exception as e:
                logger.error(f"AI processing error: {e}")
                # Fallback to keyword extraction
                await process_with_keyword_extraction(meeting, request_data, db)
        else:
            meeting.ai_summary = "AI processing not available. Meeting notes saved."
            meeting.processed = False

        db.commit()
        db.refresh(meeting)

        #  Send instant notification + schedule reminders
        try:
            notif_service = NotificationService(db)

            # Prepare meeting data for notification
            meeting_data = {
                'id': meeting.id,
                'title': meeting.title,
                'meeting_date': meeting.meeting_date,
                'meeting_time': request_data.meeting_date.split(' ')[1] if ' ' in (request_data.meeting_date or '') else '10:00',
                'meeting_type': meeting.meeting_type,
                'raw_notes': meeting.raw_notes
            }

            # Send instant notification
            notif_service.notify_meeting_created(planner.id, meeting_data)

            # Schedule smart reminders
            notif_service.schedule_meeting_reminders(planner.id, meeting_data)

            logger.info(f"Notifications sent for meeting {meeting.id}")
        except Exception as notif_error:
            # Don't fail the whole request if notifications fail
            logger.error(f"Failed to send notifications: {notif_error}")

        return JSONResponse({
            "success": True,
            "meeting_id": meeting.id,
            "ai_summary": meeting.ai_summary,
            "action_items_count": len(json.loads(meeting.extracted_action_items or "[]")),
            "task_proposals_count": meeting.task_proposals_count,
            "extracted_insights": {
                "action_items": json.loads(meeting.extracted_action_items or "[]"),
                "decisions": json.loads(meeting.extracted_decisions or "[]"),
                "concerns": json.loads(meeting.extracted_concerns or "[]")
            }
        })

    except Exception as e:
        logger.error(f"Error processing meeting notes: {e}")
        return JSONResponse({"error": f"Failed to process meeting: {str(e)}"}, status_code=500)


@router.get("/meetings/{meeting_id}")
async def get_meeting(
    meeting_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Get a specific meeting with notes and task proposals."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    meeting = db.query(models.Meeting).filter(
        models.Meeting.id == meeting_id,
        models.Meeting.planner_id == planner.id
    ).first()

    if not meeting:
        return JSONResponse({"error": "Meeting not found"}, status_code=404)

    # Get task proposals
    proposals = db.query(models.TaskProposal).filter(
        models.TaskProposal.meeting_id == meeting_id
    ).all()

    # Get meeting notes
    notes = db.query(models.MeetingNote).filter(
        models.MeetingNote.meeting_id == meeting_id
    ).order_by(models.MeetingNote.sort_order).all()

    return JSONResponse({
        "id": meeting.id,
        "event_id": meeting.event_id,
        "title": meeting.title,
        "meeting_type": meeting.meeting_type,
        "meeting_date": meeting.meeting_date,
        "raw_notes": meeting.raw_notes,
        "processed": meeting.processed,
        "ai_summary": meeting.ai_summary,
        "task_proposals_count": meeting.task_proposals_count,
        "approved_proposals_count": meeting.approved_proposals_count,
        "created_at": meeting.created_at.isoformat() if meeting.created_at else None,
        "extracted_insights": {
            "action_items": json.loads(meeting.extracted_action_items or "[]"),
            "decisions": json.loads(meeting.extracted_decisions or "[]"),
            "concerns": json.loads(meeting.extracted_concerns or "[]")
        },
        "proposals": [
            {
                "id": p.id,
                "title": p.title,
                "description": p.description,
                "priority": p.priority,
                "due_date": p.due_date,
                "status": p.status,
                "confidence_score": p.confidence_score,
                "reasoning": p.reasoning,
                "source_text": p.source_text,
                "created_task_id": p.created_task_id
            }
            for p in proposals
        ],
        "notes": [
            {
                "id": n.id,
                "note_type": n.note_type,
                "title": n.title,
                "content": n.content,
                "priority": n.priority,
                "actioned": n.actioned
            }
            for n in notes
        ]
    })


@router.put("/meetings/{meeting_id}")
async def update_meeting(
    meeting_id: int,
    update_data: UpdateMeetingRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update meeting notes (does NOT re-run AI processing)."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    meeting = db.query(models.Meeting).filter(
        models.Meeting.id == meeting_id,
        models.Meeting.planner_id == planner.id
    ).first()

    if not meeting:
        return JSONResponse({"error": "Meeting not found"}, status_code=404)

    # Update meeting fields
    meeting.title = update_data.title
    meeting.raw_notes = update_data.raw_notes
    meeting.meeting_type = update_data.meeting_type
    meeting.meeting_date = update_data.meeting_date

    db.commit()
    db.refresh(meeting)

    return JSONResponse({
        "success": True,
        "message": "Meeting updated successfully",
        "meeting_id": meeting.id
    })


@router.delete("/meetings/{meeting_id}")
async def delete_meeting(
    meeting_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a meeting and all associated task proposals."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    meeting = db.query(models.Meeting).filter(
        models.Meeting.id == meeting_id,
        models.Meeting.planner_id == planner.id
    ).first()

    if not meeting:
        return JSONResponse({"error": "Meeting not found"}, status_code=404)

    # Delete meeting (cascade will delete task proposals)
    db.delete(meeting)
    db.commit()

    return JSONResponse({
        "success": True,
        "message": "Meeting deleted successfully"
    })


@router.post("/task-proposals/{proposal_id}/review")
async def review_task_proposal(
    proposal_id: int,
    review_data: ReviewProposalRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Approve or reject a task proposal."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    proposal = db.query(models.TaskProposal).filter(
        models.TaskProposal.id == proposal_id
    ).first()

    if not proposal:
        return JSONResponse({"error": "Proposal not found"}, status_code=404)

    # Verify planner owns the meeting/event
    meeting = db.query(models.Meeting).filter(
        models.Meeting.id == proposal.meeting_id,
        models.Meeting.planner_id == planner.id
    ).first()

    if not meeting:
        return JSONResponse({"error": "Not authorized"}, status_code=403)

    if review_data.action == "approve":
        # Use the model's approve_and_create_task method
        created_task = proposal.approve_and_create_task(db, planner.id)

        # Update meeting stats
        meeting.approved_proposals_count = db.query(models.TaskProposal).filter(
            models.TaskProposal.meeting_id == meeting.id,
            models.TaskProposal.status == "approved"
        ).count()

        db.commit()

        return JSONResponse({
            "success": True,
            "message": "Task proposal approved and task created",
            "created_task_id": created_task.id if created_task else None
        })

    elif review_data.action == "reject":
        proposal.status = "rejected"
        proposal.reviewed_by_planner_id = planner.id
        proposal.reviewed_at = datetime.utcnow()
        if review_data.review_notes:
            proposal.review_notes = review_data.review_notes

        db.commit()

        return JSONResponse({
            "success": True,
            "message": "Task proposal rejected"
        })

    else:
        return JSONResponse({"error": "Invalid action. Must be 'approve' or 'reject'"}, status_code=400)


# ============================================================================
# PROJECT CREATION (Event + First Meeting)
# ============================================================================

@router.get("/projects/create", response_class=HTMLResponse)
async def create_project_page(
    request: Request,
    db: Session = Depends(get_db)
):
    """Show create project page with complete template."""
    planner = get_current_planner(request, db=db)
    if not planner:
        return RedirectResponse(url="/planner/login", status_code=302)

    return templates.TemplateResponse("planner/create_project.html", {
        "request": request,
        "planner": planner
    })


@router.post("/projects/create")
async def create_project(
    form_data: dict,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Create a complete project from full form template.
    - Creates Event
    - Creates Meeting with all notes
    - Processes with Caroline AI
    - Creates ALL tasks (venue, catering, decoration, hair, makeup, transport, etc.)
    - Generates shareable link for client
    - Updates budget
    """
    planner = get_current_planner(request, db=db)
    if not planner:
        return JSONResponse({"error": "Not authenticated"}, status_code=401)

    try:
        import secrets

        # 1. Parse event date
        event_date_str = form_data.get("event_date", "")
        try:
            event_date = datetime.strptime(event_date_str, "%Y-%m-%d").date()
        except:
            event_date = None

        # 2. Calculate budget
        budget_total = form_data.get("budget_total")
        if budget_total:
            try:
                budget_total = float(budget_total)
            except:
                budget_total = None

        # 3. Create Event with share token
        share_token = secrets.token_urlsafe(32)

        event = models.Event(
            planner_id=planner.id,
            name=form_data.get("project_name", "Untitled Project"),
            event_type=form_data.get("event_type", "other"),
            event_date=event_date_str,
            venue_name=form_data.get("venue_name"),
            expected_guests=int(form_data.get("guest_count", 0)) if form_data.get("guest_count") else 0,
            budget=str(budget_total) if budget_total else None,
            share_token=share_token,
            status="planning",
            notes=f"Created from complete template on {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}"
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        # 4. Build structured notes from ALL form fields
        meeting_notes = build_meeting_notes_from_form(form_data)

        # 5. Create Meeting
        meeting = models.Meeting(
            event_id=event.id,
            planner_id=planner.id,
            title=f"Reunião Inicial - {form_data.get('project_name')}",
            raw_notes=meeting_notes,
            meeting_type="client",
            meeting_date=form_data.get("meeting_date") or datetime.utcnow().strftime("%Y-%m-%d"),
            processing_started_at=datetime.utcnow()
        )
        db.add(meeting)
        db.commit()
        db.refresh(meeting)

        # 6. Process with Caroline AI
        tasks_created = 0
        if AGENT_AVAILABLE:
            try:
                extraction_result = await extract_meeting_insights_llm(
                    meeting_notes=meeting_notes,
                    meeting_title=meeting.title,
                    meeting_type="client"
                )

                if extraction_result["success"]:
                    action_items = extraction_result["action_items"]
                    decisions = extraction_result["decisions"]
                    concerns = extraction_result["concerns"]

                    meeting.extracted_action_items = json.dumps(action_items)
                    meeting.extracted_decisions = json.dumps(decisions)
                    meeting.extracted_concerns = json.dumps(concerns)
                    meeting.ai_summary = extraction_result["summary"]

                    # Create task proposals
                    for action_item in action_items[:20]:  # Up to 20 tasks
                        title = action_item.get("text", "Task")
                        priority = action_item.get("priority", "medium")
                        category = action_item.get("category", "Outros")

                        description = f" From: {meeting.title}\n Category: {category}\n {action_item.get('context', '')}"

                        proposal = models.TaskProposal(
                            meeting_id=meeting.id,
                            event_id=event.id,
                            title=title[:255],
                            description=description,
                            category=category,
                            priority=priority,
                            due_date=action_item.get("deadline"),
                            confidence_score=extraction_result.get("confidence", 0.8),
                            reasoning=action_item.get("reasoning", "Extracted by Caroline AI"),
                            source_text=title,
                            status="pending"
                        )
                        db.add(proposal)
                        tasks_created += 1

                    meeting.task_proposals_count = tasks_created
                    meeting.processed = True
                    meeting.processing_completed_at = datetime.utcnow()

            except Exception as e:
                logger.error(f"Caroline AI processing error: {e}")
                meeting.ai_summary = f"Processing error: {str(e)}"
                meeting.processed = False
        else:
            meeting.ai_summary = "AI not available"
            meeting.processed = False

        db.commit()

        # 7. Generate shareable link
        share_link = f"{request.base_url}event/{share_token}"

        return JSONResponse({
            "success": True,
            "event_id": event.id,
            "meeting_id": meeting.id,
            "tasks_created": tasks_created,
            "share_link": share_link,
            "share_token": share_token,
            "message": f"Projeto criado! {tasks_created} tasks propostas pela Caroline"
        })

    except Exception as e:
        logger.error(f"Error creating project: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
        return JSONResponse({"error": f"Failed to create project: {str(e)}"}, status_code=500)


def build_meeting_notes_from_form(form_data: dict) -> str:
    """Build structured meeting notes from form data."""

    lines = []
    lines.append("═" * 70)
    lines.append(" PLANEAMENTO COMPLETO DE EVENTO - EventFlow")
    lines.append("═" * 70)
    lines.append("")

    # Meeting info
    if form_data.get("meeting_date"):
        lines.append(f" DATA DA REUNIÃO: {form_data['meeting_date']}")
    if form_data.get("participants"):
        lines.append(f" PARTICIPANTES: {form_data['participants']}")
    lines.append("")

    # CLIENT INFO
    lines.append("═" * 70)
    lines.append("1⃣ INFORMAÇÕES DO CLIENTE")
    lines.append("═" * 70)
    if form_data.get("client1_name"):
        lines.append(f"Nome Completo: {form_data['client1_name']}")
        lines.append(f"Email: {form_data.get('client1_email', '')}")
        lines.append(f"Telefone/WhatsApp: {form_data.get('client1_phone', '')}")
        lines.append(f"NIF: {form_data.get('client1_nif', '')}")
        lines.append(f"Morada: {form_data.get('client1_address', '')}")
        lines.append("")

    if form_data.get("client2_name"):
        lines.append(f"Cliente 2 - Nome: {form_data['client2_name']}")
        lines.append(f"Email: {form_data.get('client2_email', '')}")
        lines.append(f"Telefone: {form_data.get('client2_phone', '')}")
        lines.append("")

    # EVENT INFO
    lines.append("═" * 70)
    lines.append("2⃣ INFORMAÇÕES DO EVENTO")
    lines.append("═" * 70)
    lines.append(f"Tipo de Evento: {form_data.get('event_type', '')}")
    lines.append(f"Data Pretendida: {form_data.get('event_date', '')}")
    lines.append(f"Data Flexível: {form_data.get('date_flexible', 'Não')}")
    lines.append(f"Hora do Evento: {form_data.get('event_time', '')}")
    lines.append(f"Duração: {form_data.get('event_duration', '')}")
    lines.append("")
    lines.append(f"Local/Venue: {form_data.get('venue_name', 'A definir')}")
    lines.append(f"Cidade/Região: {form_data.get('venue_city', '')}")
    lines.append(f"Tipo de Espaço: {form_data.get('venue_type', '')}")
    lines.append("")
    lines.append(f"Número de Convidados: {form_data.get('guest_count', '0')}")
    lines.append(f"  Adultos: {form_data.get('guest_adults', '')}")
    lines.append(f"  Crianças: {form_data.get('guest_children', '')}")
    lines.append("")
    lines.append(f"Orçamento Total: €{form_data.get('budget_total', '0')}")
    lines.append(f"  Venue: €{form_data.get('budget_venue', '0')}")
    lines.append(f"  Catering: €{form_data.get('budget_catering', '0')}")
    lines.append(f"  Fotografia: €{form_data.get('budget_photography', '0')}")
    lines.append(f"  Decoração: €{form_data.get('budget_decoration', '0')}")
    lines.append(f"  Outros: €{form_data.get('budget_other', '0')}")
    lines.append("")
    lines.append(f"Estilo/Tema: {form_data.get('style_theme', '')}")
    lines.append(f"Cores: {form_data.get('style_colors', '')}")
    lines.append(f"Ambiente: {form_data.get('style_ambience', '')}")
    lines.append("")

    # VENDORS
    lines.append("═" * 70)
    lines.append("3⃣ FORNECEDORES & SERVIÇOS")
    lines.append("═" * 70)

    lines.append("")
    lines.append(" CATERING")
    lines.append(f"  Empresa: {form_data.get('catering_company', 'A definir')}")
    lines.append(f"  Tipo: {form_data.get('catering_type', '')}")
    lines.append(f"  Menu: {form_data.get('catering_menu', '')}")

    lines.append("")
    lines.append(" FOTOGRAFIA & VÍDEO")
    lines.append(f"  Fotógrafo: {form_data.get('photography_name', 'A contratar')}")
    lines.append(f"  Estilo: {form_data.get('photography_style', '')}")
    lines.append(f"  Videógrafo: {form_data.get('video_name', '')}")
    lines.append(f"  Tipo vídeo: {form_data.get('video_type', '')}")

    lines.append("")
    lines.append(" MÚSICA & ENTRETENIMENTO")
    lines.append(f"  DJ/Banda: {form_data.get('music_dj', 'A contratar')}")
    lines.append(f"  Tipo: {form_data.get('music_type', '')}")
    lines.append(f"  Estilo: {form_data.get('music_style', '')}")

    lines.append("")
    lines.append(" DECORAÇÃO & FLORES")
    lines.append(f"  Decorador: {form_data.get('decoration_company', 'A contratar')}")
    lines.append(f"  Flores: {form_data.get('decoration_flowers', '')}")

    lines.append("")
    lines.append(" CONVITES")
    lines.append(f"  Designer: {form_data.get('invites_designer', 'A definir')}")
    lines.append(f"  Estilo: {form_data.get('invites_style', '')}")

    lines.append("")
    lines.append(" BOLO")
    lines.append(f"  Pastelaria: {form_data.get('cake_company', 'A definir')}")
    lines.append(f"  Tipo/Sabores: {form_data.get('cake_type', '')}")

    lines.append("")
    lines.append(" TRANSPORTES")
    lines.append(f"  Empresa: {form_data.get('transport_company', 'A definir')}")
    lines.append(f"  Transfer convidados: {form_data.get('transport_guests', 'Não')}")

    lines.append("")
    lines.append(" STYLING & BELEZA")
    lines.append(f"  Cabeleireiro: {form_data.get('hair_stylist', 'A contratar')}")
    lines.append(f"  Maquilhadora: {form_data.get('makeup_artist', 'A contratar')}")
    lines.append("")

    # URGENT TASKS
    if form_data.get("urgent_tasks"):
        lines.append("═" * 70)
        lines.append("4⃣ TAREFAS URGENTES")
        lines.append("═" * 70)
        lines.append(form_data["urgent_tasks"])
        lines.append("")

    # PENDING
    if form_data.get("pending_decisions"):
        lines.append("═" * 70)
        lines.append("5⃣ PENDENTES / A DECIDIR")
        lines.append("═" * 70)
        lines.append(form_data["pending_decisions"])
        lines.append("")

    # RED FLAGS
    if form_data.get("concerns"):
        lines.append("═" * 70)
        lines.append("6⃣ RED FLAGS / PREOCUPAÇÕES")
        lines.append("═" * 70)
        lines.append(form_data["concerns"])
        lines.append("")

    # ADDITIONAL NOTES
    if form_data.get("special_preferences") or form_data.get("planner_notes"):
        lines.append("═" * 70)
        lines.append("7⃣ NOTAS ADICIONAIS")
        lines.append("═" * 70)
        if form_data.get("special_preferences"):
            lines.append(f"Preferências especiais: {form_data['special_preferences']}")
        if form_data.get("planner_notes"):
            lines.append(f"Observações do planner: {form_data['planner_notes']}")
        lines.append("")

    lines.append("═" * 70)

    return "\n".join(lines)


def extract_event_info_from_notes(notes: str) -> dict:
    """Extract basic event information from template notes."""
    info = {}

    # Extract event type
    event_type_patterns = [
        (r"Tipo de Evento:\s*(\w+)", "event_type"),
        (r"Casamento", "wedding"),
        (r"Aniversário", "birthday"),
        (r"Corporativo", "corporate"),
    ]

    for pattern, value in event_type_patterns:
        match = re.search(pattern, notes, re.IGNORECASE)
        if match:
            if value == "event_type":
                event_type_text = match.group(1).lower()
                if "casamento" in event_type_text:
                    info["event_type"] = "wedding"
                elif "aniversário" in event_type_text or "aniversario" in event_type_text:
                    info["event_type"] = "birthday"
                elif "corporativo" in event_type_text:
                    info["event_type"] = "corporate"
                else:
                    info["event_type"] = "other"
            else:
                info["event_type"] = value
            break

    # Extract date (various formats)
    date_match = re.search(r"Data Pretendida:\s*(\d{1,2}[/-]\d{1,2}[/-]\d{4})", notes)
    if date_match:
        date_str = date_match.group(1)
        try:
            # Try to parse DD/MM/YYYY or DD-MM-YYYY
            for fmt in ["%d/%m/%Y", "%d-%m-%Y"]:
                try:
                    parsed_date = datetime.strptime(date_str, fmt)
                    info["event_date"] = parsed_date.date()
                    break
                except:
                    continue
        except:
            pass

    # Extract venue
    venue_match = re.search(r"Local/Venue:\s*([^\n]+)", notes)
    if venue_match:
        venue = venue_match.group(1).strip()
        if venue and venue.lower() not in ["a definir", "tbd", ""]:
            info["venue_name"] = venue

    # Extract guest count
    guest_match = re.search(r"Número de Convidados:\s*(\d+)", notes)
    if guest_match:
        try:
            info["guest_count"] = int(guest_match.group(1))
        except:
            pass

    # Extract budget
    budget_match = re.search(r"Orçamento Total:\s*€?\s*([\d,]+)", notes)
    if budget_match:
        try:
            budget_str = budget_match.group(1).replace(",", "")
            info["budget"] = float(budget_str)
        except:
            pass

    return info
