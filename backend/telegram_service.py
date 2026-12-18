"""
Telegram Bot Service for EventFlow

Provides:
- Real-time notifications for events, tasks, vendors, guests
- Interactive commands to query event status
- Daily/weekly summaries
- Alert notifications for critical tasks
"""
import requests
import os
from typing import Optional, Dict, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Simple Telegram notification service using requests"""

    def __init__(self, bot_token: Optional[str] = None, chat_id: Optional[str] = None):
        self.bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
        self.chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID")

        if self.bot_token:
            self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        else:
            self.base_url = None
            logger.warning("Telegram bot token not configured - notifications disabled")

    def is_enabled(self) -> bool:
        """Check if Telegram notifications are enabled"""
        return bool(self.bot_token and self.chat_id)

    def send_message(self, text: str, parse_mode: str = "HTML", disable_notification: bool = False) -> Dict:
        """
        Send a text message via Telegram

        Args:
            text: Message text (supports HTML or Markdown)
            parse_mode: "HTML" or "Markdown"
            disable_notification: Send silently (no sound/vibration)

        Returns:
            Response from Telegram API
        """
        if not self.is_enabled():
            logger.warning("Telegram not configured - skipping notification")
            return {"success": False, "error": "Telegram not configured"}

        url = f"{self.base_url}/sendMessage"
        params = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_notification": disable_notification
        }

        try:
            response = requests.post(url, json=params, timeout=10)
            response.raise_for_status()
            return {"success": True, "data": response.json()}
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return {"success": False, "error": str(e)}

    def send_photo(self, photo_url: str, caption: str = "", parse_mode: str = "HTML") -> Dict:
        """Send a photo via Telegram"""
        if not self.is_enabled():
            return {"success": False, "error": "Telegram not configured"}

        url = f"{self.base_url}/sendPhoto"
        params = {
            "chat_id": self.chat_id,
            "photo": photo_url,
            "caption": caption,
            "parse_mode": parse_mode
        }

        try:
            response = requests.post(url, json=params, timeout=10)
            response.raise_for_status()
            return {"success": True, "data": response.json()}
        except Exception as e:
            logger.error(f"Failed to send Telegram photo: {e}")
            return {"success": False, "error": str(e)}


class EventNotifier:
    """High-level event notification service"""

    def __init__(self, telegram: Optional[TelegramNotifier] = None):
        self.telegram = telegram or TelegramNotifier()

    # ==================== EVENT NOTIFICATIONS ====================

    def notify_event_created(self, event) -> Dict:
        """Notify when a new event is created"""
        message = f""" <b>Novo Evento Criado!</b>

 <b>Nome:</b> {event.name}
 <b>Data:</b> {event.event_date}
 <b>Local:</b> {event.venue_name or 'Não especificado'}
 <b>Tipo:</b> {event.event_type or 'Não especificado'}

 Evento #{event.id} criado com sucesso!
"""
        return self.telegram.send_message(message)

    def notify_event_updated(self, event, changes: List[str]) -> Dict:
        """Notify when an event is updated"""
        changes_text = "\n".join([f"  • {change}" for change in changes])

        message = f""" <b>Evento Atualizado</b>

 <b>Evento:</b> {event.name}
 ID: {event.id}

<b>Alterações:</b>
{changes_text}

⏰ Atualizado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}
"""
        return self.telegram.send_message(message)

    def notify_event_status_changed(self, event, old_status: str, new_status: str) -> Dict:
        """Notify when event status changes"""
        status_emoji = {
            "planning": "",
            "ready": "",
            "in_progress": "",
            "completed": "",
            "cancelled": ""
        }

        message = f"""{status_emoji.get(new_status, '')} <b>Status do Evento Alterado</b>

 <b>Evento:</b> {event.name}
 <b>Data:</b> {event.event_date}

{status_emoji.get(old_status, '•')} {old_status.replace('_', ' ').title()} → {status_emoji.get(new_status, '•')} <b>{new_status.replace('_', ' ').title()}</b>

⏰ {datetime.now().strftime('%d/%m/%Y %H:%M')}
"""
        return self.telegram.send_message(message)

    def notify_event_validation(self, event, validation_result: Dict) -> Dict:
        """Notify about event validation status"""
        is_ready = validation_result.get("is_ready", False)
        blockers = validation_result.get("blockers", [])
        warnings = validation_result.get("warnings", [])

        icon = "" if is_ready else ""

        message = f"""{icon} <b>Validação de Evento</b>

 <b>Evento:</b> {event.name}
 <b>Data:</b> {event.event_date}

<b>Status:</b> {validation_result.get('summary', 'Validado')}

"""
        if blockers:
            message += f"\n <b>Bloqueadores ({len(blockers)}):</b>\n"
            for blocker in blockers[:5]:  # Show first 5
                message += f"  • {blocker.get('message', 'Unknown issue')}\n"

        if warnings:
            message += f"\n <b>Avisos ({len(warnings)}):</b>\n"
            for warning in warnings[:3]:  # Show first 3
                message += f"  • {warning.get('message', 'Unknown warning')}\n"

        return self.telegram.send_message(message)

    # ==================== TASK NOTIFICATIONS ====================

    def notify_task_created(self, task, event) -> Dict:
        """Notify when a new task is created"""
        priority_emoji = {
            'critical': '',
            'high': '',
            'medium': '',
            'low': ''
        }

        message = f""" <b>Nova Tarefa Criada</b>

{priority_emoji.get(task.priority, '')} <b>{task.title}</b>

 <b>Evento:</b> {event.name}
 <b>Categoria:</b> {task.category or 'Geral'}
⏰ <b>Prazo:</b> {task.due_date or 'Sem prazo'}
 <b>Prioridade:</b> {task.priority}

{task.description or ''}
"""
        return self.telegram.send_message(message)

    def notify_task_completed(self, task, event) -> Dict:
        """Notify when a task is completed"""
        message = f""" <b>Tarefa Concluída!</b>

 <b>Tarefa:</b> {task.title}
 <b>Evento:</b> {event.name}
 <b>Concluída em:</b> {task.completed_at.strftime('%d/%m/%Y %H:%M') if task.completed_at else 'Agora'}

{task.notes or ''}
"""
        return self.telegram.send_message(message)

    def notify_task_overdue(self, task, event) -> Dict:
        """Notify when a task is overdue"""
        message = f"""⏰ <b>TAREFA ATRASADA!</b>

 <b>{task.title}</b>

 <b>Evento:</b> {event.name}
 <b>Prazo original:</b> {task.due_date}
 <b>Prioridade:</b> {task.priority}

 Esta tarefa precisa de atenção urgente!
"""
        return self.telegram.send_message(message, disable_notification=False)

    # ==================== VENDOR NOTIFICATIONS ====================

    def notify_vendor_booked(self, vendor, event_vendor, event) -> Dict:
        """Notify when a vendor is booked"""
        message = f""" <b>Fornecedor Confirmado!</b>

 <b>Fornecedor:</b> {vendor.name}
 <b>Tipo:</b> {vendor.vendor_type}
 <b>Contato:</b> {vendor.phone or vendor.email}
 <b>Valor:</b> R$ {event_vendor.agreed_price:,.2f}
 <b>Evento:</b> {event.name}

 Reserva confirmada!
"""
        return self.telegram.send_message(message)

    def notify_vendor_cancelled(self, vendor, event) -> Dict:
        """Notify when a vendor booking is cancelled"""
        message = f""" <b>Fornecedor Cancelado</b>

 <b>Fornecedor:</b> {vendor.name}
 <b>Tipo:</b> {vendor.vendor_type}
 <b>Evento:</b> {event.name}

 Será necessário encontrar substituto!
"""
        return self.telegram.send_message(message)

    # ==================== GUEST NOTIFICATIONS ====================

    def notify_guest_rsvp(self, guest, event, old_status: str, new_status: str) -> Dict:
        """Notify when a guest RSVP changes"""
        status_emoji = {
            'confirmed': '',
            'declined': '',
            'pending': '⏳',
            'tentative': ''
        }

        message = f"""{status_emoji.get(new_status, '')} <b>Resposta de Convidado</b>

 <b>Convidado:</b> {guest.name}
 <b>Evento:</b> {event.name}

{status_emoji.get(old_status, '•')} {old_status.title()} → {status_emoji.get(new_status, '•')} <b>{new_status.title()}</b>
"""

        if guest.plus_one:
            message += f"\n <b>Acompanhante:</b> Sim"

        return self.telegram.send_message(message)

    def notify_guest_milestone(self, event, milestone: str, count: int, total: int) -> Dict:
        """Notify when guest RSVP reaches a milestone (e.g., 50% confirmed)"""
        percentage = (count / total * 100) if total > 0 else 0

        message = f""" <b>Marco de Confirmações!</b>

 <b>Evento:</b> {event.name}
 <b>Confirmados:</b> {count}/{total} ({percentage:.1f}%)

 {milestone}
"""
        return self.telegram.send_message(message)

    # ==================== CLIENT COLLABORATION ====================

    def notify_client_request(self, request, event, client_profile) -> Dict:
        """Notify when client creates a new request"""
        message = f""" <b>Novo Pedido do Cliente</b>

 <b>Cliente:</b> {client_profile.client_name}
 <b>Evento:</b> {event.name}
 <b>Tipo:</b> {request.request_type}

<b>Descrição:</b>
{request.description}

{(' <b>Auto-resolução:</b> ' + request.resolution_condition) if request.auto_resolvable else ''}
"""
        return self.telegram.send_message(message)

    def notify_request_resolved(self, request, event) -> Dict:
        """Notify when a client request is resolved"""
        auto_text = "automaticamente" if request.status == "auto_resolved" else "manualmente"

        message = f""" <b>Pedido Resolvido</b>

 <b>Pedido:</b> {request.description[:100]}...
 <b>Evento:</b> {event.name}

 Resolvido {auto_text}

{request.resolution_notes or ''}
"""
        return self.telegram.send_message(message)

    # ==================== SUMMARY REPORTS ====================

    def send_daily_summary(self, events_count: int, tasks_pending: int, tasks_overdue: int,
                          budget_total: float, confirmations_today: int) -> Dict:
        """Send daily summary report"""
        message = f""" <b>Resumo Diário - EventFlow</b>

 {datetime.now().strftime('%d/%m/%Y')}

 <b>Eventos ativos:</b> {events_count}
⏰ <b>Tarefas pendentes:</b> {tasks_pending}
 <b>Tarefas atrasadas:</b> {tasks_overdue}
 <b>Orçamento total:</b> R$ {budget_total:,.2f}
 <b>Confirmações hoje:</b> {confirmations_today}

{' Tudo sob controle!' if tasks_overdue == 0 else ' Há tarefas atrasadas que precisam de atenção!'}
"""
        return self.telegram.send_message(message)

    def send_event_summary(self, event, task_stats: Dict, guest_stats: Dict,
                          vendor_stats: Dict, validation: Dict) -> Dict:
        """Send comprehensive event summary"""
        is_ready = validation.get("is_ready", False)

        message = f""" <b>Resumo do Evento</b>

 <b>{event.name}</b>
 Data: {event.event_date}
 Local: {event.venue_name or 'A definir'}

<b> Tarefas:</b>
   Concluídas: {task_stats.get('completed', 0)}/{task_stats.get('total', 0)}
  ⏳ Pendentes: {task_stats.get('pending', 0)}
   Críticas: {task_stats.get('critical', 0)}

<b> Convidados:</b>
   Confirmados: {guest_stats.get('confirmed', 0)}/{guest_stats.get('total', 0)}
   Recusados: {guest_stats.get('declined', 0)}
  ⏳ Pendentes: {guest_stats.get('pending', 0)}

<b> Fornecedores:</b>
   Confirmados: {vendor_stats.get('confirmed', 0)}
  ⏳ Pendentes: {vendor_stats.get('pending', 0)}
   Total: R$ {vendor_stats.get('total_cost', 0):,.2f}

{' <b>Evento pronto para execução!</b>' if is_ready else ' <b>Evento ainda não está pronto</b>'}
"""
        return self.telegram.send_message(message)

    # ==================== SHARE LINK NOTIFICATIONS ====================

    def notify_share_link_generated(self, event, portal_url: str) -> Dict:
        """Notify when a shareable link is generated"""
        message = f""" <b>Link de Compartilhamento Gerado</b>

 <b>Evento:</b> {event.name}

<b>Link do Portal:</b>
{portal_url}

 Envie este link para o cliente ou co-organizador para que possam:
   Ver progresso do evento
   Acompanhar tarefas
   Verificar confirmações
   Conversar com IA sobre o evento

 Acesso somente leitura (seguro para compartilhar)
"""
        return self.telegram.send_message(message)


# Global instance (singleton pattern)
_event_notifier_instance = None

def get_event_notifier() -> EventNotifier:
    """Get or create the global EventNotifier instance"""
    global _event_notifier_instance
    if _event_notifier_instance is None:
        _event_notifier_instance = EventNotifier()
    return _event_notifier_instance
