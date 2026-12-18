"""
Zoom Meeting Integration Service

Automatically creates Zoom meetings when planner schedules a video call.
"""

import requests
import jwt
import time
from datetime import datetime, timedelta
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)


class ZoomService:
    """Service to create and manage Zoom meetings."""

    def __init__(self, account_id: str = None, client_id: str = None, client_secret: str = None):
        """
        Initialize Zoom service with Server-to-Server OAuth credentials.

        Args:
            account_id: Zoom Account ID
            client_id: Zoom Client ID
            client_secret: Zoom Client Secret
        """
        self.account_id = account_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.base_url = "https://api.zoom.us/v2"
        self._access_token = None
        self._token_expires_at = None

    def _get_access_token(self) -> str:
        """
        Get OAuth access token using Server-to-Server OAuth.
        Caches token until expiration.
        """
        # Return cached token if still valid
        if self._access_token and self._token_expires_at:
            if datetime.now() < self._token_expires_at:
                return self._access_token

        # Request new token
        token_url = "https://zoom.us/oauth/token"

        try:
            response = requests.post(
                token_url,
                params={
                    "grant_type": "account_credentials",
                    "account_id": self.account_id
                },
                auth=(self.client_id, self.client_secret),
                timeout=10
            )

            response.raise_for_status()
            data = response.json()

            self._access_token = data["access_token"]
            # Token expires in 1 hour, refresh 5 minutes before
            self._token_expires_at = datetime.now() + timedelta(seconds=data["expires_in"] - 300)

            logger.info("Successfully obtained Zoom access token")
            return self._access_token

        except Exception as e:
            logger.error(f"Failed to get Zoom access token: {e}")
            raise

    def create_meeting(
        self,
        topic: str,
        start_time: Optional[datetime] = None,
        duration: int = 60,
        timezone: str = "Europe/Lisbon",
        agenda: Optional[str] = None,
        password: Optional[str] = None
    ) -> Dict:
        """
        Create a Zoom meeting.

        Args:
            topic: Meeting title/topic
            start_time: When the meeting starts (None for instant meeting)
            duration: Meeting duration in minutes (default: 60)
            timezone: Timezone for the meeting (default: Europe/Lisbon)
            agenda: Meeting agenda/description
            password: Meeting password (optional, Zoom will generate if not provided)

        Returns:
            Dict with meeting details:
            {
                "id": 123456789,
                "join_url": "https://zoom.us/j/123456789?pwd=...",
                "start_url": "https://zoom.us/s/123456789?...",
                "password": "abc123",
                "meeting_id": "123 456 789"
            }
        """
        if not all([self.account_id, self.client_id, self.client_secret]):
            logger.warning("Zoom credentials not configured - cannot create meeting")
            return None

        token = self._get_access_token()

        # Prepare meeting payload
        payload = {
            "topic": topic,
            "type": 2 if start_time else 1,  # 1=Instant, 2=Scheduled
            "duration": duration,
            "timezone": timezone,
            "settings": {
                "host_video": True,
                "participant_video": True,
                "join_before_host": False,
                "mute_upon_entry": True,
                "watermark": False,
                "use_pmi": False,
                "approval_type": 2,  # No registration required
                "audio": "both",  # Telephone and VoIP
                "auto_recording": "none",
                "waiting_room": True,
                "meeting_authentication": False
            }
        }

        # Add start time if scheduled
        if start_time:
            # Format: 2025-11-01T14:00:00
            payload["start_time"] = start_time.strftime("%Y-%m-%dT%H:%M:%S")

        # Add agenda if provided
        if agenda:
            payload["agenda"] = agenda

        # Add password if provided
        if password:
            payload["password"] = password

        try:
            # Create meeting (uses "me" as user_id for account owner)
            response = requests.post(
                f"{self.base_url}/users/me/meetings",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                json=payload,
                timeout=15
            )

            response.raise_for_status()
            data = response.json()

            logger.info(f"Successfully created Zoom meeting: {data['id']}")

            return {
                "id": data["id"],
                "join_url": data["join_url"],
                "start_url": data.get("start_url"),
                "password": data.get("password", ""),
                "meeting_id": str(data["id"])
            }

        except requests.exceptions.HTTPError as e:
            logger.error(f"Zoom API error: {e.response.status_code} - {e.response.text}")
            raise Exception(f"Failed to create Zoom meeting: {e.response.text}")
        except Exception as e:
            logger.error(f"Failed to create Zoom meeting: {e}")
            raise

    def delete_meeting(self, meeting_id: str) -> bool:
        """
        Delete a Zoom meeting.

        Args:
            meeting_id: Zoom meeting ID

        Returns:
            True if successful, False otherwise
        """
        if not all([self.account_id, self.client_id, self.client_secret]):
            return False

        try:
            token = self._get_access_token()

            response = requests.delete(
                f"{self.base_url}/meetings/{meeting_id}",
                headers={"Authorization": f"Bearer {token}"},
                timeout=10
            )

            response.raise_for_status()
            logger.info(f"Successfully deleted Zoom meeting: {meeting_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete Zoom meeting {meeting_id}: {e}")
            return False


def create_zoom_meeting_for_planner(
    planner,
    meeting_title: str,
    meeting_date: Optional[datetime] = None,
    duration: int = 60,
    agenda: Optional[str] = None
) -> Optional[Dict]:
    """
    Helper function to create Zoom meeting using planner's credentials.

    Args:
        planner: Planner model instance with Zoom credentials
        meeting_title: Title of the meeting
        meeting_date: When meeting starts (None for instant)
        duration: Duration in minutes
        agenda: Meeting agenda

    Returns:
        Dict with meeting details or None if Zoom not configured
    """
    # Check if planner has Zoom credentials configured
    zoom_account_id = getattr(planner, 'zoom_account_id', None)
    zoom_client_id = getattr(planner, 'zoom_client_id', None)
    zoom_client_secret = getattr(planner, 'zoom_client_secret', None)

    if not all([zoom_account_id, zoom_client_id, zoom_client_secret]):
        logger.info(f"Planner {planner.id} doesn't have Zoom configured")
        return None

    try:
        zoom = ZoomService(
            account_id=zoom_account_id,
            client_id=zoom_client_id,
            client_secret=zoom_client_secret
        )

        meeting = zoom.create_meeting(
            topic=meeting_title,
            start_time=meeting_date,
            duration=duration,
            agenda=agenda
        )

        return meeting

    except Exception as e:
        logger.error(f"Failed to create Zoom meeting for planner {planner.id}: {e}")
        return None
