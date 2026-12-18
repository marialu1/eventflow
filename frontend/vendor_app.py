"""EventFlow Vendor Business App - Professional dashboard for event service vendors."""
import gradio as gr
import requests
import plotly.graph_objects as go
from datetime import datetime, timedelta
from typing import Optional, List, Dict

API_URL = "http://localhost:8000"

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def format_currency(amount: Optional[float]) -> str:
    """Format amount as EUR currency."""
    if amount is None or amount == 0:
        return "€0.00"
    return f"€{amount:,.2f}"


def get_status_badge(status: str) -> str:
    """Return colored emoji badge for status."""
    badges = {
        "pending": "",
        "confirmed": "",
        "completed": "",
        "cancelled": "",
        "in_progress": ""
    }
    return badges.get(status.lower(), "")


def format_date(date_str: Optional[str]) -> str:
    """Format ISO date to readable format."""
    if not date_str:
        return "N/A"
    try:
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.strftime("%d %b %Y")
    except:
        return date_str[:10] if len(date_str) >= 10 else date_str


# ============================================================================
# API CALLS
# ============================================================================

def get_vendor_by_email(email: str) -> Optional[dict]:
    """Get vendor by email using login endpoint."""
    try:
        response = requests.get(f"{API_URL}/vendors/login/{email}", timeout=5)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"Error fetching vendor: {e}")
        return None


def get_vendor_by_id(vendor_id: int) -> Optional[dict]:
    """Get vendor by ID."""
    try:
        response = requests.get(f"{API_URL}/vendors/{vendor_id}", timeout=5)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"Error fetching vendor: {e}")
        return None


def get_vendor_bookings(vendor_id: int) -> list:
    """Get all bookings for a vendor."""
    try:
        response = requests.get(f"{API_URL}/vendors/{vendor_id}/bookings", timeout=5)
        if response.status_code == 200:
            return response.json()
        return []
    except Exception as e:
        print(f"Error fetching bookings: {e}")
        return []


def get_vendor_stats(vendor_id: int) -> dict:
    """Get statistics for vendor."""
    try:
        response = requests.get(f"{API_URL}/vendors/{vendor_id}/stats", timeout=5)
        if response.status_code == 200:
            return response.json()
        return {}
    except Exception as e:
        print(f"Error fetching stats: {e}")
        return {}


def get_vendor_earnings(vendor_id: int) -> dict:
    """Get earnings breakdown."""
    try:
        response = requests.get(f"{API_URL}/vendors/{vendor_id}/earnings", timeout=5)
        if response.status_code == 200:
            return response.json()
        return {"total_earned": 0, "pending_payments": 0, "paid_this_month": 0, "currency": "EUR"}
    except Exception as e:
        print(f"Error fetching earnings: {e}")
        return {"total_earned": 0, "pending_payments": 0, "paid_this_month": 0, "currency": "EUR"}


def get_vendor_analytics(vendor_id: int) -> dict:
    """Get analytics data."""
    try:
        response = requests.get(f"{API_URL}/vendors/{vendor_id}/analytics", timeout=5)
        if response.status_code == 200:
            return response.json()
        return {}
    except Exception as e:
        print(f"Error fetching analytics: {e}")
        return {}


def accept_booking_api(booking_id: int) -> bool:
    """Accept booking via API."""
    try:
        response = requests.post(f"{API_URL}/vendors/bookings/{booking_id}/accept", timeout=5)
        return response.status_code == 200
    except:
        return False


def decline_booking_api(booking_id: int, reason: str = "") -> bool:
    """Decline booking via API."""
    try:
        params = {"reason": reason} if reason else {}
        response = requests.post(f"{API_URL}/vendors/bookings/{booking_id}/decline", params=params, timeout=5)
        return response.status_code == 200
    except:
        return False


# ============================================================================
# AVAILABILITY API HELPERS
# ============================================================================

def get_vendor_availability(vendor_id: int, start_date: str = None, end_date: str = None) -> dict:
    """Get vendor availability calendar."""
    try:
        params = {}
        if start_date:
            params['start_date'] = start_date
        if end_date:
            params['end_date'] = end_date

        response = requests.get(
            f"{API_URL}/vendors/{vendor_id}/availability/",
            params=params,
            timeout=5
        )
        if response.status_code == 200:
            return response.json()
        return {}
    except:
        return {}


def set_availability(vendor_id: int, date: str, available: bool, reason: str = None) -> bool:
    """Set availability for a specific date."""
    try:
        payload = {
            "date": date,
            "available": available,
            "reason": reason
        }
        response = requests.post(
            f"{API_URL}/vendors/{vendor_id}/availability/",
            json=payload,
            timeout=5
        )
        return response.status_code == 200
    except:
        return False


def set_bulk_availability(vendor_id: int, start_date: str, end_date: str, available: bool, reason: str = None) -> dict:
    """Set availability for a date range."""
    try:
        params = {
            "start_date": start_date,
            "end_date": end_date,
            "available": available
        }
        if reason:
            params["reason"] = reason

        response = requests.post(
            f"{API_URL}/vendors/{vendor_id}/availability/bulk",
            params=params,
            timeout=10
        )
        if response.status_code == 200:
            return response.json()
        return {"success": False, "dates_updated": 0}
    except Exception as e:
        print(f"Error in bulk availability: {e}")
        return {"success": False, "dates_updated": 0}


# ============================================================================
# LOGIN SECTION
# ============================================================================

def vendor_login(email: str) -> tuple:
    """Login vendor by email."""
    if not email or not email.strip():
        return (
            gr.update(visible=True),
            gr.update(visible=False),
            gr.update(value=None),
            "",  # vendor_email_hidden
            " Please enter your email address"
        )

    vendor = get_vendor_by_email(email.strip())

    if vendor is None:
        return (
            gr.update(visible=True),
            gr.update(visible=False),
            gr.update(value=None),
            "",  # vendor_email_hidden
            f" No vendor found with email: {email}"
        )

    return (
        gr.update(visible=False),
        gr.update(visible=True),
        gr.update(value=vendor),
        email.strip(),  # vendor_email_hidden - store logged-in email
        f" Welcome, {vendor['business_name']}!"
    )


def vendor_logout() -> tuple:
    """Logout vendor."""
    return (
        gr.update(visible=True),
        gr.update(visible=False),
        gr.update(value=None),
        ""
    )


# ============================================================================
# DASHBOARD TAB
# ============================================================================

def load_dashboard(vendor: dict) -> tuple:
    """Load dashboard with stats cards and next events."""
    if not vendor:
        return "", "", "", "", "", "", [[]]

    vendor_id = vendor['id']

    # Get data
    stats = get_vendor_stats(vendor_id)
    earnings = get_vendor_earnings(vendor_id)
    bookings = get_vendor_bookings(vendor_id)

    # Stat cards
    total_bookings = stats.get('total_bookings', 0)
    pending = stats.get('pending', 0)
    rating_value = vendor.get('rating', 0) / 10
    total_earned = earnings.get('total_earned', 0)

    card1 = f"###  Total Bookings\n# {total_bookings}\nAll time"
    card2 = f"###  Pending\n# {pending}\nRequests waiting"
    card3 = f"###  Revenue\n# {format_currency(total_earned)}\nTotal earned"
    card4 = f"###  Rating\n# {rating_value:.1f}\n({vendor.get('total_reviews', 0)} reviews)"

    # Next events (upcoming 5)
    next_events_md = "###  Upcoming Events\n\n"
    upcoming = [b for b in bookings if b.get('booking_status') in ['confirmed', 'in_progress']]
    upcoming = sorted(upcoming, key=lambda x: x.get('service_date', ''))[:5]

    if not upcoming:
        next_events_md += " *No upcoming events scheduled*\n\n"
        next_events_md += "Once you accept bookings, they'll appear here!"
    else:
        for booking in upcoming:
            badge = get_status_badge(booking['booking_status'])
            date = format_date(booking.get('service_date'))
            event_name = booking.get('event_name', 'Unnamed Event')
            next_events_md += f"{badge} **{date}** - {event_name}\n\n"

    # Alerts
    alerts_md = "###  Alerts\n\n"
    if pending > 0:
        alerts_md += f" **{pending} pending booking requests** waiting for your response\n\n"
    else:
        alerts_md += " All caught up! No pending requests.\n\n"

    # Recent bookings table
    recent = bookings[:10]
    table = []
    for b in recent:
        table.append([
            get_status_badge(b['booking_status']),
            b['id'],
            b.get('event_name', 'N/A'),
            format_date(b.get('service_date')),
            b['booking_status'].title(),
            format_currency(b.get('quoted_price', 0) / 100 if b.get('quoted_price') else 0)
        ])

    return card1, card2, card3, card4, next_events_md, alerts_md, table


# ============================================================================
# BOOKINGS TAB
# ============================================================================

def get_quick_filter_dates(filter_type: str) -> tuple:
    """Get date range for quick filters."""
    from datetime import datetime, timedelta

    today = datetime.now()

    if filter_type == "today":
        date_str = today.strftime("%Y-%m-%d")
        return date_str, date_str

    elif filter_type == "week":
        # Get start of week (Monday)
        start_of_week = today - timedelta(days=today.weekday())
        # Get end of week (Sunday)
        end_of_week = start_of_week + timedelta(days=6)
        return start_of_week.strftime("%Y-%m-%d"), end_of_week.strftime("%Y-%m-%d")

    elif filter_type == "month":
        # Get first day of month
        first_day = today.replace(day=1)
        # Get last day of month
        if today.month == 12:
            last_day = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            last_day = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
        return first_day.strftime("%Y-%m-%d"), last_day.strftime("%Y-%m-%d")

    else:  # all
        return "", ""


def export_bookings_to_csv(vendor: dict, status_filter: str = "All", date_from: str = "", date_to: str = "", search_query: str = ""):
    """Export filtered bookings to CSV."""
    import csv
    from io import StringIO
    from datetime import datetime

    if not vendor:
        return None

    # Get filtered bookings (reuse same logic)
    bookings = get_vendor_bookings(vendor['id'])

    # Apply same filters
    if status_filter != "All":
        bookings = [b for b in bookings if b['booking_status'].lower() == status_filter.lower()]

    if date_from:
        bookings = [b for b in bookings if b.get('service_date', '') >= date_from]
    if date_to:
        bookings = [b for b in bookings if b.get('service_date', '') <= date_to]

    if search_query:
        search_lower = search_query.lower()
        bookings = [b for b in bookings if
                   search_lower in b.get('event_name', '').lower() or
                   search_lower in b.get('client_name', '').lower() or
                   search_lower in str(b.get('id', '')).lower() or
                   search_lower in b.get('notes', '').lower()]

    # Create CSV
    output = StringIO()
    writer = csv.writer(output)

    # Headers
    writer.writerow(['ID', 'Event', 'Client', 'Date', 'Status', 'Amount', 'Payment Status', 'Notes'])

    # Data
    for b in bookings:
        writer.writerow([
            b.get('id', ''),
            b.get('event_name', ''),
            b.get('client_name', ''),
            b.get('service_date', ''),
            b.get('booking_status', ''),
            f"€{b.get('quoted_price', 0) / 100:.2f}",
            b.get('payment_status', ''),
            b.get('notes', '')
        ])

    # Save to file with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"bookings_export_{timestamp}.csv"
    filepath = f"/tmp/{filename}"

    with open(filepath, 'w') as f:
        f.write(output.getvalue())

    return filepath

def load_bookings_table(vendor: dict, status_filter: str = "All", date_from: str = "", date_to: str = "", search_query: str = "") -> tuple:
    """Load bookings with filters."""
    if not vendor:
        return [[]], ""

    bookings = get_vendor_bookings(vendor['id'])

    # Filter by status
    if status_filter != "All":
        bookings = [b for b in bookings if b['booking_status'].lower() == status_filter.lower()]

    # Filter by date range
    if date_from:
        from datetime import datetime
        try:
            date_from_obj = datetime.strptime(date_from, "%Y-%m-%d")
            bookings = [b for b in bookings if b.get('service_date') and
                       datetime.fromisoformat(b['service_date'].replace('Z', '+00:00')) >= date_from_obj]
        except:
            pass

    if date_to:
        from datetime import datetime
        try:
            date_to_obj = datetime.strptime(date_to, "%Y-%m-%d")
            bookings = [b for b in bookings if b.get('service_date') and
                       datetime.fromisoformat(b['service_date'].replace('Z', '+00:00')) <= date_to_obj]
        except:
            pass

    # Filter by search query (event name, client name, or notes)
    if search_query:
        search_lower = search_query.lower()
        bookings = [b for b in bookings if
                   search_lower in b.get('event_name', '').lower() or
                   search_lower in b.get('client_name', '').lower() or
                   search_lower in str(b.get('id', '')).lower() or
                   search_lower in b.get('notes', '').lower()]

    # Build table
    table = []
    for b in bookings:
        table.append([
            get_status_badge(b['booking_status']),
            b['id'],
            b.get('event_name', 'N/A'),
            b.get('client_name', 'N/A'),
            format_date(b.get('service_date')),
            b['booking_status'].title(),
            b.get('payment_status', 'N/A').title(),
            format_currency(b.get('quoted_price', 0) / 100 if b.get('quoted_price') else 0),
            b.get('notes', '')[:50] + ('...' if len(b.get('notes', '')) > 50 else '')
        ])

    # Status message with empty state
    if not table:
        if status_filter != "All" or date_from or date_to or search_query:
            status_msg = " **No bookings match your filters**\n\nTry adjusting the status, date range, or search query."
        else:
            status_msg = " **No bookings yet!**\n\nReady to start accepting events? Make sure your profile is complete and visible to clients."
    else:
        status_msg = f"Showing **{len(table)} booking(s)**"
        if status_filter != "All":
            status_msg += f" with status: **{status_filter}**"
        if date_from or date_to:
            status_msg += f" | Date range: **{date_from or 'any'}** to **{date_to or 'any'}**"
        if search_query:
            status_msg += f" |  Search: **\"{search_query}\"**"

    return table, status_msg


def quick_accept(vendor: dict, booking_id: int) -> tuple:
    """Quick accept booking."""
    if not vendor or not booking_id:
        return [[]], " Please select a booking"

    try:
        success = accept_booking_api(int(booking_id))

        if success:
            table, msg = load_bookings_table(vendor, "All")
            return table, f" Booking #{booking_id} accepted!"
        else:
            return [[]], f" Failed to accept booking #{booking_id}. Please try again or contact support."
    except Exception as e:
        print(f"Error in quick_accept: {e}")
        return [[]], f" Error accepting booking: {str(e)}"


def quick_decline(vendor: dict, booking_id: int, reason: str) -> tuple:
    """Quick decline booking."""
    if not vendor or not booking_id:
        return [[]], " Please select a booking"

    try:
        success = decline_booking_api(int(booking_id), reason)

        if success:
            table, msg = load_bookings_table(vendor, "All")
            return table, f" Booking #{booking_id} declined"
        else:
            return [[]], f" Failed to decline booking #{booking_id}. Please try again or contact support."
    except Exception as e:
        print(f"Error in quick_decline: {e}")
        return [[]], f" Error declining booking: {str(e)}"


def view_booking_details(vendor: dict, booking_id: int) -> str:
    """Get detailed view of a specific booking."""
    if not vendor or not booking_id:
        return " Please select a booking ID"

    bookings = get_vendor_bookings(vendor['id'])
    booking = next((b for b in bookings if b['id'] == int(booking_id)), None)

    if not booking:
        return f" Booking #{booking_id} not found"

    # Build detailed markdown
    badge = get_status_badge(booking['booking_status'])

    details = f"""## {badge} Booking #{booking['id']} - {booking.get('event_name', 'Unnamed Event')}

###  Event Information
- **Event Name:** {booking.get('event_name', 'N/A')}
- **Event Type:** {booking.get('event_type', 'N/A')}
- **Event Date:** {format_date(booking.get('service_date'))}
- **Status:** {booking['booking_status'].title()}

###  Client Information
- **Client Name:** {booking.get('client_name', 'N/A')}
- **Contact:** {booking.get('client_email', 'N/A')}

###  Service Details
- **Service Type:** {booking.get('service_type', 'N/A')}
- **Quoted Price:** {format_currency(booking.get('quoted_price', 0) / 100 if booking.get('quoted_price') else 0)}
- **Payment Status:** {booking.get('payment_status', 'N/A').title()}

###  Additional Information
- **Inquiry Message:**
  {booking.get('inquiry_message', 'No message')}

- **Vendor Response:**
  {booking.get('vendor_response', 'No response yet')}

- **Notes:**
  {booking.get('notes', 'No notes')}

###  Timeline
- **Inquiry Date:** {format_date(booking.get('inquiry_date'))}
- **Response Date:** {format_date(booking.get('response_date')) if booking.get('response_date') else 'Pending'}
- **Confirmed Date:** {format_date(booking.get('booking_confirmed_date')) if booking.get('booking_confirmed_date') else 'N/A'}

---
*Last updated: {format_date(booking.get('updated_at')) if booking.get('updated_at') else 'N/A'}*
"""

    return details


# ============================================================================
# ANALYTICS TAB
# ============================================================================

def load_analytics(vendor: dict) -> tuple:
    """Load analytics with charts."""
    if not vendor:
        return None, None, ""

    analytics = get_vendor_analytics(vendor['id'])
    bookings = get_vendor_bookings(vendor['id'])

    if not analytics or not analytics.get('bookings_by_status'):
        empty_msg = """###  **No Analytics Data Yet**

Start accepting bookings to see your business insights here!

**What you'll see:**
-  Bookings breakdown by status
-  Conversion rate (inquiries → confirmed)
-  Average booking value
-  Revenue trend over time

Get started by completing your profile and waiting for client inquiries."""
        return None, None, empty_msg

    # Bookings by status chart
    status_data = analytics.get('bookings_by_status', {})

    status_fig = go.Figure(data=[
        go.Bar(
            x=list(status_data.keys()),
            y=list(status_data.values()),
            marker_color=['#fbbf24', '#10b981', '#3b82f6', '#ef4444'],
            text=list(status_data.values()),
            textposition='auto'
        )
    ])

    status_fig.update_layout(
        title="Bookings by Status",
        xaxis_title="Status",
        yaxis_title="Count",
        height=300,
        showlegend=False
    )

    # Revenue trend chart (by month)
    from datetime import datetime
    from collections import defaultdict

    # Group bookings by month for confirmed/completed bookings
    monthly_revenue = defaultdict(float)
    for b in bookings:
        if b.get('booking_status') in ['confirmed', 'completed', 'in_progress']:
            date_str = b.get('service_date', '')
            if date_str and len(date_str) >= 7:
                month = date_str[:7]  # YYYY-MM
                price = b.get('quoted_price', 0)
                if price:
                    monthly_revenue[month] += price / 100  # Convert cents to euros

    # Sort by month
    sorted_months = sorted(monthly_revenue.keys())
    revenue_values = [monthly_revenue[m] for m in sorted_months]

    revenue_fig = go.Figure(data=[
        go.Scatter(
            x=sorted_months,
            y=revenue_values,
            mode='lines+markers',
            line=dict(color='#10b981', width=3),
            marker=dict(size=8),
            fill='tozeroy',
            fillcolor='rgba(16, 185, 129, 0.1)'
        )
    ])

    revenue_fig.update_layout(
        title=" Revenue Trend",
        xaxis_title="Month",
        yaxis_title="Revenue (€)",
        height=300,
        showlegend=False
    )

    # Stats table
    conversion = analytics.get('conversion_rate', 0) * 100
    avg_value = analytics.get('avg_booking_value', 0)
    total_inq = analytics.get('total_inquiries', 0)
    total_conf = analytics.get('total_confirmed', 0)

    stats_md = f"""###  Key Metrics

**Conversion Rate:** {conversion:.1f}% ({total_conf} / {total_inq} inquiries)

**Average Booking Value:** {format_currency(avg_value)}

**Total Inquiries:** {total_inq}

**Total Confirmed:** {total_conf}
"""

    return status_fig, revenue_fig, stats_md


# ============================================================================
# EARNINGS TAB
# ============================================================================

def load_earnings_detailed(vendor: dict) -> tuple:
    """Load detailed earnings breakdown."""
    if not vendor:
        return "", [[]]

    earnings = get_vendor_earnings(vendor['id'])
    bookings = get_vendor_bookings(vendor['id'])

    if not earnings:
        empty_msg = """###  **No Earnings Yet**

Start accepting bookings to track your revenue here!

**What you'll see:**
-  Total earned (all time)
- ⏳ Pending payments
-  Monthly earnings breakdown
-  Payment history table
"""
        return empty_msg, [[]]

    # Summary cards
    total = earnings.get('total_earned', 0)
    pending = earnings.get('pending_payments', 0)
    this_month = earnings.get('paid_this_month', 0)

    summary_md = f"""###  Earnings Summary

**Total Earned (All Time):** {format_currency(total)}

**Pending Payments:** {format_currency(pending)}

**This Month:** {format_currency(this_month)}

**Currency:** {earnings.get('currency', 'EUR')}

---
"""

    # Payment history table
    completed_bookings = [b for b in bookings if b.get('booking_status') == 'completed']

    history_table = []
    for b in completed_bookings[:20]:  # Last 20 completed
        history_table.append([
            format_date(b.get('booking_confirmed_date')),
            b.get('event_name', 'N/A'),
            b.get('client_name', 'N/A'),
            b.get('payment_status', 'N/A').title(),
            format_currency(b.get('quoted_price', 0) / 100 if b.get('quoted_price') else 0)
        ])

    if not history_table:
        history_table = [["No completed bookings yet", "", "", "", ""]]

    return summary_md, history_table


# ============================================================================
# CALENDAR TAB
# ============================================================================

def load_calendar_view(vendor: dict) -> tuple:
    """Load calendar with availability and bookings."""
    if not vendor:
        return "", [[]]

    from datetime import datetime, timedelta

    # Get next 30 days availability
    start_date = datetime.now().strftime("%Y-%m-%d")
    end_obj = datetime.now() + timedelta(days=30)
    end_date = end_obj.strftime("%Y-%m-%d")

    availability_data = get_vendor_availability(vendor['id'], start_date, end_date)
    calendar_dict = availability_data.get('calendar', {})

    # Build calendar table (Date, Status, Bookings Count, Reason)
    calendar_table = []
    current_date = datetime.now()

    for i in range(30):
        date_str = current_date.strftime("%Y-%m-%d")
        day_info = calendar_dict.get(date_str, {"available": True, "bookings_count": 0, "reason": None})

        # Status badge
        if day_info['bookings_count'] > 0:
            status = f" Booked ({day_info['bookings_count']})"
        elif not day_info.get('available', True):
            status = " Unavailable"
        else:
            status = " Available"

        calendar_table.append([
            current_date.strftime("%Y-%m-%d (%a)"),  # Date with day name
            status,
            day_info.get('bookings_count', 0),
            day_info.get('reason', '') or ''
        ])

        current_date += timedelta(days=1)

    summary_md = f"""###  Availability Calendar

**Next 30 Days** | **Total Days**: 30

Use the form below to mark days as available or unavailable.
"""

    return summary_md, calendar_table


def toggle_date_availability(vendor: dict, date: str, available_choice: str, reason: str = "") -> tuple:
    """Toggle availability for a specific date."""
    if not vendor or not date:
        return [[]], "", " Please select a date"

    try:
        # Convert choice to boolean
        available = (available_choice == "Available")

        # Set availability
        success = set_availability(vendor['id'], date, available, reason if reason else None)

        if success:
            # Reload calendar
            summary, table = load_calendar_view(vendor)
            status_msg = f" Date {date} marked as {'Available' if available else 'Unavailable'}"
            return summary, table, status_msg
        else:
            return "", [[]], f" Failed to update availability for {date}. Please try again."
    except Exception as e:
        print(f"Error in toggle_date_availability: {e}")
        return "", [[]], f" Error updating availability: {str(e)}"


def bulk_update_availability(vendor: dict, start_date: str, end_date: str, status_choice: str, reason: str = "") -> tuple:
    """Bulk update availability for a date range."""
    if not vendor or not start_date or not end_date:
        return "", [[]], " Please provide start and end dates"

    try:
        # Convert choice to boolean
        available = (status_choice == "Available")

        # Call bulk API
        result = set_bulk_availability(vendor['id'], start_date, end_date, available, reason if reason else None)

        if result.get('success'):
            # Reload calendar
            summary, table = load_calendar_view(vendor)
            dates_count = result.get('dates_updated', 0)
            status_text = "Available" if available else "Unavailable"
            status_msg = f" Successfully updated {dates_count} days from {start_date} to {end_date} as {status_text}"
            return summary, table, status_msg
        else:
            return "", [[]], f" Failed to update date range. Please check your dates and try again."
    except Exception as e:
        print(f"Error in bulk_update_availability: {e}")
        return "", [[]], f" Error updating availability: {str(e)}"


# ============================================================================
# PROFILE TAB
# ============================================================================

def load_profile_for_edit(vendor_email: str) -> tuple:
    """Load profile fields for editing using email from hidden field."""
    # Fetch vendor from API using email
    vendor = get_vendor_by_email(vendor_email) if vendor_email else None
    if not vendor:
        # Return empty fields silently (user is logged in, data just not loaded yet)
        return ("", "", "", "", "", "", "", "", 0.0, "")

    base_rate = vendor.get('base_rate', 0)
    base_rate_euro = float(base_rate / 100) if base_rate else 0.0

    return (
        vendor.get('business_name', ''),
        vendor.get('bio', ''),
        vendor.get('tagline', ''),
        vendor.get('email', ''),
        vendor.get('phone', ''),
        vendor.get('website', ''),
        vendor.get('city', ''),
        vendor.get('country', 'Portugal'),
        base_rate_euro,
        ""
    )


def save_profile(vendor: dict, business_name: str, bio: str, tagline: str,
                 email: str, phone: str, website: str, city: str,
                 country: str, base_rate: float) -> str:
    """Save profile changes."""
    if not vendor:
        return ""

    vendor_id = vendor['id']

    # Prepare payload (convert base_rate to cents)
    payload = {
        "business_name": business_name,
        "bio": bio,
        "tagline": tagline,
        "phone": phone,
        "website": website,
        "city": city,
        "base_rate": int(base_rate * 100) if base_rate else 0  # Convert to cents
    }

    # Remove empty fields
    payload = {k: v for k, v in payload.items() if v}

    try:
        response = requests.put(
            f"{API_URL}/vendors/{vendor_id}",
            json=payload,
            timeout=5
        )

        if response.status_code == 200:
            return " Profile updated successfully!"
        else:
            return f" Error saving profile: {response.text}"

    except Exception as e:
        return f" Error: {str(e)}"


# ============================================================================
# GRADIO UI
# ============================================================================

# JavaScript para gestão de cookies
COOKIE_JS = """
function() {
    // Função para definir cookie
    window.setCookie = function(name, value, days = 7) {
        const expires = new Date();
        expires.setTime(expires.getTime() + (days * 24 * 60 * 60 * 1000));
        document.cookie = name + "=" + encodeURIComponent(value) + "; expires=" + expires.toUTCString() + "; path=/; SameSite=Strict";
    };

    // Função para obter cookie
    window.getCookie = function(name) {
        const nameEQ = name + "=";
        const ca = document.cookie.split(';');
        for(let i = 0; i < ca.length; i++) {
            let c = ca[i];
            while (c.charAt(0) === ' ') c = c.substring(1, c.length);
            if (c.indexOf(nameEQ) === 0) {
                return decodeURIComponent(c.substring(nameEQ.length, c.length));
            }
        }
        return null;
    };

    // Função para apagar cookie
    window.deleteCookie = function(name) {
        document.cookie = name + "=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;";
    };
}
"""

with gr.Blocks(title="EventFlow Vendor Business", theme=gr.themes.Soft(), js=COOKIE_JS) as vendor_app:

    vendor_state = gr.State(value=None)
    # Hidden textbox to store logged-in vendor email (more reliable than State)
    vendor_email_hidden = gr.Textbox(value="", visible=False)

    gr.Markdown("#  EventFlow Vendor Business")
    gr.Markdown("Professional platform for event service vendors")

    # ========================================================================
    # LOGIN SECTION
    # ========================================================================

    with gr.Group(visible=True) as login_section:
        gr.Markdown("##  Vendor Login")
        gr.Markdown("Enter your email address to access your business dashboard")

        with gr.Row():
            login_email = gr.Textbox(
                label="Email Address",
                placeholder="vendor@example.com",
                scale=3
            )
            login_btn = gr.Button("Login", variant="primary", scale=1)

        login_status = gr.Markdown("")

    # ========================================================================
    # DASHBOARD SECTION
    # ========================================================================

    with gr.Group(visible=False) as dashboard_section:

        with gr.Row():
            gr.Markdown("##  Vendor Dashboard")
            logout_btn = gr.Button("Logout", size="sm")

        with gr.Tabs():

            # ================================================================
            # TAB 1: DASHBOARD
            # ================================================================

            with gr.Tab(" Dashboard"):

                gr.Markdown("### Quick Overview")

                # Stats cards
                with gr.Row():
                    stat_card1 = gr.Markdown("Loading...")
                    stat_card2 = gr.Markdown("Loading...")
                    stat_card3 = gr.Markdown("Loading...")
                    stat_card4 = gr.Markdown("Loading...")

                with gr.Row():
                    with gr.Column(scale=1):
                        next_events_md = gr.Markdown("Loading...")

                    with gr.Column(scale=1):
                        alerts_md = gr.Markdown("Loading...")

                gr.Markdown("### Recent Bookings")

                recent_bookings_table = gr.Dataframe(
                    headers=["", "ID", "Event", "Date", "Status", "Price"],
                    datatype=["str", "number", "str", "str", "str", "str"],
                    interactive=False,
                    value=[[]]
                )

            # ================================================================
            # TAB 2: BOOKINGS
            # ================================================================

            with gr.Tab(" Bookings"):

                gr.Markdown("### Manage Your Bookings")

                with gr.Row():
                    search_box = gr.Textbox(
                        label=" Search",
                        placeholder="Search by event, client, ID, or notes...",
                        scale=2
                    )
                    status_filter = gr.Dropdown(
                        label="Filter by Status",
                        choices=["All", "Pending", "Confirmed", "Completed", "Cancelled"],
                        value="All",
                        scale=1
                    )

                gr.Markdown("**Quick Filters:**")
                with gr.Row():
                    quick_today_btn = gr.Button(" Today", size="sm")
                    quick_week_btn = gr.Button(" This Week", size="sm")
                    quick_month_btn = gr.Button(" This Month", size="sm")
                    quick_all_btn = gr.Button(" All Dates", size="sm")

                with gr.Row():
                    date_from = gr.Textbox(
                        label="From Date (YYYY-MM-DD)",
                        placeholder="2025-10-01",
                        scale=1
                    )
                    date_to = gr.Textbox(
                        label="To Date (YYYY-MM-DD)",
                        placeholder="2025-12-31",
                        scale=1
                    )
                    refresh_bookings_btn = gr.Button(" Refresh", size="sm", scale=1)
                    export_csv_btn = gr.Button(" Export CSV", size="sm", scale=1)

                bookings_status_msg = gr.Markdown("")

                bookings_table = gr.Dataframe(
                    headers=["", "ID", "Event", "Client", "Date", "Status", "Payment", "Price", "Notes"],
                    datatype=["str", "number", "str", "str", "str", "str", "str", "str", "str"],
                    interactive=False,
                    value=[[]]
                )

                # CSV download component
                csv_download = gr.File(label="Download CSV", visible=False)

                gr.Markdown("### Quick Actions")

                with gr.Row():
                    action_booking_id = gr.Number(label="Booking ID", precision=0)
                    decline_reason = gr.Textbox(label="Decline Reason (optional)", placeholder="Already booked that day...")

                with gr.Row():
                    accept_btn = gr.Button(" Accept", variant="primary")
                    decline_btn = gr.Button(" Decline", variant="stop")

                action_status = gr.Markdown("")

                gr.Markdown("---")
                gr.Markdown("###  Booking Details")

                with gr.Row():
                    detail_booking_id = gr.Number(label="View Booking ID", precision=0)
                    view_details_btn = gr.Button(" View Details", variant="secondary")

                booking_details_display = gr.Markdown("Select a booking ID and click 'View Details'")

            # ================================================================
            # TAB 3: CALENDAR
            # ================================================================

            with gr.Tab(" Calendar"):

                calendar_summary = gr.Markdown("Loading...")

                calendar_table = gr.Dataframe(
                    headers=["Date", "Status", "Bookings", "Reason"],
                    datatype=["str", "str", "number", "str"],
                    interactive=False,
                    value=[[]]
                )

                gr.Markdown("---")
                gr.Markdown("###  Update Availability")

                with gr.Row():
                    availability_date = gr.Textbox(
                        label="Date (YYYY-MM-DD)",
                        placeholder="2025-10-25",
                        scale=2
                    )
                    availability_status = gr.Dropdown(
                        label="Status",
                        choices=["Available", "Unavailable"],
                        value="Available",
                        scale=1
                    )

                availability_reason = gr.Textbox(
                    label="Reason (optional)",
                    placeholder="e.g., Booked, Vacation, Personal",
                    scale=1
                )

                with gr.Row():
                    update_availability_btn = gr.Button(" Update Date", variant="primary")

                calendar_status = gr.Markdown("")

                gr.Markdown("---")
                gr.Markdown("###  Bulk Update (Vacation/Block Multiple Days)")

                with gr.Row():
                    bulk_start_date = gr.Textbox(
                        label="Start Date (YYYY-MM-DD)",
                        placeholder="2025-12-20",
                        scale=1
                    )
                    bulk_end_date = gr.Textbox(
                        label="End Date (YYYY-MM-DD)",
                        placeholder="2025-12-31",
                        scale=1
                    )

                with gr.Row():
                    bulk_status = gr.Dropdown(
                        label="Status",
                        choices=["Available", "Unavailable"],
                        value="Unavailable",
                        scale=1
                    )
                    bulk_reason = gr.Textbox(
                        label="Reason (optional)",
                        placeholder="e.g., Christmas vacation",
                        scale=2
                    )

                with gr.Row():
                    bulk_update_btn = gr.Button(" Block Date Range", variant="secondary")

                bulk_status_msg = gr.Markdown("")

            # ================================================================
            # TAB 4: ANALYTICS
            # ================================================================

            with gr.Tab(" Analytics"):

                gr.Markdown("### Business Insights")

                with gr.Row():
                    analytics_chart = gr.Plot(label="Bookings by Status")
                    revenue_chart = gr.Plot(label="Revenue Trend")

                analytics_stats = gr.Markdown("Loading...")

            # ================================================================
            # TAB 4: EARNINGS
            # ================================================================

            with gr.Tab(" Earnings"):

                gr.Markdown("### Track Your Revenue")

                earnings_summary = gr.Markdown("Loading...")

                gr.Markdown("###  Payment History")

                earnings_history_table = gr.Dataframe(
                    headers=["Date", "Event", "Client", "Payment Status", "Amount"],
                    datatype=["str", "str", "str", "str", "str"],
                    interactive=False,
                    value=[[]]
                )

            # ================================================================
            # TAB 5: PROFILE
            # ================================================================

            with gr.Tab(" Profile"):

                gr.Markdown("### Edit Your Business Profile")

                with gr.Row():
                    edit_business_name = gr.Textbox(label="Business Name")
                    edit_email = gr.Textbox(label="Email")

                edit_bio = gr.Textbox(label="Bio / Description", lines=3)
                edit_tagline = gr.Textbox(label="Tagline")

                with gr.Row():
                    edit_phone = gr.Textbox(label="Phone")
                    edit_website = gr.Textbox(label="Website")

                with gr.Row():
                    edit_city = gr.Textbox(label="City")
                    edit_country = gr.Textbox(label="Country")

                edit_base_rate = gr.Number(label="Base Rate (€)", precision=2)

                with gr.Row():
                    save_profile_btn = gr.Button(" Save Changes", variant="primary")

                profile_status = gr.Markdown("")

            # ================================================================
            # TAB 6: SETTINGS
            # ================================================================

            with gr.Tab(" Settings"):

                gr.Markdown("###  Account Settings")

                gr.Markdown("####  Notification Preferences")

                with gr.Row():
                    notify_new_bookings = gr.Checkbox(
                        label="Email me when I receive new booking requests",
                        value=True
                    )

                with gr.Row():
                    notify_status_changes = gr.Checkbox(
                        label="Email me when booking status changes",
                        value=True
                    )

                with gr.Row():
                    notify_payments = gr.Checkbox(
                        label="Email me about payment updates",
                        value=True
                    )

                gr.Markdown("---")
                gr.Markdown("####  Account Information")

                settings_status = gr.Markdown("**Account Type:** Vendor\n\n**Member Since:** 2025")

                gr.Markdown("---")
                gr.Markdown("####  Help & Support")

                gr.Markdown("""
**Need help?**
-  [Vendor Guide](https://eventflow.example.com/vendor-guide)
-  [Contact Support](mailto:support@eventflow.example.com)
-  Phone: +351 XXX XXX XXX

**Planned features coming soon:**
- Advanced notification settings
- Privacy settings
- Business hours configuration
- Privacy settings
""")

    # ========================================================================
    # EVENT HANDLERS
    # ========================================================================

    # Login
    login_btn.click(
        fn=vendor_login,
        inputs=[login_email],
        outputs=[login_section, dashboard_section, vendor_state, vendor_email_hidden, login_status]
    ).then(
        fn=load_dashboard,
        inputs=[vendor_state],
        outputs=[stat_card1, stat_card2, stat_card3, stat_card4, next_events_md, alerts_md, recent_bookings_table]
    ).then(
        fn=load_bookings_table,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[bookings_table, bookings_status_msg]
    ).then(
        fn=load_analytics,
        inputs=[vendor_state],
        outputs=[analytics_chart, revenue_chart, analytics_stats]
    ).then(
        fn=load_earnings_detailed,
        inputs=[vendor_state],
        outputs=[earnings_summary, earnings_history_table]
    ).then(
        fn=load_calendar_view,
        inputs=[vendor_state],
        outputs=[calendar_summary, calendar_table]
    ).then(
        fn=load_profile_for_edit,
        inputs=[vendor_email_hidden],
        outputs=[edit_business_name, edit_bio, edit_tagline, edit_email, edit_phone,
                 edit_website, edit_city, edit_country, edit_base_rate, profile_status]
    ).then(
        fn=None,
        inputs=[vendor_email_hidden],
        outputs=None,
        js="""
        (email) => {
            if (email && window.setCookie) {
                window.setCookie('vendor_email', email, 7);
                console.log(' Cookie saved:', email);
            }
        }
        """
    )

    # Logout
    logout_btn.click(
        fn=vendor_logout,
        inputs=[],
        outputs=[login_section, dashboard_section, vendor_state, login_status]
    )

    # Quick filter buttons
    quick_today_btn.click(
        fn=lambda: get_quick_filter_dates("today"),
        inputs=[],
        outputs=[date_from, date_to]
    )

    quick_week_btn.click(
        fn=lambda: get_quick_filter_dates("week"),
        inputs=[],
        outputs=[date_from, date_to]
    )

    quick_month_btn.click(
        fn=lambda: get_quick_filter_dates("month"),
        inputs=[],
        outputs=[date_from, date_to]
    )

    quick_all_btn.click(
        fn=lambda: get_quick_filter_dates("all"),
        inputs=[],
        outputs=[date_from, date_to]
    )

    # Search box
    search_box.change(
        fn=load_bookings_table,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[bookings_table, bookings_status_msg]
    )

    # Bookings filter
    status_filter.change(
        fn=load_bookings_table,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[bookings_table, bookings_status_msg]
    )

    # Date filters
    date_from.change(
        fn=load_bookings_table,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[bookings_table, bookings_status_msg]
    )

    date_to.change(
        fn=load_bookings_table,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[bookings_table, bookings_status_msg]
    )

    # Refresh bookings
    refresh_bookings_btn.click(
        fn=load_bookings_table,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[bookings_table, bookings_status_msg]
    )

    # Export bookings to CSV
    export_csv_btn.click(
        fn=export_bookings_to_csv,
        inputs=[vendor_state, status_filter, date_from, date_to, search_box],
        outputs=[csv_download]
    ).then(
        fn=lambda: gr.File(visible=True),
        inputs=[],
        outputs=[csv_download]
    )

    # Accept booking
    accept_btn.click(
        fn=quick_accept,
        inputs=[vendor_state, action_booking_id],
        outputs=[bookings_table, action_status]
    )

    # Decline booking
    decline_btn.click(
        fn=quick_decline,
        inputs=[vendor_state, action_booking_id, decline_reason],
        outputs=[bookings_table, action_status]
    )

    # View booking details
    view_details_btn.click(
        fn=view_booking_details,
        inputs=[vendor_state, detail_booking_id],
        outputs=[booking_details_display]
    )

    # Save profile
    # Update availability
    update_availability_btn.click(
        fn=toggle_date_availability,
        inputs=[vendor_state, availability_date, availability_status, availability_reason],
        outputs=[calendar_summary, calendar_table, calendar_status]
    )

    # Bulk update availability
    bulk_update_btn.click(
        fn=bulk_update_availability,
        inputs=[vendor_state, bulk_start_date, bulk_end_date, bulk_status, bulk_reason],
        outputs=[calendar_summary, calendar_table, bulk_status_msg]
    )

    save_profile_btn.click(
        fn=save_profile,
        inputs=[vendor_state, edit_business_name, edit_bio, edit_tagline, edit_email,
                edit_phone, edit_website, edit_city, edit_country, edit_base_rate],
        outputs=[profile_status]
    )


# ============================================================================
# LAUNCH
# ============================================================================

if __name__ == "__main__":
    vendor_app.launch(
        server_name="0.0.0.0",
        server_port=7864,
        share=True,  #  PUBLIC LINK ENABLED
        show_error=True
    )
