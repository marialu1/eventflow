#!/usr/bin/env python3
"""
Simple Telegram Bot for Notifications
Handles /start command to link user account and receive notifications
"""
import os
import sys
import logging
from dotenv import load_dotenv

load_dotenv()

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from backend.database import get_db
from backend.services.notification_service import NotificationService
from backend import models

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot token
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

if not TELEGRAM_BOT_TOKEN:
    logger.error("TELEGRAM_BOT_TOKEN not set in .env file!")
    sys.exit(1)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - Link user account"""
    chat_id = update.effective_chat.id
    user = update.effective_user

    message = f""" Olá {user.first_name}!

 **EventFlow Notifications Bot**

Para receberes notificações sobre meetings, tasks e eventos:

1. Preciso vincular este número ao teu email de planner
2. Envia o teu email de registo

**Exemplo:**
\`alex@example.com\`

Depois vais receber:
•  Notificações quando marcas meetings
• ⏰ Reminders antes das meetings
•  Updates de tasks
•  Daily summary (9 AM)

**Bot Username:** @eventflow_planner_bot
**Teu Chat ID:** {chat_id}
"""

    await update.message.reply_text(message)
    logger.info(f"/start from {user.username} (chat_id: {chat_id})")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help message"""
    message = """ **Comandos Disponíveis**

/start - Vincular conta
/settings - Ver preferências
/help - Esta mensagem

 **Como funciona:**

Depois de vincular o teu email, vais receber:
• Notificações instantâneas
• Reminders automáticos
• Daily summaries

 As notificações vêm automaticamente!
Não precisas de enviar comandos.
"""

    await update.message.reply_text(message)


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show notification settings"""
    chat_id = update.effective_chat.id

    # Get planner from DB
    db = next(get_db())
    notif_service = NotificationService(db)

    # Try to find planner by telegram_chat_id
    result = db.execute(
        "SELECT planner_id FROM notification_preferences WHERE telegram_chat_id = ?",
        (chat_id,)
    ).fetchone()

    if not result:
        await update.message.reply_text(
            " Conta não vinculada!\n\n"
            "Usa /start e envia o teu email para vincular."
        )
        return

    planner_id = result[0]
    prefs = notif_service.get_preferences(planner_id)

    if not prefs:
        await update.message.reply_text(" Erro ao carregar preferências.")
        return

    status_emoji = lambda x: "" if x else ""

    message = f""" **Tuas Preferências de Notificações**

{status_emoji(prefs.get('instant_notifications'))} Notificações Instantâneas
{status_emoji(prefs.get('meeting_reminders'))} Meeting Reminders
{status_emoji(prefs.get('task_reminders'))} Task Reminders
{status_emoji(prefs.get('daily_summary'))} Daily Summary

 Daily Summary às: {prefs.get('daily_summary_time', '09:00')}
 Quiet Hours: {prefs.get('quiet_hours_start', '22:00')} - {prefs.get('quiet_hours_end', '08:00')}

Para mudar preferências, acede à app web em:
http://localhost:8000/planner/settings
"""

    await update.message.reply_text(message)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages - Try to link email"""
    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    # Check if looks like email
    if '@' in text and '.' in text:
        # Try to find planner with this email
        db = next(get_db())

        planner = db.query(models.Planner).filter(
            models.Planner.email == text
        ).first()

        if planner:
            # Link chat_id to planner
            notif_service = NotificationService(db)
            success = notif_service.set_telegram_chat_id(planner.id, chat_id)

            if success:
                await update.message.reply_text(
                    f" **Conta Vinculada!**\n\n"
                    f"Email: {text}\n"
                    f"Chat ID: {chat_id}\n\n"
                    f"Agora vais receber notificações aqui! \n\n"
                    f"Cria uma meeting para testar:\n"
                    f"http://localhost:8000/planner/calendar"
                )
                logger.info(f"Linked planner {planner.id} ({text}) to chat {chat_id}")
            else:
                await update.message.reply_text(" Erro ao vincular conta. Tenta novamente.")
        else:
            await update.message.reply_text(
                f" Email não encontrado: {text}\n\n"
                f"Verifica se está correto ou cria uma conta em:\n"
                f"http://localhost:8000/planner/register"
            )
    else:
        await update.message.reply_text(
            " Envia o teu email de planner para vincular a conta.\n\n"
            "Exemplo: alex@example.com"
        )


def main():
    """Start the bot"""
    logger.info("Starting EventFlow Notifications Bot...")

    # Create application
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Add handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("settings", settings_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Start bot
    logger.info("Bot started! Send /start to begin.")
    logger.info(f"Bot username: @eventflow_planner_bot")

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    try:
        # Import MessageHandler and filters
        from telegram.ext import MessageHandler, filters
        main()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Bot error: {e}")
        raise
