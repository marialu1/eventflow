"""
Smolagent Tools for CLIENT Portal (Read-only + Requests)
=========================================================

Clientes só podem:
- Ver informação do evento
- Ver tarefas/convidados/fornecedores
- Criar requests (sugestões/pedidos)
- Ver o próprio perfil

NÃO podem:
- Modificar tarefas
- Adicionar convidados
- Reservar fornecedores
- Mudar configurações
"""

from smolagents import Tool
import requests
from typing import Dict

API_URL = "http://localhost:8000"


# =============================================================================
# EVENT INFO (Read-only)
# =============================================================================

class GetEventInfoTool(Tool):
    name = "get_event_info"
    description = "Ver informações do evento (data, local, tipo, status)"
    inputs = {"event_id": {"type": "integer", "description": "ID do evento"}}
    output_type = "object"

    def forward(self, event_id: int) -> Dict:
        response = requests.get(f"{API_URL}/events/{event_id}")
        if response.status_code == 200:
            event = response.json()
            return {
                "success": True,
                "event": {
                    "name": event["name"],
                    "date": event["event_date"],
                    "venue": event.get("venue_name"),
                    "type": event.get("event_type"),
                    "status": event.get("status", "planning")
                }
            }
        return {"success": False, "error": "Event not found"}


class GetEventTasksTool(Tool):
    name = "get_event_tasks"
    description = "Ver lista de tarefas do evento (para acompanhar progresso)"
    inputs = {"event_id": {"type": "integer", "description": "ID do evento"}}
    output_type = "object"

    def forward(self, event_id: int) -> Dict:
        response = requests.get(f"{API_URL}/tasks/events/{event_id}/tasks")
        if response.status_code == 200:
            tasks = response.json()
            return {
                "success": True,
                "total": len(tasks),
                "completed": sum(1 for t in tasks if t["status"] == "completed"),
                "tasks": [
                    {
                        "title": t["title"],
                        "status": t["status"],
                        "priority": t["priority"],
                        "due_date": t.get("due_date")
                    }
                    for t in tasks
                ]
            }
        return {"success": False, "error": "Tasks not found"}


class GetEventGuestsSummaryTool(Tool):
    name = "get_guests_summary"
    description = "Ver resumo de convidados (quantos confirmaram, etc)"
    inputs = {"event_id": {"type": "integer", "description": "ID do evento"}}
    output_type = "object"

    def forward(self, event_id: int) -> Dict:
        response = requests.get(f"{API_URL}/guests/events/{event_id}/guests/stats")
        if response.status_code == 200:
            return {"success": True, **response.json()}
        return {"success": False, "error": "Stats not found"}


class GetEventValidationTool(Tool):
    name = "get_event_readiness"
    description = "Ver se o evento está pronto (validation check)"
    inputs = {"event_id": {"type": "integer", "description": "ID do evento"}}
    output_type = "object"

    def forward(self, event_id: int) -> Dict:
        response = requests.get(f"{API_URL}/events/{event_id}/readiness-summary")
        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "is_ready": data["is_ready"],
                "completion": data["completion_percentage"],
                "blockers": data["blockers_count"],
                "summary": data["summary"]
            }
        return {"success": False, "error": "Validation not found"}


# =============================================================================
# CLIENT PROFILE
# =============================================================================

class GetClientProfileTool(Tool):
    name = "get_my_profile"
    description = "Ver o meu perfil e preferências do evento"
    inputs = {"event_id": {"type": "integer", "description": "ID do evento"}}
    output_type = "object"

    def forward(self, event_id: int) -> Dict:
        response = requests.get(f"{API_URL}/events/{event_id}/client-profile")
        if response.status_code == 200:
            return {"success": True, "profile": response.json()}
        return {"success": False, "error": "Profile not found"}


class UpdateClientProfileTool(Tool):
    name = "update_my_profile"
    description = "Atualizar o meu perfil (visão do evento, preferências, requisitos)"
    inputs = {
        "event_id": {"type": "integer", "description": "ID do evento"},
        "event_vision": {"type": "string", "description": "Descrição do evento dos sonhos (opcional)"},
        "must_haves": {"type": "string", "description": "Coisas obrigatórias (opcional)"},
        "nice_to_haves": {"type": "string", "description": "Coisas desejáveis (opcional)"},
        "deal_breakers": {"type": "string", "description": "Coisas a evitar (opcional)"}
    }
    output_type = "object"

    def forward(self, event_id: int, event_vision: str = None, must_haves: str = None,
                nice_to_haves: str = None, deal_breakers: str = None) -> Dict:
        params = {}
        if event_vision:
            params["event_vision"] = event_vision
        if must_haves:
            params["must_haves"] = must_haves
        if nice_to_haves:
            params["nice_to_haves"] = nice_to_haves
        if deal_breakers:
            params["deal_breakers"] = deal_breakers

        response = requests.post(f"{API_URL}/events/{event_id}/client-profile", params=params)
        if response.status_code == 200:
            return {"success": True, "message": "Profile updated", "profile": response.json()}
        return {"success": False, "error": "Failed to update profile"}


# =============================================================================
# CLIENT REQUESTS (Main feature for client interaction)
# =============================================================================

class CreateClientRequestTool(Tool):
    name = "create_request"
    description = "Criar um pedido/sugestão para o planner (ex: quero flores roxas, preciso de fotógrafo)"
    inputs = {
        "event_id": {"type": "integer", "description": "ID do evento"},
        "title": {"type": "string", "description": "Título curto do pedido"},
        "description": {"type": "string", "description": "Descrição detalhada"},
        "request_type": {"type": "string", "description": "Tipo: vendor, guest, task, preference, question"}
    }
    output_type = "object"

    def forward(self, event_id: int, title: str, description: str, request_type: str = "general") -> Dict:
        data = {
            "title": title,
            "description": description,
            "request_type": request_type,
            "priority": "medium"
        }

        response = requests.post(f"{API_URL}/events/{event_id}/client-requests", json=data)
        if response.status_code == 200:
            return {
                "success": True,
                "message": "Request created! O planner vai ver e responder.",
                "request": response.json()
            }
        return {"success": False, "error": "Failed to create request"}


class GetMyRequestsTool(Tool):
    name = "get_my_requests"
    description = "Ver os meus pedidos/sugestões (pendentes, resolvidos, etc)"
    inputs = {"event_id": {"type": "integer", "description": "ID do evento"}}
    output_type = "object"

    def forward(self, event_id: int) -> Dict:
        response = requests.get(f"{API_URL}/events/{event_id}/client-requests")
        if response.status_code == 200:
            requests_list = response.json()
            return {
                "success": True,
                "total": len(requests_list),
                "pending": sum(1 for r in requests_list if r["status"] == "pending"),
                "resolved": sum(1 for r in requests_list if r["status"] in ["auto_resolved", "manually_resolved"]),
                "requests": requests_list
            }
        return {"success": False, "error": "Requests not found"}


# =============================================================================
# Tool Registry
# =============================================================================

def get_client_tools():
    """Get all tools available to CLIENT portal."""
    return [
        GetEventInfoTool(),
        GetEventTasksTool(),
        GetEventGuestsSummaryTool(),
        GetEventValidationTool(),
        GetClientProfileTool(),
        UpdateClientProfileTool(),
        CreateClientRequestTool(),
        GetMyRequestsTool()
    ]
