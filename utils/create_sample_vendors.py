#!/usr/bin/env python3
"""Create sample vendors for marketplace testing."""
import requests

API_URL = "http://localhost:8000"

# Sample vendors for the marketplace
vendors = [
    {
        "business_name": "João Silva Photography",
        "email": "vendor@example.com",
        "vendor_type": "photographer",
        "phone": "+351 912 345 678",
        "city": "Lisbon",
        "tagline": "Capturing your special moments with artistic vision",
        "bio": "Award-winning wedding photographer with 10+ years experience. Specializing in natural, candid shots that tell your love story.",
        "years_experience": 10,
        "pricing_model": "per_event",
        "base_rate": 120000,  # €1,200
        "min_booking": 80000,  # €800
        "rating": 48,  # 4.8 stars
        "total_reviews": 45,
        "total_events_completed": 120,
        "verified": True
    },
    {
        "business_name": "Sabores de Portugal Catering",
        "email": "info@saborespt.com",
        "vendor_type": "caterer",
        "phone": "+351 213 456 789",
        "city": "Lisbon",
        "tagline": "Traditional Portuguese cuisine for your celebration",
        "bio": "Family-owned catering business serving authentic Portuguese dishes. From intimate gatherings to 500+ guest events.",
        "years_experience": 15,
        "pricing_model": "per_person",
        "base_rate": 4500,  # €45 per person
        "max_capacity": 500,
        "rating": 50,  # 5.0 stars
        "total_reviews": 87,
        "total_events_completed": 250,
        "verified": True,
        "insurance_verified": True
    },
    {
        "business_name": "DJ Beats - Miguel Costa",
        "email": "miguel@djbeats.pt",
        "vendor_type": "dj",
        "phone": "+351 918 765 432",
        "city": "Porto",
        "tagline": "Making your party unforgettable with perfect music",
        "bio": "Professional DJ with experience in weddings, corporate events, and private parties. Custom playlists tailored to your taste.",
        "years_experience": 8,
        "pricing_model": "per_event",
        "base_rate": 50000,  # €500
        "min_booking": 40000,
        "rating": 46,  # 4.6 stars
        "total_reviews": 32,
        "total_events_completed": 85,
        "verified": True
    },
    {
        "business_name": "Quinta do Sol Event Venue",
        "email": "eventos@quintadosol.pt",
        "vendor_type": "venue",
        "phone": "+351 214 567 890",
        "city": "Sintra",
        "tagline": "Stunning countryside venue for magical celebrations",
        "bio": "Historic quinta with beautiful gardens, indoor/outdoor spaces. Perfect for weddings up to 300 guests. Includes parking, catering kitchen.",
        "years_experience": 20,
        "pricing_model": "per_event",
        "base_rate": 250000,  # €2,500
        "max_capacity": 300,
        "rating": 49,  # 4.9 stars
        "total_reviews": 78,
        "total_events_completed": 180,
        "verified": True,
        "insurance_verified": True
    },
    {
        "business_name": "Flores & Magia Floristry",
        "email": "ana@floresemagia.pt",
        "vendor_type": "florist",
        "phone": "+351 915 432 876",
        "city": "Lisbon",
        "tagline": "Creating floral art for your special day",
        "bio": "Boutique florist specializing in romantic, rustic, and modern arrangements. We source seasonal Portuguese flowers.",
        "years_experience": 12,
        "pricing_model": "package",
        "base_rate": 80000,  # €800 base package
        "min_booking": 50000,
        "rating": 47,  # 4.7 stars
        "total_reviews": 54,
        "total_events_completed": 95,
        "verified": True
    },
    {
        "business_name": "Cinema Dreams Videography",
        "email": "pedro@cinemadreams.pt",
        "vendor_type": "videographer",
        "phone": "+351 919 876 543",
        "city": "Lisbon",
        "tagline": "Cinematic wedding films that tell your story",
        "bio": "Documenting your special day with a cinematic approach. Includes full-day coverage, highlight reel, and full ceremony video.",
        "years_experience": 6,
        "pricing_model": "per_event",
        "base_rate": 150000,  # €1,500
        "min_booking": 100000,
        "rating": 48,  # 4.8 stars
        "total_reviews": 28,
        "total_events_completed": 45,
        "verified": True
    },
    {
        "business_name": "Elegance Makeup & Hair",
        "email": "vendor@example.com",
        "vendor_type": "makeup",
        "phone": "+351 916 234 567",
        "city": "Porto",
        "tagline": "Bridal beauty that lasts all day",
        "bio": "Professional makeup artist and hairstylist team. Trial session included. We come to your location.",
        "years_experience": 9,
        "pricing_model": "per_person",
        "base_rate": 12000,  # €120 per person
        "min_booking": 20000,
        "rating": 50,  # 5.0 stars
        "total_reviews": 67,
        "total_events_completed": 110,
        "verified": True
    },
    {
        "business_name": "The Jazz Collective",
        "email": "vendor@example.com",
        "vendor_type": "band",
        "phone": "+351 213 987 654",
        "city": "Lisbon",
        "tagline": "Live jazz and soul music for sophisticated events",
        "bio": "5-piece band performing jazz, bossa nova, and soul. Perfect for cocktail hours and dinner music.",
        "years_experience": 11,
        "pricing_model": "per_event",
        "base_rate": 180000,  # €1,800
        "min_booking": 150000,
        "rating": 49,  # 4.9 stars
        "total_reviews": 41,
        "total_events_completed": 92,
        "verified": True
    },
    {
        "business_name": "Event Magic Decorators",
        "email": "decoracao@eventmagic.pt",
        "vendor_type": "decorator",
        "phone": "+351 917 345 678",
        "city": "Cascais",
        "tagline": "Transforming spaces into dream celebrations",
        "bio": "Full-service event decoration. From simple centerpieces to complete venue transformations. Rentals included.",
        "years_experience": 7,
        "pricing_model": "per_event",
        "base_rate": 95000,  # €950
        "min_booking": 60000,
        "rating": 46,  # 4.6 stars
        "total_reviews": 38,
        "total_events_completed": 72,
        "verified": False
    },
    {
        "business_name": "Your Perfect Day Planning",
        "email": "mariana@perfectdayplanning.pt",
        "vendor_type": "planner",
        "phone": "+351 918 234 567",
        "city": "Lisbon",
        "tagline": "Stress-free event planning from start to finish",
        "bio": "Full-service event planning and coordination. We handle everything from vendor booking to day-of coordination.",
        "years_experience": 13,
        "pricing_model": "per_event",
        "base_rate": 200000,  # €2,000
        "min_booking": 150000,
        "rating": 50,  # 5.0 stars
        "total_reviews": 63,
        "total_events_completed": 135,
        "verified": True,
        "insurance_verified": True
    }
]

print("Creating sample vendors for EventFlow marketplace...\n")

created = 0
errors = 0

for vendor_data in vendors:
    try:
        response = requests.post(
            f"{API_URL}/vendors/register",
            json=vendor_data,
            timeout=5
        )

        if response.status_code == 201:
            data = response.json()
            print(f"Created: {data['business_name']} ({data['vendor_type']}) - €{data.get('base_rate', 0)/100:.2f}")
            created += 1
        else:
            print(f"Failed: {vendor_data['business_name']} - {response.json().get('detail')}")
            errors += 1

    except Exception as e:
        print(f"Error: {vendor_data['business_name']} - {str(e)}")
        errors += 1

print(f"\n Summary:")
print(f"Created: {created} vendors")
print(f"Errors: {errors}")
print(f"\n View marketplace at: http://localhost:8000/vendors")
print(f"API docs: http://localhost:8000/docs")
