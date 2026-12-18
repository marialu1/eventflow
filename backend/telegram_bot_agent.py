#!/usr/bin/env python3
"""
Interactive Telegram Bot with SmoLAgent Integration

This bot provides:
- Natural language AI conversation (same as Gradio)
- Role-based access (planner, client, guest)
- Deep link support for event-specific contexts
- Automatic tool selection based on user role
"""
import os
import sys
import logging
from typing import Optional, Dict
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# SmoLAgent imports
from smolagents import CodeAgent, LiteLLMModel
from smolagent_tools import get_all_tools_with_refresh
from smolagent_tools_client import get_client_tools

# Database imports
from backend.database import get_db
from backend.models import Event

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Configuration
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# User roles database (in production, use real database)
# Telegram user ids allowed to act as planners, comma separated in PLANNER_TELEGRAM_IDS.
USER_ROLES: Dict[int, str] = {
    int(i): "planner" for i in os.getenv("PLANNER_TELEGRAM_IDS", "").split(",") if i.strip().isdigit()
}

# Event context tracking (chat_id -> event_id)
USER_EVENT_CONTEXT: Dict[int, int] = {}


class TelegramBotAgent:
    """Telegram bot with SmoLAgent integration"""

    def __init__(self):
        self.planner_agent = None
        self.client_agent = None

    def get_planner_agent(self) -> CodeAgent:
        """Get or create planner agent with all tools (AUTO-REFRESH enabled!)"""
        if self.planner_agent is None:
            # Load tools with auto-refresh to get latest changes
            tools = get_all_tools_with_refresh()

            model = LiteLLMModel(
                model_id="groq/openai/gpt-oss-120b",
                temperature=0.3,
                api_key=GROQ_API_KEY,
                max_tokens=32000
            )
            self.planner_agent = CodeAgent(
                tools=tools,
                model=model,
                max_steps=10,
                planning_interval=3,
                additional_authorized_imports=["requests", "json"]
            )

            # Log tool count for debugging
            logger.info(f"Planner agent initialized with {len(tools)} tools (auto-refreshed)")
        return self.planner_agent

    def get_client_agent(self) -> CodeAgent:
        """Get or create client agent with limited tools"""
        if self.client_agent is None:
            model = LiteLLMModel(
                model_id="groq/openai/gpt-oss-120b",
                temperature=0.1,
                api_key=GROQ_API_KEY,
                max_tokens=32000
            )
            self.client_agent = CodeAgent(
                tools=get_client_tools(),
                model=model,
                max_steps=10,
                planning_interval=3,
                additional_authorized_imports=["requests", "json"]
            )
        return self.client_agent

    async def process_message(self, chat_id: int, message: str, role: str = "planner",
                             event_context: Optional[int] = None) -> str:
        """Process message through SmoLAgent based on role"""
        try:
            # Add event context if available
            if event_context:
                context_prefix = f"[Contexto: Este pedido é sobre o evento ID {event_context}]\n\n"
                message = context_prefix + message

            # Select agent based on role
            if role == "planner":
                agent = self.get_planner_agent()
            elif role == "client":
                agent = self.get_client_agent()
            else:
                return " Tipo de usuário não suportado."

            # Run through agent (same as Gradio!)
            result = agent.run(message)
            return str(result) if result else " Processado com sucesso!"

        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return f" Erro ao processar: {str(e)[:200]}"


# Global bot instance
bot_agent = TelegramBotAgent()


# ============================================================================
# COMMAND HANDLERS
# ============================================================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command with deep link support"""
    chat_id = update.effective_chat.id
    args = context.args

    # Check for deep link parameter
    if args and args[0].startswith("event_"):
        # Event-specific deep link
        try:
            event_id = int(args[0].replace("event_", ""))
            USER_EVENT_CONTEXT[chat_id] = event_id
            USER_ROLES[chat_id] = "client"  # Assume client role for event links

            # Get event info
            db = next(get_db())
            event = db.query(Event).filter(Event.id == event_id).first()

            if event:
                message = f""" Bem-vindo ao EventFlow!

Você está conectado ao evento:
 **{event.name}**
 Data: {event.event_date}
 Local: {event.venue_name or 'A definir'}

Você pode:
 Ver detalhes do evento
 Acompanhar tarefas
 Verificar confirmações
 Fazer perguntas sobre o evento

Experimente perguntar:
• "Como está o progresso do evento?"
• "Quantas tarefas faltam?"
• "Quantos convidados confirmaram?"
"""
            else:
                message = " Evento não encontrado."

        except Exception as e:
            logger.error(f"Error loading event context: {e}")
            message = " Link inválido."

    elif args and args[0].startswith("client_"):
        # Client profile deep link
        USER_ROLES[chat_id] = "client"
        message = """ Bem-vindo ao EventFlow - Portal do Cliente!

Você pode:
 Ver seus eventos
 Atualizar suas preferências
 Fazer pedidos ao planner
 Acompanhar o progresso

Experimente:
• "Mostrar meus eventos"
• "Quero adicionar uma sugestão"
"""

    else:
        # Default start (planner)
        role = USER_ROLES.get(chat_id, "guest")

        if role == "planner":
            message = """ Olá! Sou o EventFlow Bot!

Sou seu assistente de planejamento de eventos com IA.

**Comandos disponíveis:**
/events - Listar todos os eventos
/tasks - Ver tarefas pendentes
/summary - Resumo do dia
/help - Ver ajuda

**Ou converse naturalmente:**
• "Criar evento casamento dia 15 de dezembro"
• "Quantas tarefas críticas tenho?"
• "Mostrar orçamento total"

Estou conectado ao mesmo sistema que o Gradio - mesmas ferramentas, mesma IA! 
"""
        else:
            message = """ Olá! Bem-vindo ao EventFlow!

Para acessar um evento específico, use o link compartilhado pelo organizador.

Se você é um organizador, entre em contato para configurar seu acesso.
"""

    await update.message.reply_text(message)


async def events_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List all events"""
    chat_id = update.effective_chat.id
    role = USER_ROLES.get(chat_id, "guest")

    if role != "planner":
        await update.message.reply_text(" Comando disponível apenas para planners.")
        return

    await update.message.reply_text(" Buscando eventos...")

    response = await bot_agent.process_message(
        chat_id=chat_id,
        message="listar todos os eventos com nome, data e status",
        role=role
    )

    await update.message.reply_text(response)


async def tasks_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show pending tasks"""
    chat_id = update.effective_chat.id
    role = USER_ROLES.get(chat_id, "guest")

    if role != "planner":
        await update.message.reply_text(" Comando disponível apenas para planners.")
        return

    await update.message.reply_text(" Buscando tarefas...")

    response = await bot_agent.process_message(
        chat_id=chat_id,
        message="mostrar todas as tarefas pendentes com prioridade e prazo",
        role=role
    )

    await update.message.reply_text(response)


async def summary_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show daily summary"""
    chat_id = update.effective_chat.id
    role = USER_ROLES.get(chat_id, "guest")

    if role != "planner":
        await update.message.reply_text(" Comando disponível apenas para planners.")
        return

    await update.message.reply_text(" Gerando resumo...")

    response = await bot_agent.process_message(
        chat_id=chat_id,
        message="criar um resumo completo de todos os eventos ativos, tarefas pendentes, orçamentos",
        role=role
    )

    await update.message.reply_text(response)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help message"""
    chat_id = update.effective_chat.id
    role = USER_ROLES.get(chat_id, "guest")

    if role == "planner":
        help_text = """ **EventFlow Bot - Ajuda**

**Comandos:**
/start - Iniciar bot
/events - Listar eventos
/tasks - Ver tarefas pendentes
/summary - Resumo do dia
/help - Esta mensagem

**Conversa Natural:**
Você pode conversar normalmente comigo! Tenho acesso a todas as ferramentas do EventFlow:

**Eventos:**
• "Criar evento casamento dia 25/12"
• "Listar eventos"
• "Validar evento 4"

**Tarefas:**
• "Adicionar tarefa crítica: contratar fotógrafo"
• "Marcar tarefa 5 como concluída"
• "Quantas tarefas faltam?"

**Fornecedores:**
• "Listar todos os fornecedores"
• "Reservar fotógrafo João para evento 4"

**Convidados:**
• "Quantos convidados confirmaram?"
• "Adicionar convidado alex@example.com"

**Relatórios:**
• "Resumo completo do evento 4"
• "Orçamento total"

Sou o mesmo sistema do Gradio - mesma IA, mesmas ferramentas! 
"""
    elif role == "client":
        help_text = """ **EventFlow Bot - Portal do Cliente**

**Comandos:**
/start - Iniciar bot
/help - Esta mensagem

**O que você pode fazer:**
• Ver detalhes do seu evento
• Acompanhar tarefas
• Ver confirmações de convidados
• Fazer perguntas sobre o evento
• Enviar sugestões ao planner

**Exemplos:**
• "Como está o progresso?"
• "Quantas tarefas faltam?"
• "Quero sugerir um fotógrafo"
"""
    else:
        help_text = """ **EventFlow Bot**

Use o link compartilhado pelo organizador para acessar seu evento.
"""

    await update.message.reply_text(help_text)


# ============================================================================
# MESSAGE HANDLER
# ============================================================================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular messages through SmoLAgent"""
    chat_id = update.effective_chat.id
    message_text = update.message.text

    # Get user role
    role = USER_ROLES.get(chat_id, "guest")

    if role == "guest":
        await update.message.reply_text(
            " Acesso não autorizado. Use o link compartilhado pelo organizador."
        )
        return

    # Get event context if available
    event_context = USER_EVENT_CONTEXT.get(chat_id)

    # Show typing indicator
    await update.message.chat.send_action("typing")

    # Process through SmoLAgent
    response = await bot_agent.process_message(
        chat_id=chat_id,
        message=message_text,
        role=role,
        event_context=event_context
    )

    # Send response
    # Split long messages
    max_length = 4096
    if len(response) > max_length:
        for i in range(0, len(response), max_length):
            await update.message.reply_text(response[i:i + max_length])
    else:
        await update.message.reply_text(response)


# ============================================================================
# ERROR HANDLER
# ============================================================================

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors"""
    logger.error(f"Update {update} caused error {context.error}")

    if update and update.effective_message:
        await update.effective_message.reply_text(
            " Desculpe, ocorreu um erro. Tente novamente."
        )


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Start the bot"""
    if not TELEGRAM_BOT_TOKEN:
        print("TELEGRAM_BOT_TOKEN not configured in .env")
        return

    print("Starting EventFlow Telegram Bot...")
    print(f"Bot token configured: {TELEGRAM_BOT_TOKEN[:20]}...")
    print(f"Using model: groq/openai/gpt-oss-120b")
    print()

    # Create application
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Add command handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("events", events_command))
    app.add_handler(CommandHandler("tasks", tasks_command))
    app.add_handler(CommandHandler("summary", summary_command))
    app.add_handler(CommandHandler("help", help_command))

    # Add message handler
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Add error handler
    app.add_error_handler(error_handler)

    # Start bot
    print("Bot is running! Press Ctrl+C to stop.")
    print("Send /start to your bot to begin!")
    print()

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
