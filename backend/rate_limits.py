"""
Rate limiting configuration for EventFlow API endpoints.

This module defines rate limit decorators for different types of endpoints.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

# Initialize limiter (shared with main app)
limiter = Limiter(key_func=get_remote_address)

# Rate limit configurations by endpoint type

# General API endpoints - moderate limits
GENERAL_API_LIMIT = "100/minute"

# Authentication endpoints - stricter limits to prevent brute force
AUTH_LIMIT = "10/minute"

# Data modification endpoints - moderate limits
WRITE_LIMIT = "60/minute"

# Read-only endpoints - more permissive
READ_LIMIT = "200/minute"

# AI/LLM endpoints - very strict (expensive operations)
AI_LIMIT = "20/minute"

# File upload endpoints - strict
UPLOAD_LIMIT = "30/minute"

# Client portal - moderate
CLIENT_PORTAL_LIMIT = "100/minute"

# Vendor endpoints - moderate
VENDOR_LIMIT = "100/minute"


def get_rate_limit(endpoint_type: str) -> str:
    """
    Get rate limit for a specific endpoint type.

    Args:
        endpoint_type: Type of endpoint (auth, read, write, ai, upload, client, vendor)

    Returns:
        Rate limit string (e.g., "10/minute")
    """
    limits = {
        "auth": AUTH_LIMIT,
        "read": READ_LIMIT,
        "write": WRITE_LIMIT,
        "ai": AI_LIMIT,
        "upload": UPLOAD_LIMIT,
        "client": CLIENT_PORTAL_LIMIT,
        "vendor": VENDOR_LIMIT,
        "general": GENERAL_API_LIMIT
    }
    return limits.get(endpoint_type, GENERAL_API_LIMIT)


# Decorator helpers for common use cases
def rate_limit_auth(func):
    """Apply authentication rate limit to endpoint."""
    return limiter.limit(AUTH_LIMIT)(func)


def rate_limit_read(func):
    """Apply read operation rate limit to endpoint."""
    return limiter.limit(READ_LIMIT)(func)


def rate_limit_write(func):
    """Apply write operation rate limit to endpoint."""
    return limiter.limit(WRITE_LIMIT)(func)


def rate_limit_ai(func):
    """Apply AI operation rate limit to endpoint."""
    return limiter.limit(AI_LIMIT)(func)
