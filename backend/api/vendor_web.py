"""Vendor Web Interface - HTML Templates with Jinja2."""
from fastapi import APIRouter, Depends, Request, Form, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional, List
from backend import models
from backend.database import get_db
import json
import os
import shutil
import re
from pathlib import Path
from passlib.context import CryptContext

router = APIRouter(prefix="/vendor", tags=["Vendor Web UI"])

# Templates setup (path relative to project root where uvicorn runs)
templates = Jinja2Templates(directory="frontend/templates")

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ============================================================================
# SESSION HELPER
# ============================================================================

def get_current_vendor(request: Request, db: Session):
    """Get currently logged in vendor from session."""
    vendor_email = request.session.get("vendor_email")
    if not vendor_email:
        return None

    vendor = db.query(models.Vendor).filter(
        models.Vendor.email == vendor_email
    ).first()

    return vendor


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


# ============================================================================
# REGISTRATION
# ============================================================================

@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, error: Optional[str] = None, success: Optional[str] = None):
    """Show registration page."""
    return templates.TemplateResponse(
        "vendor/register.html",
        {"request": request, "error": error, "success": success}
    )


@router.post("/register")
def register_post(
    request: Request,
    business_name: str = Form(...),
    vendor_type: str = Form(...),
    city: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    nif: str = Form(...),
    id_number: str = Form(...),
    terms: bool = Form(False),
    db: Session = Depends(get_db)
):
    """Process vendor registration form with ID verification."""
    # Validate email
    email = email.lower().strip()
    if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return templates.TemplateResponse(
            "vendor/register.html",
            {
                "request": request,
                "error": "Email inválido",
                "email": email,
                "business_name": business_name,
                "city": city,
                "phone": phone
            }
        )

    # Check if email already exists
    existing_vendor = db.query(models.Vendor).filter(models.Vendor.email == email).first()
    if existing_vendor:
        return templates.TemplateResponse(
            "vendor/register.html",
            {
                "request": request,
                "error": "Este email já está registado. Faz login!",
                "email": email,
                "business_name": business_name,
                "city": city,
                "phone": phone
            }
        )

    # Validate password match
    if password != confirm_password:
        return templates.TemplateResponse(
            "vendor/register.html",
            {
                "request": request,
                "error": "As passwords não coincidem",
                "email": email,
                "business_name": business_name,
                "city": city,
                "phone": phone
            }
        )

    # Validate password strength
    is_valid, error_msg = validate_password_strength(password)
    if not is_valid:
        return templates.TemplateResponse(
            "vendor/register.html",
            {
                "request": request,
                "error": error_msg,
                "email": email,
                "business_name": business_name,
                "city": city,
                "phone": phone
            }
        )

    # Validate terms accepted
    if not terms:
        return templates.TemplateResponse(
            "vendor/register.html",
            {
                "request": request,
                "error": "Deves aceitar os Termos de Serviço para continuar",
                "email": email,
                "business_name": business_name,
                "city": city,
                "phone": phone,
                "nif": nif,
                "id_number": id_number
            }
        )

    # Validate NIF (9 digits)
    if not re.match(r'^\d{9}$', nif):
        return templates.TemplateResponse(
            "vendor/register.html",
            {
                "request": request,
                "error": "NIF deve ter 9 dígitos",
                "email": email,
                "business_name": business_name,
                "city": city,
                "phone": phone,
                "id_number": id_number
            }
        )

    # Hash password
    password_hash = pwd_context.hash(password)

    # Create vendor record
    new_vendor = models.Vendor(
        email=email,
        password_hash=password_hash,
        business_name=business_name,
        vendor_type=vendor_type,
        city=city,
        phone=phone,
        country="Portugal",  # Default
        verified=False,  # Will be verified after admin checks NIF/ID
        license_number=nif,  # Store NIF in license_number field
        created_at=datetime.utcnow()
    )

    db.add(new_vendor)
    db.commit()
    db.refresh(new_vendor)

    # Store ID number and verification info
    new_vendor.id_verification_photo = id_number  # Reuse field to store ID number instead
    new_vendor.id_verification_status = "pending"  # Pending manual verification
    db.commit()

    # Set session
    request.session["vendor_email"] = new_vendor.email

    # Redirect to dashboard with welcome message
    return RedirectResponse(url="/vendor/dashboard", status_code=303)


# ============================================================================
# LOGIN / LOGOUT
# ============================================================================

@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: Optional[str] = None):
    """Show login page."""
    return templates.TemplateResponse(
        "vendor/login.html",
        {"request": request, "error": error}
    )


@router.post("/login")
def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(None),  # Optional for backwards compatibility
    db: Session = Depends(get_db)
):
    """Process login form."""
    vendor = db.query(models.Vendor).filter(
        models.Vendor.email == email
    ).first()

    if not vendor:
        return templates.TemplateResponse(
            "vendor/login.html",
            {
                "request": request,
                "error": "Vendor not found with this email",
                "email": email
            }
        )

    # Verify password if provided (new vendors will have password_hash)
    if password and hasattr(vendor, 'password_hash') and vendor.password_hash:
        if not pwd_context.verify(password, vendor.password_hash):
            return templates.TemplateResponse(
                "vendor/login.html",
                {
                    "request": request,
                    "error": "Password incorreta",
                    "email": email
                }
            )

    # Set session
    request.session["vendor_email"] = vendor.email

    return RedirectResponse(url="/vendor/dashboard", status_code=303)


@router.get("/logout")
def logout(request: Request):
    """Logout vendor."""
    request.session.clear()
    return RedirectResponse(url="/vendor/login", status_code=303)


# ============================================================================
# DASHBOARD
# ============================================================================

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    """Show vendor dashboard."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Get bookings
    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor.id
    ).all()

    # Calculate stats
    total_bookings = len(bookings)
    pending = sum(1 for b in bookings if b.status == "pending")
    confirmed = sum(1 for b in bookings if b.status == "confirmed")
    completed = sum(1 for b in bookings if b.status == "completed")
    cancelled = sum(1 for b in bookings if b.status == "cancelled")

    stats = {
        "total_bookings": total_bookings,
        "pending": pending,
        "confirmed": confirmed,
        "completed": completed,
        "cancelled": cancelled
    }

    # Prepare bookings data with event info
    bookings_data = []
    for booking in bookings:
        event = db.query(models.Event).filter(
            models.Event.id == booking.event_id
        ).first()

        # Calculate payment status
        payment_status = "pending"
        if booking.deposit_paid and booking.balance_due == 0:
            payment_status = "paid"
        elif booking.deposit_paid:
            payment_status = "partial"

        # Get client info
        client_name = None
        client_email = None
        if event and event.client_profile:
            try:
                client_name = f"{event.client_profile.bride_name} & {event.client_profile.groom_name}" if event.client_profile.bride_name and event.client_profile.groom_name else event.client_profile.bride_name or event.client_profile.groom_name
                client_email = event.client_profile.email
            except:
                pass

        bookings_data.append({
            "id": booking.id,
            "event_id": booking.event_id,
            "event_name": event.name if event else "Unknown Event",
            "event_type": event.event_type if event else None,
            "event_date": event.event_date if event else None,
            "service_date": booking.service_date.isoformat() if booking.service_date else None,
            "booking_status": booking.status,
            "payment_status": payment_status,
            "quoted_price": booking.quoted_price or 0,
            "deposit_paid": booking.deposit_paid or 0,
            "balance_due": booking.balance_due or 0,
            "client_name": client_name,
            "client_email": client_email,
            "notes": booking.notes
        })

    # Chart data (simple by month)
    from collections import defaultdict
    monthly_counts = defaultdict(int)
    for booking in bookings:
        if booking.inquiry_date:
            month = booking.inquiry_date.strftime("%b")
            monthly_counts[month] += 1

    # Last 6 months
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    current_month = datetime.now().month
    last_6_months = [months[(current_month - 6 + i) % 12] for i in range(6)]

    chart_labels = last_6_months
    chart_data = [monthly_counts.get(m, 0) for m in last_6_months]

    # Generate Morning Briefing
    from datetime import date, timedelta

    # Time of day greeting
    hour = datetime.now().hour
    if hour < 12:
        time_of_day = "morning"
    elif hour < 18:
        time_of_day = "afternoon"
    else:
        time_of_day = "evening"

    # Current date
    current_date = datetime.now().strftime("%A, %B %d, %Y")

    # Today's tasks (events happening today)
    today = date.today()
    today_tasks = []
    for booking in bookings:
        if booking.service_date and booking.service_date.date() == today:
            event = db.query(models.Event).filter(models.Event.id == booking.event_id).first()
            event_name = event.name if event else "Event"
            time_str = booking.service_date.strftime("%H:%M") if booking.service_date else ""
            today_tasks.append(f" {time_str} - {event_name}")

    # Month snapshot (current month)
    first_day_of_month = datetime(today.year, today.month, 1)
    month_bookings_list = [b for b in bookings if b.inquiry_date and b.inquiry_date >= first_day_of_month]
    month_bookings_count = len(month_bookings_list)

    # Calculate month revenue
    month_revenue = sum(b.quoted_price or 0 for b in month_bookings_list if b.status in ["confirmed", "completed"]) / 100

    # Calculate revenue growth (compare with last month)
    last_month_start = (first_day_of_month - timedelta(days=1)).replace(day=1)
    last_month_bookings = [b for b in bookings if b.inquiry_date and last_month_start <= b.inquiry_date < first_day_of_month]
    last_month_revenue = sum(b.quoted_price or 0 for b in last_month_bookings if b.status in ["confirmed", "completed"]) / 100

    if last_month_revenue > 0:
        revenue_growth = int(((month_revenue - last_month_revenue) / last_month_revenue) * 100)
    else:
        revenue_growth = 0 if month_revenue == 0 else 100

    # Next payment (mock data for now - would integrate with real payment system)
    next_payment_date = "Friday"
    next_payment_amount = month_revenue * 0.85  # After 15% commission

    # Action needed
    action_needed = []

    # Check pending bookings > 24h old
    yesterday = datetime.now() - timedelta(hours=24)
    old_pending = [b for b in bookings if b.status == "pending" and b.inquiry_date and b.inquiry_date < yesterday]
    if old_pending:
        action_needed.append(f" {len(old_pending)} client{'s' if len(old_pending) > 1 else ''} waiting >24h for response")

    # Check incomplete profile
    completeness = vendor.calculate_profile_completeness()
    if completeness < 80:
        action_needed.append(f" Profile {completeness}% complete - Finish to get more bookings!")

    # Check upcoming events in next 3 days
    three_days = today + timedelta(days=3)
    upcoming = [b for b in bookings if b.service_date and today < b.service_date.date() <= three_days and b.status == "confirmed"]
    if upcoming:
        action_needed.append(f" {len(upcoming)} event{'s' if len(upcoming) > 1 else ''} in next 3 days - Prepare!")

    briefing = {
        "time_of_day": time_of_day,
        "current_date": current_date,
        "today_tasks": today_tasks[:5],  # Limit to 5
        "month_revenue": month_revenue,
        "revenue_growth": revenue_growth,
        "month_bookings": month_bookings_count,
        "next_payment_date": next_payment_date,
        "next_payment_amount": next_payment_amount,
        "action_needed": action_needed[:3]  # Limit to 3
    }

    return templates.TemplateResponse(
        "vendor/dashboard.html",
        {
            "request": request,
            "vendor": vendor,
            "stats": stats,
            "bookings": bookings_data,
            "chart_labels": chart_labels,
            "chart_data": chart_data,
            "briefing": briefing
        }
    )


# ============================================================================
# BOOKINGS
# ============================================================================

@router.get("/bookings", response_class=HTMLResponse)
def bookings_page(
    request: Request,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Show bookings list."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Get bookings
    query = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor.id
    )

    if status:
        query = query.filter(models.EventVendor.status == status)

    bookings = query.all()

    # Calculate stats for filter buttons
    all_bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor.id
    ).all()

    stats = {
        "total_bookings": len(all_bookings),
        "pending": sum(1 for b in all_bookings if b.status == "pending"),
        "confirmed": sum(1 for b in all_bookings if b.status == "confirmed"),
        "completed": sum(1 for b in all_bookings if b.status == "completed"),
        "cancelled": sum(1 for b in all_bookings if b.status == "cancelled")
    }

    # Prepare bookings data
    bookings_data = []
    for booking in bookings:
        event = db.query(models.Event).filter(
            models.Event.id == booking.event_id
        ).first()

        # Payment status
        payment_status = "pending"
        if booking.deposit_paid and booking.balance_due == 0:
            payment_status = "paid"
        elif booking.deposit_paid:
            payment_status = "partial"

        # Client info
        client_name = None
        client_email = None
        if event and event.client_profile:
            try:
                client_name = f"{event.client_profile.bride_name} & {event.client_profile.groom_name}" if event.client_profile.bride_name and event.client_profile.groom_name else event.client_profile.bride_name or event.client_profile.groom_name
                client_email = event.client_profile.email
            except:
                pass

        bookings_data.append({
            "id": booking.id,
            "event_id": booking.event_id,
            "event_name": event.name if event else "Unknown Event",
            "event_type": event.event_type if event else None,
            "event_date": event.event_date if event else None,
            "service_date": booking.service_date.isoformat() if booking.service_date else None,
            "booking_status": booking.status,
            "payment_status": payment_status,
            "quoted_price": booking.quoted_price or 0,
            "deposit_paid": booking.deposit_paid or 0,
            "balance_due": booking.balance_due or 0,
            "client_name": client_name,
            "client_email": client_email,
            "notes": booking.notes
        })

    return templates.TemplateResponse(
        "vendor/bookings.html",
        {
            "request": request,
            "vendor": vendor,
            "bookings": bookings_data,
            "stats": stats,
            "status_filter": status
        }
    )


# ============================================================================
# PROFILE
# ============================================================================

@router.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, db: Session = Depends(get_db)):
    """Show vendor profile page."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    return templates.TemplateResponse(
        "vendor/profile.html",
        {
            "request": request,
            "vendor": vendor
        }
    )


@router.post("/profile")
def profile_update(
    request: Request,
    business_name: str = Form(...),
    phone: Optional[str] = Form(None),
    whatsapp_number: Optional[str] = Form(None),
    website: Optional[str] = Form(None),
    instagram_handle: Optional[str] = Form(None),
    facebook_page: Optional[str] = Form(None),
    bio: Optional[str] = Form(None),
    tagline: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    country: Optional[str] = Form(None),
    base_rate: Optional[str] = Form(None),  # Accept as string to handle empty values
    years_experience: Optional[str] = Form(None),  # Accept as string to handle empty values
    services_offered: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Update vendor profile."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Update vendor - handle string fields with planner pattern
    vendor.business_name = business_name.strip() if business_name else vendor.business_name
    vendor.phone = phone.strip() if phone else None
    vendor.whatsapp_number = whatsapp_number.strip() if whatsapp_number else None
    vendor.website = website.strip() if website else None
    vendor.instagram_handle = instagram_handle.strip() if instagram_handle else None
    vendor.facebook_page = facebook_page.strip() if facebook_page else None
    vendor.bio = bio.strip() if bio else None
    vendor.tagline = tagline.strip() if tagline else None
    vendor.city = city.strip() if city else None
    vendor.country = country.strip() if country else None
    vendor.services_offered = services_offered.strip() if services_offered else None

    # Handle numeric fields - check for empty strings before conversion
    if base_rate and base_rate.strip():
        try:
            vendor.base_rate = int(float(base_rate) * 100)  # Convert to cents
        except (ValueError, TypeError):
            pass  # Keep existing value if conversion fails

    if years_experience and years_experience.strip():
        try:
            vendor.years_experience = int(years_experience)
        except (ValueError, TypeError):
            pass  # Keep existing value if conversion fails

    # Update profile completeness
    vendor.profile_completeness_pct = vendor.calculate_profile_completeness()

    db.commit()

    return templates.TemplateResponse(
        "vendor/profile.html",
        {
            "request": request,
            "vendor": vendor,
            "success": "Profile updated successfully!"
        }
    )


@router.post("/upload-portfolio")
async def upload_portfolio(
    request: Request,
    photos: List[UploadFile] = File(...),
    db: Session = Depends(get_db)
):
    """Upload portfolio photos for vendor."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "Not authenticated"}
        )

    # Validate file count
    if len(photos) > 10:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "Maximum 10 photos allowed"}
        )

    # Create upload directory if it doesn't exist
    upload_dir = Path("../frontend/static/uploads/portfolios")
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Load existing portfolio images
    existing_images = json.loads(vendor.portfolio_images) if vendor.portfolio_images else []

    uploaded_files = []
    for photo in photos:
        # Validate file type
        if not photo.content_type.startswith("image/"):
            continue

        # Validate file size (5MB max)
        contents = await photo.read()
        if len(contents) > 5 * 1024 * 1024:
            continue

        # Generate unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"vendor_{vendor.id}_{timestamp}_{photo.filename}"
        file_path = upload_dir / filename

        # Save file
        with open(file_path, "wb") as f:
            f.write(contents)

        # Add to uploaded files list
        uploaded_files.append(f"/static/uploads/portfolios/{filename}")

    # Update vendor portfolio_images
    existing_images.extend(uploaded_files)
    vendor.portfolio_images = json.dumps(existing_images[:10])  # Limit to 10 total

    # Update profile completeness
    vendor.profile_completeness_pct = vendor.calculate_profile_completeness()

    db.commit()

    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "uploaded": len(uploaded_files),
            "total": len(existing_images)
        }
    )


@router.post("/delete-portfolio-image")
async def delete_portfolio_image(
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a portfolio image from vendor's collection."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "Not authenticated"}
        )

    # Get image URL from request body
    body = await request.json()
    image_url = body.get("image_url")

    if not image_url:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "No image URL provided"}
        )

    # Load existing portfolio images
    existing_images = json.loads(vendor.portfolio_images) if vendor.portfolio_images else []

    # Remove image from list
    if image_url in existing_images:
        existing_images.remove(image_url)

        # Delete physical file
        try:
            file_path = Path(f"..{image_url}")  # Assuming URL is /static/uploads/...
            if file_path.exists():
                file_path.unlink()
        except Exception as e:
            print(f"Error deleting file: {e}")

        # Update vendor portfolio_images
        vendor.portfolio_images = json.dumps(existing_images)

        # Update profile completeness
        vendor.profile_completeness_pct = vendor.calculate_profile_completeness()

        db.commit()

        return JSONResponse(
            status_code=200,
            content={
                "success": True,
                "remaining": len(existing_images)
            }
        )
    else:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "Image not found"}
        )


# ============================================================================
# BOOKING ACTIONS
# ============================================================================

@router.post("/bookings/{booking_id}/accept")
def accept_booking(
    booking_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Accept a booking request."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    booking = db.query(models.EventVendor).filter(
        models.EventVendor.id == booking_id,
        models.EventVendor.vendor_id == vendor.id
    ).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.status = "confirmed"
    booking.confirmed_at = datetime.now()
    db.commit()

    # Create notification for booking confirmation
    event = db.query(models.Event).filter(models.Event.id == booking.event_id).first()
    notification = models.VendorNotification(
        vendor_id=vendor.id,
        title="Booking Confirmed",
        message=f"You confirmed booking for {event.name if event else 'an event'}",
        notification_type="booking_confirmed",
        booking_id=booking.id,
        event_id=booking.event_id,
        priority="normal",
        action_url=f"/vendor/bookings"
    )
    db.add(notification)
    db.commit()

    return RedirectResponse(url="/vendor/bookings?status=pending", status_code=303)


@router.post("/bookings/{booking_id}/reject")
def reject_booking(
    booking_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Reject a booking request."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    booking = db.query(models.EventVendor).filter(
        models.EventVendor.id == booking_id,
        models.EventVendor.vendor_id == vendor.id
    ).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.status = "cancelled"
    db.commit()

    # Create notification for booking cancellation
    event = db.query(models.Event).filter(models.Event.id == booking.event_id).first()
    notification = models.VendorNotification(
        vendor_id=vendor.id,
        title="Booking Cancelled",
        message=f"You cancelled booking for {event.name if event else 'an event'}",
        notification_type="booking_cancelled",
        booking_id=booking.id,
        event_id=booking.event_id,
        priority="normal",
        action_url=f"/vendor/bookings"
    )
    db.add(notification)
    db.commit()

    return RedirectResponse(url="/vendor/bookings?status=pending", status_code=303)


# ============================================================================
# EARNINGS / FINANCIAL STATISTICS
# ============================================================================

@router.get("/earnings", response_class=HTMLResponse)
def earnings_page(request: Request, db: Session = Depends(get_db)):
    """Show vendor earnings and financial statistics."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Get all bookings
    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor.id
    ).all()

    # Calculate earnings
    total_earnings = 0
    pending_earnings = 0
    paid_earnings = 0
    partial_earnings = 0
    this_month_earnings = 0

    # Get current month
    current_month = datetime.now().month
    current_year = datetime.now().year

    bookings_data = []
    for booking in bookings:
        event = db.query(models.Event).filter(
            models.Event.id == booking.event_id
        ).first()

        # Payment status
        payment_status = "pending"
        if booking.deposit_paid and booking.balance_due == 0:
            payment_status = "paid"
            paid_earnings += booking.quoted_price or 0
        elif booking.deposit_paid:
            payment_status = "partial"
            partial_earnings += booking.deposit_paid or 0
            pending_earnings += booking.balance_due or 0
        else:
            pending_earnings += booking.quoted_price or 0

        # Total earnings (confirmed or completed only)
        if booking.status in ["confirmed", "completed"]:
            total_earnings += booking.quoted_price or 0

            # This month earnings
            if booking.confirmed_at:
                if booking.confirmed_at.month == current_month and booking.confirmed_at.year == current_year:
                    this_month_earnings += booking.quoted_price or 0

        # Client info
        client_name = None
        if event and event.client_profile:
            try:
                client_name = f"{event.client_profile.bride_name} & {event.client_profile.groom_name}" if event.client_profile.bride_name and event.client_profile.groom_name else event.client_profile.bride_name or event.client_profile.groom_name
            except:
                pass

        bookings_data.append({
            "id": booking.id,
            "event_name": event.name if event else "Unknown Event",
            "event_date": event.event_date if event else None,
            "booking_status": booking.status,
            "payment_status": payment_status,
            "quoted_price": booking.quoted_price or 0,
            "deposit_paid": booking.deposit_paid or 0,
            "balance_due": booking.balance_due or 0,
            "client_name": client_name
        })

    # Calculate average
    confirmed_count = len([b for b in bookings if b.status in ["confirmed", "completed"]])
    average_booking = total_earnings // confirmed_count if confirmed_count > 0 else 0

    earnings_summary = {
        "total": total_earnings,
        "pending": pending_earnings,
        "paid": paid_earnings,
        "partial": partial_earnings,
        "average_booking": average_booking,
        "this_month": this_month_earnings
    }

    # Chart data (last 6 months)
    from collections import defaultdict
    monthly_revenue = defaultdict(int)

    for booking in bookings:
        if booking.status in ["confirmed", "completed"] and booking.confirmed_at:
            month_key = booking.confirmed_at.strftime("%b")
            monthly_revenue[month_key] += booking.quoted_price or 0

    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    last_6_months = [months[(current_month - 6 + i) % 12] for i in range(6)]

    chart_labels = last_6_months
    chart_data = [monthly_revenue.get(m, 0) for m in last_6_months]

    # Calculate insights
    # Best month
    best_month_revenue = 0
    best_month_name = "N/A"
    for month_name, revenue in monthly_revenue.items():
        if revenue > best_month_revenue:
            best_month_revenue = revenue
            best_month_name = month_name

    # Growth rate (current month vs last month)
    current_month_idx = (current_month - 1) % 12
    last_month_idx = (current_month - 2) % 12
    current_month_revenue = monthly_revenue.get(months[current_month_idx], 0)
    last_month_revenue = monthly_revenue.get(months[last_month_idx], 0)

    if last_month_revenue > 0:
        growth_rate = ((current_month_revenue - last_month_revenue) / last_month_revenue) * 100
    else:
        growth_rate = 0 if current_month_revenue == 0 else 100

    # Year projection (based on current monthly average)
    months_so_far = current_month
    avg_monthly = total_earnings // months_so_far if months_so_far > 0 else 0
    year_projection = avg_monthly * 12

    # Add to earnings summary
    earnings_summary["best_month_name"] = best_month_name
    earnings_summary["best_month_revenue"] = best_month_revenue
    earnings_summary["growth_rate"] = growth_rate
    earnings_summary["year_projection"] = year_projection

    return templates.TemplateResponse(
        "vendor/earnings.html",
        {
            "request": request,
            "vendor": vendor,
            "earnings": earnings_summary,
            "bookings": bookings_data,
            "chart_labels": chart_labels,
            "chart_data": chart_data
        }
    )


# ============================================================================
# PRICING & PACKAGES
# ============================================================================

@router.get("/pricing", response_class=HTMLResponse)
def pricing_page(request: Request, db: Session = Depends(get_db)):
    """Show vendor pricing and packages page."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Get all packages for this vendor
    packages = db.query(models.VendorPricingPackage).filter(
        models.VendorPricingPackage.vendor_id == vendor.id
    ).order_by(models.VendorPricingPackage.display_order, models.VendorPricingPackage.price).all()

    return templates.TemplateResponse(
        "vendor/pricing.html",
        {
            "request": request,
            "vendor": vendor,
            "packages": packages
        }
    )


@router.post("/pricing/base-rate")
def update_base_rate(
    request: Request,
    pricing_model: str = Form(...),
    base_rate: Optional[float] = Form(None),
    min_booking: Optional[float] = Form(None),
    max_capacity: Optional[int] = Form(None),
    db: Session = Depends(get_db)
):
    """Update vendor base pricing."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    vendor.pricing_model = pricing_model
    if base_rate is not None:
        vendor.base_rate = int(base_rate * 100)
    if min_booking is not None:
        vendor.min_booking = int(min_booking * 100)
    vendor.max_capacity = max_capacity

    db.commit()

    # Redirect back with success
    packages = db.query(models.VendorPricingPackage).filter(
        models.VendorPricingPackage.vendor_id == vendor.id
    ).order_by(models.VendorPricingPackage.display_order, models.VendorPricingPackage.price).all()

    return templates.TemplateResponse(
        "vendor/pricing.html",
        {
            "request": request,
            "vendor": vendor,
            "packages": packages,
            "success": "Base rate updated successfully!"
        }
    )


@router.post("/pricing/package/create")
def create_package(
    request: Request,
    name: str = Form(...),
    price: float = Form(...),
    pricing_unit: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    features: Optional[str] = Form(None),
    max_guests: Optional[int] = Form(None),
    is_active: int = Form(1),
    db: Session = Depends(get_db)
):
    """Create new pricing package."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    package = models.VendorPricingPackage(
        vendor_id=vendor.id,
        name=name,
        price=int(price * 100),
        pricing_unit=pricing_unit if pricing_unit else None,
        description=description,
        features=features,
        max_guests=max_guests,
        is_active=bool(is_active)
    )

    db.add(package)
    db.commit()

    return RedirectResponse(url="/vendor/pricing", status_code=303)


@router.post("/pricing/package/{package_id}/delete")
def delete_package(
    package_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete pricing package."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    package = db.query(models.VendorPricingPackage).filter(
        models.VendorPricingPackage.id == package_id,
        models.VendorPricingPackage.vendor_id == vendor.id
    ).first()

    if package:
        db.delete(package)
        db.commit()

    return RedirectResponse(url="/vendor/pricing", status_code=303)


# ============================================================================
# CALENDAR & AVAILABILITY
# ============================================================================

@router.get("/calendar", response_class=HTMLResponse)
def calendar_page(request: Request, db: Session = Depends(get_db)):
    """Show vendor calendar and availability."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Get upcoming events (confirmed bookings)
    upcoming_bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor.id,
        models.EventVendor.status.in_(["confirmed", "pending"])
    ).all()

    # Process upcoming events
    upcoming_events = []
    booked_dates = []
    pending_dates = []

    for booking in upcoming_bookings:
        event = db.query(models.Event).filter(models.Event.id == booking.event_id).first()
        if event:
            # Get client info
            client_name = None
            if event.client_profile:
                try:
                    client_name = f"{event.client_profile.bride_name} & {event.client_profile.groom_name}" if event.client_profile.bride_name and event.client_profile.groom_name else event.client_profile.bride_name or event.client_profile.groom_name
                except:
                    pass

            upcoming_events.append({
                "event_name": event.name,
                "event_date": event.event_date,
                "booking_status": booking.status,
                "quoted_price": booking.quoted_price or 0,
                "client_name": client_name
            })

            # Add to date lists
            if booking.status == "confirmed":
                booked_dates.append(event.event_date)
            elif booking.status == "pending":
                pending_dates.append(event.event_date)

    # Sort by date
    upcoming_events.sort(key=lambda x: x["event_date"])

    # Get blocked dates
    blocked_availability = db.query(models.VendorAvailability).filter(
        models.VendorAvailability.vendor_id == vendor.id,
        models.VendorAvailability.available == False
    ).all()

    blocked_dates = [av.date for av in blocked_availability]

    # Get custom calendar events
    custom_events = db.query(models.VendorCalendarEvent).filter(
        models.VendorCalendarEvent.vendor_id == vendor.id
    ).all()

    # Group custom events by date
    custom_events_by_date = {}
    for event in custom_events:
        if event.date not in custom_events_by_date:
            custom_events_by_date[event.date] = []
        custom_events_by_date[event.date].append({
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "time": event.time,
            "event_type": event.event_type,
            "is_all_day": event.is_all_day,
            "completed": event.completed,
            "added_by_ai": event.added_by_ai
        })

    # Stats
    import datetime
    current_month = datetime.datetime.now().month
    current_year = datetime.datetime.now().year

    upcoming_count = len([e for e in upcoming_events])
    this_month_count = len([e for e in upcoming_events if e["event_date"].startswith(f"{current_year}-{current_month:02d}")])
    blocked_days = len(blocked_dates)
    available_days = 30 - blocked_days - len(booked_dates)  # Simplified

    return templates.TemplateResponse(
        "vendor/calendar.html",
        {
            "request": request,
            "vendor": vendor,
            "upcoming_events": upcoming_events[:10],  # Limit to 10
            "upcoming_count": upcoming_count,
            "this_month_count": this_month_count,
            "blocked_days": blocked_days,
            "available_days": max(0, available_days),
            "booked_dates": booked_dates,
            "blocked_dates": blocked_dates,
            "pending_dates": pending_dates,
            "custom_events": custom_events_by_date,
            "current_month": datetime.datetime.now().strftime("%B %Y")
        }
    )


@router.post("/calendar/block")
def block_date(
    request: Request,
    date: str = Form(...),
    reason: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Block a date in vendor's calendar."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Check if date already blocked
    existing = db.query(models.VendorAvailability).filter(
        models.VendorAvailability.vendor_id == vendor.id,
        models.VendorAvailability.date == date
    ).first()

    if existing:
        existing.available = False
        existing.reason = reason
    else:
        availability = models.VendorAvailability(
            vendor_id=vendor.id,
            date=date,
            available=False,
            reason=reason
        )
        db.add(availability)

    db.commit()

    return RedirectResponse(url="/vendor/calendar", status_code=303)


@router.post("/calendar/events/add")
def add_calendar_event(
    request: Request,
    date: str = Form(...),
    time: Optional[str] = Form(None),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    event_type: Optional[str] = Form("reminder"),
    is_all_day: bool = Form(True),
    db: Session = Depends(get_db)
):
    """Add a custom event to vendor's calendar."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "Not authenticated"}
        )

    # Create new calendar event
    new_event = models.VendorCalendarEvent(
        vendor_id=vendor.id,
        date=date,
        time=time if not is_all_day else None,
        title=title,
        description=description,
        event_type=event_type,
        is_all_day=is_all_day,
        added_by_ai=False
    )

    db.add(new_event)
    db.commit()
    db.refresh(new_event)

    return JSONResponse(
        status_code=201,
        content={
            "success": True,
            "message": "Event added successfully",
            "event": {
                "id": new_event.id,
                "date": new_event.date,
                "title": new_event.title,
                "description": new_event.description,
                "event_type": new_event.event_type
            }
        }
    )


@router.get("/calendar/events/{date}")
def get_calendar_events_for_date(
    date: str,
    request: Request,
    db: Session = Depends(get_db)
):
    """Get all custom events for a specific date."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "Not authenticated"}
        )

    events = db.query(models.VendorCalendarEvent).filter(
        models.VendorCalendarEvent.vendor_id == vendor.id,
        models.VendorCalendarEvent.date == date
    ).order_by(models.VendorCalendarEvent.time).all()

    return JSONResponse(
        content={
            "success": True,
            "events": [
                {
                    "id": event.id,
                    "date": event.date,
                    "time": event.time,
                    "title": event.title,
                    "description": event.description,
                    "event_type": event.event_type,
                    "is_all_day": event.is_all_day,
                    "completed": event.completed,
                    "added_by_ai": event.added_by_ai
                }
                for event in events
            ]
        }
    )


@router.delete("/calendar/events/{event_id}")
def delete_calendar_event(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a custom calendar event."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "Not authenticated"}
        )

    event = db.query(models.VendorCalendarEvent).filter(
        models.VendorCalendarEvent.id == event_id,
        models.VendorCalendarEvent.vendor_id == vendor.id
    ).first()

    if not event:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "Event not found"}
        )

    db.delete(event)
    db.commit()

    return JSONResponse(
        content={"success": True, "message": "Event deleted"}
    )


@router.put("/calendar/events/{event_id}/complete")
def toggle_event_completion(
    event_id: int,
    request: Request,
    completed: bool = Form(...),
    db: Session = Depends(get_db)
):
    """Mark event as completed/uncompleted."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return JSONResponse(
            status_code=401,
            content={"success": False, "error": "Not authenticated"}
        )

    event = db.query(models.VendorCalendarEvent).filter(
        models.VendorCalendarEvent.id == event_id,
        models.VendorCalendarEvent.vendor_id == vendor.id
    ).first()

    if not event:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": "Event not found"}
        )

    event.completed = completed
    db.commit()

    return JSONResponse(
        content={"success": True, "message": f"Event marked as {'completed' if completed else 'incomplete'}"}
    )


# ============================================================================
# BOOKING DETAILS API
# ============================================================================

@router.get("/bookings/{booking_id}/details")
def get_booking_details(
    booking_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Get booking details for modal display."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        raise HTTPException(status_code=401, detail="Not authenticated")

    booking = db.query(models.EventVendor).filter(
        models.EventVendor.id == booking_id,
        models.EventVendor.vendor_id == vendor.id
    ).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    event = db.query(models.Event).filter(
        models.Event.id == booking.event_id
    ).first()

    # Payment status
    payment_status = "pending"
    if booking.deposit_paid and booking.balance_due == 0:
        payment_status = "paid"
    elif booking.deposit_paid:
        payment_status = "partial"

    # Client info
    client_name = None
    client_email = None
    if event and event.client_profile:
        try:
            client_name = f"{event.client_profile.bride_name} & {event.client_profile.groom_name}" if event.client_profile.bride_name and event.client_profile.groom_name else event.client_profile.bride_name or event.client_profile.groom_name
            client_email = event.client_profile.email
        except:
            pass

    return {
        "id": booking.id,
        "event_id": booking.event_id,
        "event_name": event.name if event else "Unknown Event",
        "event_type": event.event_type if event else None,
        "event_date": event.event_date if event else None,
        "service_date": booking.service_date.isoformat() if booking.service_date else None,
        "booking_status": booking.status,
        "payment_status": payment_status,
        "quoted_price": booking.quoted_price or 0,
        "deposit_paid": booking.deposit_paid or 0,
        "balance_due": booking.balance_due or 0,
        "client_name": client_name,
        "client_email": client_email,
        "notes": booking.notes,
        "service_type": booking.service_type
    }


# ===== NOTIFICATIONS =====

@router.get("/notifications")
def get_notifications(
    request: Request,
    unread_only: bool = False,
    db: Session = Depends(get_db)
):
    """Get vendor notifications (for API/JSON responses)."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        raise HTTPException(status_code=401, detail="Not authenticated")

    query = db.query(models.VendorNotification).filter(
        models.VendorNotification.vendor_id == vendor.id
    )

    if unread_only:
        query = query.filter(models.VendorNotification.is_read == False)

    notifications = query.order_by(models.VendorNotification.created_at.desc()).limit(50).all()

    return {
        "success": True,
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "type": n.notification_type,
                "priority": n.priority,
                "is_read": n.is_read,
                "action_url": n.action_url,
                "created_at": n.created_at.isoformat(),
                "read_at": n.read_at.isoformat() if n.read_at else None
            }
            for n in notifications
        ],
        "unread_count": db.query(models.VendorNotification).filter(
            models.VendorNotification.vendor_id == vendor.id,
            models.VendorNotification.is_read == False
        ).count()
    }


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Mark a notification as read."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        raise HTTPException(status_code=401, detail="Not authenticated")

    notification = db.query(models.VendorNotification).filter(
        models.VendorNotification.id == notification_id,
        models.VendorNotification.vendor_id == vendor.id
    ).first()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.commit()

    return {"success": True}


@router.post("/notifications/mark-all-read")
def mark_all_read(
    request: Request,
    db: Session = Depends(get_db)
):
    """Mark all notifications as read."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        raise HTTPException(status_code=401, detail="Not authenticated")

    db.query(models.VendorNotification).filter(
        models.VendorNotification.vendor_id == vendor.id,
        models.VendorNotification.is_read == False
    ).update({
        "is_read": True,
        "read_at": datetime.utcnow()
    })
    db.commit()

    return {"success": True}


@router.delete("/notifications/{notification_id}")
def delete_notification(
    notification_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete a notification."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        raise HTTPException(status_code=401, detail="Not authenticated")

    notification = db.query(models.VendorNotification).filter(
        models.VendorNotification.id == notification_id,
        models.VendorNotification.vendor_id == vendor.id
    ).first()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    db.delete(notification)
    db.commit()

    return {"success": True}


# ============================================================================
# OPPORTUNITIES
# ============================================================================

@router.get("/opportunities", response_class=HTMLResponse)
def opportunities_page(
    request: Request,
    event_type: Optional[str] = None,
    city: Optional[str] = None,
    budget: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Show available event opportunities for vendors."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Get all events that don't have this vendor booked yet
    # and are in "planning" status
    existing_bookings = db.query(models.EventVendor.event_id).filter(
        models.EventVendor.vendor_id == vendor.id
    ).all()
    booked_event_ids = [b[0] for b in existing_bookings]

    # Query events
    query = db.query(models.Event).filter(
        models.Event.id.notin_(booked_event_ids),
        models.Event.status == "planning"
    )

    # Apply filters
    if event_type:
        query = query.filter(models.Event.event_type == event_type)

    # Note: Event model doesn't have city filter, only venue_name
    # if city:
    #     query = query.filter(models.Event.venue_name.ilike(f"%{city}%"))

    events = query.order_by(models.Event.created_at.desc()).limit(20).all()

    # Calculate match scores and prepare opportunities
    from datetime import datetime, timedelta
    opportunities = []

    for event in events:
        # Calculate match score
        score = 0
        reasons = []

        # Location match - skip since Event doesn't have city/country
        # Give base points for all events
        score += 15

        # Vendor type match (25 points) - simplified for now
        score += 25

        # Budget alignment (20 points) - if vendor has base_rate
        if vendor.base_rate and event.budget:
            try:
                vendor_rate = vendor.base_rate / 100
                # Budget is stored as string, convert to float
                event_budget_val = float(event.budget) if isinstance(event.budget, str) else event.budget
                event_budget_per_vendor = event_budget_val / 5  # Assume 5 vendors
                if vendor_rate <= event_budget_per_vendor:
                    score += 20
                    reasons.append(f" Budget matches your rate")
                elif vendor_rate <= event_budget_per_vendor * 1.5:
                    score += 10
            except (ValueError, TypeError):
                pass

        # Event is soon (15 points for urgency)
        if event.event_date:
            try:
                event_dt = datetime.strptime(event.event_date, "%Y-%m-%d") if isinstance(event.event_date, str) else event.event_date
                days_until = (event_dt - datetime.now()).days
                if 7 <= days_until <= 30:
                    score += 15
                    reasons.append(f" Event in {days_until} days")
                elif 30 < days_until <= 90:
                    score += 10
            except:
                pass

        # Rating appropriate (10 points)
        if vendor.rating and vendor.rating >= 40:  # 4.0+ rating
            score += 10
            reasons.append(f" Your high rating ({vendor.rating/10:.1f}) is a great match")

        # Calculate time since posted
        posted_ago = "Just now"
        if event.created_at:
            delta = datetime.now() - event.created_at
            if delta.days > 0:
                posted_ago = f"{delta.days}d ago"
            elif delta.seconds >= 3600:
                posted_ago = f"{delta.seconds // 3600}h ago"
            else:
                posted_ago = f"{delta.seconds // 60}m ago"

        # Budget filter
        if budget and event.budget:
            try:
                event_budget_val = float(event.budget) if isinstance(event.budget, str) else event.budget
                if budget == "low" and event_budget_val > 500:
                    continue
                elif budget == "medium" and (event_budget_val < 500 or event_budget_val > 2000):
                    continue
                elif budget == "high" and event_budget_val < 2000:
                    continue
            except (ValueError, TypeError):
                pass

        # Convert budget to float if it's a string
        budget_numeric = None
        if event.budget:
            try:
                budget_numeric = float(event.budget) if isinstance(event.budget, str) else event.budget
            except (ValueError, TypeError):
                budget_numeric = None

        opportunities.append({
            "event_id": event.id,
            "event_name": event.name,
            "event_type": event.event_type,
            "event_date": event.event_date,
            "city": vendor.city,  # Use vendor city instead (Event doesn't have city)
            "country": vendor.country,  # Use vendor country
            "description": event.description,
            "guest_count": event.expected_guests,  # Event has expected_guests not guest_count
            "budget": budget_numeric,  # Convert to numeric
            "match_score": min(score, 100),  # Cap at 100
            "match_reasons": reasons[:3],  # Top 3 reasons
            "posted_ago": posted_ago
        })

    # Sort by match score
    opportunities.sort(key=lambda x: x["match_score"], reverse=True)

    return templates.TemplateResponse(
        "vendor/opportunities.html",
        {
            "request": request,
            "vendor": vendor,
            "opportunities": opportunities,
            "filters": {
                "event_type": event_type,
                "city": city,
                "budget": budget
            }
        }
    )


@router.post("/opportunities/{event_id}/express-interest")
def express_interest(
    event_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Vendor expresses interest in an event opportunity."""
    vendor = get_current_vendor(request, db)
    if not vendor:
        return RedirectResponse(url="/vendor/login", status_code=303)

    # Check if event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Check if already booked
    existing = db.query(models.EventVendor).filter(
        models.EventVendor.event_id == event_id,
        models.EventVendor.vendor_id == vendor.id
    ).first()

    if existing:
        return RedirectResponse(url="/vendor/opportunities?error=already_applied", status_code=303)

    # Create booking request with status "pending"
    booking = models.EventVendor(
        event_id=event_id,
        vendor_id=vendor.id,
        status="pending",
        quoted_price=vendor.base_rate or 0,
        inquiry_date=datetime.now()
    )
    db.add(booking)

    # Create notification for vendor
    notification = models.VendorNotification(
        vendor_id=vendor.id,
        title="Interest Submitted",
        message=f"You expressed interest in {event.name}. The event planner will review your profile.",
        notification_type="message",
        booking_id=None,
        event_id=event_id,
        priority="normal",
        action_url="/vendor/bookings?status=pending"
    )
    db.add(notification)

    db.commit()

    return RedirectResponse(url="/vendor/bookings?status=pending&success=interest_sent", status_code=303)
