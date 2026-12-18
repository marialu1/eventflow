"""SQLAlchemy database models."""
from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Boolean, Text
from sqlalchemy.orm import relationship
from backend.database import Base
from datetime import datetime
import uuid


class Event(Base):
    """Event model with automatic validation and completion tracking."""
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    event_date = Column(String, nullable=False)  # Storing as string for simplicity (YYYY-MM-DD)
    event_time = Column(String, nullable=True)  # Event start time (HH:MM format)
    event_duration = Column(Integer, nullable=True)  # Event duration in minutes
    venue_name = Column(String, nullable=True)
    event_type = Column(String, nullable=True)  # wedding, corporate, birthday, etc.

    # Event details
    description = Column(Text, nullable=True)  # Event description and notes
    notes = Column(Text, nullable=True)  # Private planner notes (for Notas Gerais tab)
    expected_guests = Column(Integer, nullable=True)  # Expected number of guests
    budget = Column(Text, nullable=True)  # Budget as text to allow flexibility (will store as float-compatible string)
    currency = Column(String(3), default="EUR")  # Currency code (EUR, USD, GBP, etc.)

    # Event status and validation
    status = Column(String(20), default="planning")  # planning, ready, in_progress, completed, cancelled
    validation_enabled = Column(Boolean, default=True)  # Enable/disable automatic validation

    # Shareable link for clients/collaborators
    share_token = Column(String(255), unique=True, nullable=True, index=True)

    # Organizer/Planner (who manages this event)
    planner_id = Column(Integer, ForeignKey("planners.id"), nullable=True, index=True)

    # Validation thresholds (can be customized per event)
    min_task_completion_pct = Column(Integer, default=80)  # % of tasks that must be completed
    min_critical_tasks_pct = Column(Integer, default=100)  # % of critical tasks (default: all)
    min_rsvp_response_pct = Column(Integer, default=70)  # % of guests who responded
    require_all_vendors_confirmed = Column(Boolean, default=False)  # All vendors must be confirmed

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_validated_at = Column(DateTime, nullable=True)

    # Relationships
    planner = relationship("Planner", back_populates="events")
    guests = relationship("Guest", back_populates="event", cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="event", cascade="all, delete-orphan")
    client_profile = relationship("ClientProfile", back_populates="event", uselist=False, cascade="all, delete-orphan")
    client_requests = relationship("ClientRequest", back_populates="event", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Event(id={self.id}, name='{self.name}', date='{self.event_date}', status='{self.status}')>"

    @staticmethod
    def generate_share_token():
        """Generate a unique share token for event portal access."""
        return str(uuid.uuid4())


class Guest(Base):
    """Guest model for event attendees with RSVP tracking."""
    __tablename__ = "guests"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)

    # Personal information
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)

    # Guest categorization and RSVP
    category = Column(String(50), default="guest")  # VIP, family, friends, colleagues, vendor
    rsvp_status = Column(String(20), default="pending")  # pending, confirmed, declined, tentative
    rsvp_token = Column(String(255), unique=True, nullable=False, index=True)

    # Plus ones
    plus_ones_allowed = Column(Integer, default=0)
    plus_ones_confirmed = Column(Integer, default=0)

    # Additional details
    dietary_restrictions = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)

    # Check-in tracking
    checked_in = Column(Boolean, default=False)
    checked_in_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship to event
    event = relationship("Event", back_populates="guests")

    def __repr__(self):
        return f"<Guest(id={self.id}, name='{self.first_name} {self.last_name}', rsvp='{self.rsvp_status}')>"

    @staticmethod
    def generate_rsvp_token():
        """Generate a unique RSVP token."""
        return str(uuid.uuid4())


class Vendor(Base):
    """Vendor/Service Provider model - LinkedIn-style marketplace for event professionals."""
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)

    # Authentication (vendors can log in)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)  # Optional if they just list without login

    # Professional Profile (LinkedIn-style)
    business_name = Column(String(255), nullable=False)
    contact_person = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    whatsapp_number = Column(String(50), nullable=True)  # Direct communication
    website = Column(String(255), nullable=True)
    instagram_handle = Column(String(100), nullable=True)  # For portfolio import
    facebook_page = Column(String(255), nullable=True)

    # Location
    city = Column(String(100), nullable=True)
    country = Column(String(100), default="Portugal")
    address = Column(Text, nullable=True)

    # Professional Info
    vendor_type = Column(String(50), nullable=False, index=True)  # photographer, caterer, dj, venue, etc.
    bio = Column(Text, nullable=True)  # About the business
    years_experience = Column(Integer, nullable=True)
    tagline = Column(String(255), nullable=True)  # One-liner pitch

    # Pricing Structure
    pricing_model = Column(String(50), default="per_event")  # per_event, hourly, per_person, package
    base_rate = Column(Integer, nullable=True)  # Base price in cents (e.g., 50000 = €500)
    currency = Column(String(10), default="EUR")
    min_booking = Column(Integer, nullable=True)  # Minimum booking amount
    max_capacity = Column(Integer, nullable=True)  # Max guests they can serve (for caterers/venues)

    # Availability
    available_for_booking = Column(Boolean, default=True)
    accepts_weekend_bookings = Column(Boolean, default=True)
    advance_booking_days = Column(Integer, default=30)  # How far in advance they need

    # Social Proof
    rating = Column(Integer, default=0)  # 0-5 stars (stored as 0-50 for decimals)
    total_reviews = Column(Integer, default=0)
    total_events_completed = Column(Integer, default=0)
    response_time_hours = Column(Integer, nullable=True)  # Average response time

    # Portfolio (JSON array of image URLs)
    portfolio_images = Column(Text, nullable=True)  # JSON array of URLs
    services_offered = Column(Text, nullable=True)  # JSON array of services

    # Verification
    verified = Column(Boolean, default=False)
    insurance_verified = Column(Boolean, default=False)
    license_number = Column(String(100), nullable=True)

    # ID Verification (Zaask-style)
    id_verification_photo = Column(String(500), nullable=True)  # Path to uploaded ID photo
    id_verification_status = Column(String(20), default="none")  # none, pending, approved, rejected

    # Platform Stats
    profile_views = Column(Integer, default=0)
    inquiries_received = Column(Integer, default=0)
    last_active = Column(DateTime, nullable=True)

    # Onboarding & Profile Completeness
    onboarding_completed = Column(Boolean, default=False)
    profile_completeness_pct = Column(Integer, default=0)  # 0-100%

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    event_bookings = relationship("EventVendor", back_populates="vendor")

    def __repr__(self):
        return f"<Vendor(id={self.id}, name='{self.business_name}', type='{self.vendor_type}')>"

    @property
    def rating_display(self):
        """Convert rating to 0-5 scale."""
        return self.rating / 10 if self.rating else 0

    @property
    def price_display(self):
        """Convert price from cents to euros."""
        return self.base_rate / 100 if self.base_rate else 0

    def calculate_profile_completeness(self):
        """Calculate profile completeness percentage."""
        fields = {
            'business_name': 10,
            'email': 10,
            'phone': 5,
            'whatsapp_number': 5,
            'city': 5,
            'vendor_type': 10,
            'bio': 10,
            'tagline': 5,
            'base_rate': 10,
            'portfolio_images': 15,
            'website': 5,
            'instagram_handle': 5,
            'services_offered': 10,
            'years_experience': 5
        }

        score = 0
        for field, weight in fields.items():
            value = getattr(self, field, None)
            if value:
                if isinstance(value, str) and len(value) > 0:
                    score += weight
                elif isinstance(value, int) and value > 0:
                    score += weight
                elif value:  # For booleans, lists, etc
                    score += weight

        return min(score, 100)  # Cap at 100%


class EventVendor(Base):
    """Junction table linking events to vendors with booking details."""
    __tablename__ = "event_vendors"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)

    # Planner responsible for managing this booking
    managed_by_planner_id = Column(Integer, ForeignKey("planners.id"), nullable=True, index=True)

    # Booking Details
    service_type = Column(String(50), nullable=False)  # What service for this event
    status = Column(String(20), default="inquiry")  # inquiry, quoted, booked, paid, completed, cancelled

    # Pricing for this specific booking
    quoted_price = Column(Integer, nullable=True)  # In cents
    final_price = Column(Integer, nullable=True)
    deposit_paid = Column(Integer, default=0)
    balance_due = Column(Integer, default=0)

    # Contract & Docs
    contract_signed = Column(Boolean, default=False)
    contract_url = Column(Text, nullable=True)
    invoice_url = Column(Text, nullable=True)

    # Communication
    inquiry_message = Column(Text, nullable=True)
    vendor_response = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)

    # Dates
    inquiry_date = Column(DateTime, default=datetime.utcnow)
    response_date = Column(DateTime, nullable=True)
    booking_confirmed_date = Column(DateTime, nullable=True)
    service_date = Column(DateTime, nullable=True)

    # Review after event
    rating_given = Column(Integer, nullable=True)  # 0-50 (0-5 stars * 10)
    review_text = Column(Text, nullable=True)
    review_date = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    event = relationship("Event")
    vendor = relationship("Vendor", back_populates="event_bookings")
    managed_by = relationship("Planner", back_populates="managed_bookings")

    def __repr__(self):
        return f"<EventVendor(event={self.event_id}, vendor={self.vendor_id}, status='{self.status}')>"


class Task(Base):
    """Task/checklist model for event planning."""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)

    # Task details
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)  # venue, catering, decor, guests, vendors, logistics, etc.

    # Status and priority
    status = Column(String(20), default="todo")  # todo, in_progress, completed, cancelled
    priority = Column(String(20), default="medium")  # low, medium, high, critical

    # Scheduling
    due_date = Column(String, nullable=True)  # ISO date string
    completed_at = Column(DateTime, nullable=True)

    # Assignment (for team collaboration)
    assigned_to = Column(String(255), nullable=True)  # Email or name (legacy)
    assigned_to_planner_id = Column(Integer, ForeignKey("planners.id"), nullable=True, index=True)  # Proper FK

    # Dependencies
    depends_on_task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)

    # Progress tracking
    estimated_hours = Column(Integer, nullable=True)
    actual_hours = Column(Integer, nullable=True)

    # Notes
    notes = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    event = relationship("Event", back_populates="tasks")
    assigned_planner = relationship("Planner", back_populates="assigned_tasks")
    depends_on = relationship("Task", remote_side=[id], backref="blocked_tasks")

    def __repr__(self):
        return f"<Task(id={self.id}, title='{self.title}', status='{self.status}')>"


class TaskTemplate(Base):
    """Pre-defined task templates for different event types."""
    __tablename__ = "task_templates"

    id = Column(Integer, primary_key=True, index=True)

    # Template details
    event_type = Column(String(50), nullable=False, index=True)  # wedding, corporate, birthday, etc.
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)
    priority = Column(String(20), default="medium")

    # Timing (days before event)
    days_before_event = Column(Integer, nullable=True)

    # Order in checklist
    sort_order = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<TaskTemplate(event_type='{self.event_type}', title='{self.title}')>"


class ClientProfile(Base):
    """Client/Bride profile with preferences, goals, and requirements."""
    __tablename__ = "client_profiles"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, unique=True)

    # Client info
    client_name = Column(String(255), nullable=True)  # "Ana & Pedro" or "Sarah Johnson"
    client_email = Column(String(255), nullable=True)
    client_phone = Column(String(50), nullable=True)

    # Event vision & preferences
    event_vision = Column(Text, nullable=True)  # Long-form description of dream event
    style_preferences = Column(Text, nullable=True)  # JSON: {"colors": ["purple", "gold"], "theme": "romantic"}
    must_haves = Column(Text, nullable=True)  # Critical requirements
    nice_to_haves = Column(Text, nullable=True)  # Wishlist items
    deal_breakers = Column(Text, nullable=True)  # Absolute nos

    # Budget & logistics
    budget_min = Column(Integer, nullable=True)  # In cents
    budget_max = Column(Integer, nullable=True)  # In cents
    guest_count_target = Column(Integer, nullable=True)
    accessibility_requirements = Column(Text, nullable=True)

    # Mood board & inspiration
    inspiration_links = Column(Text, nullable=True)  # JSON array of URLs
    pinterest_board = Column(String(500), nullable=True)
    reference_images = Column(Text, nullable=True)  # JSON array of image URLs

    # Communication preferences
    preferred_contact_method = Column(String(50), default="email")  # email, phone, whatsapp
    timezone = Column(String(50), nullable=True)
    language = Column(String(10), default="en")  # pt, en, es, etc.

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    event = relationship("Event", back_populates="client_profile")

    def __repr__(self):
        return f"<ClientProfile(event_id={self.event_id}, client='{self.client_name}')>"


class ClientRequest(Base):
    """Client requests/suggestions with automatic resolution tracking."""
    __tablename__ = "client_requests"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)

    # Request details
    request_type = Column(String(50), nullable=False)  # vendor, guest, task, preference, question, general
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    original_message = Column(Text, nullable=True)  # Raw client input

    # Structured data (extracted by AI)
    structured_data = Column(Text, nullable=True)  # JSON with extracted entities

    # Status & resolution
    status = Column(String(20), default="pending")  # pending, in_progress, auto_resolved, manually_resolved, rejected
    priority = Column(String(20), default="medium")  # low, medium, high, urgent

    # Auto-resolution logic
    auto_resolvable = Column(Boolean, default=False)
    resolution_condition = Column(Text, nullable=True)  # JSON: {"type": "vendor_booked", "vendor_type": "photographer"}
    auto_resolved_at = Column(DateTime, nullable=True)
    auto_resolved_by = Column(String(100), nullable=True)  # Which action triggered resolution

    # Manual resolution
    resolved_by_planner = Column(String(255), nullable=True)  # Planner email/name
    resolved_at = Column(DateTime, nullable=True)
    resolution_notes = Column(Text, nullable=True)
    planner_response = Column(Text, nullable=True)

    # Linked entities (what was created/updated to resolve this)
    linked_task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    linked_vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=True)
    linked_guest_id = Column(Integer, ForeignKey("guests.id"), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    event = relationship("Event", back_populates="client_requests")
    linked_task = relationship("Task", foreign_keys=[linked_task_id])

    def __repr__(self):
        return f"<ClientRequest(id={self.id}, type='{self.request_type}', status='{self.status}')>"

    def check_auto_resolution(self, db):
        """
        Check if this request can be auto-resolved based on current state.

        Auto-resolution conditions:
        - Vendor request → Vendor of that type booked & confirmed
        - Guest request → Guest added to list
        - Task request → Task created
        - Preference change → Profile updated
        - Question → Answer provided by planner
        """
        if not self.auto_resolvable or self.status in ["auto_resolved", "manually_resolved", "rejected"]:
            return False

        if not self.resolution_condition:
            return False

        import json
        try:
            condition = json.loads(self.resolution_condition)
        except:
            return False

        condition_type = condition.get("type")

        # Vendor booking condition
        if condition_type == "vendor_booked":
            from models import EventVendor, Vendor
            vendor_type = condition.get("vendor_type")

            # Check if vendor of this type is booked and confirmed
            vendor_booking = db.query(EventVendor).join(Vendor).filter(
                EventVendor.event_id == self.event_id,
                Vendor.vendor_type == vendor_type,
                EventVendor.status.in_(["confirmed", "booked"])
            ).first()

            if vendor_booking:
                self.status = "auto_resolved"
                self.auto_resolved_at = datetime.utcnow()
                self.auto_resolved_by = f"vendor_booking_{vendor_booking.id}"
                self.linked_vendor_id = vendor_booking.vendor_id
                return True

        # Task created condition
        elif condition_type == "task_created":
            task_title_contains = condition.get("title_contains")

            # Check if task with matching title exists
            matching_task = db.query(Task).filter(
                Task.event_id == self.event_id,
                Task.title.ilike(f"%{task_title_contains}%")
            ).first()

            if matching_task:
                self.status = "auto_resolved"
                self.auto_resolved_at = datetime.utcnow()
                self.auto_resolved_by = f"task_created_{matching_task.id}"
                self.linked_task_id = matching_task.id
                return True

        # Guest added condition
        elif condition_type == "guest_added":
            guest_email = condition.get("email")

            # Check if guest with email exists
            matching_guest = db.query(Guest).filter(
                Guest.event_id == self.event_id,
                Guest.email == guest_email
            ).first()

            if matching_guest:
                self.status = "auto_resolved"
                self.auto_resolved_at = datetime.utcnow()
                self.auto_resolved_by = f"guest_added_{matching_guest.id}"
                self.linked_guest_id = matching_guest.id
                return True

        # Profile updated condition
        elif condition_type == "profile_updated":
            field_name = condition.get("field")

            # Check if profile field has been updated
            profile = db.query(ClientProfile).filter(
                ClientProfile.event_id == self.event_id
            ).first()

            if profile and getattr(profile, field_name, None):
                self.status = "auto_resolved"
                self.auto_resolved_at = datetime.utcnow()
                self.auto_resolved_by = f"profile_updated_{field_name}"
                return True

        return False


class StatusChange(Base):
    """Audit log for tracking all status changes across entities."""
    __tablename__ = "status_changes"

    id = Column(Integer, primary_key=True, index=True)

    # What entity changed?
    entity_type = Column(String(50), nullable=False)  # event, task, vendor_booking, guest
    entity_id = Column(Integer, nullable=False)  # ID of the entity

    # What changed?
    field_name = Column(String(100), nullable=False)  # status, rsvp_status, etc.
    old_value = Column(String(255), nullable=True)
    new_value = Column(String(255), nullable=False)

    # Who changed it?
    changed_by = Column(String(255), nullable=True)  # planner, system, client, telegram_bot
    change_source = Column(String(100), nullable=True)  # web, telegram, api, auto

    # When?
    changed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Optional context
    notes = Column(Text, nullable=True)
    related_event_id = Column(Integer, ForeignKey("events.id"), nullable=True)

    def __repr__(self):
        return f"<StatusChange({self.entity_type}#{self.entity_id}: {self.field_name} {self.old_value}→{self.new_value})>"


class VendorAvailability(Base):
    """Vendor availability calendar."""
    __tablename__ = "vendor_availability"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False, index=True)
    date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD format
    available = Column(Boolean, default=True)  # True = available, False = unavailable/booked
    reason = Column(String(255), nullable=True)  # "Booked", "Personal", "Holiday", etc.
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<VendorAvailability(vendor_id={self.vendor_id}, date='{self.date}', available={self.available})>"


class VendorCalendarEvent(Base):
    """Vendor custom calendar events (reminders, notes, tasks)."""
    __tablename__ = "vendor_calendar_events"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False, index=True)
    date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD format
    time = Column(String(5), nullable=True)  # HH:MM format (optional)

    # Event Details
    title = Column(String(255), nullable=False)  # Short title
    description = Column(Text, nullable=True)  # Detailed notes
    event_type = Column(String(50), nullable=True)  # "meeting", "reminder", "task", "consultation", etc.

    # Auto-added by Caroline
    added_by_ai = Column(Boolean, default=False)  # True if Caroline added it
    ai_conversation_id = Column(String(100), nullable=True)  # Reference to Telegram conversation

    # Status
    completed = Column(Boolean, default=False)
    is_all_day = Column(Boolean, default=True)  # True if no specific time

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<VendorCalendarEvent(vendor_id={self.vendor_id}, date='{self.date}', title='{self.title}')>"


class VendorPricingPackage(Base):
    """Vendor pricing packages/tiers for service offerings."""
    __tablename__ = "vendor_pricing_packages"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)

    # Package Details
    name = Column(String(255), nullable=False)  # e.g., "Basic", "Premium", "Platinum"
    description = Column(Text, nullable=True)
    price = Column(Integer, nullable=False)  # In cents
    pricing_unit = Column(String(50), nullable=True)  # e.g., "hour", "person", "day", null for one-time

    # Package Features
    features = Column(Text, nullable=True)  # Comma-separated list or JSON
    max_guests = Column(Integer, nullable=True)  # Max capacity for this package
    duration_hours = Column(Integer, nullable=True)  # Duration included

    # Visibility
    is_active = Column(Boolean, default=True)
    display_order = Column(Integer, default=0)  # For sorting packages

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<VendorPricingPackage(id={self.id}, vendor={self.vendor_id}, name='{self.name}', price={self.price})>"


class VendorNotification(Base):
    """Notifications and alerts for vendors."""
    __tablename__ = "vendor_notifications"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)

    # Notification Details
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(50), nullable=False)  # new_booking, booking_confirmed, booking_cancelled, payment_received, upcoming_event, message

    # Reference to related entity (optional)
    booking_id = Column(Integer, ForeignKey("event_vendors.id", ondelete="CASCADE"), nullable=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=True)

    # Status
    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime, nullable=True)

    # Priority
    priority = Column(String(20), default="normal")  # low, normal, high, urgent

    # Action URL (optional - where to redirect when clicked)
    action_url = Column(String(500), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<VendorNotification(id={self.id}, vendor={self.vendor_id}, type='{self.notification_type}', read={self.is_read})>"


class VendorFAQ(Base):
    """FAQ database for vendor knowledge base and auto-reply bot."""
    __tablename__ = "vendor_faqs"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)

    # FAQ Content
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    category = Column(String(100), nullable=True)  # pricing, availability, services, policies, etc.

    # Usage tracking
    times_used = Column(Integer, default=0)
    last_used_at = Column(DateTime, nullable=True)

    # Auto-reply settings
    enabled_for_auto_reply = Column(Boolean, default=True)
    confidence_threshold = Column(Integer, default=75)  # 0-100, minimum similarity to trigger auto-reply

    # SEO/Keywords for better matching
    keywords = Column(Text, nullable=True)  # Comma-separated keywords

    # Status
    is_active = Column(Boolean, default=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    vendor = relationship("Vendor")

    def __repr__(self):
        return f"<VendorFAQ(id={self.id}, vendor={self.vendor_id}, question='{self.question[:50]}...')>"


class ClientInquiry(Base):
    """Client inquiries/messages sent to vendors."""
    __tablename__ = "client_inquiries"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="SET NULL"), nullable=True)

    # Client Info
    client_name = Column(String(255), nullable=False)
    client_email = Column(String(255), nullable=False)
    client_phone = Column(String(50), nullable=True)

    # Inquiry Details
    subject = Column(String(500), nullable=True)
    message = Column(Text, nullable=False)
    event_type = Column(String(100), nullable=True)
    event_date = Column(String, nullable=True)
    estimated_budget = Column(Integer, nullable=True)  # In cents
    guest_count = Column(Integer, nullable=True)

    # Response tracking
    status = Column(String(50), default="new")  # new, auto_replied, vendor_replied, converted, rejected
    auto_reply_sent = Column(Boolean, default=False)
    auto_reply_text = Column(Text, nullable=True)
    auto_reply_sent_at = Column(DateTime, nullable=True)
    matched_faq_id = Column(Integer, ForeignKey("vendor_faqs.id", ondelete="SET NULL"), nullable=True)

    # Vendor response
    vendor_replied = Column(Boolean, default=False)
    vendor_reply_text = Column(Text, nullable=True)
    vendor_replied_at = Column(DateTime, nullable=True)

    # Conversion tracking
    converted_to_booking = Column(Boolean, default=False)
    booking_id = Column(Integer, ForeignKey("event_vendors.id", ondelete="SET NULL"), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    vendor = relationship("Vendor")
    matched_faq = relationship("VendorFAQ", foreign_keys=[matched_faq_id])

    def __repr__(self):
        return f"<ClientInquiry(id={self.id}, vendor={self.vendor_id}, client='{self.client_name}', status='{self.status}')>"


class AIProposal(Base):
    """AI-generated proposals for vendor bookings."""
    __tablename__ = "ai_proposals"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    inquiry_id = Column(Integer, ForeignKey("client_inquiries.id", ondelete="CASCADE"), nullable=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="SET NULL"), nullable=True)

    # Proposal Content
    title = Column(String(500), nullable=False)
    proposal_text = Column(Text, nullable=False)  # Full markdown/HTML proposal
    summary = Column(Text, nullable=True)  # Executive summary

    # Pricing
    quoted_price = Column(Integer, nullable=False)  # In cents
    breakdown = Column(Text, nullable=True)  # JSON: line items with prices

    # AI Generation metadata
    generated_by = Column(String(100), default="ai")  # ai, vendor, hybrid
    ai_model = Column(String(100), nullable=True)  # e.g., "groq/mixtral-8x7b"
    generation_time_ms = Column(Integer, nullable=True)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)

    # Vendor customization
    vendor_edited = Column(Boolean, default=False)
    vendor_edit_notes = Column(Text, nullable=True)

    # Status
    status = Column(String(50), default="draft")  # draft, sent, viewed, accepted, rejected
    sent_at = Column(DateTime, nullable=True)
    viewed_at = Column(DateTime, nullable=True)
    client_feedback = Column(Text, nullable=True)

    # Conversion
    converted_to_booking = Column(Boolean, default=False)
    booking_id = Column(Integer, ForeignKey("event_vendors.id", ondelete="SET NULL"), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    vendor = relationship("Vendor")
    inquiry = relationship("ClientInquiry", foreign_keys=[inquiry_id])

    def __repr__(self):
        return f"<AIProposal(id={self.id}, vendor={self.vendor_id}, title='{self.title[:50]}...', status='{self.status}')>"


class PricingRecommendation(Base):
    """AI-powered dynamic pricing recommendations for vendors."""
    __tablename__ = "pricing_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)

    # Event context
    event_type = Column(String(100), nullable=False)
    event_date = Column(String, nullable=True)
    guest_count = Column(Integer, nullable=True)
    city = Column(String(100), nullable=True)
    season = Column(String(20), nullable=True)  # spring, summer, fall, winter
    day_of_week = Column(String(20), nullable=True)  # monday-sunday

    # Current vendor pricing
    vendor_base_rate = Column(Integer, nullable=False)  # In cents

    # AI recommendation
    recommended_price = Column(Integer, nullable=False)  # In cents
    price_adjustment_pct = Column(Integer, nullable=False)  # +/- percentage from base rate
    confidence_score = Column(Integer, nullable=False)  # 0-100

    # Reasoning
    reasoning = Column(Text, nullable=True)  # Human-readable explanation
    factors = Column(Text, nullable=True)  # JSON: {"demand": "high", "seasonality": 1.2, "competition": 0.9}

    # Market intelligence
    market_avg_price = Column(Integer, nullable=True)  # In cents
    competitor_count = Column(Integer, nullable=True)
    demand_level = Column(String(20), nullable=True)  # low, medium, high, very_high

    # Vendor action
    accepted = Column(Boolean, default=False)
    rejected = Column(Boolean, default=False)
    vendor_feedback = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)  # Recommendation validity period

    # Relationship
    vendor = relationship("Vendor")

    def __repr__(self):
        return f"<PricingRecommendation(id={self.id}, vendor={self.vendor_id}, event='{self.event_type}', rec_price={self.recommended_price})>"


class Planner(Base):
    """Event planner/organizer model with Telegram integration."""
    __tablename__ = "planners"

    id = Column(Integer, primary_key=True, index=True)

    # Authentication & Profile
    name = Column(String(255), nullable=True)  # Can be NULL initially, filled in profile setup
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)  # Optional for now (simple auth)

    # Contact Info
    phone = Column(String(50), nullable=True)  # For Telegram registration

    # Telegram Integration
    telegram_chat_id = Column(String(100), nullable=True, unique=True)  # Telegram user chat ID
    telegram_username = Column(String(100), nullable=True)  # @username
    telegram_verified = Column(Boolean, default=False)  # Whether they completed Telegram setup
    telegram_notifications_enabled = Column(Boolean, default=True)  # Can disable notifications

    # Professional Info (DEPRECATED - moved to PlannerProfile)
    company_name = Column(String(255), nullable=True)
    bio = Column(Text, nullable=True)
    profile_image_url = Column(String(500), nullable=True)

    # Settings & Preferences
    language = Column(String(10), default="pt")  # pt, en, es, etc.
    timezone = Column(String(50), default="Europe/Lisbon")
    notification_preferences = Column(Text, nullable=True)  # JSON: {"email": true, "telegram": true, "sms": false}

    # Stats
    total_events_managed = Column(Integer, default=0)
    active_events_count = Column(Integer, default=0)

    # Account Status
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)  # For platform admin access
    profile_completed = Column(Boolean, default=False)  # Basic profile setup completed after registration

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login_at = Column(DateTime, nullable=True)
    last_telegram_activity_at = Column(DateTime, nullable=True)

    # Relationships
    events = relationship("Event", back_populates="planner")
    assigned_tasks = relationship("Task", back_populates="assigned_planner")
    managed_bookings = relationship("EventVendor", back_populates="managed_by")
    profile = relationship("PlannerProfile", back_populates="planner", uselist=False, cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Planner(id={self.id}, name='{self.name}', email='{self.email}', telegram={self.telegram_verified})>"

    @property
    def has_telegram(self):
        """Check if planner has Telegram configured."""
        return bool(self.telegram_chat_id)

    def update_last_activity(self, activity_type="web"):
        """Update last activity timestamp."""
        if activity_type == "telegram":
            self.last_telegram_activity_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()


class PlannerProfile(Base):
    """Planner professional profile with 2-step completion (Basic + Full)."""
    __tablename__ = "planner_profiles"

    id = Column(Integer, primary_key=True, index=True)
    planner_id = Column(Integer, ForeignKey("planners.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)

    # ============================================================================
    # STEP 1: BASIC PROFILE (Required to access dashboard)
    # ============================================================================
    full_name = Column(String(255), nullable=True)  # Null until basic profile completed
    planner_type = Column(String(20), nullable=True)  # 'freelancer' or 'company'
    timezone = Column(String(50), default='Europe/Lisbon')

    basic_profile_completed = Column(Boolean, default=False)
    basic_completed_at = Column(DateTime, nullable=True)

    # ============================================================================
    # STEP 2: FULL PROFILE (Optional, can complete later)
    # ============================================================================
    website = Column(String(255), nullable=True)
    portfolio_url = Column(String(500), nullable=True)
    city = Column(String(100), nullable=True)
    country = Column(String(100), default='Portugal')
    bio = Column(Text, nullable=True)
    photo_url = Column(String(500), nullable=True)

    full_profile_completed = Column(Boolean, default=False)
    full_completed_at = Column(DateTime, nullable=True)

    # ============================================================================
    # VERIFICATION SYSTEM (Zaask-style: Bronze/Silver/Gold)
    # ============================================================================
    verified = Column(Boolean, default=False)  # Any level of verification
    verification_level = Column(String(20), default='none')  # 'none', 'bronze', 'silver', 'gold'
    verification_points = Column(Integer, default=0)  # 0-100 points

    # Document verification
    id_document_verified = Column(Boolean, default=False)  # +30 points
    id_document_url = Column(String(500), nullable=True)
    id_verified_at = Column(DateTime, nullable=True)

    insurance_verified = Column(Boolean, default=False)  # +25 points
    insurance_document_url = Column(String(500), nullable=True)
    insurance_verified_at = Column(DateTime, nullable=True)

    license_verified = Column(Boolean, default=False)  # +25 points
    license_number = Column(String(100), nullable=True)
    license_document_url = Column(String(500), nullable=True)
    license_verified_at = Column(DateTime, nullable=True)

    # Other verification factors (+10 points each)
    website_verified = Column(Boolean, default=False)
    portfolio_verified = Column(Boolean, default=False)

    # Admin notes on verification
    verification_notes = Column(Text, nullable=True)
    verified_by_admin_id = Column(Integer, nullable=True)

    # ============================================================================
    # TIMESTAMPS
    # ============================================================================
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ============================================================================
    # RELATIONSHIPS
    # ============================================================================
    planner = relationship("Planner", back_populates="profile")

    def __repr__(self):
        return f"<PlannerProfile(planner_id={self.planner_id}, name='{self.full_name}', type='{self.planner_type}', verified={self.verification_level})>"

    def calculate_verification_points(self):
        """Calculate total verification points (0-100)."""
        points = 0

        # Document verifications
        if self.id_document_verified:
            points += 30
        if self.insurance_verified:
            points += 25
        if self.license_verified:
            points += 25

        # Profile completeness
        if self.website and self.website_verified:
            points += 10
        if self.portfolio_url and self.portfolio_verified:
            points += 10

        return min(points, 100)

    def update_verification_level(self):
        """Update verification level based on points."""
        self.verification_points = self.calculate_verification_points()

        if self.verification_points >= 86:
            self.verification_level = 'gold'
            self.verified = True
        elif self.verification_points >= 61:
            self.verification_level = 'silver'
            self.verified = True
        elif self.verification_points >= 31:
            self.verification_level = 'bronze'
            self.verified = True
        else:
            self.verification_level = 'none'
            self.verified = False

        return self.verification_level


class Conversation(Base):
    """AI Chat conversation between planner and Caroline assistant."""
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    planner_id = Column(Integer, ForeignKey("planners.id"), nullable=False)

    # Conversation metadata
    title = Column(String(255), nullable=True)  # Auto-generated from first message
    is_archived = Column(Boolean, default=False)
    message_count = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_message_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")

    def __repr__(self):
        return f"<Conversation(id={self.id}, planner_id={self.planner_id}, title='{self.title}', messages={self.message_count})>"


class Message(Base):
    """Individual message in a conversation."""
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)

    # Message content
    role = Column(String(20), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)

    # Optional: AI tool calls and results
    tool_calls = Column(Text, nullable=True)  # JSON string of tool calls
    tool_results = Column(Text, nullable=True)  # JSON string of results

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")

    def __repr__(self):
        return f"<Message(id={self.id}, conversation_id={self.conversation_id}, role='{self.role}')>"


class TelegramGroup(Base):
    """Telegram group created for Planner-Vendor collaboration."""
    __tablename__ = "telegram_groups"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    vendor_booking_id = Column(Integer, nullable=True)  # Reference to specific booking

    # Telegram data
    telegram_group_id = Column(String(100), unique=True, nullable=False)  # Telegram chat ID
    group_name = Column(String(255), nullable=True)
    invite_link = Column(String(500), nullable=True)

    # Status
    is_active = Column(Boolean, default=True)

    # Stats
    message_count = Column(Integer, default=0)
    last_bot_update_at = Column(DateTime, nullable=True)  # Last time bot updated data from messages

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    members = relationship("TelegramGroupMember", back_populates="group", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<TelegramGroup(id={self.id}, event_id={self.event_id}, telegram_id='{self.telegram_group_id}')>"


class TelegramGroupMember(Base):
    """Member of a Telegram group (Planner, Vendor, or Bot)."""
    __tablename__ = "telegram_group_members"

    id = Column(Integer, primary_key=True, index=True)
    telegram_group_id = Column(Integer, ForeignKey("telegram_groups.id"), nullable=False)

    # Member info
    user_type = Column(String(20), nullable=False)  # "planner", "vendor", "bot"
    telegram_user_id = Column(String(100), nullable=True)  # Telegram user ID
    telegram_username = Column(String(100), nullable=True)
    name = Column(String(255), nullable=False)

    # Reference to internal user (if applicable)
    planner_id = Column(Integer, ForeignKey("planners.id"), nullable=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=True)

    # Status
    is_active = Column(Boolean, default=True)
    joined_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    group = relationship("TelegramGroup", back_populates="members")

    def __repr__(self):
        return f"<TelegramGroupMember(id={self.id}, user_type='{self.user_type}', name='{self.name}')>"


class Meeting(Base):
    """Meeting notes storage for client/vendor meetings with AI processing."""
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    planner_id = Column(Integer, ForeignKey("planners.id"), nullable=False, index=True)

    # Meeting metadata
    title = Column(String(255), nullable=False)
    meeting_date = Column(String, nullable=True)  # ISO date string when meeting happened
    meeting_type = Column(String(50), nullable=True)  # client, vendor, internal, site_visit, planning
    attendees = Column(Text, nullable=True)  # JSON array of attendee names/emails

    # Meeting notes (raw)
    raw_notes = Column(Text, nullable=True)  # Original uploaded/pasted notes
    notes_format = Column(String(20), default="text")  # text, markdown, audio_transcript

    # AI Processing status
    processed = Column(Boolean, default=False)
    processing_started_at = Column(DateTime, nullable=True)
    processing_completed_at = Column(DateTime, nullable=True)
    processing_error = Column(Text, nullable=True)

    # AI Extracted insights (JSON)
    extracted_action_items = Column(Text, nullable=True)  # JSON: [{"item": "...", "assigned_to": "...", "priority": "..."}]
    extracted_decisions = Column(Text, nullable=True)  # JSON: ["Decision 1", "Decision 2"]
    extracted_concerns = Column(Text, nullable=True)  # JSON: ["Concern 1", "Concern 2"]
    extracted_deadlines = Column(Text, nullable=True)  # JSON: [{"task": "...", "deadline": "2025-11-01"}]

    # Summary
    ai_summary = Column(Text, nullable=True)  # AI-generated meeting summary
    key_points = Column(Text, nullable=True)  # JSON: ["Point 1", "Point 2"]

    # Stats
    task_proposals_count = Column(Integer, default=0)
    approved_proposals_count = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    event = relationship("Event")
    planner = relationship("Planner")
    notes = relationship("MeetingNote", back_populates="meeting", cascade="all, delete-orphan")
    task_proposals = relationship("TaskProposal", back_populates="meeting", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Meeting(id={self.id}, event_id={self.event_id}, title='{self.title}', processed={self.processed})>"


class MeetingNote(Base):
    """Individual notes/sections within a meeting for better organization."""
    __tablename__ = "meeting_notes"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)

    # Note content
    note_type = Column(String(50), nullable=True)  # action_item, decision, concern, discussion, question
    title = Column(String(255), nullable=True)  # Optional section title
    content = Column(Text, nullable=False)
    speaker = Column(String(255), nullable=True)  # Who said/wrote this

    # Categorization
    category = Column(String(50), nullable=True)  # venue, catering, budget, timeline, etc.
    priority = Column(String(20), default="medium")  # low, medium, high, urgent

    # Links to created entities
    linked_task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    linked_proposal_id = Column(Integer, ForeignKey("task_proposals.id"), nullable=True)

    # Status
    actioned = Column(Boolean, default=False)  # Has this been addressed/converted to task?
    actioned_at = Column(DateTime, nullable=True)

    # Sort order
    sort_order = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    meeting = relationship("Meeting", back_populates="notes")
    linked_task = relationship("Task", foreign_keys=[linked_task_id])

    def __repr__(self):
        return f"<MeetingNote(id={self.id}, meeting_id={self.meeting_id}, type='{self.note_type}', actioned={self.actioned})>"


class TaskProposal(Base):
    """AI-proposed tasks from meeting notes awaiting planner approval."""
    __tablename__ = "task_proposals"

    id = Column(Integer, primary_key=True, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_note_id = Column(Integer, ForeignKey("meeting_notes.id"), nullable=True)  # Source note

    # Proposed task details
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)
    priority = Column(String(20), default="medium")
    due_date = Column(String, nullable=True)  # ISO date string
    assigned_to = Column(String(255), nullable=True)  # Suggested assignee

    # AI metadata
    confidence_score = Column(Integer, default=0)  # 0-100, how confident AI is about this proposal
    reasoning = Column(Text, nullable=True)  # Why AI thinks this task is needed
    source_text = Column(Text, nullable=True)  # Original text from meeting notes that triggered this

    # Review status
    status = Column(String(20), default="pending")  # pending, approved, rejected, modified
    reviewed_by_planner_id = Column(Integer, ForeignKey("planners.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_notes = Column(Text, nullable=True)  # Planner's notes on why approved/rejected

    # If approved - link to created task
    created_task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True, unique=True)

    # Batch processing
    batch_id = Column(String(100), nullable=True, index=True)  # UUID for batch approval

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    meeting = relationship("Meeting", back_populates="task_proposals")
    event = relationship("Event")
    source_note = relationship("MeetingNote", foreign_keys=[meeting_note_id], backref="proposals")
    created_task = relationship("Task", foreign_keys=[created_task_id], backref="proposal_source")
    reviewed_by = relationship("Planner", foreign_keys=[reviewed_by_planner_id])

    def __repr__(self):
        return f"<TaskProposal(id={self.id}, title='{self.title}', status='{self.status}', confidence={self.confidence_score})>"

    def approve_and_create_task(self, db, planner_id):
        """Approve this proposal and create the actual task."""
        if self.status == "approved" and self.created_task_id:
            return False  # Already approved

        # Create the task
        new_task = Task(
            event_id=self.event_id,
            title=self.title,
            description=self.description,
            category=self.category,
            priority=self.priority,
            due_date=self.due_date,
            assigned_to=self.assigned_to,
            notes=f"Created from meeting proposal (confidence: {self.confidence_score}%)\n\nReasoning: {self.reasoning}"
        )
        db.add(new_task)
        db.flush()  # Get the new task ID

        # Update proposal
        self.status = "approved"
        self.reviewed_by_planner_id = planner_id
        self.reviewed_at = datetime.utcnow()
        self.created_task_id = new_task.id

        # Update meeting note if linked
        if self.meeting_note_id:
            note = db.query(MeetingNote).filter(MeetingNote.id == self.meeting_note_id).first()
            if note:
                note.actioned = True
                note.actioned_at = datetime.utcnow()
                note.linked_task_id = new_task.id
                note.linked_proposal_id = self.id

        return new_task


class Lead(Base):
    """Client leads from marketplace (meeting requests)."""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    planner_id = Column(Integer, ForeignKey("planners.id", ondelete="CASCADE"), nullable=False, index=True)

    # Client information
    client_name = Column(String(255), nullable=False)
    client_email = Column(String(255), nullable=False)
    client_phone = Column(String(50), nullable=True)

    # Event details
    event_type = Column(String(50), nullable=True)
    event_date_approx = Column(String, nullable=True)  # ISO date string
    guest_count_approx = Column(Integer, nullable=True)
    location = Column(String(255), nullable=True)
    budget_range = Column(String(50), nullable=True)
    message = Column(Text, nullable=True)

    # Lead management
    status = Column(String(20), default="new")  # new, contacted, qualified, converted, lost
    source = Column(String(50), default="marketplace")
    fit_score = Column(Integer, nullable=True)  # 0-100, AI confidence score
    caroline_notes = Column(Text, nullable=True)  # AI analysis of the lead

    # Activity tracking
    first_contact_date = Column(DateTime, nullable=True)
    last_activity_date = Column(DateTime, nullable=True)

    # Conversion tracking
    converted_to_project_id = Column(Integer, ForeignKey("events.id"), nullable=True)
    converted_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Access token for passwordless client dashboard
    access_token = Column(String(255), unique=True, nullable=True, index=True)
    contact_preference = Column(String(20), default="email")  # email, sms

    # Relationships
    planner = relationship("Planner", backref="leads")
    converted_project = relationship("Event", foreign_keys=[converted_to_project_id])

    def __repr__(self):
        return f"<Lead(id={self.id}, client='{self.client_name}', status='{self.status}')>"
