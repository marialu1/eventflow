"""
AI services for EventFlow Vendor Marketplace.

Features:
- Intelligent FAQ matching with semantic search
- Auto-reply bot for client inquiries
- AI-powered proposal generation
- Dynamic pricing recommendations
"""

import os
import json
import time
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re

# LiteLLM for LLM calls
try:
    from litellm import completion
    LITELLM_AVAILABLE = True
except ImportError:
    LITELLM_AVAILABLE = False
    print("litellm not available - AI features will use fallback logic")


class FAQMatcher:
    """Intelligent FAQ matching using hybrid search (keyword + semantic)."""

    def __init__(self, vendor_id: int, db):
        """Initialize FAQ matcher for a specific vendor."""
        self.vendor_id = vendor_id
        self.db = db
        from models import VendorFAQ
        self.VendorFAQ = VendorFAQ

        # Load vendor FAQs
        self.faqs = db.query(VendorFAQ).filter(
            VendorFAQ.vendor_id == vendor_id,
            VendorFAQ.is_active == True,
            VendorFAQ.enabled_for_auto_reply == True
        ).all()

    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate similarity between two strings (0-100)."""
        text1_lower = text1.lower().strip()
        text2_lower = text2.lower().strip()

        # SequenceMatcher gives ratio 0-1
        ratio = SequenceMatcher(None, text1_lower, text2_lower).ratio()
        return ratio * 100

    def _extract_keywords(self, text: str) -> List[str]:
        """Extract important keywords from text."""
        # Remove common words
        stopwords = {'the', 'a', 'an', 'in', 'on', 'at', 'for', 'to', 'of', 'is', 'are', 'was', 'were', 'be', 'been'}
        words = re.findall(r'\b\w+\b', text.lower())
        return [w for w in words if w not in stopwords and len(w) > 3]

    def _keyword_match_score(self, query: str, faq_question: str, faq_keywords: Optional[str]) -> float:
        """Calculate keyword match score (0-100)."""
        query_keywords = set(self._extract_keywords(query))
        question_keywords = set(self._extract_keywords(faq_question))

        # Add FAQ's predefined keywords
        if faq_keywords:
            faq_keyword_list = [k.strip().lower() for k in faq_keywords.split(',')]
            question_keywords.update(faq_keyword_list)

        if not query_keywords or not question_keywords:
            return 0.0

        # Jaccard similarity
        intersection = query_keywords.intersection(question_keywords)
        union = query_keywords.union(question_keywords)

        if not union:
            return 0.0

        return (len(intersection) / len(union)) * 100

    def find_best_match(self, client_message: str, min_confidence: int = 75) -> Optional[Tuple[object, int]]:
        """
        Find the best matching FAQ for a client inquiry.

        Args:
            client_message: The client's question/message
            min_confidence: Minimum confidence score (0-100) to return a match

        Returns:
            Tuple of (FAQ object, confidence_score) or None if no good match
        """
        if not self.faqs:
            return None

        best_match = None
        best_score = 0

        for faq in self.faqs:
            # Skip if FAQ has higher confidence threshold
            if faq.confidence_threshold > min_confidence:
                continue

            # Calculate similarity score
            text_similarity = self._calculate_similarity(client_message, faq.question)

            # Calculate keyword match score
            keyword_score = self._keyword_match_score(client_message, faq.question, faq.keywords)

            # Weighted combination (70% text similarity, 30% keyword match)
            combined_score = (text_similarity * 0.7) + (keyword_score * 0.3)

            if combined_score > best_score:
                best_score = combined_score
                best_match = faq

        # Return best match if it meets minimum confidence
        if best_match and best_score >= min_confidence:
            return (best_match, int(best_score))

        return None


class AutoReplyBot:
    """Intelligent auto-reply bot for client inquiries."""

    def __init__(self, vendor, db):
        """Initialize auto-reply bot for a vendor."""
        self.vendor = vendor
        self.db = db
        self.faq_matcher = FAQMatcher(vendor.id, db)

    def generate_reply(self, client_inquiry) -> Optional[Dict]:
        """
        Generate an automatic reply for a client inquiry.

        Returns:
            Dict with keys: success, reply_text, confidence, matched_faq_id
            Or None if no suitable reply could be generated
        """
        # Try FAQ matching first
        match_result = self.faq_matcher.find_best_match(client_inquiry.message)

        if match_result:
            faq, confidence = match_result

            # Update FAQ usage stats
            faq.times_used += 1
            faq.last_used_at = datetime.utcnow()
            self.db.commit()

            # Personalize the reply
            reply_text = self._personalize_reply(faq.answer, client_inquiry)

            return {
                "success": True,
                "reply_text": reply_text,
                "confidence": confidence,
                "matched_faq_id": faq.id,
                "method": "faq_match"
            }

        # Fallback: Use AI to generate reply (if available)
        if LITELLM_AVAILABLE:
            ai_reply = self._generate_ai_reply(client_inquiry)
            if ai_reply:
                return ai_reply

        # No suitable reply found
        return None

    def _personalize_reply(self, template_reply: str, inquiry) -> str:
        """Personalize an FAQ reply with client details."""
        reply = template_reply

        # Add greeting
        greeting = f"Hi {inquiry.client_name.split()[0]},\n\n"

        # Add closing with vendor name
        closing = f"\n\nBest regards,\n{self.vendor.business_name}"

        # Combine
        full_reply = greeting + reply + closing

        return full_reply

    def _generate_ai_reply(self, inquiry) -> Optional[Dict]:
        """Generate AI-powered reply using LLM."""
        if not LITELLM_AVAILABLE:
            return None

        try:
            # Build prompt
            prompt = f"""You are an assistant for {self.vendor.business_name}, a {self.vendor.vendor_type} vendor.

Client inquiry from {inquiry.client_name}:
"{inquiry.message}"

Event details:
- Type: {inquiry.event_type or 'Not specified'}
- Date: {inquiry.event_date or 'Not specified'}
- Budget: {f'€{inquiry.estimated_budget/100:.0f}' if inquiry.estimated_budget else 'Not specified'}
- Guest count: {inquiry.guest_count or 'Not specified'}

Vendor info:
- Type: {self.vendor.vendor_type}
- Base rate: €{self.vendor.base_rate/100:.2f if self.vendor.base_rate else 'Contact for pricing'}
- Bio: {self.vendor.bio or 'Professional event services'}

Generate a friendly, professional reply. Be helpful and encouraging. If they asked about pricing, mention the base rate. Keep it under 150 words."""

            response = completion(
                model=os.getenv("GROQ_MODEL", "groq/llama-3.1-70b-versatile"),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=300
            )

            ai_reply_text = response.choices[0].message.content.strip()

            return {
                "success": True,
                "reply_text": ai_reply_text,
                "confidence": 80,  # AI-generated replies get 80% confidence
                "matched_faq_id": None,
                "method": "ai_generated"
            }

        except Exception as e:
            print(f"AI reply generation failed: {e}")
            return None


class ProposalGenerator:
    """AI-powered proposal generator for vendor bookings."""

    def __init__(self, vendor, db):
        """Initialize proposal generator."""
        self.vendor = vendor
        self.db = db

    def generate_proposal(self, inquiry, custom_instructions: Optional[str] = None) -> Optional[Dict]:
        """
        Generate a professional proposal for a client inquiry.

        Returns:
            Dict with keys: title, proposal_text, quoted_price, breakdown, summary
        """
        if not LITELLM_AVAILABLE:
            return self._generate_template_proposal(inquiry)

        try:
            start_time = time.time()

            # Build prompt
            prompt = f"""Generate a professional event service proposal for:

VENDOR: {self.vendor.business_name}
Type: {self.vendor.vendor_type}
Bio: {self.vendor.bio or 'Professional event services'}
Base Rate: €{self.vendor.base_rate/100:.2f if self.vendor.base_rate else 'TBD'}

CLIENT: {inquiry.client_name}
Event Type: {inquiry.event_type or 'Special Event'}
Date: {inquiry.event_date or 'TBD'}
Guest Count: {inquiry.guest_count or 'TBD'}
Budget: {f'€{inquiry.estimated_budget/100:.0f}' if inquiry.estimated_budget else 'TBD'}

Message: "{inquiry.message}"

{f'Custom Instructions: {custom_instructions}' if custom_instructions else ''}

Create a compelling proposal with:
1. Title (catchy, under 60 chars)
2. Executive Summary (2-3 sentences)
3. Services Included (bullet points)
4. Pricing breakdown
5. Why choose us (2-3 points)
6. Next steps

Use markdown formatting. Be professional but warm. Price should be competitive but profitable."""

            response = completion(
                model=os.getenv("GROQ_MODEL", "groq/llama-3.1-70b-versatile"),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=1500
            )

            generation_time_ms = int((time.time() - start_time) * 1000)
            proposal_text = response.choices[0].message.content.strip()

            # Extract title (first line)
            lines = proposal_text.split('\n')
            title = lines[0].replace('#', '').strip() if lines else "Proposal"

            # Extract summary (text before first section)
            summary_end = proposal_text.find('\n##')
            summary = proposal_text[:summary_end].strip() if summary_end > 0 else proposal_text[:200]

            # Calculate quoted price
            quoted_price = self._calculate_price(inquiry)

            # Generate pricing breakdown
            breakdown = self._generate_breakdown(inquiry, quoted_price)

            return {
                "title": title,
                "proposal_text": proposal_text,
                "summary": summary,
                "quoted_price": quoted_price,
                "breakdown": json.dumps(breakdown),
                "generation_time_ms": generation_time_ms,
                "ai_model": response.model,
                "prompt_tokens": response.usage.prompt_tokens if hasattr(response, 'usage') else None,
                "completion_tokens": response.usage.completion_tokens if hasattr(response, 'usage') else None
            }

        except Exception as e:
            print(f"Proposal generation failed: {e}")
            return self._generate_template_proposal(inquiry)

    def _calculate_price(self, inquiry) -> int:
        """Calculate quoted price based on inquiry details."""
        base_price = self.vendor.base_rate or 50000  # Default €500

        # Adjust based on guest count
        if inquiry.guest_count:
            if inquiry.guest_count > 200:
                base_price = int(base_price * 1.5)
            elif inquiry.guest_count > 100:
                base_price = int(base_price * 1.3)
            elif inquiry.guest_count > 50:
                base_price = int(base_price * 1.1)

        # Round to nearest 50
        base_price = (base_price // 5000) * 5000

        return base_price

    def _generate_breakdown(self, inquiry, total_price: int) -> List[Dict]:
        """Generate pricing breakdown."""
        # Simple 3-tier breakdown
        return [
            {"item": "Service Fee", "price": int(total_price * 0.6)},
            {"item": "Materials & Setup", "price": int(total_price * 0.25)},
            {"item": "Additional Services", "price": int(total_price * 0.15)}
        ]

    def _generate_template_proposal(self, inquiry) -> Dict:
        """Generate a template proposal (fallback when AI unavailable)."""
        quoted_price = self._calculate_price(inquiry)
        breakdown = self._generate_breakdown(inquiry, quoted_price)

        proposal_text = f"""# Proposal for {inquiry.event_type or 'Your Event'}

## Executive Summary
Thank you for considering {self.vendor.business_name} for your {inquiry.event_type or 'special event'}. We're excited to bring our expertise to make your event unforgettable.

## Services Included
- Professional {self.vendor.vendor_type} services
- Pre-event consultation
- On-site coordination
- Post-event support

## Investment
Total: €{quoted_price/100:.2f}

## Why Choose Us
- {self.vendor.years_experience or '5+'} years of experience
- Proven track record of successful events
- Personalized service tailored to your needs

## Next Steps
1. Review this proposal
2. Schedule a call to discuss details
3. Sign agreement and secure your date

Looking forward to working with you!

{self.vendor.business_name}"""

        return {
            "title": f"Proposal for {inquiry.client_name}",
            "proposal_text": proposal_text,
            "summary": f"Professional {self.vendor.vendor_type} services for {inquiry.event_type or 'your event'}",
            "quoted_price": quoted_price,
            "breakdown": json.dumps(breakdown),
            "generation_time_ms": 0,
            "ai_model": "template",
            "prompt_tokens": None,
            "completion_tokens": None
        }


class PricingOptimizer:
    """AI-powered dynamic pricing recommendations."""

    def __init__(self, vendor, db):
        """Initialize pricing optimizer."""
        self.vendor = vendor
        self.db = db

    def get_recommendation(self, event_type: str, event_date: Optional[str] = None,
                          guest_count: Optional[int] = None, city: Optional[str] = None) -> Dict:
        """
        Get AI-powered pricing recommendation for an event.

        Returns:
            Dict with recommended_price, adjustment_pct, confidence, reasoning, factors
        """
        # Calculate base factors
        factors = self._calculate_factors(event_type, event_date, guest_count, city)

        # Get base rate
        base_rate = self.vendor.base_rate or 50000  # Default €500

        # Calculate adjustment multiplier
        multiplier = 1.0
        reasoning_parts = []

        # Seasonality factor
        if factors.get("season"):
            season = factors["season"]
            if season == "summer":
                multiplier *= 1.2
                reasoning_parts.append("Summer peak season (+20%)")
            elif season == "spring":
                multiplier *= 1.1
                reasoning_parts.append("Spring wedding season (+10%)")
            elif season == "winter":
                multiplier *= 0.9
                reasoning_parts.append("Winter off-season (-10%)")

        # Guest count factor
        if guest_count:
            if guest_count > 200:
                multiplier *= 1.3
                reasoning_parts.append(f"Large event ({guest_count} guests, +30%)")
            elif guest_count > 100:
                multiplier *= 1.15
                reasoning_parts.append(f"Medium event ({guest_count} guests, +15%)")

        # Weekend factor
        if factors.get("is_weekend"):
            multiplier *= 1.15
            reasoning_parts.append("Weekend date (+15%)")

        # Location factor
        if city and city.lower() in ["lisboa", "lisbon", "porto"]:
            multiplier *= 1.1
            reasoning_parts.append("Major city premium (+10%)")

        # Calculate final price
        recommended_price = int(base_rate * multiplier)
        adjustment_pct = int((multiplier - 1.0) * 100)

        # Round to nearest 50
        recommended_price = (recommended_price // 5000) * 5000

        # Confidence based on data availability
        confidence = 70
        if event_date:
            confidence += 10
        if guest_count:
            confidence += 10
        if city:
            confidence += 10

        reasoning = "Based on: " + ", ".join(reasoning_parts) if reasoning_parts else "Standard rate recommended"

        return {
            "recommended_price": recommended_price,
            "price_adjustment_pct": adjustment_pct,
            "confidence_score": min(confidence, 100),
            "reasoning": reasoning,
            "factors": json.dumps(factors),
            "market_avg_price": int(base_rate * 1.1),  # Placeholder
            "demand_level": self._assess_demand(event_date, event_type)
        }

    def _calculate_factors(self, event_type: str, event_date: Optional[str],
                          guest_count: Optional[int], city: Optional[str]) -> Dict:
        """Calculate pricing factors."""
        factors = {}

        if event_date:
            try:
                date_obj = datetime.strptime(event_date, "%Y-%m-%d")

                # Season
                month = date_obj.month
                if month in [6, 7, 8]:
                    factors["season"] = "summer"
                elif month in [3, 4, 5]:
                    factors["season"] = "spring"
                elif month in [9, 10, 11]:
                    factors["season"] = "fall"
                else:
                    factors["season"] = "winter"

                # Day of week
                factors["day_of_week"] = date_obj.strftime("%A").lower()
                factors["is_weekend"] = date_obj.weekday() >= 5

                # Days until event
                days_until = (date_obj - datetime.now()).days
                if days_until < 30:
                    factors["urgency"] = "high"
                elif days_until < 90:
                    factors["urgency"] = "medium"
                else:
                    factors["urgency"] = "low"
            except:
                pass

        return factors

    def _assess_demand(self, event_date: Optional[str], event_type: str) -> str:
        """Assess demand level for the given date/type."""
        # Simple heuristic - can be enhanced with real market data
        if event_type and event_type.lower() in ["wedding", "corporate"]:
            return "high"
        return "medium"
