"""Vendor Marketplace API - LinkedIn-style platform for event service providers."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from typing import List, Optional
from datetime import datetime

from backend import models, schemas
from backend.database import get_db

router = APIRouter(prefix="/vendors", tags=["Vendor Marketplace"])


# ============================================================================
# VENDOR REGISTRATION & PROFILE MANAGEMENT
# ============================================================================

@router.post("/register", response_model=schemas.VendorPublicProfile, status_code=201)
def register_vendor(
    vendor_data: schemas.VendorRegister,
    db: Session = Depends(get_db)
):
    """
    Register as a vendor on the marketplace.

    Creates a professional profile that event planners can discover and book.
    Similar to creating a LinkedIn profile but for event service providers.
    """
    # Check if email already registered
    existing = db.query(models.Vendor).filter(models.Vendor.email == vendor_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create vendor profile
    new_vendor = models.Vendor(
        **vendor_data.dict(exclude={'password'}),
        password_hash=vendor_data.password if vendor_data.password else None  # TODO: Hash password
    )

    db.add(new_vendor)
    db.commit()
    db.refresh(new_vendor)

    return new_vendor


@router.get("/{vendor_id}", response_model=schemas.VendorPublicProfile)
def get_vendor_profile(vendor_id: int, db: Session = Depends(get_db)):
    """
    Get vendor public profile.

    Increments profile views automatically (like LinkedIn profile views).
    """
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Increment profile views
    vendor.profile_views += 1
    vendor.last_active = datetime.utcnow()
    db.commit()

    return vendor


@router.put("/{vendor_id}", response_model=schemas.VendorPublicProfile)
def update_vendor_profile(
    vendor_id: int,
    profile_data: schemas.VendorProfileUpdate,
    db: Session = Depends(get_db)
):
    """
    Update vendor profile.

    Vendors can update their pricing, bio, services, etc.
    """
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Update fields
    for field, value in profile_data.dict(exclude_unset=True).items():
        setattr(vendor, field, value)

    vendor.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(vendor)

    return vendor


# ============================================================================
# MARKETPLACE SEARCH & DISCOVERY
# ============================================================================

@router.get("/", response_model=List[schemas.VendorSearchResult])
def search_vendors(
    vendor_type: Optional[str] = None,
    city: Optional[str] = None,
    min_price: Optional[int] = None,  # In cents
    max_price: Optional[int] = None,
    min_rating: Optional[int] = None,  # 0-50 scale
    verified_only: bool = False,
    available_only: bool = True,
    sort_by: str = Query("rating", enum=["rating", "price_low", "price_high", "reviews", "recent"]),
    limit: int = Query(50, le=100),
    db: Session = Depends(get_db)
):
    """
    Search and browse vendors in the marketplace.

    **Filters:**
    - `vendor_type`: photographer, caterer, dj, venue, etc.
    - `city`: Filter by location
    - `min_price`/`max_price`: Price range in cents
    - `min_rating`: Minimum rating (0-50 scale, e.g., 40 = 4.0 stars)
    - `verified_only`: Only show verified vendors
    - `available_only`: Only show vendors accepting bookings
    - `sort_by`: rating (default), price_low, price_high, reviews, recent

    **Similar to**: LinkedIn talent search, Thumbtack, Bark.com
    """
    query = db.query(models.Vendor)

    # Filters
    if vendor_type:
        query = query.filter(models.Vendor.vendor_type == vendor_type.lower())

    if city:
        query = query.filter(models.Vendor.city.ilike(f"%{city}%"))

    if min_price:
        query = query.filter(models.Vendor.base_rate >= min_price)

    if max_price:
        query = query.filter(models.Vendor.base_rate <= max_price)

    if min_rating:
        query = query.filter(models.Vendor.rating >= min_rating)

    if verified_only:
        query = query.filter(models.Vendor.verified == True)

    if available_only:
        query = query.filter(models.Vendor.available_for_booking == True)

    # Sorting
    if sort_by == "rating":
        query = query.order_by(models.Vendor.rating.desc())
    elif sort_by == "price_low":
        query = query.order_by(models.Vendor.base_rate.asc())
    elif sort_by == "price_high":
        query = query.order_by(models.Vendor.base_rate.desc())
    elif sort_by == "reviews":
        query = query.order_by(models.Vendor.total_reviews.desc())
    elif sort_by == "recent":
        query = query.order_by(models.Vendor.created_at.desc())

    vendors = query.limit(limit).all()
    return vendors


@router.get("/types/summary")
def get_vendor_types_summary(db: Session = Depends(get_db)):
    """
    Get summary of available vendors by type.

    Shows how many vendors are registered for each service type.
    Useful for marketplace homepage.
    """
    summary = db.query(
        models.Vendor.vendor_type,
        func.count(models.Vendor.id).label('count'),
        func.avg(models.Vendor.base_rate).label('avg_price')
    ).filter(
        models.Vendor.available_for_booking == True
    ).group_by(models.Vendor.vendor_type).all()

    return [
        {
            "vendor_type": row.vendor_type,
            "total_vendors": row.count,
            "average_price": int(row.avg_price) if row.avg_price else None
        }
        for row in summary
    ]


# ============================================================================
# EVENT PLANNER: BOOKING & INQUIRIES
# ============================================================================

@router.post("/events/{event_id}/vendors", response_model=schemas.EventVendorResponse, status_code=201)
def book_vendor_for_event(
    event_id: int,
    booking_data: schemas.EventVendorCreate,
    db: Session = Depends(get_db)
):
    """
    Inquire or book a vendor for your event.

    Event planners use this to:
    1. Send inquiry to vendor
    2. Vendor gets notified
    3. Vendor responds with quote
    4. Planner confirms booking
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Verify vendor exists and is available
    vendor = db.query(models.Vendor).filter(models.Vendor.id == booking_data.vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    if not vendor.available_for_booking:
        raise HTTPException(status_code=400, detail="Vendor is not accepting bookings")

    # Check for duplicate booking
    existing = db.query(models.EventVendor).filter(
        models.EventVendor.event_id == event_id,
        models.EventVendor.vendor_id == booking_data.vendor_id,
        models.EventVendor.status.in_(['inquiry', 'quoted', 'booked', 'paid'])
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="Already have an active inquiry/booking with this vendor")

    # Create booking/inquiry
    event_vendor = models.EventVendor(
        event_id=event_id,
        vendor_id=booking_data.vendor_id,
        service_type=booking_data.service_type,
        inquiry_message=booking_data.inquiry_message,
        status="inquiry"
    )

    db.add(event_vendor)

    # Update vendor stats
    vendor.inquiries_received += 1

    db.commit()
    db.refresh(event_vendor)

    return event_vendor


@router.get("/events/{event_id}/vendors", response_model=List[schemas.EventVendorResponse])
def list_event_vendors(event_id: int, db: Session = Depends(get_db)):
    """
    List all vendors for an event.

    Shows all inquiries, quotes, and bookings.
    """
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.event_id == event_id
    ).order_by(models.EventVendor.created_at.desc()).all()

    return bookings


@router.put("/events/{event_id}/vendors/{booking_id}", response_model=schemas.EventVendorResponse)
def update_vendor_booking(
    event_id: int,
    booking_id: int,
    update_data: schemas.EventVendorUpdate,
    db: Session = Depends(get_db)
):
    """
    Update vendor booking status/details.

    Use this to:
    - Accept vendor quote
    - Mark as paid
    - Upload contract
    - Complete service
    """
    booking = db.query(models.EventVendor).filter(
        models.EventVendor.id == booking_id,
        models.EventVendor.event_id == event_id
    ).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    # Update fields
    for field, value in update_data.dict(exclude_unset=True).items():
        setattr(booking, field, value)

    # Calculate balance due
    if booking.final_price and booking.deposit_paid:
        booking.balance_due = booking.final_price - booking.deposit_paid

    # Update vendor stats if completed
    if update_data.status == "completed" and booking.status != "completed":
        vendor = db.query(models.Vendor).filter(models.Vendor.id == booking.vendor_id).first()
        if vendor:
            vendor.total_events_completed += 1

    booking.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(booking)

    return booking


# ============================================================================
# BUDGET ESTIMATION (AI/Smart Feature)
# ============================================================================

@router.post("/estimate-budget")
def estimate_event_budget(
    estimation_request: schemas.BudgetEstimation,
    db: Session = Depends(get_db)
):
    """
    Get automatic budget estimation based on:
    - Event type
    - Guest count
    - Location
    - Services needed

    Analyzes marketplace vendor pricing to give realistic estimates.
    """
    estimates = {}
    total_estimated = 0

    for service_type in estimation_request.services_needed:
        # Query vendors of this type in the area
        query = db.query(
            func.avg(models.Vendor.base_rate).label('avg_price'),
            func.min(models.Vendor.base_rate).label('min_price'),
            func.max(models.Vendor.base_rate).label('max_price'),
            func.count(models.Vendor.id).label('vendor_count')
        ).filter(
            models.Vendor.vendor_type == service_type.lower(),
            models.Vendor.available_for_booking == True
        )

        if estimation_request.city:
            query = query.filter(models.Vendor.city.ilike(f"%{estimation_request.city}%"))

        result = query.first()

        if result and result.avg_price:
            avg = int(result.avg_price)

            # Adjust based on guest count (some services scale with guests)
            if service_type.lower() in ['caterer', 'venue']:
                # Per-person services
                estimated_cost = avg * estimation_request.guest_count
            else:
                # Flat rate services
                estimated_cost = avg

            estimates[service_type] = {
                "estimated_cost": estimated_cost,
                "min_cost": int(result.min_price) if result.min_price else None,
                "max_cost": int(result.max_price) if result.max_price else None,
                "available_vendors": result.vendor_count,
                "currency": "EUR"
            }

            total_estimated += estimated_cost
        else:
            estimates[service_type] = {
                "estimated_cost": None,
                "message": "No vendors found in this category/area",
                "available_vendors": 0
            }

    return {
        "total_estimated_budget": total_estimated,
        "currency": "EUR",
        "breakdown_by_service": estimates,
        "guest_count": estimation_request.guest_count,
        "note": "Estimates based on current marketplace vendor pricing"
    }


@router.get("/featured")
def get_featured_vendors(limit: int = Query(10, le=20), db: Session = Depends(get_db)):
    """
    Get featured/top vendors for marketplace homepage.

    Shows best-rated, most experienced vendors.
    """
    vendors = db.query(models.Vendor).filter(
        models.Vendor.available_for_booking == True,
        models.Vendor.verified == True
    ).order_by(
        models.Vendor.rating.desc(),
        models.Vendor.total_events_completed.desc()
    ).limit(limit).all()

    return [schemas.VendorSearchResult.from_orm(v) for v in vendors]


@router.get("/login/{email}", response_model=schemas.VendorPublicProfile)
def vendor_login_by_email(email: str, db: Session = Depends(get_db)):
    """
    Login vendor by email.

    Returns full vendor profile if found.
    """
    vendor = db.query(models.Vendor).filter(models.Vendor.email == email).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found with this email")

    # Update last active
    vendor.last_active = datetime.utcnow()
    db.commit()

    return vendor


@router.get("/{vendor_id}/earnings")
def get_vendor_earnings(vendor_id: int, db: Session = Depends(get_db)):
    """
    Get vendor earnings breakdown.

    Returns total earned, pending payments, and monthly totals.
    """
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Get all bookings
    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor_id
    ).all()

    # Calculate earnings
    total_earned = 0
    pending_payments = 0
    paid_this_month = 0

    current_month = datetime.utcnow().month
    current_year = datetime.utcnow().year

    for booking in bookings:
        price = booking.quoted_price or 0

        if booking.payment_status == "paid":
            total_earned += price
            # Check if paid this month
            if booking.service_date:
                service_date = datetime.fromisoformat(booking.service_date) if isinstance(booking.service_date, str) else booking.service_date
                if service_date.month == current_month and service_date.year == current_year:
                    paid_this_month += price

        elif booking.payment_status in ["pending", "partial"]:
            pending_payments += price

    return {
        "total_earned": total_earned / 100,  # Convert cents to euros
        "pending_payments": pending_payments / 100,
        "paid_this_month": paid_this_month / 100,
        "currency": vendor.currency or "EUR"
    }


@router.get("/{vendor_id}/analytics")
def get_vendor_analytics(vendor_id: int, db: Session = Depends(get_db)):
    """
    Get vendor analytics data for charts.

    Returns bookings by status, revenue trend, conversion rate, etc.
    """
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Get all bookings
    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor_id
    ).all()

    # Bookings by status
    bookings_by_status = {
        "pending": 0,
        "confirmed": 0,
        "completed": 0,
        "cancelled": 0
    }

    total_inquiries = len(bookings)
    total_confirmed = 0
    total_revenue = 0

    for booking in bookings:
        status = booking.booking_status
        if status in bookings_by_status:
            bookings_by_status[status] += 1

        if status in ["confirmed", "completed"]:
            total_confirmed += 1

        if booking.payment_status == "paid" and booking.quoted_price:
            total_revenue += booking.quoted_price

    # Calculate metrics
    conversion_rate = (total_confirmed / total_inquiries) if total_inquiries > 0 else 0
    avg_booking_value = (total_revenue / total_confirmed) if total_confirmed > 0 else 0

    return {
        "bookings_by_status": bookings_by_status,
        "conversion_rate": round(conversion_rate, 2),
        "avg_booking_value": round(avg_booking_value / 100, 2),  # Convert to euros
        "total_inquiries": total_inquiries,
        "total_confirmed": total_confirmed
    }


@router.post("/bookings/{booking_id}/accept")
def accept_booking(booking_id: int, db: Session = Depends(get_db)):
    """Quick accept booking request."""
    booking = db.query(models.EventVendor).filter(models.EventVendor.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.booking_status = "confirmed"
    booking.response_date = datetime.utcnow()
    db.commit()
    db.refresh(booking)

    return {"success": True, "booking_id": booking_id, "status": "confirmed"}


@router.post("/bookings/{booking_id}/decline")
def decline_booking(
    booking_id: int,
    reason: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Quick decline booking request."""
    booking = db.query(models.EventVendor).filter(models.EventVendor.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.booking_status = "cancelled"
    booking.response_date = datetime.utcnow()

    if reason:
        booking.vendor_response = reason

    db.commit()
    db.refresh(booking)

    return {"success": True, "booking_id": booking_id, "status": "cancelled"}


@router.get("/{vendor_id}/bookings")
def get_vendor_bookings(vendor_id: int, db: Session = Depends(get_db)):
    """Get all bookings for a specific vendor."""
    try:
        # Verify vendor exists
        vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
        if not vendor:
            raise HTTPException(status_code=404, detail="Vendor not found")

        # Get all bookings
        bookings = db.query(models.EventVendor).filter(
            models.EventVendor.vendor_id == vendor_id
        ).all()

        # If no bookings, return empty list
        if not bookings:
            return []

        # Format response
        result = []
        for booking in bookings:
            # Get event details
            event = db.query(models.Event).filter(models.Event.id == booking.event_id).first()

            # Calculate payment status from deposit and balance
            payment_status = "pending"
            if booking.deposit_paid and booking.balance_due == 0:
                payment_status = "paid"
            elif booking.deposit_paid:
                payment_status = "partial"

            # Get client info from ClientProfile if it exists
            client_name = None
            client_email = None
            if event and event.client_profile:
                try:
                    client_name = f"{event.client_profile.bride_name} & {event.client_profile.groom_name}" if event.client_profile.bride_name and event.client_profile.groom_name else event.client_profile.bride_name or event.client_profile.groom_name
                    client_email = event.client_profile.email
                except Exception:
                    pass

            result.append({
                "id": booking.id,
                "event_id": booking.event_id,
                "event_name": event.name if event else "Unknown Event",
                "event_type": event.event_type if event else None,
                "event_date": event.event_date if event else None,  # Already a string
                "service_date": booking.service_date.isoformat() if booking.service_date else None,
                "booking_status": booking.status,
                "payment_status": payment_status,
                "quoted_price": booking.quoted_price or 0,
                "deposit_paid": booking.deposit_paid or 0,
                "balance_due": booking.balance_due or 0,
                "booking_date": booking.inquiry_date.isoformat() if booking.inquiry_date else None,
                "response_date": booking.response_date.isoformat() if booking.response_date else None,
                "vendor_response": booking.vendor_response,
                "notes": booking.notes,
                "client_name": client_name,
                "client_email": client_email
            })

        return result
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_vendor_bookings: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{vendor_id}/stats")
def get_vendor_stats(vendor_id: int, db: Session = Depends(get_db)):
    """Get statistics for a specific vendor."""
    # Verify vendor exists
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Get bookings
    bookings = db.query(models.EventVendor).filter(
        models.EventVendor.vendor_id == vendor_id
    ).all()

    # Calculate stats
    total_bookings = len(bookings)
    pending = len([b for b in bookings if b.status == "pending"])
    confirmed = len([b for b in bookings if b.status == "confirmed"])
    completed = len([b for b in bookings if b.status == "completed"])
    cancelled = len([b for b in bookings if b.status == "cancelled"])

    return {
        "total_bookings": total_bookings,
        "pending": pending,
        "confirmed": confirmed,
        "completed": completed,
        "cancelled": cancelled,
        "rating": vendor.rating,
        "total_reviews": vendor.total_reviews,
        "total_events_completed": vendor.total_events_completed
    }
