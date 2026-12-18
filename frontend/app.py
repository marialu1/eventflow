"""EventFlow - Gradio Frontend for Event Planning Platform."""
import gradio as gr
import requests
from typing import List, Tuple
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import smolagent tools
try:
    from smolagents import CodeAgent, LiteLLMModel
    from smolagent_tools import get_all_tools_with_refresh
    from agent_chat_structured import StructuredExtractor
    AGENT_AVAILABLE = True
    # Initialize API key
    GROQ_API_KEY = os.environ["GROQ_API_KEY"]
    extractor = StructuredExtractor(api_key=GROQ_API_KEY)

    # Create agent with all tools (AUTO-REFRESH enabled!)
    def create_eventflow_agent():
        model = LiteLLMModel(
            model_id="groq/openai/gpt-oss-120b",
            temperature=0.1,  # Very low for deterministic tool calling
            api_key=GROQ_API_KEY,
            max_tokens=32000  # Conservative limit for reliability (was 65536)
        )
        # Load tools with auto-refresh to get latest changes
        tools = get_all_tools_with_refresh()
        print(f"Agent initialized with {len(tools)} tools (auto-refreshed)")
        return CodeAgent(
            tools=tools,
            model=model,
            max_steps=10,
            planning_interval=3,  # Re-plan every 3 steps for better context retention
            additional_authorized_imports=["requests", "json"]
        )
except Exception as e:
    print(f"Warning: Could not load smolagent: {e}")
    AGENT_AVAILABLE = False
    extractor = None

# API Configuration
API_URL = "http://localhost:8000"

# Global chat log for monitoring
CHAT_LOG = []

# Custom CSS for professional look
custom_css = """
.gradio-container {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    max-width: 1200px !important;
}
.success-message {
    padding: 15px;
    background-color: #d1fae5;
    border-left: 4px solid #10b981;
    border-radius: 4px;
    margin: 10px 0;
}
.error-message {
    padding: 15px;
    background-color: #fee2e2;
    border-left: 4px solid #ef4444;
    border-radius: 4px;
    margin: 10px 0;
}
"""


def create_event(name: str, event_date: str, venue_name: str, event_type: str) -> Tuple[str, str]:
    """Create a new event via API."""
    if not name or not event_date:
        return " Error: Event name and date are required!", ""
    
    try:
        response = requests.post(
            f"{API_URL}/events/",
            json={
                "name": name,
                "event_date": event_date,
                "venue_name": venue_name if venue_name else None,
                "event_type": event_type if event_type else None
            },
            timeout=5
        )
        
        if response.status_code == 201:
            data = response.json()
            success_msg = f""" Event created successfully!
            
**Event ID:** {data['id']}
**Name:** {data['name']}
**Date:** {data['event_date']}
**Venue:** {data.get('venue_name', 'Not specified')}
**Type:** {data.get('event_type', 'Not specified')}
"""
            return success_msg, load_events_list()
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}", ""
            
    except requests.exceptions.ConnectionError:
        return " Error: Cannot connect to API. Make sure the backend is running at http://localhost:8000", ""
    except Exception as e:
        return f" Error: {str(e)}", ""


def get_chat_log_table():
    """Return chat log as table."""
    import datetime
    if not CHAT_LOG:
        return [[]]

    # Return last 50 messages
    return CHAT_LOG[-50:]


def get_status_changes_table():
    """Get recent status changes from the database."""
    try:
        response = requests.get(f"{API_URL}/status-changes/?limit=50", timeout=5)

        if response.status_code == 200:
            changes = response.json()

            if not changes:
                return [[]]

            # Convert to table format
            table_data = []
            for change in changes:
                table_data.append([
                    change['id'],
                    change['changed_at'][:19],  # Trim milliseconds
                    change['entity_type'].title(),
                    change['entity_id'],
                    change['field_name'],
                    change.get('old_value', '-'),
                    change['new_value'],
                    change.get('changed_by', 'system'),
                    change.get('change_source', 'auto')
                ])
            return table_data
        else:
            return [[]]

    except Exception as e:
        print(f"Error loading status changes: {e}")
        return [[]]


def load_events_table():
    """Load events as a table for Gradio Dataframe."""
    try:
        response = requests.get(f"{API_URL}/events/", timeout=5)

        if response.status_code == 200:
            events = response.json()

            if not events:
                return [[]]

            # Convert to table format
            table_data = []
            for event in events:
                table_data.append([
                    event['id'],
                    event['name'],
                    event['event_date'],
                    event.get('venue_name', '-'),
                    event.get('event_type', '-'),
                    event.get('status', 'planning'),
                    event['created_at'][:10]
                ])
            return table_data
        else:
            return [[]]
    except:
        return [[]]


def load_events_list() -> str:
    """Load and display all events."""
    try:
        response = requests.get(f"{API_URL}/events/", timeout=5)

        if response.status_code == 200:
            events = response.json()

            if not events:
                return "No events found. Create your first event!"

            events_text = "#  Your Events\n\n"
            for event in events:
                events_text += f"""
---
** {event['name']}**
- **ID:** {event['id']}
- **Date:** {event['event_date']}
- **Venue:** {event.get('venue_name', 'Not specified')}
- **Type:** {event.get('event_type', 'Not specified')}
- **Created:** {event['created_at'][:10]}

"""
            return events_text
        else:
            return f" Error loading events: {response.status_code}"

    except requests.exceptions.ConnectionError:
        return " Cannot connect to API. Make sure the backend is running."
    except Exception as e:
        return f" Error: {str(e)}"


def generate_share_link(event_id: int, regenerate: bool = False) -> str:
    """Generate a share link for an event."""
    if not event_id:
        return " Please select an event first!"

    try:
        response = requests.post(
            f"{API_URL}/events/{event_id}/generate-share-link",
            params={"regenerate": regenerate},
            timeout=5
        )

        if response.status_code == 200:
            data = response.json()
            share_token = data['share_token']
            portal_url = data.get('portal_url', f"http://localhost:7861/?token={share_token}")
            telegram_link = data.get('telegram_link', '')

            return f""" **Share Link Generated!**

**Event:** {data['event_name']}

---

##  Access Methods

### 1. Telegram Bot (Recommended)
**Send this link:**
```
{telegram_link}
```
 Opens directly in Telegram with AI chat and full event context!

### 2. Web Portal
**Send this link:**
```
{portal_url}
```
 Opens in browser with event dashboard

### 3. Manual Access
- Portal: http://localhost:7861
- Token: `{share_token}`

---

##  What They Can Do

**Via Telegram Bot:**
 Chat naturally with AI about the event
 Ask questions ("How many tasks left?")
 Get instant updates
 Full event context

**Via Web Portal:**
 View event progress and readiness
 See task checklist
 Track RSVP responses
 Browse event details

 Both are read-only (safe to share!)

_Perfect for brides, co-organizers, or clients!_ 
"""
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}"

    except Exception as e:
        return f" Error: {str(e)}"


def validate_event_status(event_id: int) -> str:
    """Check if an event is ready."""
    if not event_id:
        return " Please select an event first!"

    try:
        response = requests.get(f"{API_URL}/events/{event_id}/readiness-summary", timeout=5)

        if response.status_code == 200:
            data = response.json()

            ready_icon = "" if data['is_ready'] else ""

            return f"""# {ready_icon} Event Readiness Report

**Event:** {data['event_name']}
**Status:** {data['current_status'].replace('_', ' ').title()}
**Is Ready:** {"Yes " if data['is_ready'] else "No "}

**Completion:** {data['completion_percentage']}%

**Issues:**
-  Blockers: {data['blockers_count']}
-  Warnings: {data['warnings_count']}

**Summary:** {data['summary']}

_Last validated: {data['last_validated'][:19]}_
"""
        else:
            return f" Error: {response.json().get('detail', 'Event not found')}"

    except Exception as e:
        return f" Error: {str(e)}"


def check_api_status() -> str:
    """Check if API is running."""
    try:
        response = requests.get(f"{API_URL}/health", timeout=2)
        if response.status_code == 200:
            return " API is running"
        else:
            return " API returned unexpected status"
    except:
        return " API is not running. Start it with: cd backend && uvicorn main:app --reload"


def create_event_from_chat(message: str, history: list) -> list:
    """AI Assistant with access to all EventFlow features (events, tasks, vendors, guests)."""
    import time
    import datetime

    if not message or not message.strip():
        response = """ Olá! Sou o assistente de planeamento de eventos EventFlow.

**O que posso fazer:**
 Criar e gerir eventos
 Criar e acompanhar tarefas
 Procurar e reservar fornecedores
 Gerir lista de convidados
 Estimar orçamentos

**Exemplos de pedidos:**
- "criar um casamento em junho de 2027 na quinta dos anjos"
- "mostrar todos os eventos"
- "adicionar tarefa: reservar fotógrafo para o evento 4"
- "procurar caterers em Lisboa"
- "adicionar convidado Maria Silva ao evento 4"
- "mostrar estatísticas de tarefas do evento 4"
"""
        return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]

    if not AGENT_AVAILABLE:
        response = " AI Agent não disponível. Use os formulários manuais."
        return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]

    # Retry logic with exponential backoff
    max_retries = 2
    retry_delay = 1  # seconds

    for attempt in range(max_retries + 1):
        try:
            # Create agent with all tools
            agent = create_eventflow_agent()

            # Run agent with better error handling
            try:
                # Build context from history - use full conversation history
                # With 100k context window, we can be very liberal
                context_messages = []
                if history and len(history) > 0:
                    # Get last 40 messages (20 exchanges) for rich context
                    recent_history = history[-40:] if len(history) > 40 else history
                    for msg in recent_history:
                        if msg.get("role") == "user":
                            context_messages.append(f"User: {msg.get('content', '')}")
                        elif msg.get("role") == "assistant":
                            # Keep full assistant responses (no truncation)
                            context_messages.append(f"Assistant: {msg.get('content', '')}")

                # Combine context with current message
                if context_messages:
                    full_message = "\n".join(context_messages) + f"\n\nUser (current): {message}"
                else:
                    full_message = message

                result = agent.run(full_message)
                response = str(result) if result else " Pedido processado com sucesso!"

                # Log to global chat log
                timestamp = datetime.datetime.now().strftime("%H:%M:%S")
                CHAT_LOG.append([timestamp, "User", message[:100]])
                CHAT_LOG.append([timestamp, "Assistant", response[:100]])

                break  # Success, exit retry loop

            except Exception as agent_error:
                error_msg = str(agent_error)

                # If it's a Groq API error and we have retries left
                if ("tool_use_failed" in error_msg or "GroqException" in error_msg or "rate_limit" in error_msg.lower()):
                    if attempt < max_retries:
                        time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff
                        continue  # Retry
                    else:
                        response = " Erro ao processar após várias tentativas. Tente reformular a pergunta de forma mais específica.\n\n**Exemplos:**\n- 'mostrar todos os eventos'\n- 'listar fornecedores'\n- 'quantos eventos temos?'"
                else:
                    # Non-retryable error
                    response = f" Erro: {error_msg[:200]}"
                break

        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(f"Agent creation error: {error_details}")  # Log to console

            if attempt < max_retries:
                time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff
                continue  # Retry
            else:
                response = f" Erro ao criar agent: {str(e)[:300]}\n\nVerifique se o backend está a correr."
                break

    return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]


# Guest Management Functions

def get_events_dropdown() -> List[Tuple[str, int]]:
    """Get list of events for dropdown."""
    try:
        response = requests.get(f"{API_URL}/events/", timeout=5)
        if response.status_code == 200:
            events = response.json()
            return [(f"{e['name']} ({e['event_date']})", e['id']) for e in events]
        return []
    except:
        return []


def add_guest(event_id: int, first_name: str, last_name: str, email: str,
              phone: str, category: str, plus_ones: int, dietary: str) -> Tuple[str, str, str]:
    """Add a guest to an event."""
    if not event_id:
        return " Please select an event first!", "", ""

    if not first_name:
        return " First name is required!", "", ""

    try:
        response = requests.post(
            f"{API_URL}/guests/events/{event_id}/guests",
            json={
                "first_name": first_name,
                "last_name": last_name if last_name else None,
                "email": email if email else None,
                "phone": phone if phone else None,
                "category": category if category else "guest",
                "plus_ones_allowed": plus_ones if plus_ones else 0,
                "dietary_restrictions": dietary if dietary else None
            },
            timeout=5
        )

        if response.status_code == 201:
            data = response.json()
            success_msg = f""" Guest added successfully!

**Name:** {data['first_name']} {data.get('last_name', '')}
**Email:** {data.get('email', 'Not provided')}
**Category:** {data['category']}
**RSVP Token:** {data['rsvp_token'][:8]}...
**RSVP Link:** http://localhost:8000/guests/rsvp/{data['rsvp_token']}
"""
            return success_msg, load_guests_list(event_id), load_guest_stats(event_id)
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}", "", ""

    except Exception as e:
        return f" Error: {str(e)}", "", ""


def load_guests_list(event_id: int) -> str:
    """Load and display guests for an event."""
    if not event_id:
        return "Please select an event to view guests."

    try:
        response = requests.get(f"{API_URL}/guests/events/{event_id}/guests", timeout=5)

        if response.status_code == 200:
            guests = response.json()

            if not guests:
                return "No guests yet. Add your first guest!"

            # Group by RSVP status
            pending = [g for g in guests if g['rsvp_status'] == 'pending']
            confirmed = [g for g in guests if g['rsvp_status'] == 'confirmed']
            declined = [g for g in guests if g['rsvp_status'] == 'declined']

            guests_text = "#  Guest List\n\n"

            if confirmed:
                guests_text += "##  Confirmed\n"
                for g in confirmed:
                    guests_text += f"- **{g['first_name']} {g.get('last_name', '')}** "
                    guests_text += f"({g['category']}) - {g.get('email', 'No email')}"
                    if g['plus_ones_confirmed'] > 0:
                        guests_text += f" +{g['plus_ones_confirmed']}"
                    guests_text += "\n"
                guests_text += "\n"

            if pending:
                guests_text += "## ⏳ Pending Response\n"
                for g in pending:
                    guests_text += f"- **{g['first_name']} {g.get('last_name', '')}** "
                    guests_text += f"({g['category']}) - {g.get('email', 'No email')}\n"
                guests_text += "\n"

            if declined:
                guests_text += "##  Declined\n"
                for g in declined:
                    guests_text += f"- {g['first_name']} {g.get('last_name', '')} ({g['category']})\n"
                guests_text += "\n"

            return guests_text
        else:
            return f" Error loading guests: {response.status_code}"

    except Exception as e:
        return f" Error: {str(e)}"


def load_guest_stats(event_id: int) -> str:
    """Load guest statistics for an event."""
    if not event_id:
        return "Select an event to view statistics."

    try:
        response = requests.get(f"{API_URL}/guests/events/{event_id}/guests/stats", timeout=5)

        if response.status_code == 200:
            stats = response.json()

            stats_text = f"""#  Guest Statistics

**Total Invited:** {stats['total_guests']} guests
**Expected Attendance:** {stats['expected_attendance']} people

### RSVP Status
-  Confirmed: {stats['rsvp_status']['confirmed']}
- ⏳ Pending: {stats['rsvp_status']['pending']}
-  Declined: {stats['rsvp_status']['declined']}
-  Tentative: {stats['rsvp_status']['tentative']}

### Plus Ones
- Allowed: {stats['plus_ones_allowed']}
- Confirmed: {stats['plus_ones_confirmed']}

### By Category
"""
            for category, count in stats['by_category'].items():
                stats_text += f"- {category.title()}: {count}\n"

            return stats_text
        else:
            return f" Error loading stats: {response.status_code}"

    except Exception as e:
        return f" Error: {str(e)}"


def import_guests_csv(event_id: int, csv_file) -> Tuple[str, str, str]:
    """Import guests from CSV file."""
    if not event_id:
        return " Please select an event first!", "", ""

    if csv_file is None:
        return " Please upload a CSV file!", "", ""

    try:
        # Upload file to backend
        files = {'file': open(csv_file.name, 'rb')}
        response = requests.post(
            f"{API_URL}/guests/events/{event_id}/guests/bulk-import",
            files=files,
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()

            result_msg = f""" CSV Import Complete!

**Guests Created:** {data['guests_created']}
**Total Rows Processed:** {data['total_rows_processed']}
"""

            if data['errors']:
                result_msg += f"\n\n **Errors ({len(data['errors'])}):**\n"
                for error in data['errors'][:10]:  # Show first 10 errors
                    result_msg += f"- {error}\n"
                if len(data['errors']) > 10:
                    result_msg += f"\n...and {len(data['errors']) - 10} more errors"

            return result_msg, load_guests_list(event_id), load_guest_stats(event_id)
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}", "", ""

    except Exception as e:
        return f" Error: {str(e)}", "", ""


# Vendor Marketplace Functions

def browse_vendors_table(vendor_type: str, city: str, sort_by: str) -> list:
    """Browse vendor marketplace with filters - returns table data."""
    try:
        params = {}
        if vendor_type and vendor_type != "All":
            params['vendor_type'] = vendor_type.lower()
        if city:
            params['city'] = city
        if sort_by:
            params['sort_by'] = sort_by

        response = requests.get(f"{API_URL}/vendors/", params=params, timeout=5)

        if response.status_code == 200:
            vendors = response.json()

            if not vendors:
                return [[]]

            # Convert to table format
            table_data = []
            for v in vendors:
                price = v.get('base_rate', 0) / 100 if v.get('base_rate') else 0
                rating = v.get('rating', 0) / 10 if v.get('rating') else 0
                verified = "" if v.get('verified') else ""

                table_data.append([
                    v['id'],
                    v['business_name'],
                    v['vendor_type'].title(),
                    f"{v.get('city', 'N/A')}, {v.get('country', 'PT')}",
                    f"€{price:.0f}" if price > 0 else "Contact",
                    f"{rating:.1f} ({v.get('total_reviews', 0)})",
                    v.get('total_events_completed', 0),
                    verified
                ])
            return table_data
        else:
            return [[]]

    except Exception as e:
        print(f"Error loading vendors: {e}")
        return [[]]


def browse_vendors(vendor_type: str, city: str, sort_by: str) -> str:
    """Browse vendor marketplace with filters - returns markdown (for backward compatibility)."""
    try:
        params = {}
        if vendor_type and vendor_type != "All":
            params['vendor_type'] = vendor_type.lower()
        if city:
            params['city'] = city
        if sort_by:
            params['sort_by'] = sort_by

        response = requests.get(f"{API_URL}/vendors/", params=params, timeout=5)

        if response.status_code == 200:
            vendors = response.json()

            if not vendors:
                return "No vendors found matching your criteria."

            vendors_text = "#  Vendor Marketplace\n\n"

            for v in vendors:
                price = v.get('base_rate', 0) / 100 if v.get('base_rate') else 0
                rating = v.get('rating', 0) / 10 if v.get('rating') else 0

                vendors_text += f"""
---
## {v['business_name']} {' Verified' if v.get('verified') else ''}

**Type:** {v['vendor_type'].title()}
**Location:** {v.get('city', 'N/A')}, {v.get('country', 'Portugal')}
**Price:** €{price:.2f} {' per person' if v.get('base_rate') else ''}
**Rating:** {'' * int(rating)} {rating:.1f}/5.0 ({v.get('total_reviews', 0)} reviews)
**Experience:** {v.get('total_events_completed', 0)} events completed

_{v.get('tagline', 'Professional event service provider')}_

**ID:** {v['id']}

"""

            return vendors_text
        else:
            return f" Error loading vendors: {response.status_code}"

    except Exception as e:
        return f" Error: {str(e)}"


def get_vendor_types() -> List[str]:
    """Get list of vendor types for dropdown."""
    return ["All", "Photographer", "Videographer", "Caterer", "Venue", "DJ", "Band",
            "Florist", "Decorator", "Planner", "Makeup", "Hair"]


def book_vendor(event_id: int, vendor_id: int, service_type: str, message: str) -> str:
    """Book/inquire a vendor for an event."""
    if not event_id:
        return " Please select an event first!"

    if not vendor_id:
        return " Please enter a vendor ID!"

    try:
        response = requests.post(
            f"{API_URL}/vendors/events/{event_id}/vendors",
            json={
                "vendor_id": vendor_id,
                "service_type": service_type if service_type else "General service",
                "inquiry_message": message if message else None
            },
            timeout=5
        )

        if response.status_code == 201:
            data = response.json()
            return f""" Inquiry Sent Successfully!

**Booking ID:** {data['id']}
**Status:** {data['status'].title()}
**Service:** {data['service_type']}

The vendor has been notified and will respond soon!
"""
        else:
            error_detail = response.json().get('detail', 'Unknown error')
            return f" Error: {error_detail}"

    except Exception as e:
        return f" Error: {str(e)}"


def get_event_vendors(event_id: int) -> str:
    """List vendors booked for an event."""
    if not event_id:
        return "Select an event to view booked vendors."

    try:
        response = requests.get(f"{API_URL}/vendors/events/{event_id}/vendors", timeout=5)

        if response.status_code == 200:
            bookings = response.json()

            if not bookings:
                return "No vendors booked yet for this event."

            text = "#  Booked Vendors\n\n"

            for booking in bookings:
                status_emoji = {
                    'inquiry': '',
                    'quoted': '',
                    'booked': '',
                    'paid': '',
                    'completed': '',
                    'cancelled': ''
                }.get(booking['status'], '')

                quoted = booking.get('quoted_price', 0) / 100 if booking.get('quoted_price') else 0
                final = booking.get('final_price', 0) / 100 if booking.get('final_price') else 0

                text += f"""
---
{status_emoji} **Booking #{booking['id']}**

**Vendor ID:** {booking['vendor_id']}
**Service:** {booking['service_type']}
**Status:** {booking['status'].title()}
**Quoted:** €{quoted:.2f}
**Final:** €{final:.2f}
**Deposit Paid:** €{booking.get('deposit_paid', 0)/100:.2f}

"""

            return text
        else:
            return f" Error: {response.status_code}"

    except Exception as e:
        return f" Error: {str(e)}"


def estimate_budget(event_type: str, guest_count: int, city: str, services: List[str]) -> str:
    """Get automatic budget estimation."""
    if not services:
        return " Please select at least one service!"

    if guest_count < 1:
        return " Please enter a valid guest count!"

    try:
        response = requests.post(
            f"{API_URL}/vendors/estimate-budget",
            json={
                "event_type": event_type.lower(),
                "guest_count": guest_count,
                "city": city if city else None,
                "services_needed": [s.lower() for s in services]
            },
            timeout=5
        )

        if response.status_code == 200:
            data = response.json()

            total = data['total_estimated_budget'] / 100

            text = f"""#  Budget Estimation

**Total Estimated:** €{total:,.2f}
**For:** {guest_count} guests
**Event Type:** {event_type.title()}

## Breakdown by Service:

"""

            for service, details in data['breakdown_by_service'].items():
                if details.get('estimated_cost'):
                    cost = details['estimated_cost'] / 100
                    text += f"### {service.title()}\n"
                    text += f"- **Estimated:** €{cost:,.2f}\n"
                    text += f"- **Available Vendors:** {details.get('available_vendors', 0)}\n"

                    if details.get('min_cost') and details.get('max_cost'):
                        min_cost = details['min_cost'] / 100
                        max_cost = details['max_cost'] / 100
                        text += f"- **Range:** €{min_cost:,.2f} - €{max_cost:,.2f}\n"
                    text += "\n"
                else:
                    text += f"### {service.title()}\n"
                    text += f"- {details.get('message', 'No data available')}\n\n"

            text += f"\n_Note: {data.get('note', 'Estimates based on marketplace data')}_"

            return text
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}"

    except Exception as e:
        return f" Error: {str(e)}"


# ============================================================================
# TASK MANAGEMENT FUNCTIONS
# ============================================================================

def create_task_from_template(event_id: int, event_type: str) -> str:
    """Generate tasks from template for an event."""
    if not event_id:
        return " Please select an event!"

    try:
        response = requests.post(
            f"{API_URL}/tasks/events/{event_id}/tasks/from-template",
            params={"event_type": event_type.lower()},
            timeout=5
        )

        if response.status_code == 200:
            data = response.json()
            return f""" Success!

**{data['tasks_created']} tasks** created from {event_type} template.

View them in the task list below."""
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}"

    except Exception as e:
        return f" Error: {str(e)}"


def create_task(event_id: int, title: str, description: str, category: str, priority: str, due_date: str) -> str:
    """Create a new task manually."""
    if not event_id or not title:
        return " Event ID and task title are required!"

    try:
        response = requests.post(
            f"{API_URL}/tasks/events/{event_id}/tasks",
            json={
                "title": title,
                "description": description if description else None,
                "category": category if category else None,
                "priority": priority if priority else "medium",
                "due_date": due_date if due_date else None
            },
            timeout=5
        )

        if response.status_code == 201:
            data = response.json()
            return f""" Task Created!

**{data['title']}**
Priority: {data['priority'].title()}
Category: {data.get('category', 'N/A').title()}
Due: {data.get('due_date', 'Not set')}
Status: {data['status'].title()}"""
        else:
            return f" Error: {response.json().get('detail', 'Unknown error')}"

    except Exception as e:
        return f" Error: {str(e)}"


def list_tasks(event_id: int, status_filter: str, category_filter: str, priority_filter: str) -> str:
    """List all tasks for an event with filters."""
    if not event_id:
        return " Please select an event!"

    try:
        params = {}
        if status_filter and status_filter != "all":
            params['status'] = status_filter
        if category_filter and category_filter != "all":
            params['category'] = category_filter
        if priority_filter and priority_filter != "all":
            params['priority'] = priority_filter

        response = requests.get(
            f"{API_URL}/tasks/events/{event_id}/tasks",
            params=params,
            timeout=5
        )

        if response.status_code == 200:
            tasks = response.json()

            if not tasks:
                return "No tasks found. Create your first task or generate from template!"

            text = f"#  Tasks ({len(tasks)})\n\n"

            for task in tasks:
                status_emoji = {
                    'todo': '⏳',
                    'in_progress': '',
                    'completed': '',
                    'cancelled': ''
                }.get(task['status'], '')

                priority_emoji = {
                    'critical': '',
                    'high': '',
                    'medium': '',
                    'low': ''
                }.get(task['priority'], '')

                text += f"""---
{status_emoji} {priority_emoji} **{task['title']}**

**Status:** {task['status'].title()} | **Priority:** {task['priority'].title()}
**Category:** {task.get('category', 'N/A').title()}
**Due Date:** {task.get('due_date', 'Not set')}
**Task ID:** {task['id']}

{task.get('description', '')}

"""

            return text
        else:
            return f" Error: {response.status_code}"

    except Exception as e:
        return f" Error: {str(e)}"


def update_task_status(task_id: int, new_status: str) -> str:
    """Update task status."""
    if not task_id:
        return " Please enter a task ID!"

    try:
        response = requests.put(
            f"{API_URL}/tasks/{task_id}",
            json={"status": new_status},
            timeout=5
        )

        if response.status_code == 200:
            data = response.json()
            return f""" Task Updated!

**{data['title']}**
New Status: {data['status'].title()}"""
        else:
            return f" Error: {response.json().get('detail', 'Task not found')}"

    except Exception as e:
        return f" Error: {str(e)}"


def get_task_stats(event_id: int) -> str:
    """Get task statistics for an event."""
    if not event_id:
        return " Please select an event!"

    try:
        response = requests.get(f"{API_URL}/tasks/events/{event_id}/tasks/stats", timeout=5)

        if response.status_code == 200:
            data = response.json()

            if data['total_tasks'] == 0:
                return "No tasks yet. Create your first task!"

            text = f"""#  Task Statistics

**Total Tasks:** {data['total_tasks']}
**Completion Rate:** {data['completion_rate']}%
**Overdue Tasks:** {data['overdue_count']}

## By Status:
"""
            for status, count in data['by_status'].items():
                status_emoji = {
                    'todo': '⏳',
                    'in_progress': '',
                    'completed': '',
                    'cancelled': ''
                }.get(status, '')
                text += f"- {status_emoji} {status.replace('_', ' ').title()}: {count}\n"

            text += "\n## By Priority:\n"
            for priority, count in data['by_priority'].items():
                priority_emoji = {
                    'critical': '',
                    'high': '',
                    'medium': '',
                    'low': ''
                }.get(priority, '')
                text += f"- {priority_emoji} {priority.title()}: {count}\n"

            text += "\n## By Category:\n"
            for category, count in data['by_category'].items():
                text += f"- {category.title()}: {count}\n"

            return text
        else:
            return f" Error: {response.status_code}"

    except Exception as e:
        return f" Error: {str(e)}"


# Create Gradio Interface
with gr.Blocks(css=custom_css, title="EventFlow - Event Planning Platform", theme=gr.themes.Soft()) as demo:
    
    # Header
    gr.Markdown("""
    #  EventFlow - Event Planning Platform
    ### Week 3: Complete Task Management & Checklist System
    """)
    
    # API Status
    with gr.Row():
        api_status = gr.Markdown(check_api_status())
        refresh_status_btn = gr.Button(" Check API Status", size="sm")
    
    refresh_status_btn.click(fn=check_api_status, outputs=api_status)
    
    # Main Tabs
    with gr.Tabs():
        
        # Tab 1: Create Event
        with gr.Tab(" Create Event"):
            gr.Markdown("### Create a New Event")

            # AI Chat for Event Creation
            with gr.Accordion(" AI Assistant - All Features (Natural Language)", open=True):
                if AGENT_AVAILABLE:
                    with gr.Row():
                        # Left column: Instructions and examples
                        with gr.Column(scale=1):
                            gr.Markdown("""
                            **Assistente AI com acesso a todas as funcionalidades EventFlow!**

                            **Pode fazer:**
                            -  Criar/listar/atualizar eventos
                            -  Criar e gerir tarefas (com templates automáticos)
                            -  Procurar e reservar fornecedores
                            -  Adicionar e gerir convidados
                            -  Estimar orçamentos
                            -  Ver estatísticas e progresso

                            **Exemplos:**
                            - "criar um casamento em junho de 2027 na quinta dos anjos"
                            - "mostrar todos os eventos"
                            - "adicionar tarefa: reservar fotógrafo para o evento 4"
                            - "procurar caterers em Lisboa"
                            - "adicionar convidado Maria Silva ao evento 4"
                            - "gerar tarefas de casamento para o evento 1"
                            - "mostrar estatísticas de tarefas do evento 4"
                            """)

                        # Right column: Chatbot
                        with gr.Column(scale=2):
                            chatbot = gr.Chatbot(
                                label="EventFlow AI Assistant (26 Tools)",
                                height=500,
                                show_label=True,
                                type="messages"
                            )
                            chat_input = gr.Textbox(
                                placeholder="Pergunte qualquer coisa sobre eventos, tarefas, fornecedores, convidados...",
                                label="Mensagem",
                                lines=2
                            )
                            with gr.Row():
                                chat_btn = gr.Button(" Enviar", variant="primary", scale=1)
                                clear_btn = gr.Button(" Limpar", variant="secondary", scale=0)

                    # Event handlers
                    chat_btn.click(
                        fn=create_event_from_chat,
                        inputs=[chat_input, chatbot],
                        outputs=chatbot
                    ).then(
                        lambda: "",
                        outputs=chat_input
                    )

                    chat_input.submit(
                        fn=create_event_from_chat,
                        inputs=[chat_input, chatbot],
                        outputs=chatbot
                    ).then(
                        lambda: "",
                        outputs=chat_input
                    )

                    clear_btn.click(
                        lambda: [],
                        outputs=chatbot
                    )
                else:
                    gr.Markdown(" AI Chat não disponível. Use o formulário abaixo.")

            gr.Markdown("---")
            gr.Markdown("###  Manual Form")

            with gr.Row():
                with gr.Column():
                    event_name = gr.Textbox(
                        label="Event Name *",
                        placeholder="e.g., Alex & Sam's Wedding",
                        info="Required"
                    )
                    event_date = gr.Textbox(
                        label="Event Date *",
                        placeholder="e.g., 2026-06-15",
                        info="Format: YYYY-MM-DD (Required)"
                    )

                with gr.Column():
                    venue_name = gr.Textbox(
                        label="Venue Name",
                        placeholder="e.g., Grand Hotel Lisbon",
                        info="Optional"
                    )
                    event_type = gr.Dropdown(
                        label="Event Type",
                        choices=["wedding", "corporate", "birthday", "conference", "party", "other"],
                        info="Optional"
                    )

            create_btn = gr.Button(" Create Event", variant="primary", size="lg")

            create_result = gr.Markdown()

            # Event creation action
            create_btn.click(
                fn=create_event,
                inputs=[event_name, event_date, venue_name, event_type],
                outputs=[create_result, gr.Markdown(visible=False)]
            )
        
        # Tab 2: View Events
        with gr.Tab(" View Events"):
            gr.Markdown("### All Events")

            events_table = gr.Dataframe(
                value=load_events_table(),
                headers=["ID", "Name", "Date", "Venue", "Type", "Status", "Created"],
                datatype=["number", "str", "str", "str", "str", "str", "str"],
                interactive=False,
                wrap=True
            )
            refresh_events_btn = gr.Button(" Refresh Events", size="sm")

            refresh_events_btn.click(
                fn=load_events_table,
                outputs=events_table
            )

            gr.Markdown("---")

            # Event Management Actions
            with gr.Row():
                with gr.Column():
                    gr.Markdown("###  Share Event Portal")
                    gr.Markdown("Generate a shareable link for clients, brides, or collaborators to view event progress.")

                    share_event_id = gr.Number(
                        label="Event ID",
                        precision=0,
                        minimum=1,
                        info="Enter the event ID from the list above"
                    )
                    with gr.Row():
                        generate_link_btn = gr.Button(" Generate Share Link", variant="primary", scale=1)
                        regenerate_link_btn = gr.Button(" Regenerate", variant="secondary", scale=0)

                    share_link_result = gr.Markdown("")

                    generate_link_btn.click(
                        fn=lambda eid: generate_share_link(eid, False),
                        inputs=share_event_id,
                        outputs=share_link_result
                    )

                    regenerate_link_btn.click(
                        fn=lambda eid: generate_share_link(eid, True),
                        inputs=share_event_id,
                        outputs=share_link_result
                    )

                with gr.Column():
                    gr.Markdown("###  Event Validation")
                    gr.Markdown("Check if an event is ready based on completion conditions.")

                    validate_event_id = gr.Number(
                        label="Event ID",
                        precision=0,
                        minimum=1,
                        info="Enter the event ID to validate"
                    )
                    validate_btn = gr.Button(" Check Readiness", variant="primary")

                    validation_result = gr.Markdown("")

                    validate_btn.click(
                        fn=validate_event_status,
                        inputs=validate_event_id,
                        outputs=validation_result
                    )

        # Tab 3: Guest Management
        with gr.Tab(" Guest Management"):
            gr.Markdown("### Manage Event Guests")

            # Event selector
            with gr.Row():
                event_selector = gr.Dropdown(
                    label="Select Event",
                    choices=get_events_dropdown(),
                    info="Choose an event to manage its guests"
                )
                refresh_events_dropdown = gr.Button(" Refresh Events", size="sm")

            with gr.Row():
                # Left column: Add Guest Form
                with gr.Column(scale=1):
                    gr.Markdown("###  Add Guest")

                    guest_first_name = gr.Textbox(
                        label="First Name *",
                        placeholder="John"
                    )
                    guest_last_name = gr.Textbox(
                        label="Last Name",
                        placeholder="Silva"
                    )
                    guest_email = gr.Textbox(
                        label="Email",
                        placeholder="john@example.com"
                    )
                    guest_phone = gr.Textbox(
                        label="Phone",
                        placeholder="+351 912 345 678"
                    )
                    guest_category = gr.Dropdown(
                        label="Category",
                        choices=["guest", "vip", "family", "friends", "colleagues", "vendor"],
                        value="guest"
                    )
                    guest_plus_ones = gr.Number(
                        label="Plus Ones Allowed",
                        value=0,
                        minimum=0,
                        maximum=10
                    )
                    guest_dietary = gr.Textbox(
                        label="Dietary Restrictions",
                        placeholder="e.g., Vegetarian, No nuts",
                        lines=2
                    )

                    add_guest_btn = gr.Button(" Add Guest", variant="primary")
                    add_guest_result = gr.Markdown()

                # Right column: Guest List & Stats
                with gr.Column(scale=1):
                    gr.Markdown("###  Guest List")
                    guests_display = gr.Markdown("Select an event to view guests.")
                    refresh_guests_btn = gr.Button(" Refresh Guests", size="sm")

                    gr.Markdown("---")

                    guest_stats_display = gr.Markdown("Select an event to view statistics.")
                    refresh_stats_btn = gr.Button(" Refresh Stats", size="sm")

            # CSV Bulk Import Section
            gr.Markdown("---")
            gr.Markdown("###  Bulk Import Guests from CSV")

            with gr.Row():
                with gr.Column(scale=2):
                    gr.Markdown("""
**CSV Format Instructions:**

Your CSV file should have these columns (only `first_name` is required):
- `first_name` - Guest's first name (required)
- `last_name` - Guest's last name (optional)
- `email` - Guest's email (optional)
- `phone` - Guest's phone number (optional)
- `category` - guest, vip, family, friends, colleagues, or vendor (optional, defaults to "guest")
- `plus_ones_allowed` - Number of plus ones (optional, defaults to 0)

**Example CSV:**
```
first_name,last_name,email,phone,category,plus_ones_allowed
John,Silva,john@example.com,+351912345678,family,1
Maria,Costa,maria@example.com,,friends,0
```
                    """)

                with gr.Column(scale=1):
                    csv_file_upload = gr.File(
                        label="Upload CSV File",
                        file_types=[".csv"],
                        type="filepath"
                    )
                    import_csv_btn = gr.Button(" Import Guests from CSV", variant="primary")
                    import_csv_result = gr.Markdown()

            # Actions
            refresh_events_dropdown.click(
                fn=get_events_dropdown,
                outputs=event_selector
            )

            event_selector.change(
                fn=lambda eid: (load_guests_list(eid), load_guest_stats(eid)),
                inputs=event_selector,
                outputs=[guests_display, guest_stats_display]
            )

            add_guest_btn.click(
                fn=add_guest,
                inputs=[
                    event_selector, guest_first_name, guest_last_name, guest_email,
                    guest_phone, guest_category, guest_plus_ones, guest_dietary
                ],
                outputs=[add_guest_result, guests_display, guest_stats_display]
            )

            refresh_guests_btn.click(
                fn=load_guests_list,
                inputs=event_selector,
                outputs=guests_display
            )

            refresh_stats_btn.click(
                fn=load_guest_stats,
                inputs=event_selector,
                outputs=guest_stats_display
            )

            import_csv_btn.click(
                fn=import_guests_csv,
                inputs=[event_selector, csv_file_upload],
                outputs=[import_csv_result, guests_display, guest_stats_display]
            )

        # Tab 4: Vendor Marketplace
        with gr.Tab(" Vendor Marketplace"):
            gr.Markdown("### Browse & Book Event Service Providers")

            with gr.Row():
                # Filters
                vendor_type_filter = gr.Dropdown(
                    label="Vendor Type",
                    choices=get_vendor_types(),
                    value="All"
                )
                city_filter = gr.Textbox(
                    label="City",
                    placeholder="e.g., Lisbon, Porto"
                )
                sort_filter = gr.Dropdown(
                    label="Sort By",
                    choices=["rating", "price_low", "price_high", "reviews", "recent"],
                    value="rating"
                )
                browse_btn = gr.Button(" Search Vendors", variant="primary")

            # Vendor table
            vendors_table = gr.Dataframe(
                value=browse_vendors_table("All", "", "rating"),
                headers=["ID", "Business Name", "Type", "Location", "Price", "Rating", "Events", "Verified"],
                datatype=["number", "str", "str", "str", "str", "str", "number", "str"],
                interactive=False,
                wrap=True
            )

            gr.Markdown("---")
            gr.Markdown("###  Book a Vendor for Your Event")

            with gr.Row():
                with gr.Column(scale=1):
                    booking_event_selector = gr.Dropdown(
                        label="Select Your Event",
                        choices=get_events_dropdown(),
                        info="Choose which event to book for"
                    )
                    booking_vendor_id = gr.Number(
                        label="Vendor ID *",
                        info="Enter the vendor ID from the list above",
                        minimum=1
                    )
                    booking_service = gr.Textbox(
                        label="Service Type",
                        placeholder="e.g., Wedding Photography, Catering for 150",
                        value="Event service"
                    )
                    booking_message = gr.Textbox(
                        label="Message to Vendor",
                        placeholder="Tell them about your event...",
                        lines=3
                    )
                    book_vendor_btn = gr.Button(" Send Inquiry", variant="primary")
                    booking_result = gr.Markdown()

                with gr.Column(scale=1):
                    gr.Markdown("###  Your Booked Vendors")
                    event_vendors_display = gr.Markdown("Select an event to view vendors.")
                    refresh_event_vendors_btn = gr.Button(" Refresh", size="sm")

            # Actions
            browse_btn.click(
                fn=browse_vendors_table,
                inputs=[vendor_type_filter, city_filter, sort_filter],
                outputs=vendors_table
            )

            book_vendor_btn.click(
                fn=book_vendor,
                inputs=[booking_event_selector, booking_vendor_id, booking_service, booking_message],
                outputs=booking_result
            )

            booking_event_selector.change(
                fn=get_event_vendors,
                inputs=booking_event_selector,
                outputs=event_vendors_display
            )

            refresh_event_vendors_btn.click(
                fn=get_event_vendors,
                inputs=booking_event_selector,
                outputs=event_vendors_display
            )

        # Tab 5: Budget Estimator
        with gr.Tab(" Budget Estimator"):
            gr.Markdown("### AI-Powered Budget Estimation")
            gr.Markdown("Get automatic budget estimates based on real marketplace vendor pricing!")

            with gr.Row():
                with gr.Column():
                    budget_event_type = gr.Dropdown(
                        label="Event Type",
                        choices=["wedding", "corporate", "birthday", "conference", "party"],
                        value="wedding"
                    )
                    budget_guest_count = gr.Number(
                        label="Number of Guests",
                        value=100,
                        minimum=1
                    )
                    budget_city = gr.Textbox(
                        label="City (optional)",
                        placeholder="e.g., Lisbon"
                    )
                    budget_services = gr.CheckboxGroup(
                        label="Services Needed",
                        choices=["photographer", "videographer", "caterer", "venue", "dj",
                                "band", "florist", "decorator", "planner", "makeup"],
                        value=["photographer", "caterer", "venue"]
                    )
                    estimate_btn = gr.Button(" Calculate Budget", variant="primary", size="lg")

                with gr.Column():
                    budget_result = gr.Markdown("Select services and click Calculate Budget.")

            estimate_btn.click(
                fn=estimate_budget,
                inputs=[budget_event_type, budget_guest_count, budget_city, budget_services],
                outputs=budget_result
            )

        # Tab 6: Task Management & Checklist
        with gr.Tab(" Task Management"):
            gr.Markdown("""
            ### Organize Your Event Planning with Tasks
            Create tasks from templates or add custom tasks. Track progress, set priorities, and never miss a deadline!
            """)

            with gr.Row():
                # Left column: Task creation
                with gr.Column():
                    gr.Markdown("###  Create Tasks")

                    # Generate from template
                    with gr.Group():
                        gr.Markdown("#### From Template (Recommended)")
                        template_event_id = gr.Number(label="Event ID", precision=0, value=1)
                        template_type = gr.Dropdown(
                            label="Event Type",
                            choices=["wedding", "corporate", "birthday"],
                            value="wedding"
                        )
                        generate_btn = gr.Button(" Generate Task List", variant="primary", size="lg")
                        template_result = gr.Markdown("")

                    generate_btn.click(
                        fn=create_task_from_template,
                        inputs=[template_event_id, template_type],
                        outputs=template_result
                    )

                    # Manual task creation
                    with gr.Group():
                        gr.Markdown("#### Manual Task")
                        manual_event_id = gr.Number(label="Event ID", precision=0, value=1)
                        task_title = gr.Textbox(label="Task Title", placeholder="Book photographer")
                        task_description = gr.Textbox(
                            label="Description",
                            placeholder="Research and book wedding photographer",
                            lines=2
                        )
                        task_category = gr.Dropdown(
                            label="Category",
                            choices=["venue", "catering", "decor", "guests", "vendors", "logistics", "budget", "other"],
                            value="vendors"
                        )
                        task_priority = gr.Dropdown(
                            label="Priority",
                            choices=["low", "medium", "high", "critical"],
                            value="medium"
                        )
                        task_due_date = gr.Textbox(label="Due Date (YYYY-MM-DD)", placeholder="2026-05-01")
                        create_task_btn = gr.Button(" Create Task", variant="secondary")
                        create_result = gr.Markdown("")

                    create_task_btn.click(
                        fn=create_task,
                        inputs=[manual_event_id, task_title, task_description, task_category, task_priority, task_due_date],
                        outputs=create_result
                    )

                # Right column: Task list and management
                with gr.Column():
                    gr.Markdown("###  Task List")

                    with gr.Row():
                        list_event_id = gr.Number(label="Event ID", precision=0, value=1)
                        refresh_tasks_btn = gr.Button(" Refresh", size="sm")

                    # Filters
                    with gr.Row():
                        status_filter = gr.Dropdown(
                            label="Status",
                            choices=["all", "todo", "in_progress", "completed", "cancelled"],
                            value="all"
                        )
                        category_filter = gr.Dropdown(
                            label="Category",
                            choices=["all", "venue", "catering", "decor", "guests", "vendors", "logistics", "budget", "other"],
                            value="all"
                        )
                        priority_filter = gr.Dropdown(
                            label="Priority",
                            choices=["all", "critical", "high", "medium", "low"],
                            value="all"
                        )

                    tasks_display = gr.Markdown("Enter Event ID and click Refresh to view tasks.")

                    refresh_tasks_btn.click(
                        fn=list_tasks,
                        inputs=[list_event_id, status_filter, category_filter, priority_filter],
                        outputs=tasks_display
                    )

                    # Update task status
                    with gr.Group():
                        gr.Markdown("#### Update Task Status")
                        with gr.Row():
                            update_task_id = gr.Number(label="Task ID", precision=0)
                            new_status = gr.Dropdown(
                                label="New Status",
                                choices=["todo", "in_progress", "completed", "cancelled"],
                                value="completed"
                            )
                            update_btn = gr.Button(" Update", size="sm")

                        update_result = gr.Markdown("")

                    update_btn.click(
                        fn=update_task_status,
                        inputs=[update_task_id, new_status],
                        outputs=update_result
                    )

            # Task Statistics
            gr.Markdown("---")
            gr.Markdown("###  Task Statistics")

            with gr.Row():
                stats_event_id = gr.Number(label="Event ID", precision=0, value=1)
                stats_btn = gr.Button(" View Stats", variant="secondary")

            stats_display = gr.Markdown("")

            stats_btn.click(
                fn=get_task_stats,
                inputs=[stats_event_id],
                outputs=stats_display
            )

        # Tab 7: API Documentation
        # Tab: Chat Log
        with gr.Tab(" Chat Log"):
            gr.Markdown("### Conversation History")
            gr.Markdown(" Log of all chat interactions with the AI assistant")
            gr.Markdown("_ Chat log populates as you use the AI chat in the Create Event tab. Click **Refresh** to update!_")

            chat_log_table = gr.Dataframe(
                value=get_chat_log_table(),
                headers=["Time", "Role", "Message Preview"],
                datatype=["str", "str", "str"],
                interactive=False,
                wrap=True
            )

            with gr.Row():
                refresh_chat_log_btn = gr.Button(" Refresh Log", size="sm", variant="primary")
                clear_chat_log_btn = gr.Button(" Clear Log", variant="secondary", size="sm")

            refresh_chat_log_btn.click(
                fn=get_chat_log_table,
                outputs=chat_log_table
            )

            def clear_log():
                CHAT_LOG.clear()
                return [[]]

            clear_chat_log_btn.click(
                fn=clear_log,
                outputs=chat_log_table
            )

        # Tab: Status Changes
        with gr.Tab(" Status Changes"):
            gr.Markdown("### Audit Log - Track All Changes")
            gr.Markdown(" Monitor all status changes across events, tasks, vendors, and guests")
            gr.Markdown("_Shows the last 50 status changes. Useful for tracking progress and debugging!_")

            status_changes_table = gr.Dataframe(
                value=get_status_changes_table(),
                headers=["ID", "Timestamp", "Entity Type", "Entity ID", "Field", "Old Value", "New Value", "Changed By", "Source"],
                datatype=["number", "str", "str", "number", "str", "str", "str", "str", "str"],
                interactive=False,
                wrap=True
            )

            with gr.Row():
                refresh_status_btn = gr.Button(" Refresh", size="sm", variant="primary")

            refresh_status_btn.click(
                fn=get_status_changes_table,
                outputs=status_changes_table
            )

        with gr.Tab(" API Docs"):
            gr.Markdown("""
            ### API Endpoints

            The backend is running at `http://localhost:8000`
            
            **Available Endpoints:**
            - `GET /` - API info
            - `GET /health` - Health check
            - `GET /events/` - List all events
            - `POST /events/` - Create new event
            - `GET /events/{event_id}` - Get specific event
            - `PUT /events/{event_id}` - Update event
            - `DELETE /events/{event_id}` - Delete event
            
            **Interactive API Documentation:**
            - Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
            - ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)
            
            ### Quick Start
            
            1. **Start the backend:**
            ```bash
            cd backend
            pip install -r requirements.txt
            uvicorn main:app --reload
            ```
            
            2. **Start this frontend:**
            ```bash
            cd frontend
            pip install -r requirements.txt
            python app.py
            ```
            """)
    
    # Footer
    gr.Markdown("""
    ---
    **EventFlow v0.4.0** | Week 3: Task Management System with 53 Templates | Built with FastAPI + Gradio + SQLite
    """)


if __name__ == "__main__":
    print("Starting EventFlow Frontend...")
    print("Frontend will be available at: http://localhost:7860")
    print("Make sure backend is running at: http://localhost:8000")
    print("MCP Server enabled for Claude Code integration")
    print()

    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        mcp_server=True  # Enable MCP server for Claude Code/Desktop
    )
