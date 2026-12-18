"""
Caroline Telegram Bot - AI Assistant for Event Planners

This bot allows planners to manage events via Telegram.
Features: Event creation, task management, notifications, reminders.
"""
import os
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot token from environment
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Check if python-telegram-bot is installed
try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
    TELEGRAM_AVAILABLE = True
except ImportError:
    logger.warning("python-telegram-bot not installed. Caroline bot disabled.")
    TELEGRAM_AVAILABLE = False


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - register planner."""
    user = update.effective_user
    chat_id = update.effective_chat.id

    welcome_message = f"""
 Olá {user.first_name}!

Sou a Caroline, tua assistente AI para gestão de eventos! 

**O que posso fazer:**
 Criar e editar eventos
 Gerir tasks
 Adicionar convidados
 Enviar notificações
⏰ Lembretes automáticos

**Comandos disponíveis:**
/start - Iniciar conversa
/help - Ver ajuda
/events - Listar eventos
/tasks - Ver tasks pendentes
/stats - Estatísticas gerais

**Chat Natural:**
Podes também falar comigo normalmente! Por exemplo:
- "criar evento casamento em junho"
- "adicionar task: reservar fotógrafo"
- "quantos convidados confirmados?"

Para te registar como planner, faz login em:
http://localhost:8000/planner/login

Depois volta aqui e envia /link para conectar a tua conta!
    """

    await update.message.reply_text(welcome_message)
    logger.info(f"New user started bot: {user.username} (chat_id: {chat_id})")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    help_text = """
 **Ajuda - Caroline Bot**

**Comandos Básicos:**
/start - Iniciar
/help - Esta mensagem
/events - Listar eventos
/tasks - Ver tasks
/stats - Estatísticas

**Como Usar:**
Fala comigo naturalmente em Português!

Exemplos:
- "criar casamento para dia 15 de junho"
- "adicionar task: contactar venue"
- "mostrar tarefas do evento 5"
- "adicionar Maria ao evento 3"

**Suporte:**
Qualquer dúvida, fala comigo! 
    """
    await update.message.reply_text(help_text)


async def events_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /events command - list planner's events."""
    # TODO: Query database for planner's events
    await update.message.reply_text(
        " **Teus Eventos**\n\n"
        "Para veres os teus eventos completos, vai a:\n"
        "http://localhost:8000/planner/events\n\n"
        " Em breve vais poder gerir tudo aqui pelo Telegram!"
    )


async def tasks_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /tasks command - show pending tasks."""
    # TODO: Query database for pending tasks
    await update.message.reply_text(
        " **Tasks Pendentes**\n\n"
        "Para veres todas as tasks, vai a:\n"
        "http://localhost:8000/planner/dashboard\n\n"
        " Em breve vais poder gerir tasks aqui!"
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stats command - show statistics."""
    # TODO: Query database for stats
    await update.message.reply_text(
        " **Estatísticas**\n\n"
        "Dashboard completo em:\n"
        "http://localhost:8000/planner/dashboard\n\n"
        " Estatísticas detalhadas em breve!"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular text messages - AI conversation."""
    user_message = update.message.text
    user = update.effective_user

    logger.info(f"Message from {user.username}: {user_message}")

    # Try to extract dates and create calendar events for vendors
    try:
        telegram_chat_id = str(update.effective_chat.id)
        username = user.username or user.first_name or "Unknown"
        calendar_events_created = await extract_dates_and_create_calendar_events(
            telegram_chat_id, user_message, username
        )

        if calendar_events_created:
            response = f" Adicionei {len(calendar_events_created)} evento(s) ao teu calendário!\n\n"
            for event in calendar_events_created:
                event_time = event.get('time')
                time_str = f" às {event_time}" if event_time else ""
                response += f" {event['title']}{time_str} - {event['date']}\n"
            response += "\n Podes ver no teu calendário de vendor!"
            await update.message.reply_text(response)
            return
    except Exception as e:
        logger.error(f"Error extracting calendar events: {e}")

    # Default response if no dates detected
    response = f"Recebi a tua mensagem: \"{user_message}\"\n\n"
    response += " Integração com AI agent em desenvolvimento!\n"
    response += "Por agora, usa os comandos:\n"
    response += "/events - Ver eventos\n"
    response += "/tasks - Ver tasks\n"
    response += "/help - Ajuda"

    await update.message.reply_text(response)


async def extract_dates_and_create_calendar_events(telegram_chat_id: str, message_text: str, username: str):
    """
    Extract dates from messages and create calendar events for vendors.

    Patterns detected:
    - Dates: dia 15, 15 de junho, 2025-06-15, 15/06, amanhã, próxima sexta
    - Event types: meeting, consulta, reunião, ensaio, fotografia, vídeo

    Args:
        telegram_chat_id: Telegram chat ID
        message_text: Message content
        username: User who sent the message

    Returns:
        List of created events or None
    """
    import re
    from datetime import datetime, timedelta
    from backend.database import SessionLocal
    from backend.models import Vendor, VendorCalendarEvent, TelegramGroup

    db = SessionLocal()
    created_events = []

    try:
        # Find vendor associated with this Telegram chat
        # Try to find TelegramGroup first (for group chats)
        group = db.query(TelegramGroup).filter(
            TelegramGroup.telegram_group_id == telegram_chat_id
        ).first()

        vendor_id = None
        if group and group.vendor_id:
            vendor_id = group.vendor_id
        else:
            # If not a group, try to find vendor by Telegram ID (if we add this field later)
            # For now, we'll skip if not in a group
            logger.debug(f"No vendor found for Telegram chat {telegram_chat_id}")
            return None

        if not vendor_id:
            return None

        # Normalize message to lowercase
        text_lower = message_text.lower()

        # Detect event type from message keywords
        event_type = "reminder"
        event_title = "Event"

        if any(word in text_lower for word in ['reunião', 'meeting', 'encontro']):
            event_type = "meeting"
            event_title = "Meeting"
        elif any(word in text_lower for word in ['consulta', 'consultation']):
            event_type = "consultation"
            event_title = "Consultation"
        elif any(word in text_lower for word in ['ensaio', 'fotografia', 'fotos', 'photography']):
            event_type = "task"
            event_title = "Photo Session"
        elif any(word in text_lower for word in ['vídeo', 'video', 'filmagem']):
            event_type = "task"
            event_title = "Video Session"

        # Extract dates
        dates_found = []

        # Pattern 1: "dia 15", "day 15"
        match = re.search(r'dia\s+(\d{1,2})', text_lower)
        if match:
            day = int(match.group(1))
            # Use current month/year
            today = datetime.now()
            try:
                event_date = datetime(today.year, today.month, day)
                # If date is in past, assume next month
                if event_date < today:
                    if today.month == 12:
                        event_date = datetime(today.year + 1, 1, day)
                    else:
                        event_date = datetime(today.year, today.month + 1, day)
                dates_found.append(event_date.strftime('%Y-%m-%d'))
            except ValueError:
                pass

        # Pattern 2: "15 de junho", "15 de June"
        month_names = {
            'janeiro': 1, 'fevereiro': 2, 'março': 3, 'abril': 4,
            'maio': 5, 'junho': 6, 'julho': 7, 'agosto': 8,
            'setembro': 9, 'outubro': 10, 'novembro': 11, 'dezembro': 12,
            'january': 1, 'february': 2, 'march': 3, 'april': 4,
            'may': 5, 'june': 6, 'july': 7, 'august': 8,
            'september': 9, 'october': 10, 'november': 11, 'december': 12
        }
        for month_name, month_num in month_names.items():
            pattern = rf'(\d{{1,2}})\s+de\s+{month_name}'
            match = re.search(pattern, text_lower)
            if match:
                day = int(match.group(1))
                today = datetime.now()
                try:
                    event_date = datetime(today.year, month_num, day)
                    # If date is in past, assume next year
                    if event_date < today:
                        event_date = datetime(today.year + 1, month_num, day)
                    dates_found.append(event_date.strftime('%Y-%m-%d'))
                except ValueError:
                    pass

        # Pattern 3: "2025-06-15" or "15/06/2025" or "15-06-2025"
        iso_match = re.search(r'(\d{4})-(\d{1,2})-(\d{1,2})', message_text)
        if iso_match:
            dates_found.append(f"{iso_match.group(1)}-{iso_match.group(2).zfill(2)}-{iso_match.group(3).zfill(2)}")

        slash_match = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', message_text)
        if slash_match:
            day, month, year = slash_match.groups()
            dates_found.append(f"{year}-{month.zfill(2)}-{day.zfill(2)}")

        # Pattern 4: "amanhã" (tomorrow)
        if 'amanhã' in text_lower or 'tomorrow' in text_lower:
            tomorrow = datetime.now() + timedelta(days=1)
            dates_found.append(tomorrow.strftime('%Y-%m-%d'))

        # Pattern 5: "próxima sexta", "next friday"
        weekdays_pt = {
            'segunda': 0, 'terça': 1, 'quarta': 2, 'quinta': 3,
            'sexta': 4, 'sábado': 5, 'domingo': 6
        }
        weekdays_en = {
            'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3,
            'friday': 4, 'saturday': 5, 'sunday': 6
        }

        for day_name, day_num in {**weekdays_pt, **weekdays_en}.items():
            if f'próxima {day_name}' in text_lower or f'next {day_name}' in text_lower:
                today = datetime.now()
                days_ahead = day_num - today.weekday()
                if days_ahead <= 0:  # Target day already happened this week
                    days_ahead += 7
                next_day = today + timedelta(days=days_ahead)
                dates_found.append(next_day.strftime('%Y-%m-%d'))

        # Extract time if mentioned (14h, 15:30, às 16h)
        time_found = None
        time_match = re.search(r'(\d{1,2})[h:](\d{2})?', text_lower)
        if time_match:
            hour = time_match.group(1).zfill(2)
            minute = time_match.group(2) or '00'
            time_found = f"{hour}:{minute}"

        # Create calendar events for each date found
        for date_str in dates_found:
            # Create event
            new_event = VendorCalendarEvent(
                vendor_id=vendor_id,
                date=date_str,
                time=time_found,
                title=event_title,
                description=f"Auto-added from conversation with {username}: {message_text[:100]}",
                event_type=event_type,
                is_all_day=(time_found is None),
                added_by_ai=True,
                ai_conversation_id=telegram_chat_id
            )

            db.add(new_event)
            db.commit()
            db.refresh(new_event)

            created_events.append({
                'id': new_event.id,
                'date': new_event.date,
                'time': new_event.time,
                'title': new_event.title,
                'event_type': new_event.event_type
            })

            logger.info(f"Created calendar event: {event_title} on {date_str} for vendor {vendor_id}")

        return created_events if created_events else None

    except Exception as e:
        logger.error(f"Error extracting dates and creating calendar events: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        db.close()


async def extract_and_update_from_message(telegram_group_id: str, message_text: str, username: str):
    """
    Extract key information from Telegram group messages and update database.

    Patterns detected:
    - Confirmations: confirmado, sim, ok, aceito, tudo bem, está bem
    - Time changes: 14h, às 15h, dia 15, 15 de junho
    - Price mentions: €500, 500 euros, por 800
    - Task completions: feito, completo, já está, concluído

    Args:
        telegram_group_id: Telegram chat ID
        message_text: Message content
        username: User who sent the message
    """
    import re
    from backend.database import SessionLocal
    from backend.models import TelegramGroup, EventVendor, Task, StatusChange

    db = SessionLocal()

    try:
        # Find the Telegram group in database
        group = db.query(TelegramGroup).filter(
            TelegramGroup.telegram_group_id == telegram_group_id
        ).first()

        if not group:
            logger.warning(f"Telegram group {telegram_group_id} not found in database")
            return

        event_id = group.event_id
        message_lower = message_text.lower()

        # Pattern 1: CONFIRMATIONS
        confirmation_patterns = [
            r'\b(confirmado|confirmei|confirmo)\b',
            r'\b(sim|yes|ok|okay)\b',
            r'\b(aceito|aceite)\b',
            r'\b(tudo bem|está bem|ok para mim)\b',
            r'\b(perfeito|excelente|ótimo)\b',
            r'\b(fechado|deal|combinado)\b'
        ]

        confirmation_detected = any(re.search(pattern, message_lower) for pattern in confirmation_patterns)

        if confirmation_detected:
            # Find vendor booking for this event
            # Get vendor_id from group members
            from backend.models import TelegramGroupMember
            vendor_member = db.query(TelegramGroupMember).filter(
                TelegramGroupMember.telegram_group_id == group.id,
                TelegramGroupMember.user_type == "vendor"
            ).first()

            if vendor_member and vendor_member.vendor_id:
                booking = db.query(EventVendor).filter(
                    EventVendor.event_id == event_id,
                    EventVendor.vendor_id == vendor_member.vendor_id,
                    EventVendor.status.in_(["inquiry", "quoted"])
                ).first()

                if booking:
                    old_status = booking.status
                    booking.status = "confirmed"
                    booking.booking_confirmed_date = datetime.utcnow()

                    # Log status change
                    status_change = StatusChange(
                        entity_type="vendor_booking",
                        entity_id=booking.id,
                        field_name="status",
                        old_value=old_status,
                        new_value="confirmed",
                        changed_by=username,
                        change_source="telegram",
                        related_event_id=event_id,
                        notes=f"Auto-detected from Telegram message: \"{message_text[:100]}\""
                    )
                    db.add(status_change)
                    db.commit()

                    logger.info(f"Booking {booking.id} confirmed via Telegram by {username}")

        # Pattern 2: TIME/DATE CHANGES
        time_patterns = [
            r'(\d{1,2}h\d{0,2})',  # 14h, 14h30
            r'(às \d{1,2})',  # às 14, às 15
            r'(\d{1,2}:\d{2})',  # 14:30, 15:00
            r'(dia \d{1,2})',  # dia 15
            r'(\d{1,2} de \w+)',  # 15 de junho
        ]

        time_matches = []
        for pattern in time_patterns:
            matches = re.findall(pattern, message_lower)
            time_matches.extend(matches)

        if time_matches:
            # Add time information to booking notes
            vendor_member = db.query(TelegramGroupMember).filter(
                TelegramGroupMember.telegram_group_id == group.id,
                TelegramGroupMember.user_type == "vendor"
            ).first()

            if vendor_member and vendor_member.vendor_id:
                booking = db.query(EventVendor).filter(
                    EventVendor.event_id == event_id,
                    EventVendor.vendor_id == vendor_member.vendor_id
                ).first()

                if booking:
                    time_note = f"[{datetime.utcnow().strftime('%Y-%m-%d')}] {username} mencionou: {', '.join(time_matches)}\n"
                    if booking.notes:
                        booking.notes += "\n" + time_note
                    else:
                        booking.notes = time_note

                    db.commit()
                    logger.info(f"⏰ Time change detected in booking {booking.id}: {time_matches}")

        # Pattern 3: PRICE MENTIONS
        price_patterns = [
            r'€\s*(\d+)',  # €500
            r'(\d+)\s*euros?',  # 500 euros
            r'(\d+)\s*€',  # 500€
            r'por\s+(\d+)',  # por 800
        ]

        price_matches = []
        for pattern in price_patterns:
            matches = re.findall(pattern, message_lower)
            price_matches.extend(matches)

        if price_matches:
            # Add price negotiation to booking notes
            vendor_member = db.query(TelegramGroupMember).filter(
                TelegramGroupMember.telegram_group_id == group.id,
                TelegramGroupMember.user_type == "vendor"
            ).first()

            if vendor_member and vendor_member.vendor_id:
                booking = db.query(EventVendor).filter(
                    EventVendor.event_id == event_id,
                    EventVendor.vendor_id == vendor_member.vendor_id
                ).first()

                if booking:
                    price_note = f"[{datetime.utcnow().strftime('%Y-%m-%d')}] {username} mencionou preço: €{', €'.join(price_matches)}\n"
                    if booking.notes:
                        booking.notes += "\n" + price_note
                    else:
                        booking.notes = price_note

                    db.commit()
                    logger.info(f"Price negotiation detected in booking {booking.id}: €{price_matches}")

        # Pattern 4: TASK COMPLETIONS
        completion_patterns = [
            r'\b(feito|completo|concluído|terminado)\b',
            r'\b(já está|já tratei|já fiz)\b',
            r'\b(pronto|done|finished)\b',
            r'\b(resolvido|resolved)\b'
        ]

        completion_detected = any(re.search(pattern, message_lower) for pattern in completion_patterns)

        if completion_detected:
            # Look for task-related keywords in the same message
            task_keywords = re.findall(r'\b(task|tarefa|reserva|contrato|pagamento|depósito)\b', message_lower)

            if task_keywords:
                # Find pending tasks for this event
                tasks = db.query(Task).filter(
                    Task.event_id == event_id,
                    Task.status.in_(["todo", "in_progress"])
                ).all()

                # Try to match task by keywords in title
                for task in tasks:
                    task_title_lower = task.title.lower()
                    if any(keyword in task_title_lower for keyword in task_keywords):
                        old_status = task.status
                        task.status = "completed"
                        task.completed_at = datetime.utcnow()

                        # Log status change
                        status_change = StatusChange(
                            entity_type="task",
                            entity_id=task.id,
                            field_name="status",
                            old_value=old_status,
                            new_value="completed",
                            changed_by=username,
                            change_source="telegram",
                            related_event_id=event_id,
                            notes=f"Auto-completed from Telegram: \"{message_text[:100]}\""
                        )
                        db.add(status_change)
                        db.commit()

                        logger.info(f"Task {task.id} marked completed via Telegram by {username}")
                        break

        # Update last bot update timestamp
        group.last_bot_update_at = datetime.utcnow()
        db.commit()

    except Exception as e:
        logger.error(f"Error extracting data from message: {e}")
        db.rollback()
    finally:
        db.close()


async def handle_group_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle messages in Telegram groups (Planner-Vendor collaboration).

    Analyzes conversation and silently updates database:
    - Booking confirmations
    - Time/date changes
    - Price negotiations
    - Task completions

    Only responds if explicitly mentioned (@Caroline).
    """
    message_text = update.message.text
    chat_id = str(update.effective_chat.id)
    user = update.effective_user

    logger.info(f"Group message from {user.username} in {chat_id}: {message_text}")

    # Update message count for this group
    try:
        from utils.telegram_groups import update_group_message_count
        import asyncio
        await update_group_message_count(chat_id, increment=1)
    except Exception as e:
        logger.error(f"Error updating group message count: {e}")

    # Check if bot is mentioned
    bot_mentioned = "@Caroline" in message_text or f"@{context.bot.username}" in message_text

    # AI Extraction: Analyze message for key patterns
    await extract_and_update_from_message(chat_id, message_text, user.username or user.first_name)

    # For now, just log and respond if mentioned
    if bot_mentioned:
        response = " Olá! Estou aqui a acompanhar a vossa conversa.\n\n"
        response += " Vou atualizar automaticamente o sistema com as vossas decisões!\n"
        response += " Podem continuar a conversar normalmente."
        await update.message.reply_text(response)


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors."""
    logger.error(f"Update {update} caused error {context.error}")


def start_caroline_bot():
    """Start the Caroline Telegram bot (thread-safe)."""
    if not TELEGRAM_AVAILABLE:
        logger.warning("Caroline bot cannot start - python-telegram-bot not installed")
        logger.info("Install with: pip install python-telegram-bot")
        return

    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set! Bot cannot start.")
        return

    try:
        import asyncio

        # Create new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # Create application
        application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

        # Add command handlers
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(CommandHandler("help", help_command))
        application.add_handler(CommandHandler("events", events_command))
        application.add_handler(CommandHandler("tasks", tasks_command))
        application.add_handler(CommandHandler("stats", stats_command))

        # Add message handlers
        # Group messages (Planner-Vendor collaboration)
        application.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS,
            handle_group_message
        ))

        # Private messages (DM with planner)
        application.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
            handle_message
        ))

        # Add error handler
        application.add_error_handler(error_handler)

        # Start polling in this thread's event loop
        logger.info("Caroline Telegram Bot starting...")
        logger.info(f"Bot token: {TELEGRAM_BOT_TOKEN[:20]}...")

        # Run polling in the new event loop
        loop.run_until_complete(application.initialize())
        loop.run_until_complete(application.start())
        loop.run_until_complete(application.updater.start_polling(allowed_updates=Update.ALL_TYPES))
        loop.run_forever()

    except Exception as e:
        logger.error(f"Error starting Caroline bot: {e}")


if __name__ == "__main__":
    start_caroline_bot()
