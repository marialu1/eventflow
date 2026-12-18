"""
Smart Notification Service for EventFlow
Sends instant notifications and schedules reminders via Telegram
"""
import os
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from dotenv import load_dotenv
import requests

load_dotenv()

logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


class NotificationService:
    """
    Smart notification service based on best practices from:
    - Google Calendar (multiple reminders)
    - Asana (instant + daily summary)
    - Monday.com (automation triggers)
    - Telegram bots (rich messages with inline buttons)
    """

    def __init__(self, db_session):
        self.db = db_session

    # ========== INSTANT NOTIFICATIONS ==========

    def notify_meeting_created(self, planner_id: int, meeting: Dict[str, Any]):
        """
        Send instant notification when meeting is created
        Format:  Meeting marcada: [Title] em [Date]
        """
        prefs = self._get_preferences(planner_id)
        if not prefs or not prefs['instant_notifications']:
            logger.info(f"Instant notifications disabled for planner {planner_id}")
            return

        chat_id = prefs['telegram_chat_id']
        if not chat_id:
            logger.warning(f"No telegram_chat_id for planner {planner_id}")
            return

        # Build rich message
        message = self._format_meeting_created_message(meeting)

        # Send with inline buttons
        buttons = self._build_meeting_buttons(meeting['id'])

        success = self._send_telegram_message(chat_id, message, buttons)

        if success:
            self._log_notification(
                planner_id=planner_id,
                notification_type='instant',
                trigger_type='meeting_created',
                entity_type='meeting',
                entity_id=meeting['id'],
                message=message
            )
            logger.info(f"Meeting notification sent to planner {planner_id}")
        else:
            logger.error(f"Failed to send meeting notification to planner {planner_id}")

    def notify_task_approved(self, planner_id: int, task: Dict[str, Any]):
        """
        Send instant notification when task is approved
        Format:  Task aprovada: [Title]
        """
        prefs = self._get_preferences(planner_id)
        if not prefs or not prefs['instant_notifications']:
            return

        chat_id = prefs['telegram_chat_id']
        if not chat_id:
            return

        message = f"""
 <b>Task Aprovada</b>

<b>Título:</b> {task['title']}
<b>Categoria:</b> {task.get('category', 'N/A')}
<b>Prioridade:</b> {task.get('priority', 'medium').upper()}
{f"<b>Deadline:</b> {task['due_date']}" if task.get('due_date') else ""}

Pode começar a trabalhar nesta task!
"""

        buttons = self._build_task_buttons(task['id'])
        success = self._send_telegram_message(chat_id, message, buttons)

        if success:
            self._log_notification(
                planner_id=planner_id,
                notification_type='instant',
                trigger_type='task_approved',
                entity_type='task',
                entity_id=task['id'],
                message=message
            )

    def notify_client_message(self, planner_id: int, client_name: str, message_preview: str):
        """
        Send instant notification for new client message
        Format:  Nova mensagem de [Client]
        """
        prefs = self._get_preferences(planner_id)
        if not prefs or not prefs['instant_notifications']:
            return

        chat_id = prefs['telegram_chat_id']
        if not chat_id:
            return

        message = f"""
 <b>Nova Mensagem de Cliente</b>

<b>Cliente:</b> {client_name}

{message_preview[:200]}...

Responde no AI Inbox!
"""

        buttons = [[
            {"text": " Ver Inbox", "url": "http://localhost:8000/planner/inbox"}
        ]]

        self._send_telegram_message(chat_id, message, buttons)

    # ========== REMINDER SCHEDULING ==========

    def schedule_meeting_reminders(self, planner_id: int, meeting: Dict[str, Any]):
        """
        Schedule smart reminders for a meeting based on type and date

        Client/Vendor meetings: 1 day, 1 hour, 15 min before
        Internal meetings: 1 hour, 15 min before
        Other: 1 day before
        """
        prefs = self._get_preferences(planner_id)
        if not prefs or not prefs['meeting_reminders']:
            logger.info(f"Meeting reminders disabled for planner {planner_id}")
            return

        meeting_date = meeting.get('meeting_date')
        meeting_time = meeting.get('meeting_time', '10:00')

        if not meeting_date:
            logger.warning(f"No meeting_date for meeting {meeting['id']}, can't schedule reminders")
            return

        # Parse meeting datetime
        try:
            meeting_datetime = datetime.strptime(f"{meeting_date} {meeting_time}", "%Y-%m-%d %H:%M")
        except:
            logger.error(f"Failed to parse meeting datetime: {meeting_date} {meeting_time}")
            return

        # Determine reminder times based on meeting type
        meeting_type = meeting.get('meeting_type', 'other')

        reminder_times = []
        if meeting_type in ['client', 'vendor']:
            # Important meetings: 3 reminders
            reminder_times = [
                ('1d', meeting_datetime - timedelta(days=1), ' Meeting amanhã'),
                ('1h', meeting_datetime - timedelta(hours=1), '⏰ Meeting em 1 hora'),
                ('15m', meeting_datetime - timedelta(minutes=15), ' Meeting em 15 min')
            ]
        elif meeting_type == 'internal':
            # Internal: 2 reminders
            reminder_times = [
                ('1h', meeting_datetime - timedelta(hours=1), '⏰ Meeting em 1 hora'),
                ('15m', meeting_datetime - timedelta(minutes=15), ' Meeting em 15 min')
            ]
        else:
            # Other: 1 reminder
            reminder_times = [
                ('1d', meeting_datetime - timedelta(days=1), ' Meeting amanhã')
            ]

        # Schedule each reminder
        for lead_time, scheduled_time, emoji_prefix in reminder_times:
            # Only schedule if time is in the future
            if scheduled_time > datetime.now():
                self._schedule_notification(
                    planner_id=planner_id,
                    entity_type='meeting',
                    entity_id=meeting['id'],
                    notification_type='reminder',
                    scheduled_for=scheduled_time,
                    message_template=f"{emoji_prefix}: {meeting['title']}"
                )
                logger.info(f"Scheduled {lead_time} reminder for meeting {meeting['id']} at {scheduled_time}")

    # ========== DATABASE HELPERS ==========

    def _get_preferences(self, planner_id: int) -> Optional[Dict]:
        """Get notification preferences for a planner"""
        try:
            result = self.db.execute(
                "SELECT * FROM notification_preferences WHERE planner_id = ?",
                (planner_id,)
            ).fetchone()

            if result:
                return dict(result)
            else:
                # Return default preferences
                return {
                    'planner_id': planner_id,
                    'telegram_chat_id': None,
                    'instant_notifications': True,
                    'meeting_reminders': True,
                    'task_reminders': True,
                    'daily_summary': True
                }
        except Exception as e:
            logger.error(f"Error getting preferences for planner {planner_id}: {e}")
            return None

    def _log_notification(self, planner_id: int, notification_type: str, trigger_type: str,
                          entity_type: str, entity_id: int, message: str):
        """Log notification to history"""
        try:
            self.db.execute("""
                INSERT INTO notification_history
                (planner_id, notification_type, trigger_type, entity_type, entity_id, message)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (planner_id, notification_type, trigger_type, entity_type, entity_id, message))
            self.db.commit()
        except Exception as e:
            logger.error(f"Error logging notification: {e}")

    def _schedule_notification(self, planner_id: int, entity_type: str, entity_id: int,
                               notification_type: str, scheduled_for: datetime, message_template: str):
        """Schedule a future notification"""
        try:
            self.db.execute("""
                INSERT INTO scheduled_notifications
                (planner_id, entity_type, entity_id, notification_type, scheduled_for, message_template)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (planner_id, entity_type, entity_id, notification_type, scheduled_for, message_template))
            self.db.commit()
        except Exception as e:
            logger.error(f"Error scheduling notification: {e}")

    # ========== MESSAGE FORMATTING ==========

    def _format_meeting_created_message(self, meeting: Dict[str, Any]) -> str:
        """Format meeting created notification"""
        meeting_date = meeting.get('meeting_date', 'Data não definida')
        meeting_time = meeting.get('meeting_time', '')
        meeting_type_emoji = {
            'client': '',
            'vendor': '',
            'internal': '',
            'site_visit': '',
            'other': ''
        }.get(meeting.get('meeting_type', 'other'), '')

        message = f"""
 <b>Meeting Marcada</b>

{meeting_type_emoji} <b>{meeting['title']}</b>

<b>Data:</b> {meeting_date}
{f"<b>Hora:</b> {meeting_time}" if meeting_time else ""}
<b>Tipo:</b> {meeting.get('meeting_type', 'N/A').title()}

{f" <b>Notas:</b> {meeting.get('raw_notes', 'Sem notas')[:150]}" if meeting.get('raw_notes') else ""}
"""
        return message.strip()

    def _build_meeting_buttons(self, meeting_id: int):
        """Build inline keyboard buttons for meeting notification"""
        return [
            [
                {"text": " Ver no Calendário", "url": "http://localhost:8000/planner/calendar"},
                {"text": " Ver Detalhes", "url": f"http://localhost:8000/planner/meetings/{meeting_id}"}
            ]
        ]

    def _build_task_buttons(self, task_id: int):
        """Build inline keyboard buttons for task notification"""
        return [
            [
                {"text": " Marcar Completa", "callback_data": f"task_complete_{task_id}"},
                {"text": " Ver Task", "url": f"http://localhost:8000/planner/events"}
            ]
        ]

    # ========== TELEGRAM API ==========

    def _send_telegram_message(self, chat_id: int, message: str, buttons: list = None) -> bool:
        """
        Send message to Telegram with optional inline keyboard
        Returns True if successful, False otherwise
        """
        if not TELEGRAM_BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN not set in environment")
            return False

        url = f"{TELEGRAM_API_URL}/sendMessage"

        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML"
        }

        if buttons:
            payload["reply_markup"] = {
                "inline_keyboard": buttons
            }

        try:
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Telegram API error: {e}")
            return False

    # ========== PUBLIC API ==========

    def set_telegram_chat_id(self, planner_id: int, chat_id: int):
        """
        Link planner to Telegram chat ID (called when user does /start)
        Creates notification_preferences entry if doesn't exist
        """
        try:
            # Check if preferences exist
            existing = self.db.execute(
                "SELECT planner_id FROM notification_preferences WHERE planner_id = ?",
                (planner_id,)
            ).fetchone()

            if existing:
                # Update existing
                self.db.execute("""
                    UPDATE notification_preferences
                    SET telegram_chat_id = ?
                    WHERE planner_id = ?
                """, (chat_id, planner_id))
            else:
                # Create new with defaults
                self.db.execute("""
                    INSERT INTO notification_preferences
                    (planner_id, telegram_chat_id)
                    VALUES (?, ?)
                """, (planner_id, chat_id))

            self.db.commit()
            logger.info(f"Linked planner {planner_id} to chat {chat_id}")
            return True
        except Exception as e:
            logger.error(f"Error setting telegram_chat_id: {e}")
            return False

    def get_preferences(self, planner_id: int) -> Dict:
        """Get notification preferences (public API)"""
        return self._get_preferences(planner_id)

    def update_preferences(self, planner_id: int, **kwargs):
        """Update notification preferences"""
        try:
            # Build UPDATE query dynamically
            fields = []
            values = []
            for key, value in kwargs.items():
                if key in ['instant_notifications', 'meeting_reminders', 'task_reminders',
                          'daily_summary', 'daily_summary_time', 'quiet_hours_start', 'quiet_hours_end']:
                    fields.append(f"{key} = ?")
                    values.append(value)

            if not fields:
                return False

            values.append(planner_id)
            query = f"UPDATE notification_preferences SET {', '.join(fields)} WHERE planner_id = ?"

            self.db.execute(query, values)
            self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Error updating preferences: {e}")
            return False
