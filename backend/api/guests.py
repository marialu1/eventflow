"""Guest management API endpoints."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
import csv
import io
from datetime import datetime

from backend import models, schemas
from backend.database import get_db

router = APIRouter(prefix="/guests", tags=["Guests"])


@router.post("/events/{event_id}/guests", response_model=schemas.GuestResponse, status_code=201)
def add_guest(
    event_id: int,
    guest_data: schemas.GuestCreate,
    db: Session = Depends(get_db)
):
    """
    Add a single guest to an event.

    - **event_id**: ID of the event
    - **guest_data**: Guest information (first_name required)
    - Returns: Created guest with RSVP token
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Generate unique RSVP token
    rsvp_token = models.Guest.generate_rsvp_token()

    # Create guest
    new_guest = models.Guest(
        event_id=event_id,
        rsvp_token=rsvp_token,
        **guest_data.dict()
    )

    db.add(new_guest)
    db.commit()
    db.refresh(new_guest)

    return new_guest


@router.get("/events/{event_id}/guests", response_model=List[schemas.GuestResponse])
def list_guests(
    event_id: int,
    rsvp_status: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List all guests for an event with optional filters.

    - **event_id**: ID of the event
    - **rsvp_status**: Filter by RSVP status (pending, confirmed, declined, tentative)
    - **category**: Filter by guest category (vip, family, friends, etc.)
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Build query
    query = db.query(models.Guest).filter(models.Guest.event_id == event_id)

    if rsvp_status:
        query = query.filter(models.Guest.rsvp_status == rsvp_status)
    if category:
        query = query.filter(models.Guest.category == category)

    guests = query.order_by(models.Guest.created_at.desc()).all()
    return guests


@router.get("/guests/{guest_id}", response_model=schemas.GuestResponse)
def get_guest(guest_id: int, db: Session = Depends(get_db)):
    """Get specific guest by ID."""
    guest = db.query(models.Guest).filter(models.Guest.id == guest_id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")
    return guest


@router.put("/guests/{guest_id}", response_model=schemas.GuestResponse)
def update_guest(
    guest_id: int,
    guest_data: schemas.GuestUpdate,
    db: Session = Depends(get_db)
):
    """Update guest information."""
    guest = db.query(models.Guest).filter(models.Guest.id == guest_id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")

    # Update fields
    for field, value in guest_data.dict(exclude_unset=True).items():
        setattr(guest, field, value)

    guest.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(guest)

    return guest


@router.delete("/guests/{guest_id}")
def delete_guest(guest_id: int, db: Session = Depends(get_db)):
    """Delete a guest."""
    guest = db.query(models.Guest).filter(models.Guest.id == guest_id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")

    db.delete(guest)
    db.commit()

    return {"message": "Guest deleted successfully", "id": guest_id}


@router.post("/events/{event_id}/guests/bulk-import")
def bulk_import_guests(
    event_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Import guests from CSV file.

    Expected CSV columns: first_name, last_name, email, phone, category, plus_ones_allowed
    - first_name is required
    - Other fields are optional
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Read CSV
    try:
        content = file.file.read()
        csv_data = csv.DictReader(io.StringIO(content.decode('utf-8')))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error reading CSV file: {str(e)}")

    guests_created = 0
    errors = []

    for row_num, row in enumerate(csv_data, start=2):  # Start at 2 (header is row 1)
        try:
            # Validate required field
            if not row.get('first_name'):
                errors.append(f"Row {row_num}: Missing required field 'first_name'")
                continue

            # Create guest
            guest = models.Guest(
                event_id=event_id,
                first_name=row['first_name'].strip(),
                last_name=row.get('last_name', '').strip() if row.get('last_name') else None,
                email=row.get('email', '').strip() if row.get('email') else None,
                phone=row.get('phone', '').strip() if row.get('phone') else None,
                category=row.get('category', 'guest').strip().lower(),
                plus_ones_allowed=int(row.get('plus_ones_allowed', 0)),
                rsvp_token=models.Guest.generate_rsvp_token()
            )

            db.add(guest)
            guests_created += 1

        except ValueError as e:
            errors.append(f"Row {row_num}: {str(e)}")
        except Exception as e:
            errors.append(f"Row {row_num}: Unexpected error - {str(e)}")

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    return {
        "guests_created": guests_created,
        "errors": errors,
        "total_rows_processed": guests_created + len(errors)
    }


@router.get("/events/{event_id}/guests/stats")
def get_guest_stats(event_id: int, db: Session = Depends(get_db)):
    """
    Get guest statistics for an event.

    Returns counts by RSVP status, category, and check-in status.
    """
    # Verify event exists
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Get all guests for the event
    guests = db.query(models.Guest).filter(models.Guest.event_id == event_id).all()

    # Calculate statistics
    total_guests = len(guests)
    rsvp_stats = {
        "pending": sum(1 for g in guests if g.rsvp_status == "pending"),
        "confirmed": sum(1 for g in guests if g.rsvp_status == "confirmed"),
        "declined": sum(1 for g in guests if g.rsvp_status == "declined"),
        "tentative": sum(1 for g in guests if g.rsvp_status == "tentative")
    }

    category_stats = {}
    for guest in guests:
        category = guest.category or "guest"
        category_stats[category] = category_stats.get(category, 0) + 1

    checked_in = sum(1 for g in guests if g.checked_in)
    total_plus_ones_allowed = sum(g.plus_ones_allowed for g in guests)
    total_plus_ones_confirmed = sum(g.plus_ones_confirmed for g in guests)

    return {
        "total_guests": total_guests,
        "rsvp_status": rsvp_stats,
        "by_category": category_stats,
        "checked_in": checked_in,
        "plus_ones_allowed": total_plus_ones_allowed,
        "plus_ones_confirmed": total_plus_ones_confirmed,
        "expected_attendance": rsvp_stats["confirmed"] + total_plus_ones_confirmed
    }


# Public RSVP endpoints (no authentication required)

@router.get("/rsvp/{rsvp_token}", response_model=schemas.GuestResponse)
def get_rsvp_details(rsvp_token: str, db: Session = Depends(get_db)):
    """
    Public endpoint: Get guest details by RSVP token.

    This allows guests to view their invitation without authentication.
    """
    guest = db.query(models.Guest).filter(models.Guest.rsvp_token == rsvp_token).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Invalid RSVP link")

    return guest


@router.post("/rsvp/{rsvp_token}")
def submit_rsvp(
    rsvp_token: str,
    rsvp_data: schemas.RSVPSubmission,
    db: Session = Depends(get_db)
):
    """
    Public endpoint: Submit RSVP response.

    Guests use their unique RSVP token to confirm/decline attendance.
    """
    guest = db.query(models.Guest).filter(models.Guest.rsvp_token == rsvp_token).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Invalid RSVP link")

    # Update guest RSVP
    guest.rsvp_status = rsvp_data.rsvp_status
    guest.plus_ones_confirmed = rsvp_data.plus_ones_confirmed or 0

    if rsvp_data.dietary_restrictions:
        guest.dietary_restrictions = rsvp_data.dietary_restrictions
    if rsvp_data.notes:
        guest.notes = rsvp_data.notes

    guest.updated_at = datetime.utcnow()
    db.commit()

    return {
        "message": "RSVP submitted successfully",
        "guest_name": f"{guest.first_name} {guest.last_name or ''}".strip(),
        "status": guest.rsvp_status
    }


@router.post("/guests/{guest_id}/check-in")
def check_in_guest(guest_id: int, db: Session = Depends(get_db)):
    """Mark guest as checked in at the event."""
    guest = db.query(models.Guest).filter(models.Guest.id == guest_id).first()
    if not guest:
        raise HTTPException(status_code=404, detail="Guest not found")

    if guest.checked_in:
        raise HTTPException(status_code=400, detail="Guest already checked in")

    guest.checked_in = True
    guest.checked_in_at = datetime.utcnow()
    guest.updated_at = datetime.utcnow()
    db.commit()

    return {
        "message": "Guest checked in successfully",
        "guest_name": f"{guest.first_name} {guest.last_name or ''}".strip(),
        "checked_in_at": guest.checked_in_at
    }
