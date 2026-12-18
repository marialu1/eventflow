"""
Advanced Search Engine for Event Planner
Supports multi-field fuzzy search across vendors, events, and leads
"""
import sqlite3
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class SearchResult:
    """Unified search result with relevance score"""
    result_type: str  # 'vendor', 'event', 'lead'
    id: int
    title: str
    subtitle: str
    description: str
    relevance_score: float
    metadata: Dict
    url: str


class SearchEngine:
    """Multi-field search engine with relevance ranking"""

    def __init__(self, db_path: str = "eventflow.db"):
        self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Access columns by name
        return conn

    def search_vendors(
        self,
        query: str,
        filters: Optional[Dict] = None,
        limit: int = 20
    ) -> List[SearchResult]:
        """
        Search vendors by business name, type, city, contact person, bio

        Relevance scoring:
        - Business name match: 10 points
        - Contact person match: 8 points
        - Vendor type match: 7 points
        - City match: 5 points
        - Bio/tagline match: 3 points
        """
        conn = self._get_connection()
        c = conn.cursor()

        # Build dynamic WHERE clause
        where_clauses = []
        params = []

        # Text search across multiple fields
        if query:
            search_pattern = f"%{query}%"
            text_search = """(
                business_name LIKE ? OR
                contact_person LIKE ? OR
                vendor_type LIKE ? OR
                city LIKE ? OR
                bio LIKE ? OR
                tagline LIKE ?
            )"""
            where_clauses.append(text_search)
            params.extend([search_pattern] * 6)

        # Apply filters
        if filters:
            if filters.get('vendor_type'):
                where_clauses.append("vendor_type = ?")
                params.append(filters['vendor_type'])
            if filters.get('city'):
                where_clauses.append("city LIKE ?")
                params.append(f"%{filters['city']}%")
            if filters.get('verified'):
                where_clauses.append("verified = ?")
                params.append(1 if filters['verified'] else 0)
            if filters.get('available'):
                where_clauses.append("available_for_booking = ?")
                params.append(1 if filters['available'] else 0)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        sql = f"""
            SELECT
                id,
                business_name,
                contact_person,
                vendor_type,
                city,
                phone,
                bio,
                tagline,
                rating,
                total_reviews,
                base_rate,
                currency,
                available_for_booking,
                verified
            FROM vendors
            WHERE {where_sql}
            ORDER BY
                verified DESC,
                rating DESC,
                total_reviews DESC
            LIMIT ?
        """
        params.append(limit)

        rows = c.execute(sql, params).fetchall()
        conn.close()

        results = []
        for row in rows:
            # Calculate relevance score
            score = 0.0
            q_lower = query.lower() if query else ""

            if row['business_name'] and q_lower in row['business_name'].lower():
                score += 10.0
            if row['contact_person'] and q_lower in row['contact_person'].lower():
                score += 8.0
            if row['vendor_type'] and q_lower in row['vendor_type'].lower():
                score += 7.0
            if row['city'] and q_lower in row['city'].lower():
                score += 5.0
            if row['bio'] and q_lower in str(row['bio']).lower():
                score += 3.0
            if row['tagline'] and q_lower in str(row['tagline']).lower():
                score += 3.0

            # Boost for quality signals
            if row['verified']:
                score *= 1.2
            if row['rating'] and row['rating'] >= 4:
                score *= 1.1

            # Build subtitle
            parts = []
            if row['vendor_type']:
                parts.append(row['vendor_type'])
            if row['city']:
                parts.append(row['city'])
            if row['rating']:
                parts.append(f" {row['rating']}/5")
            subtitle = " • ".join(parts)

            # Build description
            description = row['tagline'] or row['bio'] or ""
            if len(description) > 150:
                description = description[:147] + "..."

            results.append(SearchResult(
                result_type='vendor',
                id=row['id'],
                title=row['business_name'] or row['contact_person'] or f"Vendor #{row['id']}",
                subtitle=subtitle,
                description=description,
                relevance_score=score,
                metadata={
                    'vendor_type': row['vendor_type'],
                    'city': row['city'],
                    'phone': row['phone'],
                    'rating': row['rating'],
                    'reviews': row['total_reviews'],
                    'base_rate': row['base_rate'],
                    'currency': row['currency'],
                    'available': bool(row['available_for_booking']),
                    'verified': bool(row['verified'])
                },
                url=f"/planner/vendors/{row['id']}"
            ))

        # Sort by relevance score
        results.sort(key=lambda x: x.relevance_score, reverse=True)
        return results

    def search_events(
        self,
        query: str,
        filters: Optional[Dict] = None,
        limit: int = 20
    ) -> List[SearchResult]:
        """
        Search events by name, venue, type, description

        Relevance scoring:
        - Event name match: 10 points
        - Venue name match: 8 points
        - Event type match: 7 points
        - Description match: 3 points
        """
        conn = self._get_connection()
        c = conn.cursor()

        where_clauses = []
        params = []

        if query:
            search_pattern = f"%{query}%"
            text_search = """(
                name LIKE ? OR
                venue_name LIKE ? OR
                event_type LIKE ? OR
                description LIKE ?
            )"""
            where_clauses.append(text_search)
            params.extend([search_pattern] * 4)

        if filters:
            if filters.get('event_type'):
                where_clauses.append("event_type = ?")
                params.append(filters['event_type'])
            if filters.get('status'):
                where_clauses.append("status = ?")
                params.append(filters['status'])
            if filters.get('planner_id'):
                where_clauses.append("planner_id = ?")
                params.append(filters['planner_id'])

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        sql = f"""
            SELECT
                id,
                name,
                event_date,
                venue_name,
                event_type,
                description,
                expected_guests,
                budget,
                currency,
                status,
                planner_id
            FROM events
            WHERE {where_sql}
            ORDER BY
                event_date DESC,
                created_at DESC
            LIMIT ?
        """
        params.append(limit)

        rows = c.execute(sql, params).fetchall()
        conn.close()

        results = []
        for row in rows:
            score = 0.0
            q_lower = query.lower() if query else ""

            if row['name'] and q_lower in row['name'].lower():
                score += 10.0
            if row['venue_name'] and q_lower in row['venue_name'].lower():
                score += 8.0
            if row['event_type'] and q_lower in row['event_type'].lower():
                score += 7.0
            if row['description'] and q_lower in str(row['description']).lower():
                score += 3.0

            # Build subtitle
            parts = []
            if row['event_type']:
                parts.append(row['event_type'])
            if row['event_date']:
                parts.append(row['event_date'])
            if row['venue_name']:
                parts.append(row['venue_name'])
            subtitle = " • ".join(parts)

            description = row['description'] or ""
            if len(description) > 150:
                description = description[:147] + "..."

            results.append(SearchResult(
                result_type='event',
                id=row['id'],
                title=row['name'] or f"Event #{row['id']}",
                subtitle=subtitle,
                description=description,
                relevance_score=score,
                metadata={
                    'event_type': row['event_type'],
                    'event_date': row['event_date'],
                    'venue_name': row['venue_name'],
                    'expected_guests': row['expected_guests'],
                    'budget': row['budget'],
                    'currency': row['currency'],
                    'status': row['status'],
                    'planner_id': row['planner_id']
                },
                url=f"/planner/events/{row['id']}"
            ))

        results.sort(key=lambda x: x.relevance_score, reverse=True)
        return results

    def search_leads(
        self,
        query: str,
        filters: Optional[Dict] = None,
        limit: int = 20
    ) -> List[SearchResult]:
        """
        Search leads by client name, email, phone, location, event type

        Relevance scoring:
        - Client name match: 10 points
        - Email match: 8 points
        - Phone match: 7 points
        - Location match: 5 points
        - Event type match: 4 points
        """
        conn = self._get_connection()
        c = conn.cursor()

        where_clauses = []
        params = []

        if query:
            search_pattern = f"%{query}%"
            text_search = """(
                client_name LIKE ? OR
                client_email LIKE ? OR
                client_phone LIKE ? OR
                location LIKE ? OR
                event_type LIKE ? OR
                message LIKE ?
            )"""
            where_clauses.append(text_search)
            params.extend([search_pattern] * 6)

        if filters:
            if filters.get('status'):
                where_clauses.append("status = ?")
                params.append(filters['status'])
            if filters.get('event_type'):
                where_clauses.append("event_type = ?")
                params.append(filters['event_type'])
            if filters.get('planner_id'):
                where_clauses.append("planner_id = ?")
                params.append(filters['planner_id'])

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        sql = f"""
            SELECT
                id,
                client_name,
                client_email,
                client_phone,
                event_type,
                event_date_approx,
                guest_count_approx,
                location,
                budget_range,
                message,
                status,
                fit_score,
                caroline_notes
            FROM leads
            WHERE {where_sql}
            ORDER BY
                fit_score DESC,
                created_at DESC
            LIMIT ?
        """
        params.append(limit)

        rows = c.execute(sql, params).fetchall()
        conn.close()

        results = []
        for row in rows:
            score = 0.0
            q_lower = query.lower() if query else ""

            if row['client_name'] and q_lower in row['client_name'].lower():
                score += 10.0
            if row['client_email'] and q_lower in row['client_email'].lower():
                score += 8.0
            if row['client_phone'] and q_lower in str(row['client_phone']).lower():
                score += 7.0
            if row['location'] and q_lower in row['location'].lower():
                score += 5.0
            if row['event_type'] and q_lower in row['event_type'].lower():
                score += 4.0

            # Boost for fit score
            if row['fit_score']:
                score *= (1 + row['fit_score'] / 100)

            # Build subtitle
            parts = []
            if row['event_type']:
                parts.append(row['event_type'])
            if row['event_date_approx']:
                parts.append(str(row['event_date_approx']))
            if row['location']:
                parts.append(row['location'])
            subtitle = " • ".join(parts)

            description = row['caroline_notes'] or row['message'] or ""
            if len(description) > 150:
                description = description[:147] + "..."

            results.append(SearchResult(
                result_type='lead',
                id=row['id'],
                title=row['client_name'] or row['client_email'] or f"Lead #{row['id']}",
                subtitle=subtitle,
                description=description,
                relevance_score=score,
                metadata={
                    'email': row['client_email'],
                    'phone': row['client_phone'],
                    'event_type': row['event_type'],
                    'event_date': str(row['event_date_approx']) if row['event_date_approx'] else None,
                    'location': row['location'],
                    'budget_range': row['budget_range'],
                    'status': row['status'],
                    'fit_score': row['fit_score']
                },
                url=f"/planner/leads/{row['id']}"
            ))

        results.sort(key=lambda x: x.relevance_score, reverse=True)
        return results

    def search_all(
        self,
        query: str,
        filters: Optional[Dict] = None,
        limit_per_type: int = 10
    ) -> Dict[str, List[SearchResult]]:
        """
        Search across all types (vendors, events, leads)
        Returns results grouped by type
        """
        return {
            'vendors': self.search_vendors(query, filters, limit_per_type),
            'events': self.search_events(query, filters, limit_per_type),
            'leads': self.search_leads(query, filters, limit_per_type)
        }

    def get_search_suggestions(self, query: str, limit: int = 5) -> List[str]:
        """
        Get search suggestions based on partial query
        Returns common terms from database that match the query
        """
        if not query or len(query) < 2:
            return []

        conn = self._get_connection()
        c = conn.cursor()

        pattern = f"%{query}%"
        suggestions = set()

        # Get suggestions from vendors
        vendors = c.execute("""
            SELECT DISTINCT business_name, vendor_type, city
            FROM vendors
            WHERE business_name LIKE ? OR vendor_type LIKE ? OR city LIKE ?
            LIMIT ?
        """, (pattern, pattern, pattern, limit)).fetchall()

        for v in vendors:
            if v['business_name'] and query.lower() in v['business_name'].lower():
                suggestions.add(v['business_name'])
            if v['vendor_type'] and query.lower() in v['vendor_type'].lower():
                suggestions.add(v['vendor_type'])
            if v['city'] and query.lower() in v['city'].lower():
                suggestions.add(v['city'])

        # Get suggestions from events
        events = c.execute("""
            SELECT DISTINCT name, event_type, venue_name
            FROM events
            WHERE name LIKE ? OR event_type LIKE ? OR venue_name LIKE ?
            LIMIT ?
        """, (pattern, pattern, pattern, limit)).fetchall()

        for e in events:
            if e['name'] and query.lower() in e['name'].lower():
                suggestions.add(e['name'])
            if e['event_type'] and query.lower() in e['event_type'].lower():
                suggestions.add(e['event_type'])
            if e['venue_name'] and query.lower() in e['venue_name'].lower():
                suggestions.add(e['venue_name'])

        conn.close()

        return sorted(list(suggestions))[:limit]


# Global instance
search_engine = SearchEngine()
