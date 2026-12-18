"""EventFlow - Shared Event Portal for Clients/Collaborators."""
import gradio as gr
import requests
from typing import Optional
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import smolagent tools for chat
try:
    from smolagents import CodeAgent, LiteLLMModel
    from smolagent_tools import get_all_tools_with_refresh
    AGENT_AVAILABLE = True
    GROQ_API_KEY = os.environ["GROQ_API_KEY"]
except Exception as e:
    print(f"Warning: Could not load smolagent: {e}")
    AGENT_AVAILABLE = False

# API Configuration
API_URL = "http://localhost:8000"

# Custom CSS for professional look
custom_css = """
.gradio-container {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    max-width: 1400px !important;
}
.event-header {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    padding: 30px;
    border-radius: 12px;
    color: white;
    margin-bottom: 20px;
}
.status-badge {
    display: inline-block;
    padding: 6px 12px;
    border-radius: 20px;
    font-weight: 600;
    font-size: 0.9em;
}
.status-planning { background-color: #fbbf24; color: #78350f; }
.status-ready { background-color: #10b981; color: #065f46; }
.status-in_progress { background-color: #3b82f6; color: #1e3a8a; }
.status-completed { background-color: #8b5cf6; color: #4c1d95; }
"""


def load_event_data(share_token: str) -> dict:
    """Load event data from the API using share token."""
    if not share_token or not share_token.strip():
        return None

    try:
        response = requests.get(
            f"{API_URL}/events/share/{share_token.strip()}",
            timeout=10
        )

        if response.status_code == 200:
            return response.json()
        else:
            return None

    except Exception as e:
        print(f"Error loading event: {e}")
        return None


def format_event_header(event_data: dict) -> str:
    """Format the event header with key information."""
    if not event_data:
        return " Event not found. Please check your share link."

    event = event_data.get("event", {})
    validation = event_data.get("validation", {})

    status_emoji = {
        "planning": "",
        "ready": "",
        "in_progress": "",
        "completed": "",
        "cancelled": ""
    }.get(event.get("status", "planning"), "")

    readiness_icon = "" if validation.get("is_ready") else ""

    return f"""# {status_emoji} {event.get('name', 'Event')}

<div class="event-header">

** Date:** {event.get('event_date', 'Not set')}
** Venue:** {event.get('venue_name', 'Not specified')}
** Type:** {event.get('event_type', 'Not specified').title()}
** Status:** {event.get('status', 'planning').replace('_', ' ').title()}

---

{readiness_icon} **Event Readiness:** {validation.get('summary', 'Checking...')}

**Blockers:** {validation.get('blockers_count', 0)} | **Warnings:** {validation.get('warnings_count', 0)}

</div>

_This is a read-only view shared with you. You can view progress and chat about the event, but cannot make changes._
"""


def format_tasks_section(event_data: dict) -> str:
    """Format the tasks section with completion status."""
    if not event_data:
        return "No tasks available."

    tasks_data = event_data.get("tasks", {})
    tasks = tasks_data.get("items", [])
    total = tasks_data.get("total", 0)
    completed = tasks_data.get("completed", 0)

    if total == 0:
        return "No tasks defined yet for this event."

    completion_pct = (completed / total * 100) if total > 0 else 0

    text = f"""#  Task Checklist

**Progress:** {completed}/{total} tasks completed ({completion_pct:.1f}%)

"""

    # Group by status
    todo_tasks = [t for t in tasks if t['status'] == 'todo']
    in_progress_tasks = [t for t in tasks if t['status'] == 'in_progress']
    completed_tasks = [t for t in tasks if t['status'] == 'completed']

    # Show in progress first
    if in_progress_tasks:
        text += "\n##  In Progress\n\n"
        for task in in_progress_tasks:
            priority_emoji = {'critical': '', 'high': '', 'medium': '', 'low': ''}.get(task['priority'], '')
            text += f"- {priority_emoji} **{task['title']}**"
            if task.get('due_date'):
                text += f" (Due: {task['due_date']})"
            text += "\n"

    # Show to-do tasks
    if todo_tasks:
        text += "\n## ⏳ To Do\n\n"
        for task in todo_tasks:
            priority_emoji = {'critical': '', 'high': '', 'medium': '', 'low': ''}.get(task['priority'], '')
            text += f"- {priority_emoji} {task['title']}"
            if task.get('due_date'):
                text += f" (Due: {task['due_date']})"
            text += "\n"

    # Show completed (collapsed)
    if completed_tasks:
        text += f"\n##  Completed ({len(completed_tasks)})\n\n"
        for task in completed_tasks[:5]:  # Show first 5
            text += f"- ~~{task['title']}~~\n"
        if len(completed_tasks) > 5:
            text += f"\n_...and {len(completed_tasks) - 5} more completed tasks_\n"

    return text


def format_guests_section(event_data: dict) -> str:
    """Format the guests section with RSVP summary."""
    if not event_data:
        return "No guest information available."

    guests = event_data.get("guests", {})
    total = guests.get("total", 0)
    confirmed = guests.get("confirmed", 0)
    declined = guests.get("declined", 0)
    pending = guests.get("pending", 0)

    if total == 0:
        return "No guests invited yet."

    response_rate = ((confirmed + declined) / total * 100) if total > 0 else 0

    return f"""#  Guest List Summary

**Total Invited:** {total} guests
**Response Rate:** {response_rate:.1f}%

### RSVP Status

-  **Confirmed:** {confirmed}
-  **Declined:** {declined}
- ⏳ **Pending:** {pending}

_Individual guest details are private and not shown in the shared view._
"""


def create_event_chat(message: str, history: list, share_token: str) -> list:
    """AI Assistant for the specific event with context-aware responses."""
    import time

    if not message or not message.strip():
        response = """ Olá! Sou o assistente EventFlow para este evento.

**Posso ajudar com:**
 Ver progresso e estatísticas do evento
 Informações sobre tarefas
 Detalhes sobre convidados
 Prazos e próximos passos

**Exemplos:**
- "como está o progresso do evento?"
- "quantas tarefas faltam completar?"
- "quantos convidados confirmaram?"
- "quais são as tarefas mais urgentes?"
"""
        return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]

    # Load event data to get event ID
    event_data = load_event_data(share_token)
    if not event_data:
        response = " Não foi possível carregar os dados do evento. Verifique o link."
        return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]

    event_id = event_data.get("event", {}).get("id")
    event_name = event_data.get("event", {}).get("name")

    if not AGENT_AVAILABLE:
        response = " AI Chat não disponível no momento."
        return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]

    # Add event context to the message
    contextual_message = f"""[Contexto: Este pedido é sobre o evento "{event_name}" (ID: {event_id}).
Esta é uma visualização partilhada apenas de leitura, então responde apenas com informações, não com ações de modificação.]

Pedido do utilizador: {message}"""

    # Retry logic
    max_retries = 2
    retry_delay = 1

    for attempt in range(max_retries + 1):
        try:
            # Create agent with auto-refresh
            model = LiteLLMModel(
                model_id="groq/openai/gpt-oss-120b",
                temperature=0.1,
                api_key=GROQ_API_KEY,
                max_tokens=32000
            )
            # Load tools with auto-refresh to get latest changes
            tools = get_all_tools_with_refresh()
            agent = CodeAgent(
                tools=tools,
                model=model,
                max_steps=10,
                planning_interval=3,
                additional_authorized_imports=["requests", "json"]
            )
            print(f"Agent initialized with {len(tools)} tools (auto-refreshed)")

            try:
                result = agent.run(contextual_message)
                response = str(result) if result else " Informação processada!"
                break

            except Exception as agent_error:
                error_msg = str(agent_error)

                if ("tool_use_failed" in error_msg or "GroqException" in error_msg or "rate_limit" in error_msg.lower()):
                    if attempt < max_retries:
                        time.sleep(retry_delay * (2 ** attempt))
                        continue
                    else:
                        response = " Erro ao processar. Tente reformular a pergunta."
                else:
                    response = f" Erro: {error_msg[:200]}"
                break

        except Exception as e:
            if attempt < max_retries:
                time.sleep(retry_delay * (2 ** attempt))
                continue
            else:
                response = f" Erro ao criar agent: {str(e)[:300]}"
                break

    return history + [{"role": "user", "content": message}, {"role": "assistant", "content": response}]


def load_portal_by_token(share_token: str):
    """Load the event portal content by share token."""
    event_data = load_event_data(share_token)

    if not event_data:
        return (
            " Event not found. Please check your share link.",
            "Invalid share token.",
            "No guests.",
            []
        )

    header = format_event_header(event_data)
    tasks = format_tasks_section(event_data)
    guests = format_guests_section(event_data)

    return header, tasks, guests, []


def auto_load_from_url(request: gr.Request):
    """Auto-load event if token is in URL parameters."""
    try:
        # Get token from URL query parameter
        if hasattr(request, 'query_params'):
            token = request.query_params.get('token')
            if token:
                print(f"Auto-loading event with token: {token[:8]}...")
                event_data = load_event_data(token)
                if event_data:
                    return (
                        token,  # token_state
                        token,  # share_token_input (pre-fill)
                        format_event_header(event_data),
                        format_tasks_section(event_data),
                        format_guests_section(event_data),
                        []  # chatbot
                    )
    except Exception as e:
        print(f"Error auto-loading: {e}")

    # Return empty state if no token or error
    return "", "", "", "Enter a share token to view event.", "No guests.", []


# Create Gradio Interface
with gr.Blocks(css=custom_css, title="EventFlow - Shared Event Portal", theme=gr.themes.Soft()) as demo:

    # Store share token in state
    token_state = gr.State(value="")

    gr.Markdown("""
    #  EventFlow - Event Portal
    ### View event progress and details
    """)

    # Token input
    with gr.Row():
        share_token_input = gr.Textbox(
            label="Share Token",
            placeholder="Enter your event share token (e.g., bee8429c-edee-49b3-a7ff-efb704c34d95)",
            info="This was provided to you by the event organizer",
            scale=3,
            interactive=True
        )
        load_btn = gr.Button(" Access Event", variant="primary", scale=1)

    # URL parameter hint
    gr.Markdown(" _Tip: You can also access directly via URL: `http://localhost:7861/?token=YOUR_TOKEN`_")

    # Main content area
    with gr.Row():
        with gr.Column(scale=2):
            # Event header
            event_header = gr.Markdown("")

            # Tabs for different sections
            with gr.Tabs():
                with gr.Tab(" Tasks"):
                    tasks_display = gr.Markdown("Enter a share token to view tasks.")

                with gr.Tab(" Guests"):
                    guests_display = gr.Markdown("Enter a share token to view guest information.")

                with gr.Tab(" Chat"):
                    gr.Markdown("### Ask about the event")

                    chatbot = gr.Chatbot(
                        label="Event Assistant",
                        height=500,
                        show_label=True,
                        type="messages"
                    )
                    chat_input = gr.Textbox(
                        placeholder="Ask about event progress, tasks, guests...",
                        label="Message",
                        lines=2
                    )
                    with gr.Row():
                        chat_btn = gr.Button(" Send", variant="primary", scale=1)
                        clear_chat_btn = gr.Button(" Clear", variant="secondary", scale=0)

                    # Chat handlers
                    chat_btn.click(
                        fn=lambda msg, hist, token: create_event_chat(msg, hist, token),
                        inputs=[chat_input, chatbot, token_state],
                        outputs=chatbot
                    ).then(
                        lambda: "",
                        outputs=chat_input
                    )

                    chat_input.submit(
                        fn=lambda msg, hist, token: create_event_chat(msg, hist, token),
                        inputs=[chat_input, chatbot, token_state],
                        outputs=chatbot
                    ).then(
                        lambda: "",
                        outputs=chat_input
                    )

                    clear_chat_btn.click(
                        lambda: [],
                        outputs=chatbot
                    )

    # Load button action
    load_btn.click(
        fn=lambda token: (token, *load_portal_by_token(token)),
        inputs=share_token_input,
        outputs=[token_state, event_header, tasks_display, guests_display, chatbot]
    )

    # Auto-load on page load if token in URL
    demo.load(
        fn=auto_load_from_url,
        outputs=[token_state, share_token_input, event_header, tasks_display, guests_display, chatbot]
    )

    # Footer
    gr.Markdown("""
    ---
    **EventFlow Shared Portal** | This is a read-only view. Contact the event organizer for edit access.
    """)


if __name__ == "__main__":
    print("Starting EventFlow Shared Event Portal...")
    print("Portal will be available at: http://localhost:7861")
    print("Direct link format: http://localhost:7861/?token=YOUR_TOKEN")
    print("Make sure backend is running at: http://localhost:8000")
    print()

    demo.launch(
        server_name="0.0.0.0",
        server_port=7861,
        share=False,
        show_error=True
    )
