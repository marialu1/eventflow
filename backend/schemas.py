"""Pydantic schemas for request/response validation."""
from pydantic import BaseModel, validator, EmailStr
from typing import Optional
from datetime import datetime


class EventBase(BaseModel):
    """Base schema for Event."""
    name: str
    event_date: str
    venue_name: Optional[str] = None
    event_type: Optional[str] = None
    
    @validator('name')
    def name_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Event name cannot be empty')
        return v.strip()
    
    @validator('event_type')
    def validate_event_type(cls, v):
        if v and v not in ['wedding', 'corporate', 'birthday', 'conference', 'party', 'other']:
            raise ValueError('Invalid event type')
        return v


class EventCreate(EventBase):
    """Schema for creating an event."""
    pass


class EventResponse(EventBase):
    """Schema for event response."""
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class EventUpdate(BaseModel):
    """Schema for updating an event."""
    name: Optional[str] = None
    event_date: Optional[str] = None
    venue_name: Optional[str] = None
    event_type: Optional[str] = None


# Guest Schemas

class GuestBase(BaseModel):
    """Base schema for Guest."""
    first_name: str
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    category: Optional[str] = "guest"
    plus_ones_allowed: Optional[int] = 0
    dietary_restrictions: Optional[str] = None
    notes: Optional[str] = None

    @validator('first_name')
    def first_name_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('First name cannot be empty')
        return v.strip()

    @validator('category')
    def validate_category(cls, v):
        valid_categories = ['guest', 'vip', 'family', 'friends', 'colleagues', 'vendor']
        if v and v.lower() not in valid_categories:
            raise ValueError(f'Category must be one of: {", ".join(valid_categories)}')
        return v.lower() if v else 'guest'

    @validator('plus_ones_allowed')
    def validate_plus_ones(cls, v):
        if v < 0:
            raise ValueError('Plus ones allowed cannot be negative')
        return v


class GuestCreate(GuestBase):
    """Schema for creating a guest."""
    pass


class GuestResponse(GuestBase):
    """Schema for guest response."""
    id: int
    event_id: int
    rsvp_status: str
    rsvp_token: str
    plus_ones_confirmed: int
    checked_in: bool
    checked_in_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class GuestUpdate(BaseModel):
    """Schema for updating a guest."""
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    category: Optional[str] = None
    plus_ones_allowed: Optional[int] = None
    dietary_restrictions: Optional[str] = None
    notes: Optional[str] = None
    rsvp_status: Optional[str] = None


class RSVPSubmission(BaseModel):
    """Schema for public RSVP submission (no auth required)."""
    rsvp_status: str  # confirmed, declined, tentative
    plus_ones_confirmed: Optional[int] = 0
    dietary_restrictions: Optional[str] = None
    notes: Optional[str] = None

    @validator('rsvp_status')
    def validate_rsvp_status(cls, v):
        valid_statuses = ['confirmed', 'declined', 'tentative']
        if v not in valid_statuses:
            raise ValueError(f'RSVP status must be one of: {", ".join(valid_statuses)}')
        return v


class GuestImportRow(BaseModel):
    """Schema for CSV import row."""
    first_name: str
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    category: Optional[str] = "guest"
    plus_ones_allowed: Optional[int] = 0


# Vendor Marketplace Schemas

class VendorBase(BaseModel):
    """Base schema for Vendor."""
    business_name: str
    email: EmailStr
    vendor_type: str
    phone: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = "Portugal"

    @validator('vendor_type')
    def validate_vendor_type(cls, v):
        valid_types = [
            'photographer', 'videographer', 'caterer', 'venue', 'dj', 'band',
            'florist', 'decorator', 'planner', 'makeup', 'hair', 'entertainment',
            'rentals', 'transportation', 'security', 'other'
        ]
        if v and v.lower() not in valid_types:
            raise ValueError(f'Vendor type must be one of: {", ".join(valid_types)}')
        return v.lower()


class VendorRegister(VendorBase):
    """Schema for vendor registration."""
    password: Optional[str] = None
    tagline: Optional[str] = None
    bio: Optional[str] = None
    years_experience: Optional[int] = None

    # Pricing
    pricing_model: Optional[str] = "per_event"
    base_rate: Optional[int] = None  # In cents
    min_booking: Optional[int] = None
    max_capacity: Optional[int] = None

    # Social proof (for migrating existing vendors with history)
    rating: Optional[int] = None  # 0-50 scale
    total_reviews: Optional[int] = None
    total_events_completed: Optional[int] = None

    # Verification
    verified: Optional[bool] = None
    insurance_verified: Optional[bool] = None

    @validator('password')
    def password_strength(cls, v):
        if v and len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        return v

    @validator('pricing_model')
    def validate_pricing_model(cls, v):
        if v and v not in ['per_event', 'hourly', 'per_person', 'package']:
            raise ValueError('Invalid pricing model')
        return v


class VendorProfileUpdate(BaseModel):
    """Schema for updating vendor profile."""
    business_name: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    city: Optional[str] = None
    bio: Optional[str] = None
    tagline: Optional[str] = None
    years_experience: Optional[int] = None

    # Pricing
    pricing_model: Optional[str] = None  # per_event, hourly, per_person, package
    base_rate: Optional[int] = None  # In cents
    min_booking: Optional[int] = None
    max_capacity: Optional[int] = None

    # Availability
    available_for_booking: Optional[bool] = None
    accepts_weekend_bookings: Optional[bool] = None
    advance_booking_days: Optional[int] = None

    # Portfolio & Services (JSON strings)
    services_offered: Optional[str] = None

    @validator('pricing_model')
    def validate_pricing_model(cls, v):
        if v and v not in ['per_event', 'hourly', 'per_person', 'package']:
            raise ValueError('Invalid pricing model')
        return v


class VendorPublicProfile(VendorBase):
    """Public vendor profile (what event planners see)."""
    id: int
    contact_person: Optional[str] = None
    website: Optional[str] = None
    address: Optional[str] = None
    bio: Optional[str] = None
    tagline: Optional[str] = None
    years_experience: Optional[int] = None

    # Pricing
    pricing_model: str
    base_rate: Optional[int] = None
    currency: str
    min_booking: Optional[int] = None
    max_capacity: Optional[int] = None

    # Social Proof
    rating: int
    total_reviews: int
    total_events_completed: int
    response_time_hours: Optional[int] = None

    # Verification
    verified: bool
    insurance_verified: bool

    # Platform Stats
    profile_views: int

    created_at: datetime

    class Config:
        from_attributes = True


class VendorSearchResult(BaseModel):
    """Simplified vendor info for search results."""
    id: int
    business_name: str
    vendor_type: str
    city: Optional[str] = None
    tagline: Optional[str] = None
    base_rate: Optional[int] = None
    currency: str
    rating: int
    total_reviews: int
    total_events_completed: int
    verified: bool
    available_for_booking: bool

    class Config:
        from_attributes = True


class EventVendorCreate(BaseModel):
    """Schema for booking/inquiring a vendor for an event."""
    vendor_id: int
    service_type: str
    inquiry_message: Optional[str] = None

    @validator('service_type')
    def service_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Service type cannot be empty')
        return v.strip()


class EventVendorUpdate(BaseModel):
    """Schema for updating vendor booking."""
    status: Optional[str] = None  # inquiry, quoted, booked, paid, completed, cancelled
    quoted_price: Optional[int] = None
    final_price: Optional[int] = None
    deposit_paid: Optional[int] = None
    contract_signed: Optional[bool] = None
    notes: Optional[str] = None

    @validator('status')
    def validate_status(cls, v):
        valid_statuses = ['inquiry', 'quoted', 'booked', 'paid', 'completed', 'cancelled']
        if v and v not in valid_statuses:
            raise ValueError(f'Status must be one of: {", ".join(valid_statuses)}')
        return v


class EventVendorResponse(BaseModel):
    """Schema for event vendor booking response."""
    id: int
    event_id: int
    vendor_id: int
    service_type: str
    status: str
    quoted_price: Optional[int] = None
    final_price: Optional[int] = None
    deposit_paid: int
    balance_due: int
    contract_signed: bool
    inquiry_message: Optional[str] = None
    vendor_response: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BudgetEstimation(BaseModel):
    """Schema for automatic budget estimation based on vendors."""
    event_type: str
    guest_count: int
    city: Optional[str] = None
    services_needed: list[str]  # List of vendor types needed


# ============================================================================
# TASK MANAGEMENT SCHEMAS
# ============================================================================

class TaskBase(BaseModel):
    """Base schema for Task."""
    title: str
    description: Optional[str] = None
    category: Optional[str] = None  # venue, catering, decor, guests, vendors, logistics
    priority: Optional[str] = "medium"  # low, medium, high, critical
    due_date: Optional[str] = None
    assigned_to: Optional[str] = None
    estimated_hours: Optional[int] = None
    notes: Optional[str] = None

    @validator('priority')
    def validate_priority(cls, v):
        valid = ['low', 'medium', 'high', 'critical']
        if v and v not in valid:
            raise ValueError(f'Priority must be one of: {", ".join(valid)}')
        return v

    @validator('category')
    def validate_category(cls, v):
        valid = ['venue', 'catering', 'decor', 'guests', 'vendors', 'logistics', 'budget', 'other']
        if v and v not in valid:
            raise ValueError(f'Category must be one of: {", ".join(valid)}')
        return v


class TaskCreate(TaskBase):
    """Schema for creating a task."""
    depends_on_task_id: Optional[int] = None


class TaskUpdate(BaseModel):
    """Schema for updating a task."""
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None  # todo, in_progress, completed, cancelled
    priority: Optional[str] = None
    category: Optional[str] = None
    due_date: Optional[str] = None
    assigned_to: Optional[str] = None
    actual_hours: Optional[int] = None
    notes: Optional[str] = None

    @validator('status')
    def validate_status(cls, v):
        valid = ['todo', 'in_progress', 'completed', 'cancelled']
        if v and v not in valid:
            raise ValueError(f'Status must be one of: {", ".join(valid)}')
        return v


class TaskResponse(TaskBase):
    """Schema for task response."""
    id: int
    event_id: int
    status: str
    completed_at: Optional[datetime] = None
    actual_hours: Optional[int] = None
    depends_on_task_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TaskTemplateBase(BaseModel):
    """Base schema for TaskTemplate."""
    event_type: str
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = "medium"
    days_before_event: Optional[int] = None
    sort_order: Optional[int] = 0


class TaskTemplateCreate(TaskTemplateBase):
    """Schema for creating a task template."""
    pass


class TaskTemplateResponse(TaskTemplateBase):
    """Schema for task template response."""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
