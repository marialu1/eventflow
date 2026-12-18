"""
EventFlow Smolagent Tools - All 26 MCP Tools as Smolagent Functions
Refactored to return structured data (dicts) instead of formatted strings

 WITH AUTO-REFRESH: Tools are dynamically reloaded when agent starts!
 WITH PYDANTIC VALIDATION: Type-safe inputs enforced by schemas!
"""
import requests
import importlib
import sys
from smolagents import Tool
from typing import Optional
from pydantic import ValidationError

# Import Caroline's Pydantic schemas
try:
    from caroline_schemas import (
        CreateEventInput, UpdateEventInput,
        CreateTaskInput, UpdateTaskInput,
        AddGuestInput, UpdateGuestInput,
        RegisterVendorInput,
        pydantic_to_smolagent_inputs
    )
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    print("Warning: caroline_schemas not available. Pydantic validation disabled.")

BASE_URL = "http://localhost:8000"

# ============================================================================
# EVENT MANAGEMENT TOOLS (5)
# ============================================================================

class ListEventsTool(Tool):
    name = "list_events"
    description = "List all events in the system. Returns a dict with count and list of events."
    inputs = {}
    output_type = "object"

    def forward(self) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/events/", timeout=5)
            response.raise_for_status()
            events = response.json()

            return {
                "success": True,
                "count": len(events),
                "events": events
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check if backend API is running at http://localhost:8000"
            }


class CreateEventTool(Tool):
    name = "create_event"
    description = "Create a new event. Returns the created event with id, name, event_date, venue_name, event_type. Validates inputs with Pydantic schema."
    inputs = {
        "name": {"type": "string", "description": "Event name"},
        "event_date": {"type": "string", "description": "Event date (YYYY-MM-DD)"},
        "venue_name": {"type": "string", "description": "Venue name (optional)", "nullable": True},
        "event_type": {"type": "string", "description": "Event type: wedding, conference, party, birthday, corporate (optional)", "nullable": True},
        "expected_guests": {"type": "integer", "description": "Expected number of guests (optional)", "nullable": True},
        "budget": {"type": "string", "description": "Budget as string (optional)", "nullable": True},
        "description": {"type": "string", "description": "Event description (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, name: str, event_date: str, venue_name: str = None, event_type: str = None,
                expected_guests: int = None, budget: str = None, description: str = None) -> dict:
        try:
            # Validate with Pydantic FIRST (if available)
            if PYDANTIC_AVAILABLE:
                validated_data = CreateEventInput(
                    name=name,
                    event_date=event_date,
                    venue_name=venue_name,
                    event_type=event_type,
                    expected_guests=expected_guests,
                    budget=budget,
                    description=description
                )
                # Use validated data
                data = validated_data.model_dump(exclude_none=True)
                # Convert enum to string
                if "event_type" in data:
                    data["event_type"] = data["event_type"].value if hasattr(data["event_type"], "value") else data["event_type"]
            else:
                # Fallback without validation
                data = {"name": name, "event_date": event_date}
                if venue_name:
                    data["venue_name"] = venue_name
                if event_type:
                    data["event_type"] = event_type
                if expected_guests:
                    data["expected_guests"] = expected_guests
                if budget:
                    data["budget"] = budget
                if description:
                    data["description"] = description

            response = requests.post(f"{BASE_URL}/events/", json=data, timeout=10)
            response.raise_for_status()
            event = response.json()

            return {
                "success": True,
                "event": event,
                "message": "Event created successfully with Pydantic validation "
            }
        except ValidationError as e:
            # Pydantic validation error - clear, structured errors
            return {
                "success": False,
                "validation_errors": e.errors(),
                "error": "Input validation failed. Check validation_errors for details.",
                "suggestion": "Fix the validation errors and try again. Common issues: date format (must be YYYY-MM-DD), event_type must be wedding/conference/party/birthday/corporate"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Ensure event_date format is YYYY-MM-DD and event_type is valid"
            }


class GetEventTool(Tool):
    name = "get_event"
    description = "Get details of a specific event by ID. Returns event object with all details."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/events/{event_id}", timeout=5)
            response.raise_for_status()
            event = response.json()

            return {
                "success": True,
                "event": event
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist. Use list_events to see all events."
            }


class UpdateEventTool(Tool):
    name = "update_event"
    description = "Update an existing event. Returns the updated event object. Validates inputs with Pydantic schema."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "name": {"type": "string", "description": "New event name (optional)", "nullable": True},
        "event_date": {"type": "string", "description": "New event date (optional)", "nullable": True},
        "venue_name": {"type": "string", "description": "New venue name (optional)", "nullable": True},
        "event_type": {"type": "string", "description": "New event type (optional)", "nullable": True},
        "status": {"type": "string", "description": "New event status (optional)", "nullable": True},
        "expected_guests": {"type": "integer", "description": "New guest count (optional)", "nullable": True},
        "budget": {"type": "string", "description": "New budget (optional)", "nullable": True},
        "description": {"type": "string", "description": "New description (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, name: str = None, event_date: str = None,
                venue_name: str = None, event_type: str = None, status: str = None,
                expected_guests: int = None, budget: str = None, description: str = None) -> dict:
        try:
            # Validate with Pydantic FIRST (if available)
            if PYDANTIC_AVAILABLE:
                validated_data = UpdateEventInput(
                    event_id=event_id,
                    name=name,
                    event_date=event_date,
                    venue_name=venue_name,
                    event_type=event_type,
                    status=status,
                    expected_guests=expected_guests,
                    budget=budget,
                    description=description
                )
                # Use validated data (exclude event_id and None values)
                data = validated_data.model_dump(exclude_none=True, exclude={"event_id"})
                # Convert enums to strings
                if "event_type" in data:
                    data["event_type"] = data["event_type"].value if hasattr(data["event_type"], "value") else data["event_type"]
                if "status" in data:
                    data["status"] = data["status"].value if hasattr(data["status"], "value") else data["status"]
            else:
                # Fallback without validation
                data = {}
                if name:
                    data["name"] = name
                if event_date:
                    data["event_date"] = event_date
                if venue_name:
                    data["venue_name"] = venue_name
                if event_type:
                    data["event_type"] = event_type
                if status:
                    data["status"] = status
                if expected_guests:
                    data["expected_guests"] = expected_guests
                if budget:
                    data["budget"] = budget
                if description:
                    data["description"] = description

            response = requests.put(f"{BASE_URL}/events/{event_id}", json=data, timeout=10)
            response.raise_for_status()
            event = response.json()

            return {
                "success": True,
                "event": event,
                "message": "Event updated successfully with Pydantic validation "
            }
        except ValidationError as e:
            return {
                "success": False,
                "validation_errors": e.errors(),
                "error": "Input validation failed",
                "suggestion": "Fix validation errors. Common issues: date format (YYYY-MM-DD), valid event_type/status"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist or update data is invalid"
            }


class DeleteEventTool(Tool):
    name = "delete_event"
    description = "Delete an event by ID. Returns success confirmation."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            response = requests.delete(f"{BASE_URL}/events/{event_id}", timeout=10)
            response.raise_for_status()

            return {
                "success": True,
                "event_id": event_id,
                "message": "Event deleted successfully"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist or cannot be deleted"
            }


# ============================================================================
# TASK MANAGEMENT TOOLS (8)
# ============================================================================

class ListTasksTool(Tool):
    name = "list_tasks"
    description = "List all tasks for an event with optional filters. Returns dict with count and tasks array."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "status": {"type": "string", "description": "Filter by status: todo, in_progress, completed (optional)", "nullable": True},
        "priority": {"type": "string", "description": "Filter by priority: low, medium, high, critical (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, status: str = None, priority: str = None) -> dict:
        try:
            params = {}
            if status:
                params["status"] = status
            if priority:
                params["priority"] = priority

            response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks", params=params, timeout=5)
            response.raise_for_status()
            tasks = response.json()

            return {
                "success": True,
                "count": len(tasks),
                "tasks": tasks,
                "event_id": event_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist or check filter values"
            }


class CreateTaskTool(Tool):
    name = "create_task"
    description = "Create a new task for an event. Returns the created task object. Validates inputs with Pydantic schema."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "title": {"type": "string", "description": "Task title"},
        "category": {"type": "string", "description": "Category: Venue, Catering, Fotografia, Música, Decoração, Convites, Transporte, Outros (optional)", "nullable": True},
        "priority": {"type": "string", "description": "Priority: low, medium, high, critical (optional)", "nullable": True},
        "status": {"type": "string", "description": "Status: todo, in_progress, blocked, completed (optional)", "nullable": True},
        "description": {"type": "string", "description": "Task description (optional)", "nullable": True},
        "due_date": {"type": "string", "description": "Due date YYYY-MM-DD (optional)", "nullable": True},
        "assigned_to": {"type": "string", "description": "Who is assigned (planner/client/vendor name) (optional)", "nullable": True},
        "blocked_by": {"type": "string", "description": "What blocks this task (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, title: str, category: str = None, priority: str = "medium",
                status: str = "todo", description: str = None, due_date: str = None,
                assigned_to: str = None, blocked_by: str = None) -> dict:
        try:
            # Validate with Pydantic FIRST (if available)
            if PYDANTIC_AVAILABLE:
                validated_data = CreateTaskInput(
                    event_id=event_id,
                    title=title,
                    category=category,
                    priority=priority,
                    status=status,
                    description=description,
                    due_date=due_date,
                    assigned_to=assigned_to,
                    blocked_by=blocked_by
                )
                # Use validated data (exclude event_id)
                data = validated_data.model_dump(exclude_none=True, exclude={"event_id"})
                # Convert enums to strings
                if "category" in data:
                    data["category"] = data["category"].value if hasattr(data["category"], "value") else data["category"]
                if "priority" in data:
                    data["priority"] = data["priority"].value if hasattr(data["priority"], "value") else data["priority"]
                if "status" in data:
                    data["status"] = data["status"].value if hasattr(data["status"], "value") else data["status"]
            else:
                # Fallback without validation
                data = {"title": title, "status": status, "priority": priority}
                if description:
                    data["description"] = description
                if category:
                    data["category"] = category
                if due_date:
                    data["due_date"] = due_date
                if assigned_to:
                    data["assigned_to"] = assigned_to
                if blocked_by:
                    data["blocked_by"] = blocked_by

            response = requests.post(f"{BASE_URL}/tasks/events/{event_id}/tasks", json=data, timeout=10)
            response.raise_for_status()
            task = response.json()

            return {
                "success": True,
                "task": task,
                "message": "Task created successfully with Pydantic validation "
            }
        except ValidationError as e:
            return {
                "success": False,
                "validation_errors": e.errors(),
                "error": "Input validation failed",
                "suggestion": "Fix validation errors. Common issues: due_date format (YYYY-MM-DD), priority/status/category must be valid"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check event_id exists and task data is valid"
            }


class GetTaskTool(Tool):
    name = "get_task"
    description = "Get details of a specific task by ID. Returns task object."
    inputs = {
        "task_id": {"type": "integer", "description": "Task ID"}
    }
    output_type = "object"

    def forward(self, task_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/tasks/tasks/{task_id}", timeout=5)
            response.raise_for_status()
            task = response.json()

            return {
                "success": True,
                "task": task
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Task ID {task_id} may not exist"
            }


class UpdateTaskTool(Tool):
    name = "update_task"
    description = "Update a task (change status, priority, etc.). Returns updated task object."
    inputs = {
        "task_id": {"type": "integer", "description": "Task ID"},
        "status": {"type": "string", "description": "New status: todo, in_progress, completed (optional)", "nullable": True},
        "priority": {"type": "string", "description": "New priority (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, task_id: int, status: str = None, priority: str = None) -> dict:
        try:
            data = {}
            if status:
                data["status"] = status
            if priority:
                data["priority"] = priority

            response = requests.put(f"{BASE_URL}/tasks/tasks/{task_id}", json=data, timeout=10)
            response.raise_for_status()
            task = response.json()

            return {
                "success": True,
                "task": task
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Task ID {task_id} may not exist or update data is invalid"
            }


class DeleteTaskTool(Tool):
    name = "delete_task"
    description = "Delete a task by ID. Returns success confirmation."
    inputs = {
        "task_id": {"type": "integer", "description": "Task ID"}
    }
    output_type = "object"

    def forward(self, task_id: int) -> dict:
        try:
            response = requests.delete(f"{BASE_URL}/tasks/tasks/{task_id}", timeout=10)
            response.raise_for_status()

            return {
                "success": True,
                "task_id": task_id,
                "message": "Task deleted successfully"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Task ID {task_id} may not exist or cannot be deleted"
            }


class GetTaskStatsTool(Tool):
    name = "get_task_stats"
    description = "Get task statistics and progress for an event. Returns stats object with totals and breakdowns."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks/stats", timeout=5)
            response.raise_for_status()
            stats = response.json()

            return {
                "success": True,
                "event_id": event_id,
                "stats": stats
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist"
            }


class CreateTasksFromTemplateTool(Tool):
    name = "create_tasks_from_template"
    description = "Create tasks from a predefined template based on event type. Returns count of tasks created."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "event_type": {"type": "string", "description": "Event type: wedding, conference, party, birthday, corporate"}
    }
    output_type = "object"

    def forward(self, event_id: int, event_type: str) -> dict:
        try:
            response = requests.post(
                f"{BASE_URL}/tasks/events/{event_id}/tasks/from-template",
                params={"event_type": event_type},
                timeout=10
            )
            response.raise_for_status()
            result = response.json()

            return {
                "success": True,
                "event_id": event_id,
                "event_type": event_type,
                "tasks_created": result.get('tasks_created', 0),
                "message": result.get('message', '')
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check event_id exists and event_type is valid (wedding, conference, party, birthday, corporate)"
            }


# ============================================================================
# VENDOR MARKETPLACE TOOLS (8)
# ============================================================================

class ListVendorsTool(Tool):
    name = "list_vendors"
    description = "Search and list vendors in the marketplace. Returns dict with count and vendors array."
    inputs = {
        "vendor_type": {"type": "string", "description": "Vendor type: photographer, caterer, dj, venue, florist (optional)", "nullable": True},
        "city": {"type": "string", "description": "City to filter by (optional)", "nullable": True},
        "sort_by": {"type": "string", "description": "Sort by: rating, price_low, price_high (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, vendor_type: str = None, city: str = None, sort_by: str = "rating") -> dict:
        try:
            params = {"sort_by": sort_by, "limit": 5}
            if vendor_type:
                params["vendor_type"] = vendor_type
            if city:
                params["city"] = city

            response = requests.get(f"{BASE_URL}/vendors/", params=params, timeout=5)
            response.raise_for_status()
            vendors = response.json()

            return {
                "success": True,
                "count": len(vendors),
                "vendors": vendors,
                "filters": {"vendor_type": vendor_type, "city": city, "sort_by": sort_by}
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check filter values and backend API connection"
            }


class GetVendorTool(Tool):
    name = "get_vendor"
    description = "Get vendor profile details by ID. Returns vendor object with all details."
    inputs = {
        "vendor_id": {"type": "integer", "description": "Vendor ID"}
    }
    output_type = "object"

    def forward(self, vendor_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/vendors/{vendor_id}", timeout=5)
            response.raise_for_status()
            vendor = response.json()

            return {
                "success": True,
                "vendor": vendor
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Vendor ID {vendor_id} may not exist. Use list_vendors to see available vendors."
            }


class RegisterVendorTool(Tool):
    name = "register_vendor"
    description = "Register a new vendor in the marketplace. Returns the created vendor object."
    inputs = {
        "business_name": {"type": "string", "description": "Business name"},
        "email": {"type": "string", "description": "Email address"},
        "vendor_type": {"type": "string", "description": "Vendor type: photographer, caterer, dj, venue, florist, etc."},
        "city": {"type": "string", "description": "City location"},
        "base_rate": {"type": "integer", "description": "Base rate in cents (e.g., 50000 = €500)"}
    }
    output_type = "object"

    def forward(self, business_name: str, email: str, vendor_type: str, city: str, base_rate: int) -> dict:
        try:
            data = {
                "business_name": business_name,
                "email": email,
                "vendor_type": vendor_type,
                "city": city,
                "base_rate": base_rate
            }

            response = requests.post(f"{BASE_URL}/vendors/register", json=data, timeout=10)
            response.raise_for_status()
            vendor = response.json()

            return {
                "success": True,
                "vendor": vendor
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check all required fields are provided and email is valid"
            }


class ListEventVendorsTool(Tool):
    name = "list_event_vendors"
    description = "List all vendors booked or inquired for an event. Returns dict with count and bookings array."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/vendors/events/{event_id}/vendors", timeout=5)
            response.raise_for_status()
            bookings = response.json()

            return {
                "success": True,
                "count": len(bookings),
                "bookings": bookings,
                "event_id": event_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist"
            }


class BookVendorTool(Tool):
    name = "book_vendor"
    description = "Send inquiry or book a vendor for an event. Returns the booking object."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "vendor_id": {"type": "integer", "description": "Vendor ID"},
        "service_type": {"type": "string", "description": "Service type needed (e.g., photography, catering)"},
        "inquiry_message": {"type": "string", "description": "Message to vendor (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, vendor_id: int, service_type: str, inquiry_message: str = None) -> dict:
        try:
            data = {
                "vendor_id": vendor_id,
                "service_type": service_type
            }
            if inquiry_message:
                data["inquiry_message"] = inquiry_message

            response = requests.post(f"{BASE_URL}/vendors/events/{event_id}/vendors", json=data, timeout=10)
            response.raise_for_status()
            booking = response.json()

            return {
                "success": True,
                "booking": booking
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check event_id and vendor_id exist"
            }


class EstimateBudgetTool(Tool):
    name = "estimate_budget"
    description = "Get automatic budget estimation for an event based on marketplace data. Returns estimate object with total and breakdown."
    inputs = {
        "event_type": {"type": "string", "description": "Event type: wedding, conference, party, etc."},
        "guest_count": {"type": "integer", "description": "Number of guests"},
        "services_needed": {"type": "string", "description": "Comma-separated services (e.g., 'caterer,photographer,dj')"},
        "city": {"type": "string", "description": "City location (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_type: str, guest_count: int, services_needed: str, city: str = None) -> dict:
        try:
            services = [s.strip() for s in services_needed.split(',')]
            data = {
                "event_type": event_type,
                "guest_count": guest_count,
                "services_needed": services
            }
            if city:
                data["city"] = city

            response = requests.post(f"{BASE_URL}/vendors/estimate-budget", json=data, timeout=10)
            response.raise_for_status()
            estimate = response.json()

            return {
                "success": True,
                "estimate": estimate
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check event_type, guest_count, and services_needed format"
            }


class UpdateVendorBookingTool(Tool):
    name = "update_vendor_booking"
    description = "Update vendor booking status, price, or notes. Returns updated booking object."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "booking_id": {"type": "integer", "description": "Booking ID"},
        "status": {"type": "string", "description": "New status: inquiry, contacted, quoted, booked, confirmed (optional)", "nullable": True},
        "quoted_price": {"type": "integer", "description": "Quoted price in cents (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, booking_id: int, status: str = None, quoted_price: int = None) -> dict:
        try:
            data = {}
            if status:
                data["status"] = status
            if quoted_price is not None:
                data["quoted_price"] = quoted_price

            response = requests.put(
                f"{BASE_URL}/vendors/events/{event_id}/vendors/{booking_id}",
                json=data,
                timeout=10
            )
            response.raise_for_status()
            booking = response.json()

            return {
                "success": True,
                "booking": booking
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Booking ID {booking_id} may not exist for event {event_id}"
            }


# ============================================================================
# GUEST MANAGEMENT TOOLS (7)
# ============================================================================

class ListGuestsTool(Tool):
    name = "list_guests"
    description = "List all guests for an event with optional filters. Returns dict with count and guests array."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "rsvp_status": {"type": "string", "description": "Filter by RSVP status: pending, confirmed, declined (optional)", "nullable": True},
        "category": {"type": "string", "description": "Filter by category: VIP, family, friends, colleagues (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, rsvp_status: str = None, category: str = None) -> dict:
        try:
            params = {}
            if rsvp_status:
                params["rsvp_status"] = rsvp_status
            if category:
                params["category"] = category

            response = requests.get(f"{BASE_URL}/guests/events/{event_id}/guests", params=params, timeout=5)
            response.raise_for_status()
            guests = response.json()

            return {
                "success": True,
                "count": len(guests),
                "guests": guests,
                "event_id": event_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist"
            }


class AddGuestTool(Tool):
    name = "add_guest"
    description = "Add a single guest to an event. Returns the created guest object."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "first_name": {"type": "string", "description": "First name"},
        "last_name": {"type": "string", "description": "Last name (optional)", "nullable": True},
        "email": {"type": "string", "description": "Email address (optional)", "nullable": True},
        "category": {"type": "string", "description": "Category: VIP, family, friends, colleagues (optional)", "nullable": True},
        "plus_ones_allowed": {"type": "integer", "description": "Number of plus ones allowed (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, first_name: str, last_name: str = None,
                email: str = None, category: str = "guest", plus_ones_allowed: int = 0) -> dict:
        try:
            data = {
                "first_name": first_name,
                "category": category,
                "plus_ones_allowed": plus_ones_allowed
            }
            if last_name:
                data["last_name"] = last_name
            if email:
                data["email"] = email

            response = requests.post(f"{BASE_URL}/guests/events/{event_id}/guests", json=data, timeout=10)
            response.raise_for_status()
            guest = response.json()

            return {
                "success": True,
                "guest": guest
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist or guest data is invalid"
            }


class GetGuestTool(Tool):
    name = "get_guest"
    description = "Get details of a specific guest by ID. Returns guest object."
    inputs = {
        "guest_id": {"type": "integer", "description": "Guest ID"}
    }
    output_type = "object"

    def forward(self, guest_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/guests/guests/{guest_id}", timeout=5)
            response.raise_for_status()
            guest = response.json()

            return {
                "success": True,
                "guest": guest
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Guest ID {guest_id} may not exist"
            }


class UpdateGuestTool(Tool):
    name = "update_guest"
    description = "Update an existing guest (RSVP status, dietary restrictions, etc.). Returns updated guest object."
    inputs = {
        "guest_id": {"type": "integer", "description": "Guest ID"},
        "rsvp_status": {"type": "string", "description": "New RSVP status: pending, confirmed, declined (optional)", "nullable": True},
        "dietary_restrictions": {"type": "string", "description": "Dietary restrictions (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, guest_id: int, rsvp_status: str = None, dietary_restrictions: str = None) -> dict:
        try:
            data = {}
            if rsvp_status:
                data["rsvp_status"] = rsvp_status
            if dietary_restrictions:
                data["dietary_restrictions"] = dietary_restrictions

            response = requests.put(f"{BASE_URL}/guests/guests/{guest_id}", json=data, timeout=10)
            response.raise_for_status()
            guest = response.json()

            return {
                "success": True,
                "guest": guest
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Guest ID {guest_id} may not exist or update data is invalid"
            }


class DeleteGuestTool(Tool):
    name = "delete_guest"
    description = "Delete a guest by ID. Returns success confirmation."
    inputs = {
        "guest_id": {"type": "integer", "description": "Guest ID"}
    }
    output_type = "object"

    def forward(self, guest_id: int) -> dict:
        try:
            response = requests.delete(f"{BASE_URL}/guests/guests/{guest_id}", timeout=10)
            response.raise_for_status()

            return {
                "success": True,
                "guest_id": guest_id,
                "message": "Guest deleted successfully"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Guest ID {guest_id} may not exist or cannot be deleted"
            }


class GetGuestStatsTool(Tool):
    name = "get_guest_stats"
    description = "Get guest statistics and RSVP progress for an event. Returns stats object."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/guests/events/{event_id}/guests/stats", timeout=5)
            response.raise_for_status()
            stats = response.json()

            return {
                "success": True,
                "event_id": event_id,
                "stats": stats
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist"
            }


class CheckInGuestTool(Tool):
    name = "check_in_guest"
    description = "Mark guest as checked in at the event. Returns check-in confirmation with timestamp."
    inputs = {
        "guest_id": {"type": "integer", "description": "Guest ID"}
    }
    output_type = "object"

    def forward(self, guest_id: int) -> dict:
        try:
            response = requests.post(f"{BASE_URL}/guests/guests/{guest_id}/check-in", timeout=10)
            response.raise_for_status()
            result = response.json()

            return {
                "success": True,
                "guest_id": guest_id,
                "guest_name": result.get('guest_name'),
                "checked_in_at": result.get('checked_in_at')
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Guest ID {guest_id} may not exist or is already checked in"
            }


# ============================================================================
# CLIENT REQUEST TOOLS (5)
# ============================================================================

class ListClientRequestsTool(Tool):
    name = "list_client_requests"
    description = "List all client requests for an event or all events. Returns dict with count and requests array."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID (optional - if omitted, shows all planner requests)", "nullable": True},
        "status": {"type": "string", "description": "Filter by status: pending, resolved, rejected (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int = None, status: str = None) -> dict:
        try:
            if event_id:
                # Event-specific requests
                params = {}
                if status:
                    params["status"] = status
                response = requests.get(f"{BASE_URL}/events/{event_id}/client-requests", params=params, timeout=5)
            else:
                # All planner requests
                params = {}
                if status:
                    params["status"] = status
                response = requests.get(f"{BASE_URL}/planner/client-requests", params=params, timeout=5)

            response.raise_for_status()
            requests_data = response.json()

            return {
                "success": True,
                "count": len(requests_data) if isinstance(requests_data, list) else requests_data.get('count', 0),
                "requests": requests_data if isinstance(requests_data, list) else requests_data.get('requests', []),
                "event_id": event_id
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check event_id exists or backend API connection"
            }


class GetClientRequestTool(Tool):
    name = "get_client_request"
    description = "Get details of a specific client request by ID. Returns request object with full details."
    inputs = {
        "request_id": {"type": "integer", "description": "Client Request ID"}
    }
    output_type = "object"

    def forward(self, request_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/client-requests/{request_id}", timeout=5)
            response.raise_for_status()
            request_data = response.json()

            return {
                "success": True,
                "request": request_data
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Client request ID {request_id} may not exist"
            }


class ResolveClientRequestTool(Tool):
    name = "resolve_client_request"
    description = "Mark a client request as resolved with optional response note. Returns updated request."
    inputs = {
        "request_id": {"type": "integer", "description": "Client Request ID"},
        "resolution_note": {"type": "string", "description": "Note explaining how the request was resolved (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, request_id: int, resolution_note: str = None) -> dict:
        try:
            data = {}
            if resolution_note:
                data["resolution_note"] = resolution_note

            response = requests.put(f"{BASE_URL}/client-requests/{request_id}/resolve", json=data, timeout=10)
            response.raise_for_status()
            request_data = response.json()

            return {
                "success": True,
                "request": request_data,
                "message": "Client request resolved successfully"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Client request ID {request_id} may not exist or is already resolved"
            }


class RejectClientRequestTool(Tool):
    name = "reject_client_request"
    description = "Reject a client request with optional reason. Returns updated request."
    inputs = {
        "request_id": {"type": "integer", "description": "Client Request ID"},
        "rejection_reason": {"type": "string", "description": "Reason for rejection (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, request_id: int, rejection_reason: str = None) -> dict:
        try:
            data = {}
            if rejection_reason:
                data["rejection_reason"] = rejection_reason

            response = requests.put(f"{BASE_URL}/client-requests/{request_id}/reject", json=data, timeout=10)
            response.raise_for_status()
            request_data = response.json()

            return {
                "success": True,
                "request": request_data,
                "message": "Client request rejected"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Client request ID {request_id} may not exist"
            }


class CheckAutoResolveRequestTool(Tool):
    name = "check_auto_resolve_request"
    description = "Check if a client request can be auto-resolved by AI and propose changes. Returns auto-resolution analysis."
    inputs = {
        "request_id": {"type": "integer", "description": "Client Request ID"}
    }
    output_type = "object"

    def forward(self, request_id: int) -> dict:
        try:
            response = requests.post(f"{BASE_URL}/client-requests/{request_id}/check-auto-resolution", timeout=15)
            response.raise_for_status()
            result = response.json()

            return {
                "success": True,
                "request_id": request_id,
                "can_auto_resolve": result.get('can_auto_resolve', False),
                "analysis": result.get('analysis', {}),
                "suggested_changes": result.get('suggested_changes', [])
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Client request ID {request_id} may not exist or AI analysis failed"
            }


# ============================================================================
# AI INBOX / CONVERSATION TOOLS (5)
# ============================================================================

class ListConversationsTool(Tool):
    name = "list_conversations"
    description = "List all AI Inbox conversations for the planner. Returns dict with count and conversations array."
    inputs = {
        "status": {"type": "string", "description": "Filter by status: active, archived (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, status: str = "active") -> dict:
        try:
            # Note: This assumes there's a planner session or we use planner_id
            # For now, we'll call the inbox endpoint directly
            params = {}
            if status:
                params["status"] = status

            # This would need to be adapted based on actual planner auth
            # For tool purposes, we'll make a direct GET to inbox data endpoint if it exists
            # Since this is web-based, we might need to create a new API endpoint

            # Placeholder return for now - needs proper API endpoint
            return {
                "success": False,
                "error": "Not implemented - needs API endpoint for conversation listing",
                "suggestion": "Create GET /planner/conversations API endpoint first"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check planner authentication"
            }


class GetConversationTool(Tool):
    name = "get_conversation"
    description = "Get full conversation details with all messages. Returns conversation object with messages array."
    inputs = {
        "conversation_id": {"type": "integer", "description": "Conversation ID"}
    }
    output_type = "object"

    def forward(self, conversation_id: int) -> dict:
        try:
            # Placeholder - needs proper API endpoint
            return {
                "success": False,
                "error": "Not implemented - needs API endpoint for conversation details",
                "suggestion": "Create GET /planner/conversations/{id} API endpoint first"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Conversation ID {conversation_id} may not exist"
            }


class SendMessageTool(Tool):
    name = "send_message"
    description = "Send a message in a conversation as the AI assistant. Returns the created message."
    inputs = {
        "conversation_id": {"type": "integer", "description": "Conversation ID"},
        "content": {"type": "string", "description": "Message content"}
    }
    output_type = "object"

    def forward(self, conversation_id: int, content: str) -> dict:
        try:
            # Placeholder - needs proper API endpoint
            return {
                "success": False,
                "error": "Not implemented - needs API endpoint for sending messages",
                "suggestion": "Create POST /planner/conversations/{id}/messages API endpoint first"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Conversation ID {conversation_id} may not exist"
            }


class ArchiveConversationTool(Tool):
    name = "archive_conversation"
    description = "Archive a conversation in AI Inbox. Returns success confirmation."
    inputs = {
        "conversation_id": {"type": "integer", "description": "Conversation ID"}
    }
    output_type = "object"

    def forward(self, conversation_id: int) -> dict:
        try:
            response = requests.post(f"{BASE_URL}/planner/inbox/{conversation_id}/archive", timeout=10)
            response.raise_for_status()

            return {
                "success": True,
                "conversation_id": conversation_id,
                "message": "Conversation archived successfully"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Conversation ID {conversation_id} may not exist or is already archived"
            }


# ============================================================================
# ANALYTICS & REASONING TOOLS (4)
# ============================================================================

class AnalyzeEventProgressTool(Tool):
    name = "analyze_event_progress"
    description = "Analyze overall event progress and provide insights. Returns comprehensive analysis with recommendations."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            # Gather data from multiple sources
            event_response = requests.get(f"{BASE_URL}/events/{event_id}", timeout=5)
            task_stats_response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks/stats", timeout=5)
            guest_stats_response = requests.get(f"{BASE_URL}/guests/events/{event_id}/guests/stats", timeout=5)

            event_response.raise_for_status()
            task_stats_response.raise_for_status()
            guest_stats_response.raise_for_status()

            event = event_response.json()
            task_stats = task_stats_response.json()
            guest_stats = guest_stats_response.json()

            # Calculate overall completion percentage
            task_completion = task_stats.get('completion_percentage', 0)
            rsvp_response_rate = guest_stats.get('response_rate', 0)

            overall_progress = (task_completion + rsvp_response_rate) / 2

            # Identify blockers
            blockers = []
            if task_completion < 50:
                blockers.append(f"Task completion low ({task_completion}%)")
            if rsvp_response_rate < 50:
                blockers.append(f"RSVP response rate low ({rsvp_response_rate}%)")

            # Recommendations
            recommendations = []
            if task_stats.get('critical_tasks_pending', 0) > 0:
                recommendations.append(f"Complete {task_stats['critical_tasks_pending']} critical tasks")
            if guest_stats.get('pending_rsvps', 0) > 10:
                recommendations.append("Send RSVP reminders to pending guests")

            return {
                "success": True,
                "event_id": event_id,
                "event_name": event.get('name'),
                "overall_progress": round(overall_progress, 1),
                "task_completion": task_completion,
                "rsvp_response_rate": rsvp_response_rate,
                "blockers": blockers,
                "recommendations": recommendations,
                "task_stats": task_stats,
                "guest_stats": guest_stats
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist or data fetch failed"
            }


class ProposeSolutionTool(Tool):
    name = "propose_solution"
    description = "Analyze a problem and propose actionable solutions. Returns structured proposal with steps."
    inputs = {
        "problem": {"type": "string", "description": "Description of the problem to solve"},
        "context": {"type": "string", "description": "Additional context (event_id, task info, etc.) (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, problem: str, context: str = None) -> dict:
        # This is a reasoning tool that structures thinking
        # It doesn't call APIs but provides structured analysis

        proposal = {
            "success": True,
            "problem": problem,
            "context": context,
            "analysis": {
                "identified_issue": problem,
                "possible_causes": [
                    "Needs investigation with actual data",
                    "Check related tasks and dependencies",
                    "Review client requests for related issues"
                ],
                "impact": "To be assessed based on event criticality"
            },
            "proposed_solutions": [
                {
                    "solution": "Gather more data",
                    "steps": [
                        "Use get_event to fetch event details",
                        "Use list_tasks to check task status",
                        "Use list_guests to check guest RSVPs"
                    ],
                    "priority": "high"
                },
                {
                    "solution": "Take immediate action",
                    "steps": [
                        "Identify critical tasks using get_task_stats",
                        "Update task priorities if needed",
                        "Communicate with stakeholders"
                    ],
                    "priority": "medium"
                }
            ],
            "next_actions": [
                "Investigate current state using available tools",
                "Identify most urgent blocker",
                "Propose specific solution based on findings"
            ]
        }

        return proposal


class SuggestTasksTool(Tool):
    name = "suggest_tasks"
    description = "Suggest tasks based on event type and current progress. Returns array of suggested tasks."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "focus_area": {"type": "string", "description": "Focus area: venue, catering, decor, guests, vendors, logistics (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, focus_area: str = None) -> dict:
        try:
            # Get event details
            event_response = requests.get(f"{BASE_URL}/events/{event_id}", timeout=5)
            event_response.raise_for_status()
            event = event_response.json()

            # Get existing tasks
            tasks_response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks", timeout=5)
            tasks_response.raise_for_status()
            existing_tasks = tasks_response.json()

            event_type = event.get('event_type', 'general')
            existing_titles = [t.get('title', '').lower() for t in existing_tasks]

            # Generic task suggestions based on common event needs
            all_suggestions = {
                "venue": [
                    "Confirm venue booking and deposit",
                    "Do venue walkthrough",
                    "Finalize floor plan and seating"
                ],
                "catering": [
                    "Book caterer",
                    "Finalize menu",
                    "Confirm dietary restrictions with caterer"
                ],
                "decor": [
                    "Choose decoration theme",
                    "Book florist",
                    "Arrange for setup crew"
                ],
                "guests": [
                    "Send invitations",
                    "Track RSVPs",
                    "Send event reminders 1 week before"
                ],
                "vendors": [
                    "Book photographer",
                    "Book entertainment/DJ",
                    "Confirm all vendor contracts"
                ],
                "logistics": [
                    "Arrange transportation",
                    "Create day-of timeline",
                    "Prepare emergency contacts list"
                ]
            }

            # Filter suggestions based on focus area
            if focus_area and focus_area in all_suggestions:
                suggestions = all_suggestions[focus_area]
            else:
                # Combine all
                suggestions = []
                for tasks in all_suggestions.values():
                    suggestions.extend(tasks)

            # Filter out tasks that already exist (by similar title)
            new_suggestions = [
                s for s in suggestions
                if not any(s.lower() in existing_title for existing_title in existing_titles)
            ]

            return {
                "success": True,
                "event_id": event_id,
                "event_type": event_type,
                "focus_area": focus_area,
                "existing_task_count": len(existing_tasks),
                "suggested_tasks": new_suggestions[:10],  # Limit to top 10
                "total_suggestions": len(new_suggestions)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Event ID {event_id} may not exist"
            }


class GetEventNotificationsTool(Tool):
    name = "get_event_notifications"
    description = "Get recent notifications and updates for the planner. Returns notifications array."
    inputs = {}
    output_type = "object"

    def forward(self) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/planner/notifications", timeout=5)
            response.raise_for_status()
            notifications = response.json()

            return {
                "success": True,
                "count": len(notifications),
                "notifications": notifications
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Check backend API connection and planner authentication"
            }


# ============================================================================
# MEETING MANAGEMENT TOOLS (3) - NEW!
# ============================================================================

class ProcessMeetingNotesTool(Tool):
    name = "process_meeting_notes"
    description = "Process meeting notes with AI to extract action items, decisions, concerns and propose tasks. Returns meeting with AI insights and task proposals."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID this meeting is for"},
        "title": {"type": "string", "description": "Meeting title"},
        "raw_notes": {"type": "string", "description": "The meeting notes text to process"},
        "meeting_type": {"type": "string", "description": "Meeting type: client, vendor, internal, site_visit, planning (optional)", "nullable": True},
        "meeting_date": {"type": "string", "description": "Meeting date YYYY-MM-DD (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, event_id: int, title: str, raw_notes: str, meeting_type: str = None, meeting_date: str = None) -> dict:
        try:
            data = {
                "event_id": event_id,
                "title": title,
                "raw_notes": raw_notes
            }
            if meeting_type:
                data["meeting_type"] = meeting_type
            if meeting_date:
                data["meeting_date"] = meeting_date

            response = requests.post(f"{BASE_URL}/planner/meetings/process", json=data, timeout=30)
            response.raise_for_status()
            result = response.json()

            return {
                "success": True,
                "meeting_id": result.get("meeting_id"),
                "ai_summary": result.get("ai_summary"),
                "action_items_count": result.get("action_items_count", 0),
                "task_proposals_count": result.get("task_proposals_count", 0),
                "extracted_insights": result.get("extracted_insights", {}),
                "message": "Meeting notes processed successfully. Task proposals awaiting review."
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Ensure event_id exists and raw_notes is not empty. AI processing may take 10-30 seconds."
            }


class GetMeetingTool(Tool):
    name = "get_meeting"
    description = "Get a specific meeting with notes, AI insights, and task proposals. Returns full meeting details."
    inputs = {
        "meeting_id": {"type": "integer", "description": "Meeting ID"}
    }
    output_type = "object"

    def forward(self, meeting_id: int) -> dict:
        try:
            response = requests.get(f"{BASE_URL}/planner/meetings/{meeting_id}", timeout=5)
            response.raise_for_status()
            meeting = response.json()

            return {
                "success": True,
                "meeting": meeting,
                "summary": {
                    "id": meeting.get("id"),
                    "title": meeting.get("title"),
                    "event_id": meeting.get("event_id"),
                    "processed": meeting.get("processed", False),
                    "task_proposals_count": meeting.get("task_proposals_count", 0),
                    "approved_proposals_count": meeting.get("approved_proposals_count", 0),
                    "pending_proposals": meeting.get("task_proposals_count", 0) - meeting.get("approved_proposals_count", 0)
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Meeting ID {meeting_id} may not exist. Use list_meetings to see all meetings."
            }


class ReviewTaskProposalTool(Tool):
    name = "review_task_proposal"
    description = "Approve or reject an AI-proposed task. If approved, creates the actual task. Returns result with created task if approved."
    inputs = {
        "proposal_id": {"type": "integer", "description": "Task proposal ID"},
        "action": {"type": "string", "description": "Action: approve or reject"},
        "review_notes": {"type": "string", "description": "Optional notes explaining the decision", "nullable": True}
    }
    output_type = "object"

    def forward(self, proposal_id: int, action: str, review_notes: str = None) -> dict:
        try:
            if action not in ["approve", "reject"]:
                return {
                    "success": False,
                    "error": "Invalid action. Must be 'approve' or 'reject'"
                }

            data = {
                "action": action
            }
            if review_notes:
                data["review_notes"] = review_notes

            response = requests.post(f"{BASE_URL}/planner/task-proposals/{proposal_id}/review", json=data, timeout=10)
            response.raise_for_status()
            result = response.json()

            return {
                "success": True,
                "action": action,
                "proposal_id": proposal_id,
                "created_task_id": result.get("created_task_id") if action == "approve" else None,
                "message": result.get("message", f"Task proposal {action}ed successfully")
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": f"Proposal ID {proposal_id} may not exist or action is invalid"
            }


# ============================================================================
# ADVANCED AI TOOLS (Caroline's Smart Features)
# ============================================================================

class SmartTaskSuggestionsTool(Tool):
    name = "smart_task_suggestions"
    description = "Analyze event context and suggest intelligent task recommendations based on progress, deadlines, and missing areas. Returns prioritized suggestions with reasoning."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID to analyze"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            # Get event details
            event_response = requests.get(f"{BASE_URL}/events/{event_id}", timeout=5)
            event_response.raise_for_status()
            event = event_response.json()

            # Get existing tasks
            tasks_response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks", timeout=5)
            tasks_response.raise_for_status()
            tasks = tasks_response.json()

            # Get vendors
            vendors_response = requests.get(f"{BASE_URL}/vendors/events/{event_id}", timeout=5)
            vendors = vendors_response.json() if vendors_response.status_code == 200 else []

            # Get guests
            guests_response = requests.get(f"{BASE_URL}/guests/events/{event_id}", timeout=5)
            guests = guests_response.json() if guests_response.status_code == 200 else []

            # Analyze context
            suggestions = []

            # 1. Check if event has date - suggest timeline planning
            if not event.get('event_date'):
                suggestions.append({
                    "task": "Set event date",
                    "priority": "critical",
                    "category": "logistics",
                    "reasoning": "Event date not set - this blocks all other planning",
                    "urgency_score": 100
                })

            # 2. Check vendor coverage
            vendor_types_booked = set(v.get('vendor_type') for v in vendors)
            essential_vendors = ['photographer', 'caterer', 'venue']
            missing_vendors = [v for v in essential_vendors if v not in vendor_types_booked]

            for vendor_type in missing_vendors:
                suggestions.append({
                    "task": f"Book {vendor_type}",
                    "priority": "high",
                    "category": "vendors",
                    "reasoning": f"Essential vendor '{vendor_type}' not yet booked",
                    "urgency_score": 85
                })

            # 3. Check guest list progress
            if len(guests) == 0:
                suggestions.append({
                    "task": "Create guest list",
                    "priority": "high",
                    "category": "guests",
                    "reasoning": "No guests added yet - essential for planning catering and seating",
                    "urgency_score": 80
                })
            else:
                pending_rsvps = sum(1 for g in guests if g.get('rsvp_status') == 'pending')
                if pending_rsvps > len(guests) * 0.5:
                    suggestions.append({
                        "task": "Follow up on pending RSVPs",
                        "priority": "medium",
                        "category": "guests",
                        "reasoning": f"{pending_rsvps} guests haven't RSVP'd yet ({int(pending_rsvps/len(guests)*100)}%)",
                        "urgency_score": 60
                    })

            # 4. Check task distribution by category
            task_categories = {}
            for task in tasks:
                cat = task.get('category', 'other')
                task_categories[cat] = task_categories.get(cat, 0) + 1

            important_categories = ['logistics', 'catering', 'decor', 'vendors']
            for category in important_categories:
                if category not in task_categories:
                    suggestions.append({
                        "task": f"Plan {category} details",
                        "priority": "medium",
                        "category": category,
                        "reasoning": f"No tasks created for {category} category yet",
                        "urgency_score": 50
                    })

            # 5. Check for tasks without due dates
            tasks_without_dates = [t for t in tasks if not t.get('due_date') and t.get('status') != 'completed']
            if len(tasks_without_dates) > 3:
                suggestions.append({
                    "task": "Set deadlines for pending tasks",
                    "priority": "medium",
                    "category": "logistics",
                    "reasoning": f"{len(tasks_without_dates)} tasks don't have due dates - hard to track progress",
                    "urgency_score": 55
                })

            # Sort by urgency score
            suggestions.sort(key=lambda x: x["urgency_score"], reverse=True)

            return {
                "success": True,
                "event_id": event_id,
                "event_name": event.get('name'),
                "analysis": {
                    "total_tasks": len(tasks),
                    "total_vendors": len(vendors),
                    "total_guests": len(guests),
                    "has_date": bool(event.get('event_date'))
                },
                "suggestions": suggestions[:8],  # Top 8 suggestions
                "total_suggestions": len(suggestions)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class EventRiskAnalysisTool(Tool):
    name = "event_risk_analysis"
    description = "Analyze event for potential risks and issues based on progress, deadlines, and completion rates. Returns risk assessment with mitigation suggestions."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID to analyze"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            from datetime import datetime, timedelta

            # Get event details
            event_response = requests.get(f"{BASE_URL}/events/{event_id}", timeout=5)
            event_response.raise_for_status()
            event = event_response.json()

            # Get tasks
            tasks_response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks", timeout=5)
            tasks = tasks_response.json() if tasks_response.status_code == 200 else []

            risks = []
            risk_score = 0  # 0-100

            # 1. Check event date proximity
            event_date = event.get('event_date')
            if event_date:
                try:
                    date_obj = datetime.strptime(event_date, "%Y-%m-%d")
                    days_until = (date_obj - datetime.now()).days

                    # 2. Calculate completion rate
                    completed_tasks = sum(1 for t in tasks if t.get('status') == 'completed')
                    completion_rate = (completed_tasks / len(tasks) * 100) if len(tasks) > 0 else 0

                    # Risk: Event soon but low completion
                    if days_until <= 30 and completion_rate < 50:
                        risk_score += 40
                        risks.append({
                            "type": "deadline_pressure",
                            "severity": "high",
                            "title": f"Event in {days_until} days with only {int(completion_rate)}% complete",
                            "impact": "High risk of missing critical preparations",
                            "mitigation": "Prioritize urgent tasks and consider delegating"
                        })
                    elif days_until <= 7 and completion_rate < 80:
                        risk_score += 60
                        risks.append({
                            "type": "critical_deadline",
                            "severity": "critical",
                            "title": f"Event in {days_until} days - urgent action needed",
                            "impact": "Very high risk of incomplete event preparation",
                            "mitigation": "Emergency planning session recommended, focus only on critical items"
                        })

                    # Risk: Overdue tasks
                    today = datetime.now().date()
                    overdue_tasks = []
                    for task in tasks:
                        if task.get('due_date') and task.get('status') != 'completed':
                            try:
                                due_date = datetime.strptime(task['due_date'], "%Y-%m-%d").date()
                                if due_date < today:
                                    overdue_tasks.append(task)
                            except:
                                pass

                    if overdue_tasks:
                        risk_score += len(overdue_tasks) * 5
                        risks.append({
                            "type": "overdue_tasks",
                            "severity": "medium",
                            "title": f"{len(overdue_tasks)} overdue task(s)",
                            "impact": "Delayed tasks may cascade and affect event timeline",
                            "mitigation": f"Review and reschedule overdue tasks: {', '.join([t.get('title', '')[:30] for t in overdue_tasks[:3]])}"
                        })
                except:
                    pass
            else:
                risk_score += 30
                risks.append({
                    "type": "missing_date",
                    "severity": "high",
                    "title": "Event date not set",
                    "impact": "Cannot plan timeline or set deadlines",
                    "mitigation": "Set event date immediately to enable proper planning"
                })

            # 3. Check critical task categories
            categories = set(t.get('category') for t in tasks)
            critical_categories = ['venue', 'catering', 'logistics']
            missing_critical = [c for c in critical_categories if c not in categories]

            if missing_critical:
                risk_score += len(missing_critical) * 10
                risks.append({
                    "type": "missing_categories",
                    "severity": "medium",
                    "title": f"Missing critical categories: {', '.join(missing_critical)}",
                    "impact": "Important event aspects may be overlooked",
                    "mitigation": f"Create tasks for: {', '.join(missing_critical)}"
                })

            # 4. Budget risk (if available)
            # This would require budget data from vendors endpoint

            # Calculate overall risk level
            if risk_score >= 70:
                risk_level = "critical"
            elif risk_score >= 40:
                risk_level = "high"
            elif risk_score >= 20:
                risk_level = "medium"
            else:
                risk_level = "low"

            return {
                "success": True,
                "event_id": event_id,
                "event_name": event.get('name'),
                "risk_score": min(risk_score, 100),
                "risk_level": risk_level,
                "risks": risks,
                "risk_count": len(risks),
                "recommendations": "Immediate action required" if risk_level in ["critical", "high"] else "Monitor closely"
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class TimelineOptimizationTool(Tool):
    name = "timeline_optimization"
    description = "Analyze task order and suggest optimal timeline based on dependencies and deadlines. Returns recommended task sequence."
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID to optimize"}
    }
    output_type = "object"

    def forward(self, event_id: int) -> dict:
        try:
            # Get tasks
            tasks_response = requests.get(f"{BASE_URL}/tasks/events/{event_id}/tasks", timeout=5)
            tasks = tasks_response.json() if tasks_response.status_code == 200 else []

            if not tasks:
                return {
                    "success": True,
                    "message": "No tasks to optimize",
                    "optimizations": []
                }

            optimizations = []

            # 1. Identify tasks without due dates
            no_date_tasks = [t for t in tasks if not t.get('due_date') and t.get('status') != 'completed']
            if no_date_tasks:
                optimizations.append({
                    "type": "missing_deadlines",
                    "priority": "high",
                    "affected_tasks": len(no_date_tasks),
                    "recommendation": f"Assign due dates to {len(no_date_tasks)} tasks for better timeline planning",
                    "task_examples": [t.get('title', '')[:40] for t in no_date_tasks[:3]]
                })

            # 2. Detect logical dependencies (based on task titles/categories)
            dependency_suggestions = []

            # Common event planning dependencies
            dependency_patterns = [
                ("venue", "catering", "Catering should be planned after venue is confirmed"),
                ("guests", "catering", "Finalize guest count before confirming catering"),
                ("decor", "setup", "Decor should be planned before setup day"),
            ]

            task_by_category = {}
            for task in tasks:
                cat = task.get('category', 'other')
                if cat not in task_by_category:
                    task_by_category[cat] = []
                task_by_category[cat].append(task)

            for cat1, cat2, reasoning in dependency_patterns:
                if cat1 in task_by_category and cat2 in task_by_category:
                    dependency_suggestions.append({
                        "type": "dependency",
                        "category_from": cat1,
                        "category_to": cat2,
                        "reasoning": reasoning
                    })

            if dependency_suggestions:
                optimizations.append({
                    "type": "task_dependencies",
                    "priority": "medium",
                    "affected_tasks": len(dependency_suggestions),
                    "recommendation": "Consider task dependencies when scheduling",
                    "dependencies": dependency_suggestions
                })

            # 3. Suggest task spacing
            # Group by priority and suggest distribution
            high_priority = [t for t in tasks if t.get('priority') == 'high' and t.get('status') != 'completed']
            if len(high_priority) > 5:
                optimizations.append({
                    "type": "workload_balance",
                    "priority": "medium",
                    "affected_tasks": len(high_priority),
                    "recommendation": f"{len(high_priority)} high-priority tasks - consider spreading deadlines to avoid overwhelm",
                    "suggestion": "Distribute high-priority tasks across multiple weeks"
                })

            return {
                "success": True,
                "event_id": event_id,
                "total_tasks": len(tasks),
                "completed_tasks": sum(1 for t in tasks if t.get('status') == 'completed'),
                "optimizations": optimizations,
                "optimization_count": len(optimizations)
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


# ============================================================================
# MEMORY SYSTEM (Caroline's Long-Term Memory)
# ============================================================================

class SaveMemoryTool(Tool):
    name = "save_memory"
    description = "Save important information to long-term memory for future reference. Use this when you learn something important about the planner, an event, or a preference that should be remembered."
    inputs = {
        "key": {"type": "string", "description": "Memory key/identifier (e.g., 'preferred_photographer', 'client_budget_concern')"},
        "value": {"type": "string", "description": "Memory value/content to save"},
        "category": {"type": "string", "description": "Memory category: preference, fact, concern, decision, goal (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, key: str, value: str, category: str = "fact") -> dict:
        try:
            # Save memory to conversation metadata (via API)
            # For now, we'll use a simple file-based storage
            # In production, this would go to database

            import os
            import json
            from datetime import datetime

            # Memory file path (per planner - would use planner_id in real implementation)
            memory_dir = "/tmp/caroline_memory"
            os.makedirs(memory_dir, exist_ok=True)
            memory_file = os.path.join(memory_dir, "memories.json")

            # Load existing memories
            if os.path.exists(memory_file):
                with open(memory_file, 'r') as f:
                    memories = json.load(f)
            else:
                memories = {}

            # Save new memory
            memories[key] = {
                "value": value,
                "category": category,
                "timestamp": datetime.utcnow().isoformat(),
                "access_count": 0
            }

            # Write back
            with open(memory_file, 'w') as f:
                json.dump(memories, f, indent=2)

            return {
                "success": True,
                "message": f"Memory saved: {key}",
                "key": key,
                "category": category
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class RecallMemoryTool(Tool):
    name = "recall_memory"
    description = "Recall previously saved memories. Use this to remember information from past conversations or context. Can search by key or category."
    inputs = {
        "key": {"type": "string", "description": "Specific memory key to recall (optional)", "nullable": True},
        "category": {"type": "string", "description": "Memory category to filter by (optional)", "nullable": True},
        "limit": {"type": "integer", "description": "Maximum number of memories to return (default 5)", "nullable": True}
    }
    output_type = "object"

    def forward(self, key: str = None, category: str = None, limit: int = 5) -> dict:
        try:
            import os
            import json

            memory_dir = "/tmp/caroline_memory"
            memory_file = os.path.join(memory_dir, "memories.json")

            if not os.path.exists(memory_file):
                return {
                    "success": True,
                    "memories": [],
                    "count": 0,
                    "message": "No memories saved yet"
                }

            # Load memories
            with open(memory_file, 'r') as f:
                all_memories = json.load(f)

            # Filter memories
            filtered = []

            if key:
                # Specific key lookup
                if key in all_memories:
                    mem = all_memories[key]
                    mem["key"] = key
                    # Update access count
                    mem["access_count"] = mem.get("access_count", 0) + 1
                    filtered.append(mem)
            else:
                # Get all or by category
                for k, v in all_memories.items():
                    if category is None or v.get("category") == category:
                        v["key"] = k
                        # Update access count
                        v["access_count"] = v.get("access_count", 0) + 1
                        filtered.append(v)

            # Sort by timestamp (most recent first)
            filtered.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

            # Limit results
            filtered = filtered[:limit]

            # Update access counts in file
            for mem in filtered:
                k = mem["key"]
                if k in all_memories:
                    all_memories[k]["access_count"] = mem["access_count"]

            with open(memory_file, 'w') as f:
                json.dump(all_memories, f, indent=2)

            return {
                "success": True,
                "memories": filtered,
                "count": len(filtered),
                "searched_by": "key" if key else ("category: " + category if category else "all")
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "memories": []
            }


# ============================================================================
# NEWS & CONTENT ANALYSIS TOOLS (3) - NEW! 
# ============================================================================

class ReadNewsArticleTool(Tool):
    name = "read_news_article"
    description = """Read and extract content from a news article URL.
    Returns the article title, text content, and metadata.
    Use this to analyze news, blog posts, or any web content relevant to event planning."""
    inputs = {
        "url": {"type": "string", "description": "Full URL of the article to read"}
    }
    output_type = "object"

    def forward(self, url: str) -> dict:
        try:
            import requests
            from bs4 import BeautifulSoup

            # Fetch the URL
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()

            # Parse HTML
            soup = BeautifulSoup(response.content, 'html.parser')

            # Extract title
            title = soup.find('title')
            title_text = title.get_text().strip() if title else "No title found"

            # Extract main content (try common article tags)
            content = ""

            # Try article tag first
            article = soup.find('article')
            if article:
                paragraphs = article.find_all('p')
                content = '\n\n'.join([p.get_text().strip() for p in paragraphs if p.get_text().strip()])

            # Fallback to all paragraphs
            if not content:
                paragraphs = soup.find_all('p')
                content = '\n\n'.join([p.get_text().strip() for p in paragraphs[:20] if p.get_text().strip()])

            # Extract metadata
            description = soup.find('meta', attrs={'name': 'description'})
            desc_text = description.get('content', '') if description else ''

            return {
                "success": True,
                "url": url,
                "title": title_text,
                "content": content[:5000],  # Limit to 5000 chars
                "description": desc_text,
                "content_length": len(content),
                "paragraphs_found": len(content.split('\n\n'))
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "url": url,
                "suggestion": "Check if URL is valid and accessible"
            }


class ReadRSSFeedTool(Tool):
    name = "read_rss_feed"
    description = """Read RSS feed and get latest articles/posts.
    Returns list of recent articles with titles, links, and summaries.
    Use this to monitor event industry news, vendor updates, or trend sources."""
    inputs = {
        "feed_url": {"type": "string", "description": "RSS feed URL"},
        "max_items": {"type": "integer", "description": "Maximum number of items to return (default 10)", "nullable": True}
    }
    output_type = "object"

    def forward(self, feed_url: str, max_items: int = 10) -> dict:
        try:
            import feedparser
            from datetime import datetime

            # Parse RSS feed
            feed = feedparser.parse(feed_url)

            if not feed.entries:
                return {
                    "success": False,
                    "error": "No entries found in feed",
                    "feed_url": feed_url
                }

            # Extract articles
            articles = []
            for entry in feed.entries[:max_items]:
                article = {
                    "title": entry.get('title', 'No title'),
                    "link": entry.get('link', ''),
                    "summary": entry.get('summary', entry.get('description', ''))[:500],
                    "published": entry.get('published', entry.get('updated', 'Unknown date'))
                }
                articles.append(article)

            return {
                "success": True,
                "feed_url": feed_url,
                "feed_title": feed.feed.get('title', 'Unknown feed'),
                "total_entries": len(feed.entries),
                "returned_count": len(articles),
                "articles": articles
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "feed_url": feed_url
            }


class AutoProcessNewsToTasksTool(Tool):
    name = "auto_process_news_to_tasks"
    description = """ POWER TOOL: Automatically read news article, interpret it, and create tasks.
    This is a complete workflow that:
    1. Reads article from URL
    2. Interprets content for event planning relevance
    3. Automatically creates tasks based on insights
    4. Returns summary of actions taken

    Use this for one-command news processing!"""
    inputs = {
        "url": {"type": "string", "description": "URL of news article to process"},
        "event_id": {"type": "integer", "description": "Event ID to create tasks for (optional)", "nullable": True},
        "auto_create_tasks": {"type": "boolean", "description": "Automatically create tasks (default True)", "nullable": True}
    }
    output_type = "object"

    def forward(self, url: str, event_id: int = None, auto_create_tasks: bool = True) -> dict:
        """
        Complete automatic workflow: URL → Read → Interpret → Create Tasks → Summary
        """
        try:
            # Step 1: Read the article
            read_tool = ReadNewsArticleTool()
            article_result = read_tool.forward(url)

            if not article_result.get("success"):
                return {
                    "success": False,
                    "error": f"Failed to read article: {article_result.get('error')}",
                    "url": url
                }

            title = article_result["title"]
            content = article_result["content"]

            # Step 2: Interpret for events
            interpret_tool = InterpretNewsForEventsTool()
            analysis = interpret_tool.forward(
                article_content=content,
                article_title=title,
                context=f"event_id {event_id}" if event_id else None
            )

            if not analysis.get("success"):
                return {
                    "success": False,
                    "error": "Failed to interpret article",
                    "article_read": True
                }

            # Step 3: Auto-create tasks if enabled
            tasks_created = []
            if auto_create_tasks and analysis.get("suggested_tasks"):
                create_tool = CreateTaskTool()

                for suggested_task in analysis["suggested_tasks"]:
                    if event_id:
                        # Create task via API
                        task_result = create_tool.forward(
                            event_id=event_id,
                            title=suggested_task["title"],
                            category=suggested_task.get("category", "Research"),
                            priority=suggested_task.get("priority", "medium"),
                            description=f"Auto-generated from article: {url}"
                        )

                        if task_result.get("success"):
                            tasks_created.append(task_result.get("task", {}))

            # Step 4: Return comprehensive summary
            return {
                "success": True,
                "url": url,
                "article_title": title,
                "article_summary": content[:300] + "...",

                # Analysis results
                "relevance_score": analysis["relevance"]["score"],
                "relevance_level": analysis["relevance"]["level"],
                "priority": analysis["priority"],

                # Insights
                "key_insights": analysis["key_insights"],
                "trends_identified": analysis["trends_identified"],
                "action_items": analysis["action_items"],

                # Tasks
                "tasks_suggested": len(analysis.get("suggested_tasks", [])),
                "tasks_created": len(tasks_created),
                "created_tasks": tasks_created,

                # Next steps
                "next_steps": self._generate_next_steps(analysis, tasks_created, event_id)
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "url": url
            }

    def _generate_next_steps(self, analysis: dict, tasks_created: list, event_id: int = None) -> list:
        """Generate recommended next steps."""
        steps = []

        if not event_id:
            steps.append("Assign tasks to a specific event using event_id parameter")

        if analysis.get("priority") == "high":
            steps.append(" HIGH PRIORITY: Review and act on insights immediately")

        if analysis.get("action_items"):
            steps.append(f"Complete {len(analysis['action_items'])} action items identified")

        if len(tasks_created) > 0:
            steps.append(f" {len(tasks_created)} tasks created - review and assign deadlines")
        else:
            steps.append("Review suggested tasks and create manually if needed")

        if analysis.get("trends_identified"):
            steps.append("Save trends to memory for future reference")

        return steps


class InterpretNewsForEventsTool(Tool):
    name = "interpret_news_for_events"
    description = """AI-powered interpretation of news/articles for event planning context.
    Analyzes content and extracts actionable insights, trends, and task suggestions.
    Use this after reading an article to understand implications for events."""
    inputs = {
        "article_content": {"type": "string", "description": "The article text content to analyze"},
        "article_title": {"type": "string", "description": "Article title"},
        "context": {"type": "string", "description": "Optional context: event type, focus area, etc.", "nullable": True}
    }
    output_type = "object"

    def forward(self, article_content: str, article_title: str, context: str = None) -> dict:
        """
        Interprets news article for event planning relevance.
        This is a structured analysis tool that helps Caroline understand
        how news/content relates to events and what actions to take.
        """
        try:
            # Structured analysis framework
            analysis = {
                "success": True,
                "article_title": article_title,
                "context": context or "general event planning",

                # Key insights extraction
                "key_insights": self._extract_insights(article_content),

                # Relevance assessment
                "relevance": self._assess_relevance(article_content, article_title),

                # Task suggestions
                "suggested_tasks": self._suggest_tasks(article_content, article_title, context),

                # Trend identification
                "trends_identified": self._identify_trends(article_content),

                # Action items
                "action_items": self._generate_actions(article_content, context),

                # Priority level
                "priority": self._assess_priority(article_content),
            }

            return analysis

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def _extract_insights(self, content: str) -> list:
        """Extract key insights from content using keyword matching."""
        insights = []
        keywords = {
            "trend": ["trend", "popular", "growing", "increase"],
            "warning": ["avoid", "risk", "mistake", "problem"],
            "opportunity": ["new", "innovative", "solution", "idea"],
            "best_practice": ["best", "recommend", "should", "tip"]
        }

        content_lower = content.lower()
        for category, words in keywords.items():
            if any(word in content_lower for word in words):
                # Find sentences containing these words
                sentences = content.split('.')
                relevant = [s.strip() for s in sentences if any(w in s.lower() for w in words)]
                if relevant:
                    insights.append({
                        "category": category,
                        "insight": relevant[0][:200]
                    })

        return insights[:5]  # Top 5 insights

    def _assess_relevance(self, content: str, title: str) -> dict:
        """Assess how relevant this is to event planning."""
        event_keywords = ["event", "wedding", "party", "conference", "venue",
                         "catering", "decoration", "guest", "planning", "celebration"]

        content_lower = (content + " " + title).lower()
        relevance_score = sum(1 for kw in event_keywords if kw in content_lower)

        return {
            "score": min(relevance_score * 10, 100),
            "level": "high" if relevance_score >= 3 else ("medium" if relevance_score >= 1 else "low"),
            "keywords_found": relevance_score
        }

    def _suggest_tasks(self, content: str, title: str, context: str) -> list:
        """Suggest concrete tasks based on article content."""
        tasks = []
        content_lower = content.lower()

        # Task patterns
        if "vendor" in content_lower or "supplier" in content_lower:
            tasks.append({
                "title": f"Research vendors mentioned in: {title[:50]}",
                "category": "Vendors",
                "priority": "medium"
            })

        if "trend" in content_lower:
            tasks.append({
                "title": f"Review trends from article: {title[:50]}",
                "category": "Research",
                "priority": "low"
            })

        if "deadline" in content_lower or "urgent" in content_lower:
            tasks.append({
                "title": f"Follow up on time-sensitive info from: {title[:50]}",
                "category": "Follow-up",
                "priority": "high"
            })

        return tasks[:3]

    def _identify_trends(self, content: str) -> list:
        """Identify trends mentioned in article."""
        trend_indicators = ["trend", "popular", "new", "2025", "2026", "growing", "emerging"]
        content_lower = content.lower()

        trends = []
        for indicator in trend_indicators:
            if indicator in content_lower:
                # Find context around the word
                idx = content_lower.find(indicator)
                if idx != -1:
                    snippet = content[max(0, idx-50):min(len(content), idx+100)]
                    trends.append(snippet.strip())

        return trends[:3]

    def _generate_actions(self, content: str, context: str) -> list:
        """Generate concrete action items."""
        actions = []

        # Action patterns
        if "contact" in content.lower() or "reach out" in content.lower():
            actions.append("Consider reaching out to mentioned vendors/contacts")

        if "book" in content.lower() or "reserve" in content.lower():
            actions.append("Check availability and make bookings if applicable")

        if "plan" in content.lower() or "schedule" in content.lower():
            actions.append("Update timeline or schedule based on article insights")

        return actions

    def _assess_priority(self, content: str) -> str:
        """Assess priority level of this information."""
        urgent_words = ["urgent", "deadline", "asap", "immediately", "critical"]
        content_lower = content.lower()

        if any(word in content_lower for word in urgent_words):
            return "high"
        elif "recommend" in content_lower or "should" in content_lower:
            return "medium"
        else:
            return "low"


# ============================================================================
# MULTI-AGENT DELEGATION SYSTEM (3) - NEW! 
# ============================================================================

class ListSubAgentsTool(Tool):
    name = "list_sub_agents"
    description = """List all available sub-agents that Caroline can delegate tasks to.
    Each sub-agent has specialized capabilities for different aspects of event planning.
    Use this to see what agents are available before delegating."""
    inputs = {}
    output_type = "object"

    def forward(self) -> dict:
        try:
            from multi_agent_system import list_available_agents
            return list_available_agents()
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class DelegateTaskToAgentTool(Tool):
    name = "delegate_task_to_agent"
    description = """Delegate a task to a specialized sub-agent.
    Caroline can offload specific tasks to agents with specialized capabilities.

    Available agents:
    - vendor_researcher: Find and vet vendors
    - news_monitor: Monitor industry news and trends
    - task_optimizer: Optimize task workflows
    - guest_manager: Handle guest-related tasks
    - budget_analyst: Monitor and analyze budgets

    The task will be queued and the agent will process it."""
    inputs = {
        "agent_id": {"type": "string", "description": "ID of the agent to delegate to (e.g., 'vendor_researcher')"},
        "task_description": {"type": "string", "description": "Clear description of what the agent should do"},
        "context": {"type": "object", "description": "Optional context (event_id, deadline, etc.)", "nullable": True},
        "priority": {"type": "string", "description": "Priority level: low, medium, high (default: medium)", "nullable": True}
    }
    output_type = "object"

    def forward(
        self,
        agent_id: str,
        task_description: str,
        context: dict = None,
        priority: str = "medium"
    ) -> dict:
        try:
            from multi_agent_system import delegate_to_agent
            return delegate_to_agent(agent_id, task_description, context, priority)
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "suggestion": "Use list_sub_agents() to see available agents"
            }


class GetDelegationStatusTool(Tool):
    name = "get_delegation_status"
    description = """Check status of delegated tasks.
    View all tasks delegated to sub-agents, their status (pending/completed),
    and workload distribution across agents."""
    inputs = {
        "agent_id": {"type": "string", "description": "Filter by specific agent (optional)", "nullable": True},
        "task_id": {"type": "integer", "description": "Get specific delegated task by ID (optional)", "nullable": True}
    }
    output_type = "object"

    def forward(self, agent_id: str = None, task_id: int = None) -> dict:
        try:
            from multi_agent_system import get_delegation_status
            return get_delegation_status(agent_id, task_id)
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


class SuggestBestAgentTool(Tool):
    name = "suggest_best_agent"
    description = """AI-powered suggestion of which sub-agent is best for a task.
    Analyzes task description and matches it with agent capabilities.
    Use this when you're not sure which agent to delegate to."""
    inputs = {
        "task_description": {"type": "string", "description": "Description of the task to delegate"}
    }
    output_type = "object"

    def forward(self, task_description: str) -> dict:
        try:
            from multi_agent_system import suggest_best_agent
            return suggest_best_agent(task_description)
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }


# ============================================================================
# ALL TOOLS COLLECTION
# ============================================================================

def get_all_tools():
    """Get all 61 EventFlow tools for smolagent - Caroline's SUPER ARSENAL! 

    Tools breakdown:
    - Events: 5
    - Tasks: 8
    - Vendors: 8
    - Guests: 7
    - Client Requests: 5
    - AI Inbox: 4
    - Analytics: 4
    - Meeting Management: 3
    - Advanced AI: 3
    - Memory: 2
    - News & Content Analysis: 4 (NEW! Including AutoProcess )
    - Multi-Agent Delegation: 4 (NEW! Team collaboration )
    """
    return [
        # Events (5)
        ListEventsTool(),
        CreateEventTool(),
        GetEventTool(),
        UpdateEventTool(),
        DeleteEventTool(),

        # Tasks (8)
        ListTasksTool(),
        CreateTaskTool(),
        GetTaskTool(),
        UpdateTaskTool(),
        DeleteTaskTool(),
        GetTaskStatsTool(),
        CreateTasksFromTemplateTool(),

        # Vendors (8)
        ListVendorsTool(),
        GetVendorTool(),
        RegisterVendorTool(),
        ListEventVendorsTool(),
        BookVendorTool(),
        EstimateBudgetTool(),
        UpdateVendorBookingTool(),

        # Guests (7)
        ListGuestsTool(),
        AddGuestTool(),
        GetGuestTool(),
        UpdateGuestTool(),
        DeleteGuestTool(),
        GetGuestStatsTool(),
        CheckInGuestTool(),

        # Client Requests (5)
        ListClientRequestsTool(),
        GetClientRequestTool(),
        ResolveClientRequestTool(),
        RejectClientRequestTool(),
        CheckAutoResolveRequestTool(),

        # AI Inbox / Conversations (4)
        ListConversationsTool(),
        GetConversationTool(),
        SendMessageTool(),
        ArchiveConversationTool(),

        # Analytics & Reasoning (4)
        AnalyzeEventProgressTool(),
        ProposeSolutionTool(),
        SuggestTasksTool(),
        GetEventNotificationsTool(),

        # Meeting Management (3)
        ProcessMeetingNotesTool(),
        GetMeetingTool(),
        ReviewTaskProposalTool(),

        # Advanced AI Tools (3) - Caroline's smart features
        SmartTaskSuggestionsTool(),
        EventRiskAnalysisTool(),
        TimelineOptimizationTool(),

        # Memory System (2) - NEW! Caroline's memory
        SaveMemoryTool(),
        RecallMemoryTool(),

        # News & Content Analysis (4) - NEW! 
        ReadNewsArticleTool(),
        ReadRSSFeedTool(),
        InterpretNewsForEventsTool(),
        AutoProcessNewsToTasksTool(),  #  POWER TOOL: Complete workflow!

        # Multi-Agent Delegation (4) - NEW! 
        ListSubAgentsTool(),
        DelegateTaskToAgentTool(),
        GetDelegationStatusTool(),
        SuggestBestAgentTool(),
    ]


def get_all_tools_with_refresh():
    """
    Get all tools with AUTO-REFRESH capability!

    This function dynamically reloads the smolagent_tools module,
    ensuring you always get the latest version of tools when starting
    the agent, regardless of which directory you're in.

     Usage: Replace get_all_tools() with get_all_tools_with_refresh()

    Example:
        # Old way (cached):
        tools = get_all_tools()

        # New way (always fresh):
        tools = get_all_tools_with_refresh()

    Returns:
        list: Fresh list of all 54 EventFlow tools
    """
    try:
        # Get current module name
        current_module = sys.modules[__name__]

        # Reload the module to get latest changes
        importlib.reload(current_module)

        # Re-import the get_all_tools function from reloaded module
        reloaded_get_all_tools = getattr(current_module, 'get_all_tools')

        # Return fresh tools
        return reloaded_get_all_tools()

    except Exception as e:
        print(f"Warning: Could not refresh tools: {e}")
        print(f"Falling back to cached tools...")
        # Fallback to regular get_all_tools if refresh fails
        return get_all_tools()
