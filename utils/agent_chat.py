import os
#!/usr/bin/env python3
"""EventFlow AI Agent - Autonomous event planning assistant using SmolaAgents + LiteLLM."""
import gradio as gr
import requests
from smolagents import CodeAgent, Tool, LiteLLMModel
from typing import Optional
import json

# API Configuration
API_URL = "http://localhost:8000"


# ============================================================================
# EVENTFLOW TOOLS - Ferramentas para o agente interagir com EventFlow
# ============================================================================

class CreateEventTool(Tool):
    """Ferramenta para criar novos eventos."""
    name = "create_event"
    description = """
    Cria um novo evento no EventFlow.

    Parâmetros:
    - name (str): Nome do evento (obrigatório)
    - event_date (str): Data do evento no formato YYYY-MM-DD (obrigatório)
    - venue_name (str): Nome do local (opcional)
    - event_type (str): Tipo do evento - wedding, corporate, birthday, etc (opcional)

    Retorna: Detalhes do evento criado em formato JSON
    """
    inputs = {
        "name": {"type": "string", "description": "Nome do evento"},
        "event_date": {"type": "string", "description": "Data do evento (YYYY-MM-DD)"},
        "venue_name": {"type": "string", "description": "Nome do local (opcional)", "nullable": True},
        "event_type": {"type": "string", "description": "Tipo: wedding, corporate, birthday", "nullable": True}
    }
    output_type = "string"

    def forward(self, name: str, event_date: str, venue_name: str = None, event_type: str = None) -> str:
        """Executa a criação do evento."""
        try:
            response = requests.post(
                f"{API_URL}/events/",
                json={
                    "name": name,
                    "event_date": event_date,
                    "venue_name": venue_name,
                    "event_type": event_type
                },
                timeout=10
            )

            if response.status_code == 201:
                data = response.json()
                return f" Evento criado com sucesso! ID: {data['id']}, Nome: {data['name']}, Data: {data['event_date']}"
            else:
                return f" Erro ao criar evento: {response.text}"
        except Exception as e:
            return f" Erro: {str(e)}"


class ListEventsTool(Tool):
    """Ferramenta para listar eventos."""
    name = "list_events"
    description = "Lista todos os eventos cadastrados no EventFlow. Retorna lista de eventos com ID, nome, data e tipo."
    inputs = {}
    output_type = "string"

    def forward(self) -> str:
        """Lista todos os eventos."""
        try:
            response = requests.get(f"{API_URL}/events/", timeout=10)

            if response.status_code == 200:
                events = response.json()
                if not events:
                    return "Nenhum evento cadastrado."

                result = f" Total de {len(events)} evento(s):\n\n"
                for event in events:
                    result += f"ID: {event['id']} | {event['name']} | {event['event_date']} | Tipo: {event.get('event_type', 'N/A')}\n"
                return result
            else:
                return f" Erro: {response.status_code}"
        except Exception as e:
            return f" Erro: {str(e)}"


class CreateTasksFromTemplateTool(Tool):
    """Ferramenta para gerar tarefas automaticamente a partir de templates."""
    name = "create_tasks_from_template"
    description = """
    Gera automaticamente uma lista completa de tarefas para um evento baseado em templates profissionais.

    Templates disponíveis:
    - wedding: 27 tarefas para casamento (12 meses de planejamento)
    - corporate: 14 tarefas para evento corporativo (90 dias)
    - birthday: 12 tarefas para festa de aniversário (60 dias)

    Parâmetros:
    - event_id (int): ID do evento
    - event_type (str): Tipo do template - wedding, corporate ou birthday

    Retorna: Número de tarefas criadas
    """
    inputs = {
        "event_id": {"type": "integer", "description": "ID do evento"},
        "event_type": {"type": "string", "description": "Tipo: wedding, corporate ou birthday"}
    }
    output_type = "string"

    def forward(self, event_id: int, event_type: str) -> str:
        """Cria tarefas a partir do template."""
        try:
            response = requests.post(
                f"{API_URL}/tasks/events/{event_id}/tasks/from-template",
                params={"event_type": event_type.lower()},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                return f" Sucesso! {data['tasks_created']} tarefas criadas para o evento #{event_id} usando template '{event_type}'"
            else:
                return f" Erro: {response.json().get('detail', 'Erro desconhecido')}"
        except Exception as e:
            return f" Erro: {str(e)}"


class ListTasksTool(Tool):
    """Ferramenta para listar tarefas de um evento."""
    name = "list_tasks"
    description = """
    Lista todas as tarefas de um evento com filtros opcionais.

    Parâmetros:
    - event_id (int): ID do evento
    - status (str): Filtro por status - todo, in_progress, completed, cancelled (opcional)
    - priority (str): Filtro por prioridade - critical, high, medium, low (opcional)

    Retorna: Lista de tarefas com detalhes
    """
    inputs = {
        "event_id": {"type": "integer", "description": "ID do evento"},
        "status": {"type": "string", "description": "Status: todo, in_progress, completed, cancelled", "nullable": True},
        "priority": {"type": "string", "description": "Prioridade: critical, high, medium, low", "nullable": True}
    }
    output_type = "string"

    def forward(self, event_id: int, status: str = None, priority: str = None) -> str:
        """Lista tarefas do evento."""
        try:
            params = {}
            if status:
                params['status'] = status
            if priority:
                params['priority'] = priority

            response = requests.get(
                f"{API_URL}/tasks/events/{event_id}/tasks",
                params=params,
                timeout=10
            )

            if response.status_code == 200:
                tasks = response.json()
                if not tasks:
                    return f"Nenhuma tarefa encontrada para evento #{event_id}"

                result = f" {len(tasks)} tarefa(s) do evento #{event_id}:\n\n"
                for task in tasks[:10]:  # Limitar a 10 para não sobrecarregar
                    status_emoji = {'todo': '⏳', 'in_progress': '', 'completed': '', 'cancelled': ''}.get(task['status'], '')
                    priority_emoji = {'critical': '', 'high': '', 'medium': '', 'low': ''}.get(task['priority'], '')
                    result += f"{status_emoji}{priority_emoji} ID:{task['id']} | {task['title']} | {task['status']} | Due: {task.get('due_date', 'N/A')}\n"

                if len(tasks) > 10:
                    result += f"\n... e mais {len(tasks) - 10} tarefas"

                return result
            else:
                return f" Erro: {response.status_code}"
        except Exception as e:
            return f" Erro: {str(e)}"


class UpdateTaskStatusTool(Tool):
    """Ferramenta para atualizar status de tarefas."""
    name = "update_task_status"
    description = """
    Atualiza o status de uma tarefa.

    Parâmetros:
    - task_id (int): ID da tarefa
    - new_status (str): Novo status - todo, in_progress, completed ou cancelled

    Retorna: Confirmação da atualização
    """
    inputs = {
        "task_id": {"type": "integer", "description": "ID da tarefa"},
        "new_status": {"type": "string", "description": "Novo status: todo, in_progress, completed, cancelled"}
    }
    output_type = "string"

    def forward(self, task_id: int, new_status: str) -> str:
        """Atualiza status da tarefa."""
        try:
            response = requests.put(
                f"{API_URL}/tasks/tasks/{task_id}",
                json={"status": new_status},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                return f" Tarefa #{task_id} atualizada! '{data['title']}' agora está como '{data['status']}'"
            else:
                return f" Erro: {response.json().get('detail', 'Tarefa não encontrada')}"
        except Exception as e:
            return f" Erro: {str(e)}"


class GetTaskStatsTool(Tool):
    """Ferramenta para obter estatísticas de tarefas."""
    name = "get_task_stats"
    description = """
    Obtém estatísticas completas das tarefas de um evento.

    Mostra:
    - Total de tarefas
    - Taxa de conclusão (%)
    - Tarefas atrasadas
    - Distribuição por status, prioridade e categoria

    Parâmetros:
    - event_id (int): ID do evento

    Retorna: Estatísticas detalhadas
    """
    inputs = {
        "event_id": {"type": "integer", "description": "ID do evento"}
    }
    output_type = "string"

    def forward(self, event_id: int) -> str:
        """Obtém estatísticas das tarefas."""
        try:
            response = requests.get(f"{API_URL}/tasks/events/{event_id}/tasks/stats", timeout=10)

            if response.status_code == 200:
                data = response.json()

                if data['total_tasks'] == 0:
                    return f"Evento #{event_id} não tem tarefas ainda."

                result = f""" Estatísticas do Evento #{event_id}:

 Total: {data['total_tasks']} tarefas
 Conclusão: {data['completion_rate']}%
 Atrasadas: {data['overdue_count']}

Por Status:
"""
                for status, count in data['by_status'].items():
                    result += f"  - {status}: {count}\n"

                result += "\nPor Prioridade:\n"
                for priority, count in data['by_priority'].items():
                    result += f"  - {priority}: {count}\n"

                return result
            else:
                return f" Erro: {response.status_code}"
        except Exception as e:
            return f" Erro: {str(e)}"


class SearchVendorsTool(Tool):
    """Ferramenta para buscar fornecedores."""
    name = "search_vendors"
    description = """
    Busca fornecedores no marketplace do EventFlow.

    Parâmetros:
    - vendor_type (str): Tipo de fornecedor - photographer, caterer, venue, dj, band, florist, etc
    - city (str): Cidade (opcional)
    - sort_by (str): Ordenar por - rating ou price (opcional)

    Retorna: Lista de fornecedores disponíveis
    """
    inputs = {
        "vendor_type": {"type": "string", "description": "Tipo: photographer, caterer, venue, dj, band, florist, decorator, planner", "nullable": True},
        "city": {"type": "string", "description": "Cidade (opcional)", "nullable": True},
        "sort_by": {"type": "string", "description": "Ordenar: rating ou price", "nullable": True}
    }
    output_type = "string"

    def forward(self, vendor_type: str = None, city: str = None, sort_by: str = "rating") -> str:
        """Busca fornecedores."""
        try:
            params = {"sort_by": sort_by}
            if vendor_type:
                params['vendor_type'] = vendor_type
            if city:
                params['city'] = city

            response = requests.get(f"{API_URL}/vendors/", params=params, timeout=10)

            if response.status_code == 200:
                vendors = response.json()
                if not vendors:
                    return "Nenhum fornecedor encontrado com esses critérios."

                result = f" {len(vendors)} fornecedor(es) encontrado(s):\n\n"
                for vendor in vendors[:5]:  # Mostrar top 5
                    rating = vendor['rating'] / 10 if vendor['rating'] else 0
                    price = f"€{vendor['base_rate']/100:.2f}" if vendor.get('base_rate') else "Sob consulta"
                    verified = " Verificado" if vendor.get('verified') else ""
                    result += f"{vendor['business_name']} ({vendor['vendor_type']})\n"
                    result += f"   {vendor['city']} |  {rating:.1f} |  {price} {verified}\n"
                    result += f"  {vendor.get('tagline', '')}\n\n"

                if len(vendors) > 5:
                    result += f"... e mais {len(vendors) - 5} fornecedores"

                return result
            else:
                return f" Erro: {response.status_code}"
        except Exception as e:
            return f" Erro: {str(e)}"


class EstimateBudgetTool(Tool):
    """Ferramenta para estimar orçamento de evento."""
    name = "estimate_budget"
    description = """
    Calcula estimativa automática de orçamento baseado nos preços reais do marketplace.

    Parâmetros:
    - event_type (str): Tipo do evento - wedding, corporate, birthday
    - guest_count (int): Número de convidados
    - services (str): Serviços necessários separados por vírgula - photographer, caterer, venue, dj, etc
    - city (str): Cidade (opcional)

    Retorna: Estimativa detalhada com breakdown por serviço
    """
    inputs = {
        "event_type": {"type": "string", "description": "Tipo: wedding, corporate, birthday"},
        "guest_count": {"type": "integer", "description": "Número de convidados"},
        "services": {"type": "string", "description": "Serviços separados por vírgula: photographer,caterer,venue"},
        "city": {"type": "string", "description": "Cidade (opcional)", "nullable": True}
    }
    output_type = "string"

    def forward(self, event_type: str, guest_count: int, services: str, city: str = None) -> str:
        """Estima orçamento do evento."""
        try:
            services_list = [s.strip() for s in services.split(',')]

            response = requests.post(
                f"{API_URL}/vendors/estimate-budget",
                json={
                    "event_type": event_type.lower(),
                    "guest_count": guest_count,
                    "city": city,
                    "services_needed": services_list
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                total = data['total_estimated_budget'] / 100 if data.get('total_estimated_budget') else 0

                result = f""" Estimativa de Orçamento:

Total Estimado: €{total:,.2f}
Para: {guest_count} convidados
Tipo: {event_type.title()}

Breakdown por Serviço:
"""
                for service, details in data['breakdown_by_service'].items():
                    if details.get('estimated_cost'):
                        cost = details['estimated_cost'] / 100
                        result += f"\n{service.title()}:\n"
                        result += f"   €{cost:,.2f}\n"
                        result += f"   {details.get('available_vendors', 0)} fornecedor(es) disponível(eis)\n"
                    else:
                        result += f"\n{service.title()}: {details.get('message', 'Sem dados')}\n"

                return result
            else:
                return f" Erro: {response.json().get('detail', 'Erro desconhecido')}"
        except Exception as e:
            return f" Erro: {str(e)}"


# ============================================================================
# CONFIGURAÇÃO DO AGENTE COM LITELLM
# ============================================================================

def create_agent():
    """Cria o agente EventFlow com LiteLLM."""

    # Configurar modelo com LiteLLM - GROQ + GPT-OSS-120B
    # Ultra-rápido: 500+ tokens/segundo
    # 120B parâmetros totais, 5.1B ativos (MoE)
    # Ótimo para reasoning e código
    model = LiteLLMModel(
        model_id="groq/openai/gpt-oss-120b",  # GPT-OSS-120B (120B params, 5.1B active MoE)
        temperature=0.7,
        api_key=os.environ["GROQ_API_KEY"]
    )

    # Criar ferramentas
    tools = [
        CreateEventTool(),
        ListEventsTool(),
        CreateTasksFromTemplateTool(),
        ListTasksTool(),
        UpdateTaskStatusTool(),
        GetTaskStatsTool(),
        SearchVendorsTool(),
        EstimateBudgetTool()
    ]

    # Criar agente CodeAgent
    agent = CodeAgent(
        tools=tools,
        model=model,
        max_steps=10,
        additional_authorized_imports=["requests", "json"]
    )

    return agent


# ============================================================================
# INTERFACE GRADIO
# ============================================================================

def chat_with_agent(message, history):
    """Processa mensagem do usuário com o agente."""
    try:
        agent = create_agent()

        # Executar agente
        response = agent.run(message)

        return str(response)

    except Exception as e:
        return f" Erro ao processar: {str(e)}\n\nVerifique se a API está rodando em {API_URL}"


# Criar interface Gradio
with gr.Blocks(title="EventFlow AI Agent", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
    #  EventFlow AI Agent
    ### Assistente autônomo de planejamento de eventos com SmolaAgents + LiteLLM

    **O agente pode:**
    -  Criar e gerenciar eventos
    -  Gerar listas completas de tarefas a partir de templates
    -  Atualizar status de tarefas
    -  Analisar estatísticas e progresso
    -  Buscar fornecedores no marketplace
    -  Estimar orçamentos automaticamente

    **Exemplos de comandos:**
    - "Cria um evento de casamento chamado 'Ana & Pedro' para 15 de junho de 2026"
    - "Lista todos os eventos cadastrados"
    - "Gera a lista de tarefas de casamento para o evento 1"
    - "Mostra as tarefas pendentes do evento 1"
    - "Marca a tarefa 5 como concluída"
    - "Busca fotógrafos em Lisboa"
    - "Estima o orçamento de um casamento para 150 pessoas com fotógrafo, caterer e venue"
    """)

    gr.Markdown(f"** API Status:** Conectado a `{API_URL}`")

    chatbot = gr.Chatbot(
        height=500,
        label="Chat com o Agente",
        show_copy_button=True
    )

    msg = gr.Textbox(
        label="Sua mensagem",
        placeholder="Digite sua solicitação aqui... (ex: 'cria um evento de casamento para junho')",
        lines=2
    )

    clear = gr.Button(" Limpar Chat")

    def respond(message, chat_history):
        """Processa mensagem e atualiza histórico."""
        if not message.strip():
            return chat_history

        # Adiciona mensagem do usuário
        chat_history.append((message, None))

        # Obtém resposta do agente
        bot_message = chat_with_agent(message, chat_history)

        # Atualiza com resposta
        chat_history[-1] = (message, bot_message)

        return chat_history

    msg.submit(respond, [msg, chatbot], [chatbot]).then(
        lambda: "", None, [msg]
    )

    clear.click(lambda: None, None, chatbot, queue=False)

    gr.Markdown("""
    ---
    **EventFlow v0.4.0** | Powered by SmolaAgents  + LiteLLM  | FastAPI Backend
    """)


if __name__ == "__main__":
    print("Iniciando EventFlow AI Agent...")
    print("Interface: http://localhost:7861")
    print(f"API Backend: {API_URL}")
    print()
    print("Dica: Certifique-se de ter a variável OPENAI_API_KEY configurada!")
    print("export OPENAI_API_KEY='sua-chave-aqui'")
    print()

    demo.launch(
        server_name="0.0.0.0",
        server_port=7862,  # Porta 7862 para não conflitar
        share=False,
        show_error=True
    )
