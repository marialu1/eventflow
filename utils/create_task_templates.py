#!/usr/bin/env python3
"""Create task templates for common event types."""
import requests

API_URL = "http://localhost:8000"

# Wedding task templates
wedding_templates = [
    # 12+ months before
    {"title": "Set wedding date", "category": "logistics", "priority": "critical", "days_before_event": 365, "sort_order": 1, "description": "Choose and confirm the wedding date"},
    {"title": "Create guest list draft", "category": "guests", "priority": "high", "days_before_event": 365, "sort_order": 2},
    {"title": "Set budget", "category": "budget", "priority": "critical", "days_before_event": 365, "sort_order": 3},

    # 9-12 months before
    {"title": "Book venue", "category": "venue", "priority": "critical", "days_before_event": 300, "sort_order": 4, "description": "Secure ceremony and reception venue"},
    {"title": "Hire wedding planner (optional)", "category": "vendors", "priority": "medium", "days_before_event": 300, "sort_order": 5},
    {"title": "Book photographer", "category": "vendors", "priority": "high", "days_before_event": 270, "sort_order": 6},
    {"title": "Book videographer", "category": "vendors", "priority": "high", "days_before_event": 270, "sort_order": 7},

    # 6-9 months before
    {"title": "Book caterer", "category": "catering", "priority": "critical", "days_before_event": 240, "sort_order": 8},
    {"title": "Book band/DJ", "category": "vendors", "priority": "high", "days_before_event": 240, "sort_order": 9},
    {"title": "Order wedding dress", "category": "other", "priority": "high", "days_before_event": 210, "sort_order": 10},
    {"title": "Book florist", "category": "decor", "priority": "high", "days_before_event": 210, "sort_order": 11},

    # 4-6 months before
    {"title": "Send save-the-dates", "category": "guests", "priority": "high", "days_before_event": 150, "sort_order": 12},
    {"title": "Book hotel blocks", "category": "logistics", "priority": "medium", "days_before_event": 150, "sort_order": 13},
    {"title": "Order invitations", "category": "guests", "priority": "high", "days_before_event": 120, "sort_order": 14},
    {"title": "Plan honeymoon", "category": "logistics", "priority": "medium", "days_before_event": 120, "sort_order": 15},

    # 2-4 months before
    {"title": "Finalize guest list", "category": "guests", "priority": "high", "days_before_event": 90, "sort_order": 16},
    {"title": "Send invitations", "category": "guests", "priority": "critical", "days_before_event": 75, "sort_order": 17},
    {"title": "Book makeup artist", "category": "vendors", "priority": "high", "days_before_event": 75, "sort_order": 18},
    {"title": "Schedule dress fittings", "category": "other", "priority": "high", "days_before_event": 60, "sort_order": 19},

    # 1 month before
    {"title": "Final venue walkthrough", "category": "venue", "priority": "high", "days_before_event": 30, "sort_order": 20},
    {"title": "Finalize menu with caterer", "category": "catering", "priority": "high", "days_before_event": 30, "sort_order": 21},
    {"title": "Submit final guest count", "category": "guests", "priority": "critical", "days_before_event": 30, "sort_order": 22},
    {"title": "Create seating chart", "category": "guests", "priority": "high", "days_before_event": 21, "sort_order": 23},

    # 1-2 weeks before
    {"title": "Final dress fitting", "category": "other", "priority": "high", "days_before_event": 14, "sort_order": 24},
    {"title": "Confirm all vendor details", "category": "vendors", "priority": "critical", "days_before_event": 7, "sort_order": 25},
    {"title": "Pack for honeymoon", "category": "logistics", "priority": "medium", "days_before_event": 3, "sort_order": 26},
    {"title": "Rehearsal dinner", "category": "logistics", "priority": "high", "days_before_event": 1, "sort_order": 27}
]

# Corporate event templates
corporate_templates = [
    {"title": "Define event objectives", "category": "logistics", "priority": "critical", "days_before_event": 90, "sort_order": 1},
    {"title": "Set budget", "category": "budget", "priority": "critical", "days_before_event": 90, "sort_order": 2},
    {"title": "Book venue", "category": "venue", "priority": "critical", "days_before_event": 75, "sort_order": 3},
    {"title": "Arrange AV equipment", "category": "logistics", "priority": "high", "days_before_event": 60, "sort_order": 4},
    {"title": "Book catering", "category": "catering", "priority": "high", "days_before_event": 60, "sort_order": 5},
    {"title": "Confirm speakers/presenters", "category": "logistics", "priority": "critical", "days_before_event": 45, "sort_order": 6},
    {"title": "Send invitations", "category": "guests", "priority": "high", "days_before_event": 45, "sort_order": 7},
    {"title": "Create event agenda", "category": "logistics", "priority": "high", "days_before_event": 30, "sort_order": 8},
    {"title": "Order branded materials", "category": "decor", "priority": "medium", "days_before_event": 30, "sort_order": 9},
    {"title": "Arrange transportation", "category": "logistics", "priority": "medium", "days_before_event": 21, "sort_order": 10},
    {"title": "Send reminder emails", "category": "guests", "priority": "medium", "days_before_event": 14, "sort_order": 11},
    {"title": "Confirm final headcount", "category": "guests", "priority": "high", "days_before_event": 7, "sort_order": 12},
    {"title": "Brief all staff/volunteers", "category": "logistics", "priority": "high", "days_before_event": 3, "sort_order": 13},
    {"title": "Venue setup", "category": "venue", "priority": "critical", "days_before_event": 1, "sort_order": 14}
]

# Birthday party templates
birthday_templates = [
    {"title": "Choose party theme", "category": "other", "priority": "high", "days_before_event": 60, "sort_order": 1},
    {"title": "Create guest list", "category": "guests", "priority": "high", "days_before_event": 60, "sort_order": 2},
    {"title": "Book venue (if needed)", "category": "venue", "priority": "high", "days_before_event": 45, "sort_order": 3},
    {"title": "Send invitations", "category": "guests", "priority": "high", "days_before_event": 30, "sort_order": 4},
    {"title": "Order cake", "category": "catering", "priority": "high", "days_before_event": 21, "sort_order": 5},
    {"title": "Plan activities/entertainment", "category": "other", "priority": "medium", "days_before_event": 21, "sort_order": 6},
    {"title": "Order decorations", "category": "decor", "priority": "medium", "days_before_event": 14, "sort_order": 7},
    {"title": "Confirm RSVPs", "category": "guests", "priority": "high", "days_before_event": 7, "sort_order": 8},
    {"title": "Buy party favors", "category": "other", "priority": "low", "days_before_event": 7, "sort_order": 9},
    {"title": "Prepare playlist", "category": "other", "priority": "medium", "days_before_event": 3, "sort_order": 10},
    {"title": "Shop for food/drinks", "category": "catering", "priority": "high", "days_before_event": 2, "sort_order": 11},
    {"title": "Decorate venue", "category": "decor", "priority": "medium", "days_before_event": 1, "sort_order": 12}
]

print("Creating task templates for EventFlow...\n")

total_created = 0
total_errors = 0

# Create wedding templates
print("Creating wedding templates...")
for template in wedding_templates:
    try:
        template['event_type'] = 'wedding'
        response = requests.post(f"{API_URL}/tasks/templates", json=template, timeout=5)
        if response.status_code == 201:
            total_created += 1
        else:
            print(f"Failed: {template['title']}")
            total_errors += 1
    except Exception as e:
        print(f"Error: {template['title']} - {e}")
        total_errors += 1

# Create corporate templates
print("Creating corporate event templates...")
for template in corporate_templates:
    try:
        template['event_type'] = 'corporate'
        response = requests.post(f"{API_URL}/tasks/templates", json=template, timeout=5)
        if response.status_code == 201:
            total_created += 1
        else:
            print(f"Failed: {template['title']}")
            total_errors += 1
    except Exception as e:
        print(f"Error: {template['title']} - {e}")
        total_errors += 1

# Create birthday templates
print("Creating birthday party templates...")
for template in birthday_templates:
    try:
        template['event_type'] = 'birthday'
        response = requests.post(f"{API_URL}/tasks/templates", json=template, timeout=5)
        if response.status_code == 201:
            total_created += 1
        else:
            print(f"Failed: {template['title']}")
            total_errors += 1
    except Exception as e:
        print(f"Error: {template['title']} - {e}")
        total_errors += 1

print(f"\n Summary:")
print(f"Created: {total_created} templates")
print(f"Errors: {total_errors}")
print(f"\n Use these templates when creating events to auto-generate task lists!")
