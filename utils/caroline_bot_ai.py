"""
Caroline Telegram Bot - AI-Powered Event Planning Assistant
Integrated with smolagents for intelligent task management and news processing
"""
import os
import logging
import sys
from datetime import datetime
from typing import Optional
import asyncio

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Bot token from environment
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Check if python-telegram-bot is installed
try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
    TELEGRAM_AVAILABLE = True
except ImportError:
    logger.error("python-telegram-bot not installed. Install with: pip install python-telegram-bot")
    TELEGRAM_AVAILABLE = False
    sys.exit(1)

# Import AI Agent
try:
    from smolagents import CodeAgent, LiteLLMModel
    from smolagent_tools import get_all_tools
    AGENT_AVAILABLE = True
    logger.info("Smolagent AI loaded successfully!")
except Exception as e:
    logger.error(f"Could not load AI agent: {e}")
    AGENT_AVAILABLE = False

# ============================================================================
# CAROLINE AI AGENT SETUP
# ============================================================================

def create_caroline_agent():
    """Create Caroline AI agent with all EventFlow tools."""
    if not AGENT_AVAILABLE:
        logger.error("Agent not available - smolagents not loaded")
        return None

    if not GROQ_API_KEY:
        logger.error("GROQ_API_KEY not set in .env file!")
        return None

    try:
        # Use fast, powerful Groq model
        model = LiteLLMModel(
            model_id="groq/llama-3.3-70b-versatile",
            temperature=0.2,
            api_key=GROQ_API_KEY,
            max_tokens=12000
        )

        # Get all 46 EventFlow tools
        tools = get_all_tools()

        # Create agent
        agent = CodeAgent(
            tools=tools,
            model=model,
            max_steps=15,
            planning_interval=4,
            additional_authorized_imports=["requests", "json", "datetime", "feedparser"]
        )

        logger.info(f"Caroline AI Agent created with {len(tools)} tools!")
        return agent

    except Exception as e:
        logger.error(f"Error creating Caroline agent: {e}")
        return None

# Initialize global agent
CAROLINE_AGENT = create_caroline_agent()

# ============================================================================
# TELEGRAM BOT HANDLERS
# ============================================================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command - register planner."""
    user = update.effective_user
    chat_id = update.effective_chat.id

    welcome_message = f"""
 Olá {user.first_name}!

Sou a **Caroline AI**, tua assistente inteligente para gestão de eventos! 

** O que posso fazer:**
 **AI-Powered**: Uso inteligência artificial para te ajudar
 Criar e editar eventos automaticamente
 Gerir tasks de forma inteligente
 Adicionar e organizar convidados
 Procurar e contratar vendors
 **NOVO**: Ler notícias e criar tasks automaticamente!
 Enviar notificações proativas
⏰ Lembretes e análises automáticas

**Comandos disponíveis:**
/start - Iniciar conversa
/help - Ver ajuda
/events - Listar eventos
/tasks - Ver tasks pendentes
/news <url> - Analisar notícia e criar tasks
/stats - Estatísticas gerais

** Chat Natural com AI:**
Podes falar comigo normalmente em Português! Por exemplo:
- "criar evento casamento em junho com 150 pessoas"
- "adicionar task: reservar fotógrafo para evento 5"
- "quantos convidados confirmados no evento 3?"
- "analisa esta notícia: <URL>"
- "cria tasks baseadas neste artigo sobre eventos"

**Powered by:** Groq + Smolagents 
**Status**: {len(CAROLINE_AGENT.tools) if CAROLINE_AGENT else 0} tools disponíveis
    """

    await update.message.reply_text(welcome_message)
    logger.info(f"New user started bot: {user.username} (chat_id: {chat_id})")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    help_text = """
 **Ajuda - Caroline AI Bot**

**Comandos Básicos:**
/start - Iniciar
/help - Esta mensagem
/events - Listar eventos
/tasks - Ver tasks
/news <url> - Analisar notícia
/stats - Estatísticas

** Como Usar a AI:**

**1. Gestão de Eventos:**
- "criar evento casamento Maria em 15 de junho"
- "atualizar evento 5 com venue Quinta do Sol"
- "mostrar progresso do evento 3"

**2. Tasks Inteligentes:**
- "criar task fotógrafo para evento 5"
- "que tasks estão bloqueadas no evento 3?"
- "sugerir tasks que faltam no evento 5"

**3. Análise de Notícias:** 
- "ler esta notícia: https://example.com/article"
- "criar tasks baseadas nesta notícia sobre decoração"
- "interpretar esta notícia e propor ações"

**4. Vendors:**
- "procurar fotógrafos em Lisboa"
- "contratar vendor 12 para evento 5"

**5. Convidados:**
- "adicionar 10 convidados ao evento 3"
- "quantos RSVPs confirmados?"

**Suporte:**
Qualquer dúvida, fala comigo! Tenho AI! 
    """
    await update.message.reply_text(help_text)


async def events_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /events command using AI agent."""
    if not CAROLINE_AGENT:
        await update.message.reply_text(" AI Agent não disponível. Contacta o admin.")
        return

    try:
        # Use AI agent to list events
        response = CAROLINE_AGENT.run("Lista todos os eventos no sistema com os detalhes principais.")
        await update.message.reply_text(f" **Eventos:**\n\n{response}")
    except Exception as e:
        logger.error(f"Error in events_command: {e}")
        await update.message.reply_text(f" Erro: {str(e)}")


async def tasks_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /tasks command using AI agent."""
    if not CAROLINE_AGENT:
        await update.message.reply_text(" AI Agent não disponível.")
        return

    try:
        response = CAROLINE_AGENT.run("Lista todas as tasks pendentes, organizadas por evento e prioridade.")
        await update.message.reply_text(f" **Tasks:**\n\n{response}")
    except Exception as e:
        logger.error(f"Error in tasks_command: {e}")
        await update.message.reply_text(f" Erro: {str(e)}")


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stats command using AI agent."""
    if not CAROLINE_AGENT:
        await update.message.reply_text(" AI Agent não disponível.")
        return

    try:
        response = CAROLINE_AGENT.run(
            "Dá-me estatísticas gerais de todos os eventos: "
            "quantos eventos, quantas tasks (total, completas, pendentes), "
            "quantos convidados, taxa de RSVPs, etc."
        )
        await update.message.reply_text(f" **Estatísticas:**\n\n{response}")
    except Exception as e:
        logger.error(f"Error in stats_command: {e}")
        await update.message.reply_text(f" Erro: {str(e)}")


async def news_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle /news <url> command - Analyze news article and create tasks.

    Example: /news https://example.com/wedding-trends-2025
    """
    if not CAROLINE_AGENT:
        await update.message.reply_text(" AI Agent não disponível.")
        return

    # Get URL from command
    if not context.args:
        await update.message.reply_text(
            "ℹ Uso: /news <url>\n\n"
            "Exemplo: /news https://exemplo.com/artigo-eventos"
        )
        return

    url = context.args[0]

    try:
        await update.message.reply_text(f" A analisar notícia...\n{url}")

        # Use AI agent to read and interpret news
        prompt = f"""
        Lê esta notícia/artigo: {url}

        Depois:
        1. Resume o conteúdo principal
        2. Identifica ideias relevantes para event planning
        3. Sugere tasks concretas que posso criar baseadas neste conteúdo
        4. Diz-me se há alguma ação urgente

        Usa a tool 'read_news_article' se disponível, ou acede ao URL diretamente.
        """

        response = CAROLINE_AGENT.run(prompt)
        await update.message.reply_text(f" **Análise da Notícia:**\n\n{response}")

    except Exception as e:
        logger.error(f"Error in news_command: {e}")
        await update.message.reply_text(f" Erro ao analisar notícia: {str(e)}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular text messages using AI agent."""
    if not CAROLINE_AGENT:
        await update.message.reply_text(" AI não disponível. Usa os comandos /events, /tasks, /help")
        return

    user_message = update.message.text
    user = update.effective_user

    logger.info(f"AI Message from {user.username}: {user_message}")

    try:
        # Show typing indicator
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

        # Use AI agent to process message
        response = CAROLINE_AGENT.run(user_message)

        # Send response
        await update.message.reply_text(response)

    except Exception as e:
        logger.error(f"Error processing message with AI: {e}")
        await update.message.reply_text(
            f" Erro ao processar: {str(e)}\n\n"
            "Tenta usar comandos específicos:\n"
            "/events - Listar eventos\n"
            "/tasks - Ver tasks\n"
            "/help - Ajuda"
        )


async def handle_group_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle messages in Telegram groups.

    - Silently monitors conversations
    - Responds only if mentioned @Caroline
    - Uses AI to extract relevant information
    """
    message_text = update.message.text
    chat_id = str(update.effective_chat.id)
    user = update.effective_user

    logger.info(f"Group message from {user.username} in {chat_id}: {message_text}")

    # Check if bot is mentioned
    bot_mentioned = "@Caroline" in message_text or f"@{context.bot.username}" in message_text

    if bot_mentioned:
        if not CAROLINE_AGENT:
            await update.message.reply_text(" AI não disponível no momento.")
            return

        try:
            # Use AI to respond
            await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

            response = CAROLINE_AGENT.run(
                f"Conversa de grupo. Mensagem: {message_text}\n"
                "Responde de forma útil e concisa."
            )

            await update.message.reply_text(response)

        except Exception as e:
            logger.error(f"Error in group message: {e}")
            await update.message.reply_text(f" Erro: {str(e)}")


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors."""
    logger.error(f"Update {update} caused error {context.error}")


# ============================================================================
# BOT STARTUP
# ============================================================================

def start_caroline_bot():
    """Start the Caroline Telegram bot with AI integration."""
    if not TELEGRAM_AVAILABLE:
        logger.error("python-telegram-bot not installed!")
        logger.info("Install with: pip install python-telegram-bot")
        return

    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set in .env!")
        return

    if not CAROLINE_AGENT:
        logger.error("Caroline AI Agent failed to initialize!")
        logger.error("Check GROQ_API_KEY and smolagents installation")
        return

    try:
        # Create application
        application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

        # Add command handlers
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(CommandHandler("help", help_command))
        application.add_handler(CommandHandler("events", events_command))
        application.add_handler(CommandHandler("tasks", tasks_command))
        application.add_handler(CommandHandler("stats", stats_command))
        application.add_handler(CommandHandler("news", news_command))

        # Add message handlers
        # Group messages
        application.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS,
            handle_group_message
        ))

        # Private messages (DM) - AI-powered
        application.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
            handle_message
        ))

        # Add error handler
        application.add_error_handler(error_handler)

        # Start bot
        logger.info("Caroline AI Telegram Bot starting...")
        logger.info(f"AI Agent: {len(CAROLINE_AGENT.tools)} tools loaded")
        logger.info(f"Model: Groq Llama 3.3 70B")
        logger.info(f"Token: {TELEGRAM_BOT_TOKEN[:20]}...")

        # Run bot
        application.run_polling(allowed_updates=Update.ALL_TYPES)

    except Exception as e:
        logger.error(f"Error starting Caroline bot: {e}")


if __name__ == "__main__":
    start_caroline_bot()
