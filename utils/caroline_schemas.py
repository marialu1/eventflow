"""
Pydantic schemas for Caroline's tools - Type-safe tool inputs with JSON Schema export
Enforces LLM to generate valid, structured data matching API requirements
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, Literal
from datetime import datetime
from enum import Enum


# ============================================================================
# ENUMS - Controlled vocabularies
# ============================================================================

class EventType(str, Enum):
    """Valid event types."""
    WEDDING = "wedding"
    CONFERENCE = "conference"
    PARTY = "party"
    BIRTHDAY = "birthday"
    CORPORATE = "corporate"


class EventStatus(str, Enum):
    """Valid event statuses."""
    PLANNING = "planning"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskPriority(str, Enum):
    """Valid task priorities."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(str, Enum):
    """Valid task statuses."""
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"


class TaskCategory(str, Enum):
    """Valid task categories."""
    VENUE = "Venue"
    CATERING = "Catering"
    PHOTOGRAPHY = "Fotografia"
    MUSIC = "Música"
    DECORATION = "Decoração"
    INVITATIONS = "Convites"
    TRANSPORT = "Transporte"
    OTHER = "Outros"


class RSVPStatus(str, Enum):
    """Valid RSVP statuses."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    DECLINED = "declined"
    TENTATIVE = "tentative"


class GuestCategory(str, Enum):
    """Valid guest categories."""
    VIP = "VIP"
    FAMILY = "family"
    FRIEND = "friend"
    COLLEAGUE = "colleague"
    VENDOR = "vendor"
    GUEST = "guest"


class VendorType(str, Enum):
    """Valid vendor types."""
    PHOTOGRAPHER = "photographer"
    CATERER = "caterer"
    DJ = "dj"
    BAND = "band"
    VENUE = "venue"
    FLORIST = "florist"
    DECORATOR = "decorator"
    VIDEOGRAPHER = "videographer"
    MAKEUP = "makeup"
    TRANSPORTATION = "transportation"
    OTHER = "other"


# ============================================================================
# EVENT SCHEMAS
# ============================================================================

class CreateEventInput(BaseModel):
    """Schema for creating a new event - validates all inputs before API call."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Event name (required, 1-255 chars)"
    )

    event_date: str = Field(
        ...,
        pattern=r'^\d{4}-\d{2}-\d{2}$',
        description="Event date in YYYY-MM-DD format (required)"
    )

    event_type: Optional[EventType] = Field(
        None,
        description="Type of event: wedding, conference, party, birthday, or corporate"
    )

    venue_name: Optional[str] = Field(
        None,
        max_length=255,
        description="Name of the venue (optional)"
    )

    expected_guests: Optional[int] = Field(
        None,
        gt=0,
        lt=100000,
        description="Expected number of guests (optional, must be positive)"
    )

    budget: Optional[str] = Field(
        None,
        description="Budget as string (e.g., '25000.00')"
    )

    description: Optional[str] = Field(
        None,
        max_length=5000,
        description="Event description and notes (optional)"
    )

    @field_validator('event_date')
    @classmethod
    def validate_event_date(cls, v: str) -> str:
        """Ensure event date is valid and in the future."""
        try:
            date = datetime.strptime(v, '%Y-%m-%d')
            if date.date() < datetime.now().date():
                raise ValueError('Event date must be today or in the future')
            return v
        except ValueError as e:
            if 'does not match format' in str(e):
                raise ValueError('Event date must be in YYYY-MM-DD format')
            raise

    @field_validator('budget')
    @classmethod
    def validate_budget(cls, v: Optional[str]) -> Optional[str]:
        """Ensure budget is a valid positive number."""
        if v is not None:
            try:
                budget_float = float(v)
                if budget_float <= 0:
                    raise ValueError('Budget must be positive')
            except ValueError:
                raise ValueError('Budget must be a valid number')
        return v


class UpdateEventInput(BaseModel):
    """Schema for updating an event - all fields optional except event_id."""

    event_id: int = Field(
        ...,
        gt=0,
        description="ID of event to update (required)"
    )

    name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=255,
        description="Updated event name"
    )

    event_date: Optional[str] = Field(
        None,
        pattern=r'^\d{4}-\d{2}-\d{2}$',
        description="Updated event date (YYYY-MM-DD)"
    )

    event_type: Optional[EventType] = Field(
        None,
        description="Updated event type"
    )

    venue_name: Optional[str] = Field(
        None,
        max_length=255,
        description="Updated venue name"
    )

    status: Optional[EventStatus] = Field(
        None,
        description="Updated event status"
    )

    expected_guests: Optional[int] = Field(
        None,
        gt=0,
        description="Updated guest count"
    )

    budget: Optional[str] = Field(
        None,
        description="Updated budget"
    )

    description: Optional[str] = Field(
        None,
        max_length=5000,
        description="Updated description"
    )


# ============================================================================
# TASK SCHEMAS
# ============================================================================

class CreateTaskInput(BaseModel):
    """Schema for creating a new task."""

    event_id: int = Field(
        ...,
        gt=0,
        description="Event ID this task belongs to (required)"
    )

    title: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Task title (required)"
    )

    category: TaskCategory = Field(
        TaskCategory.OTHER,
        description="Task category: Venue, Catering, Fotografia, Música, Decoração, Convites, Transporte, Outros"
    )

    priority: TaskPriority = Field(
        TaskPriority.MEDIUM,
        description="Task priority: low, medium, high, critical"
    )

    status: TaskStatus = Field(
        TaskStatus.TODO,
        description="Task status: todo, in_progress, blocked, completed"
    )

    due_date: Optional[str] = Field(
        None,
        pattern=r'^\d{4}-\d{2}-\d{2}$',
        description="Task deadline (YYYY-MM-DD)"
    )

    assigned_to: Optional[str] = Field(
        None,
        max_length=100,
        description="Who this task is assigned to (planner, client, vendor name)"
    )

    description: Optional[str] = Field(
        None,
        max_length=2000,
        description="Detailed task description"
    )

    blocked_by: Optional[str] = Field(
        None,
        max_length=500,
        description="What is blocking this task (if status is 'blocked')"
    )

    @field_validator('due_date')
    @classmethod
    def validate_due_date(cls, v: Optional[str]) -> Optional[str]:
        """Ensure due date is valid format."""
        if v is not None:
            try:
                datetime.strptime(v, '%Y-%m-%d')
            except ValueError:
                raise ValueError('Due date must be in YYYY-MM-DD format')
        return v


class UpdateTaskInput(BaseModel):
    """Schema for updating a task."""

    task_id: int = Field(
        ...,
        gt=0,
        description="Task ID to update (required)"
    )

    title: Optional[str] = Field(
        None,
        min_length=1,
        max_length=500,
        description="Updated task title"
    )

    category: Optional[TaskCategory] = Field(
        None,
        description="Updated category"
    )

    priority: Optional[TaskPriority] = Field(
        None,
        description="Updated priority"
    )

    status: Optional[TaskStatus] = Field(
        None,
        description="Updated status"
    )

    due_date: Optional[str] = Field(
        None,
        pattern=r'^\d{4}-\d{2}-\d{2}$',
        description="Updated deadline"
    )

    assigned_to: Optional[str] = Field(
        None,
        max_length=100,
        description="Updated assignee"
    )

    description: Optional[str] = Field(
        None,
        max_length=2000,
        description="Updated description"
    )

    blocked_by: Optional[str] = Field(
        None,
        max_length=500,
        description="Updated blocker description"
    )


# ============================================================================
# GUEST SCHEMAS
# ============================================================================

class AddGuestInput(BaseModel):
    """Schema for adding a guest to an event."""

    event_id: int = Field(
        ...,
        gt=0,
        description="Event ID to add guest to (required)"
    )

    first_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Guest first name (required)"
    )

    last_name: Optional[str] = Field(
        None,
        max_length=100,
        description="Guest last name (optional)"
    )

    email: Optional[str] = Field(
        None,
        max_length=255,
        pattern=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
        description="Guest email (optional, must be valid email format)"
    )

    phone: Optional[str] = Field(
        None,
        max_length=50,
        description="Guest phone number (optional)"
    )

    category: GuestCategory = Field(
        GuestCategory.GUEST,
        description="Guest category: VIP, family, friend, colleague, vendor, guest"
    )

    rsvp_status: RSVPStatus = Field(
        RSVPStatus.PENDING,
        description="RSVP status: pending, confirmed, declined, tentative"
    )

    plus_ones_allowed: int = Field(
        0,
        ge=0,
        le=10,
        description="Number of plus ones allowed (0-10)"
    )

    dietary_restrictions: Optional[str] = Field(
        None,
        max_length=500,
        description="Dietary restrictions or preferences"
    )

    notes: Optional[str] = Field(
        None,
        max_length=1000,
        description="Additional notes about guest"
    )


class UpdateGuestInput(BaseModel):
    """Schema for updating a guest."""

    guest_id: int = Field(
        ...,
        gt=0,
        description="Guest ID to update (required)"
    )

    first_name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Updated first name"
    )

    last_name: Optional[str] = Field(
        None,
        max_length=100,
        description="Updated last name"
    )

    email: Optional[str] = Field(
        None,
        max_length=255,
        pattern=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
        description="Updated email"
    )

    phone: Optional[str] = Field(
        None,
        max_length=50,
        description="Updated phone"
    )

    category: Optional[GuestCategory] = Field(
        None,
        description="Updated category"
    )

    rsvp_status: Optional[RSVPStatus] = Field(
        None,
        description="Updated RSVP status"
    )

    plus_ones_allowed: Optional[int] = Field(
        None,
        ge=0,
        le=10,
        description="Updated plus ones allowed"
    )

    plus_ones_confirmed: Optional[int] = Field(
        None,
        ge=0,
        le=10,
        description="Updated plus ones confirmed"
    )

    dietary_restrictions: Optional[str] = Field(
        None,
        max_length=500,
        description="Updated dietary restrictions"
    )

    notes: Optional[str] = Field(
        None,
        max_length=1000,
        description="Updated notes"
    )


# ============================================================================
# VENDOR SCHEMAS
# ============================================================================

class RegisterVendorInput(BaseModel):
    """Schema for registering a new vendor."""

    email: str = Field(
        ...,
        max_length=255,
        pattern=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
        description="Vendor email (required, must be valid)"
    )

    business_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Business name (required)"
    )

    vendor_type: VendorType = Field(
        ...,
        description="Vendor type: photographer, caterer, dj, band, venue, florist, decorator, videographer, makeup, transportation, other"
    )

    contact_person: Optional[str] = Field(
        None,
        max_length=255,
        description="Contact person name"
    )

    phone: Optional[str] = Field(
        None,
        max_length=50,
        description="Phone number"
    )

    whatsapp_number: Optional[str] = Field(
        None,
        max_length=50,
        description="WhatsApp number"
    )

    city: Optional[str] = Field(
        None,
        max_length=100,
        description="City location"
    )

    bio: Optional[str] = Field(
        None,
        max_length=2000,
        description="Business description"
    )

    base_rate: Optional[int] = Field(
        None,
        gt=0,
        description="Base rate in cents (e.g., 50000 = €500)"
    )

    instagram_handle: Optional[str] = Field(
        None,
        max_length=100,
        pattern=r'^@?[a-zA-Z0-9._]{1,30}$',
        description="Instagram handle (optional, e.g., @photographer)"
    )


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def pydantic_to_json_schema(schema: type[BaseModel]) -> dict:
    """
    Convert Pydantic schema to Groq-compatible JSON Schema format.

    This is used to enforce structured output from LLM using Groq's json_schema mode.

    Args:
        schema: Pydantic BaseModel class

    Returns:
        JSON Schema dict compatible with Groq API
    """
    return schema.model_json_schema()


def pydantic_to_smolagent_inputs(schema: type[BaseModel]) -> dict:
    """
    Convert Pydantic schema to smolagents Tool inputs format.

    This allows smolagents to understand the tool parameters while
    we use Pydantic for runtime validation.

    Args:
        schema: Pydantic BaseModel class

    Returns:
        Dict compatible with smolagents Tool.inputs format
    """
    inputs = {}

    for field_name, field_info in schema.model_fields.items():
        # Get the field type
        field_type = field_info.annotation

        # Handle Optional types
        is_nullable = False
        if hasattr(field_type, '__origin__'):
            # Optional[X] or X | None
            if field_type.__origin__ is type(None) or 'Union' in str(field_type.__origin__):
                is_nullable = True
                # Extract the actual type from Optional
                if hasattr(field_type, '__args__'):
                    for arg in field_type.__args__:
                        if arg is not type(None):
                            field_type = arg
                            break

        # Map Python types to smolagents types
        type_mapping = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            list: "array",
            dict: "object"
        }

        # Get smolagent type
        smolagent_type = "string"  # default
        for py_type, sm_type in type_mapping.items():
            if field_type == py_type or (hasattr(field_type, '__origin__') and field_type.__origin__ == py_type):
                smolagent_type = sm_type
                break

        # Handle Enums
        if hasattr(field_type, '__bases__') and Enum in field_type.__bases__:
            smolagent_type = "string"

        # Build input definition
        input_def = {
            "type": smolagent_type,
            "description": field_info.description or f"{field_name} parameter"
        }

        if is_nullable or not field_info.is_required():
            input_def["nullable"] = True

        inputs[field_name] = input_def

    return inputs


def get_all_schemas() -> dict[str, type[BaseModel]]:
    """
    Get all Caroline schemas as a dictionary.

    Returns:
        Dict mapping schema name to Pydantic class
    """
    return {
        # Events
        "CreateEventInput": CreateEventInput,
        "UpdateEventInput": UpdateEventInput,

        # Tasks
        "CreateTaskInput": CreateTaskInput,
        "UpdateTaskInput": UpdateTaskInput,

        # Guests
        "AddGuestInput": AddGuestInput,
        "UpdateGuestInput": UpdateGuestInput,

        # Vendors
        "RegisterVendorInput": RegisterVendorInput,
    }


# ============================================================================
# EXAMPLE USAGE (for testing)
# ============================================================================

if __name__ == "__main__":
    # Example: Validate event creation
    try:
        event_data = CreateEventInput(
            name="Casamento Alex & Sam",
            event_date="2026-06-14",
            event_type=EventType.WEDDING,
            venue_name="Quinta do Hespanhol",
            expected_guests=150,
            budget="30000.00"
        )
        print("Valid event:", event_data.model_dump())
    except Exception as e:
        print("Invalid:", e)

    # Example: Get JSON Schema for Groq
    json_schema = pydantic_to_json_schema(CreateEventInput)
    print("\n JSON Schema for Groq:")
    import json
    print(json.dumps(json_schema, indent=2))
