"""Vendor Availability API - Calendar management for vendors."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta
from pydantic import BaseModel

from backend import models
from backend.database import get_db

router = APIRouter(prefix="/vendors/{vendor_id}/availability", tags=["Vendor Availability"])


# ============================================================================
# SCHEMAS
# ============================================================================

class AvailabilityUpdate(BaseModel):
    """Schema for updating availability."""
    date: str  # YYYY-MM-DD
    available: bool
    reason: Optional[str] = None


# ============================================================================
# ENDPOINTS
# ============================================================================

@router.get("/")
def get_vendor_availability(
    vendor_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Get vendor availability for a date range.

    Returns dictionary with dates as keys and availability info as values.
    Also includes bookings count for each date.
    """
    # Verify vendor exists
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Default to next 30 days if no range specified
    if not start_date:
        start_date = datetime.now().strftime("%Y-%m-%d")
    if not end_date:
        end_obj = datetime.strptime(start_date, "%Y-%m-%d") + timedelta(days=30)
        end_date = end_obj.strftime("%Y-%m-%d")

    # Get availability records
    availability_records = db.query(models.VendorAvailability).filter(
        models.VendorAvailability.vendor_id == vendor_id,
        models.VendorAvailability.date >= start_date,
        models.VendorAvailability.date <= end_date
    ).all()

    # Get bookings for the date range (confirmed or in_progress)
    bookings = db.query(models.VendorBooking).filter(
        models.VendorBooking.vendor_id == vendor_id,
        models.VendorBooking.service_date >= start_date,
        models.VendorBooking.service_date <= end_date,
        models.VendorBooking.booking_status.in_(["confirmed", "in_progress"])
    ).all()

    # Build response
    calendar = {}

    # Add availability records
    for record in availability_records:
        calendar[record.date] = {
            "available": record.available,
            "reason": record.reason,
            "bookings_count": 0,
            "updated_at": record.updated_at.isoformat() if record.updated_at else None
        }

    # Add booking counts
    for booking in bookings:
        if booking.service_date:
            date_str = booking.service_date[:10]  # Extract YYYY-MM-DD
            if date_str not in calendar:
                calendar[date_str] = {
                    "available": True,  # Default available
                    "reason": None,
                    "bookings_count": 0,
                    "updated_at": None
                }
            calendar[date_str]["bookings_count"] += 1

    return {
        "vendor_id": vendor_id,
        "start_date": start_date,
        "end_date": end_date,
        "calendar": calendar,
        "total_days": len(calendar)
    }


@router.post("/")
def set_vendor_availability(
    vendor_id: int,
    update: AvailabilityUpdate,
    db: Session = Depends(get_db)
):
    """
    Set vendor availability for a specific date.

    Creates or updates availability record.
    """
    # Verify vendor exists
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Check if record exists
    existing = db.query(models.VendorAvailability).filter(
        models.VendorAvailability.vendor_id == vendor_id,
        models.VendorAvailability.date == update.date
    ).first()

    if existing:
        # Update existing
        existing.available = update.available
        existing.reason = update.reason
        existing.updated_at = datetime.utcnow()
    else:
        # Create new
        new_record = models.VendorAvailability(
            vendor_id=vendor_id,
            date=update.date,
            available=update.available,
            reason=update.reason
        )
        db.add(new_record)

    db.commit()

    return {
        "success": True,
        "vendor_id": vendor_id,
        "date": update.date,
        "available": update.available,
        "reason": update.reason
    }


@router.post("/bulk")
def set_bulk_availability(
    vendor_id: int,
    start_date: str,
    end_date: str,
    available: bool,
    reason: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Set availability for a date range (bulk update).

    Useful for blocking out multiple days at once (e.g., vacation).
    """
    # Verify vendor exists
    vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    # Parse dates
    try:
        start_obj = datetime.strptime(start_date, "%Y-%m-%d")
        end_obj = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")

    if start_obj > end_obj:
        raise HTTPException(status_code=400, detail="Start date must be before end date")

    # Generate all dates in range
    current_date = start_obj
    dates_updated = 0

    while current_date <= end_obj:
        date_str = current_date.strftime("%Y-%m-%d")

        # Check if record exists
        existing = db.query(models.VendorAvailability).filter(
            models.VendorAvailability.vendor_id == vendor_id,
            models.VendorAvailability.date == date_str
        ).first()

        if existing:
            existing.available = available
            existing.reason = reason
            existing.updated_at = datetime.utcnow()
        else:
            new_record = models.VendorAvailability(
                vendor_id=vendor_id,
                date=date_str,
                available=available,
                reason=reason
            )
            db.add(new_record)

        dates_updated += 1
        current_date += timedelta(days=1)

    db.commit()

    return {
        "success": True,
        "vendor_id": vendor_id,
        "start_date": start_date,
        "end_date": end_date,
        "available": available,
        "dates_updated": dates_updated
    }
