"""
Client Portal API - Simple interface for event clients (bride/groom, organizers)

Features:
- View event progress
- See vendor bookings
- Check guest RSVPs
- Submit requests to planner
- Upload inspiration photos/links
"""
from fastapi import APIRouter, Request, Form, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from backend.database import SessionLocal
from backend.models import ClientProfile, Event, Task, EventVendor, Guest, ClientRequest, Vendor, Conversation, Message
from datetime import datetime, timedelta
import os
import json

router = APIRouter()

# Templates
templates = Jinja2Templates(directory="frontend/templates")

# Session storage (simple in-memory for now)
client_sessions = {}


def get_current_client(request: Request):
    """Get currently logged-in client from session."""
    session_token = request.cookies.get("client_session")
    if not session_token or session_token not in client_sessions:
        return None
    return client_sessions[session_token]


@router.get("/client/login", response_class=HTMLResponse)
async def client_login_page(request: Request):
    """Client login page."""
    return templates.TemplateResponse("client/login.html", {"request": request})


@router.post("/client/login")
async def client_login(
    request: Request,
    email: str = Form(...)
):
    """
    Client login - authenticate by email.

    Looks up ClientProfile by email and creates session.
    """
    db = SessionLocal()

    try:
        # Find client profile by email
        client_profile = db.query(ClientProfile).filter(
            ClientProfile.client_email == email
        ).first()

        if not client_profile:
            # Try to find by event owner email (fallback)
            # For now, just fail
            raise HTTPException(status_code=401, detail="Email not found. Please contact your event planner.")

        # Create session
        import secrets
        session_token = secrets.token_urlsafe(32)
        client_sessions[session_token] = {
            "client_profile_id": client_profile.id,
            "event_id": client_profile.event_id,
            "email": email,
            "logged_in_at": datetime.utcnow()
        }

        # Redirect to dashboard
        response = RedirectResponse(url="/client/dashboard", status_code=303)
        response.set_cookie(key="client_session", value=session_token, httponly=True)
        return response

    finally:
        db.close()


@router.get("/client/dashboard", response_class=HTMLResponse)
async def client_dashboard(request: Request):
    """Client dashboard - event overview."""
    client = get_current_client(request)
    if not client:
        return RedirectResponse(url="/client/login", status_code=303)

    db = SessionLocal()

    try:
        event_id = client["event_id"]

        # Get event
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        # Get client profile
        client_profile = db.query(ClientProfile).filter(
            ClientProfile.id == client["client_profile_id"]
        ).first()

        # Get tasks
        tasks = db.query(Task).filter(Task.event_id == event_id).all()
        total_tasks = len(tasks)
        completed_tasks = len([t for t in tasks if t.status == "completed"])
        task_completion_pct = int((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0

        # Get vendors
        vendor_bookings = db.query(EventVendor, Vendor).join(
            Vendor, EventVendor.vendor_id == Vendor.id
        ).filter(EventVendor.event_id == event_id).all()

        confirmed_vendors = len([b for b, v in vendor_bookings if b.status in ["confirmed", "booked", "completed"]])

        # Get guests
        guests = db.query(Guest).filter(Guest.event_id == event_id).all()
        total_guests = len(guests)
        confirmed_guests = len([g for g in guests if g.rsvp_status == "confirmed"])

        # Budget
        total_budget = sum([b.quoted_price / 100 for b, v in vendor_bookings if b.quoted_price]) if vendor_bookings else 0

        # Pending requests
        pending_requests = db.query(ClientRequest).filter(
            ClientRequest.event_id == event_id,
            ClientRequest.status == "pending"
        ).count()

        return templates.TemplateResponse("client/dashboard.html", {
            "request": request,
            "client": client,
            "client_profile": client_profile,
            "event": event,
            "task_completion_pct": task_completion_pct,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "total_vendors": len(vendor_bookings),
            "confirmed_vendors": confirmed_vendors,
            "total_guests": total_guests,
            "confirmed_guests": confirmed_guests,
            "total_budget": total_budget,
            "pending_requests": pending_requests
        })

    finally:
        db.close()


@router.get("/client/event/{event_id}", response_class=HTMLResponse)
async def client_event_details(request: Request, event_id: int):
    """Client view of event details (read-only)."""
    client = get_current_client(request)
    if not client:
        return RedirectResponse(url="/client/login", status_code=303)

    # Verify client has access to this event
    if client["event_id"] != event_id:
        raise HTTPException(status_code=403, detail="Access denied")

    db = SessionLocal()

    try:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        # Get tasks grouped by category
        tasks = db.query(Task).filter(Task.event_id == event_id).order_by(Task.category).all()
        tasks_by_category = {}
        for task in tasks:
            category = task.category or "Other"
            if category not in tasks_by_category:
                tasks_by_category[category] = []
            tasks_by_category[category].append(task)

        # Get vendor bookings
        vendor_bookings = db.query(EventVendor, Vendor).join(
            Vendor, EventVendor.vendor_id == Vendor.id
        ).filter(EventVendor.event_id == event_id).all()

        # Get guests
        guests = db.query(Guest).filter(Guest.event_id == event_id).all()
        confirmed_count = len([g for g in guests if g.rsvp_status == "confirmed"])
        declined_count = len([g for g in guests if g.rsvp_status == "declined"])
        pending_count = len([g for g in guests if g.rsvp_status == "pending"])

        return templates.TemplateResponse("client/event.html", {
            "request": request,
            "client": client,
            "event": event,
            "tasks_by_category": tasks_by_category,
            "vendors": vendor_bookings,
            "guests": guests,
            "confirmed_count": confirmed_count,
            "declined_count": declined_count,
            "pending_count": pending_count
        })

    finally:
        db.close()


@router.post("/client/request")
async def submit_client_request(
    request: Request,
    request_type: str = Form(...),
    title: str = Form(...),
    description: str = Form(None)
):
    """Submit a request/question to the planner."""
    client = get_current_client(request)
    if not client:
        raise HTTPException(status_code=401, detail="Not authenticated")

    db = SessionLocal()

    try:
        event_id = client["event_id"]

        # Get event and planner info
        event = db.query(Event).filter(Event.id == event_id).first()
        client_profile = db.query(ClientProfile).filter(
            ClientProfile.id == client["client_profile_id"]
        ).first()

        client_name = client_profile.client_name if client_profile else client["email"]

        # Create client request
        client_request = ClientRequest(
            event_id=event_id,
            request_type=request_type,
            title=title,
            description=description,
            status="pending",
            priority="medium"
        )
        db.add(client_request)
        db.flush()  # Get the ID

        # Create AI Inbox Conversation for this request
        conversation_title = f"[{request_type.upper()}] {title}"

        # Get planner_id from event (if available)
        planner_id = event.planner_id if event and event.planner_id else 1  # Fallback to first planner

        conversation = Conversation(
            planner_id=planner_id,
            title=conversation_title,
            message_count=1
        )
        db.add(conversation)
        db.flush()

        # Create initial message from client
        full_message = f"""**Client Request from {client_name}**
**Event:** {event.name if event else 'Unknown'}
**Type:** {request_type}

**Subject:** {title}

{description if description else '(No additional details provided)'}

---
*This request was submitted via the client portal and needs your attention.*
"""

        message = Message(
            conversation_id=conversation.id,
            role="user",
            content=full_message
        )
        db.add(message)

        # Link conversation to client request (optional - store in structured_data)
        client_request.structured_data = json.dumps({
            "conversation_id": conversation.id,
            "client_name": client_name,
            "event_name": event.name if event else None
        })

        db.commit()

        # Redirect back to dashboard
        return RedirectResponse(url="/client/dashboard?request_sent=true", status_code=303)

    finally:
        db.close()


@router.get("/client/logout")
async def client_logout(request: Request):
    """Logout client."""
    session_token = request.cookies.get("client_session")
    if session_token and session_token in client_sessions:
        del client_sessions[session_token]

    response = RedirectResponse(url="/client/login", status_code=303)
    response.delete_cookie("client_session")
    return response


@router.post("/client/inspiration/upload")
async def upload_inspiration(
    request: Request,
    inspiration_type: str = Form(...),
    file: UploadFile = File(None),
    link: str = Form(None),
    notes: str = Form(None)
):
    """Upload inspiration (photo, link, or note) and notify planner."""
    client = get_current_client(request)
    if not client:
        raise HTTPException(status_code=401, detail="Not authenticated")

    db = SessionLocal()

    try:
        event_id = client["event_id"]

        # Get client profile to update inspiration data
        client_profile = db.query(ClientProfile).filter(
            ClientProfile.id == client["client_profile_id"]
        ).first()

        if not client_profile:
            raise HTTPException(status_code=404, detail="Client profile not found")

        # Get current inspirations (stored as JSON in reference_images or inspiration_links)
        current_inspirations = []
        if client_profile.reference_images:
            try:
                current_inspirations = json.loads(client_profile.reference_images)
            except:
                current_inspirations = []

        # Create new inspiration entry
        inspiration_entry = {
            "type": inspiration_type,
            "uploaded_at": datetime.utcnow().isoformat(),
            "notes": notes
        }

        # Handle file upload
        if inspiration_type == "photo" and file:
            # Create uploads directory if it doesn't exist
            upload_dir = "uploads/inspirations"
            os.makedirs(upload_dir, exist_ok=True)

            # Save file
            file_extension = os.path.splitext(file.filename)[1]
            filename = f"inspiration_{event_id}_{datetime.utcnow().timestamp()}{file_extension}"
            file_path = os.path.join(upload_dir, filename)

            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)

            inspiration_entry["file_path"] = file_path
            inspiration_entry["filename"] = file.filename

        # Handle link
        elif inspiration_type == "link" and link:
            inspiration_entry["link"] = link

        # Add to inspirations list
        current_inspirations.append(inspiration_entry)

        # Update client profile
        client_profile.reference_images = json.dumps(current_inspirations)
        client_profile.updated_at = datetime.utcnow()

        # Get event and planner info
        event = db.query(Event).filter(Event.id == event_id).first()
        client_name = client_profile.client_name if client_profile else "Client"

        # Create notification request to planner
        notification_request = ClientRequest(
            event_id=event_id,
            request_type="general",
            title="New Inspiration Uploaded",
            description=f"Client uploaded new inspiration ({inspiration_type}): {notes or 'No notes'}",
            status="pending",
            priority="low"
        )
        db.add(notification_request)
        db.flush()

        # Create AI Inbox Conversation for inspiration upload
        conversation_title = f"[INSPIRATION] New {inspiration_type} uploaded"
        planner_id = event.planner_id if event and event.planner_id else 1

        conversation = Conversation(
            planner_id=planner_id,
            title=conversation_title,
            message_count=1
        )
        db.add(conversation)
        db.flush()

        # Create message
        inspiration_message = f"""**New Inspiration Uploaded by {client_name}**
**Event:** {event.name if event else 'Unknown'}
**Type:** {inspiration_type}

**Notes:** {notes if notes else '(No notes provided)'}

"""
        if inspiration_type == "photo" and 'file_path' in inspiration_entry:
            inspiration_message += f"**File:** {inspiration_entry['filename']}\n**Path:** {inspiration_entry['file_path']}\n"
        elif inspiration_type == "link" and 'link' in inspiration_entry:
            inspiration_message += f"**Link:** {inspiration_entry['link']}\n"

        inspiration_message += "\n---\n*Client is sharing their vision for the event. Review and incorporate into planning.*"

        message = Message(
            conversation_id=conversation.id,
            role="user",
            content=inspiration_message
        )
        db.add(message)

        # Link conversation to request
        notification_request.structured_data = json.dumps({
            "conversation_id": conversation.id,
            "client_name": client_name,
            "event_name": event.name if event else None,
            "inspiration_type": inspiration_type
        })

        db.commit()

        return RedirectResponse(url="/client/dashboard?inspiration_uploaded=true", status_code=303)

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")
    finally:
        db.close()
