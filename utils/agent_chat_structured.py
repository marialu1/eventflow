import os
"""
EventFlow AI Agent with Structured Extraction
Uses Pydantic models matching API spec for reliable data extraction
"""
import gradio as gr
from smolagents import CodeAgent, LiteLLMModel, Tool
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Literal
from datetime import datetime, timedelta
import requests
import json
from litellm import completion

# ============================================================================
# EXTRACTION SCHEMAS - Match API spec exactly
# ============================================================================

class EventExtraction(BaseModel):
    """Extract event details from natural language"""
    name: str = Field(description="Event name")
    event_date: str = Field(description="Event date in YYYY-MM-DD format")
    venue_name: Optional[str] = Field(None, description="Venue/location name")
    event_type: Optional[Literal["wedding", "corporate", "birthday", "conference", "party", "other"]] = Field(None)

    @field_validator('event_date')
    @classmethod
    def validate_date_format(cls, v):
        """Ensure date is in ISO format"""
        try:
            datetime.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError('Date must be in YYYY-MM-DD format')


class TaskExtraction(BaseModel):
    """Extract task details from natural language"""
    title: str = Field(description="Task title/description")
    description: Optional[str] = None
    category: Optional[Literal["venue", "catering", "decor", "guests", "vendors", "logistics", "budget", "other"]] = None
    priority: Optional[Literal["low", "medium", "high", "critical"]] = "medium"
    due_date: Optional[str] = Field(None, description="Due date in YYYY-MM-DD format")
    assigned_to: Optional[str] = None


class TaskUpdateExtraction(BaseModel):
    """Extract task update details"""
    status: Optional[Literal["todo", "in_progress", "completed", "cancelled"]] = None
    priority: Optional[Literal["low", "medium", "high", "critical"]] = None
    notes: Optional[str] = None


class VendorSearchExtraction(BaseModel):
    """Extract vendor search criteria"""
    vendor_type: Optional[Literal["photographer", "videographer", "caterer", "venue", "dj", "band",
                                   "florist", "decorator", "planner", "makeup", "hair", "entertainment",
                                   "rentals", "transportation", "security", "other"]] = None
    city: Optional[str] = None
    max_price: Optional[int] = Field(None, description="Maximum price in cents")
    min_rating: Optional[int] = Field(None, description="Minimum rating (0-50 scale)")


# ============================================================================
# STRUCTURED EXTRACTION AGENT
# ============================================================================

class StructuredExtractor:
    """Extract structured data using LiteLLM + Pydantic"""

    def __init__(self, api_key: str, model: str = "groq/openai/gpt-oss-120b"):
        self.api_key = api_key
        self.model = model

    def extract_event(self, text: str) -> Optional[EventExtraction]:
        """Extract event details from text"""
        prompt = f"""
Extract event details from this text: "{text}"

Return a JSON object with these fields:
- name: string (event name)
- event_date: string (YYYY-MM-DD format)
- venue_name: string or null (location)
- event_type: "wedding" | "corporate" | "birthday" | "conference" | "party" | "other" or null

If the text doesn't describe an event, return null.

Examples:
"casamento em junho de 2027 na quinta dos anjos" -> {{"name": "Casamento", "event_date": "2027-06-15", "venue_name": "Quinta dos Anjos", "event_type": "wedding"}}
"reunião corporativa dia 20 de março" -> {{"name": "Reunião Corporativa", "event_date": "2025-03-20", "event_type": "corporate"}}
"""

        try:
            response = completion(
                model=self.model,
                api_key=self.api_key,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3
            )

            data = json.loads(response.choices[0].message.content)
            if data and data.get("name"):
                return EventExtraction(**data)
            return None
        except Exception as e:
            print(f"Extraction error: {e}")
            return None

    def extract_task(self, text: str) -> Optional[TaskExtraction]:
        """Extract task details from text"""
        prompt = f"""
Extract task details from this text: "{text}"

Return a JSON object with these fields:
- title: string (task description)
- description: string or null
- category: "venue" | "catering" | "decor" | "guests" | "vendors" | "logistics" | "budget" | "other" or null
- priority: "low" | "medium" | "high" | "critical" or null
- due_date: string (YYYY-MM-DD) or null

If the text doesn't describe a task, return null.

Examples:
"reservar fotógrafo urgente para próxima semana" -> {{"title": "Reservar fotógrafo", "category": "vendors", "priority": "high"}}
"confirmar catering até dia 15" -> {{"title": "Confirmar catering", "category": "catering", "priority": "high", "due_date": "2025-12-15"}}
"""

        try:
            response = completion(
                model=self.model,
                api_key=self.api_key,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3
            )

            data = json.loads(response.choices[0].message.content)
            if data and data.get("title"):
                return TaskExtraction(**data)
            return None
        except Exception as e:
            print(f"Extraction error: {e}")
            return None

    def extract_vendor_search(self, text: str) -> Optional[VendorSearchExtraction]:
        """Extract vendor search criteria from text"""
        prompt = f"""
Extract vendor search criteria from this text: "{text}"

Return a JSON object with these fields:
- vendor_type: "photographer" | "videographer" | "caterer" | "venue" | "dj" | "band" | "florist" | "decorator" | "planner" | "makeup" | "hair" | "entertainment" | "rentals" | "transportation" | "security" | "other" or null
- city: string or null
- max_price: number (in cents) or null
- min_rating: number (0-50 scale, where 50 = 5 stars) or null

Portuguese vendor types:
- fotógrafo/fotografia -> "photographer"
- vídeo/videógrafo -> "videographer"
- catering/comida -> "caterer"
- local/espaço -> "venue"
- DJ/música -> "dj"
- banda -> "band"
- flores/florista -> "florist"

Examples:
"buscar fotógrafos em Lisboa" -> {{"vendor_type": "photographer", "city": "Lisboa"}}
"caterers baratos em Porto" -> {{"vendor_type": "caterer", "city": "Porto"}}
"""

        try:
            response = completion(
                model=self.model,
                api_key=self.api_key,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3
            )

            data = json.loads(response.choices[0].message.content)
            return VendorSearchExtraction(**data)
        except Exception as e:
            print(f"Extraction error: {e}")
            return None


# ============================================================================
# ENHANCED TOOLS WITH STRUCTURED EXTRACTION
# ============================================================================

BASE_URL = "http://localhost:8000"

class StructuredCreateEventTool(Tool):
    name = "create_event_structured"
    description = """
    Create a new event using structured extraction.
    Extracts event details from natural language, validates against API schema,
    then creates the event.
    """
    inputs = {
        "text": {"type": "string", "description": "Natural language description of the event"}
    }
    output_type = "string"

    def __init__(self, extractor: StructuredExtractor):
        super().__init__()
        self.extractor = extractor

    def forward(self, text: str) -> str:
        # Extract structured data
        event_data = self.extractor.extract_event(text)

        if not event_data:
            return " Could not extract event details from text"

        # Validate and create via API
        try:
            response = requests.post(
                f"{BASE_URL}/events/",
                json=event_data.model_dump(exclude_none=True),
                timeout=10
            )
            response.raise_for_status()

            result = response.json()
            return f" Event created! ID: {result['id']}, Name: {result['name']}, Date: {result['event_date']}"

        except requests.exceptions.RequestException as e:
            return f" API Error: {str(e)}"


class StructuredCreateTaskTool(Tool):
    name = "create_task_structured"
    description = """
    Create a task using structured extraction.
    Extracts task details from natural language, validates, then creates.
    """
    inputs = {
        "event_id": {"type": "integer", "description": "Event ID"},
        "text": {"type": "string", "description": "Natural language task description"}
    }
    output_type = "string"

    def __init__(self, extractor: StructuredExtractor):
        super().__init__()
        self.extractor = extractor

    def forward(self, event_id: int, text: str) -> str:
        # Extract structured data
        task_data = self.extractor.extract_task(text)

        if not task_data:
            return " Could not extract task details from text"

        # Create via API
        try:
            response = requests.post(
                f"{BASE_URL}/tasks/events/{event_id}/tasks",
                json=task_data.model_dump(exclude_none=True),
                timeout=10
            )
            response.raise_for_status()

            result = response.json()
            return f" Task created! ID: {result['id']}, Title: {result['title']}, Priority: {result['priority']}"

        except requests.exceptions.RequestException as e:
            return f" API Error: {str(e)}"


class StructuredSearchVendorsTool(Tool):
    name = "search_vendors_structured"
    description = """
    Search vendors using structured extraction.
    Extracts search criteria from natural language, validates, then searches.
    """
    inputs = {
        "text": {"type": "string", "description": "Natural language vendor search query"}
    }
    output_type = "string"

    def __init__(self, extractor: StructuredExtractor):
        super().__init__()
        self.extractor = extractor

    def forward(self, text: str) -> str:
        # Extract structured search criteria
        criteria = self.extractor.extract_vendor_search(text)

        if not criteria:
            return " Could not extract search criteria"

        # Build query params
        params = {}
        if criteria.vendor_type:
            params["vendor_type"] = criteria.vendor_type
        if criteria.city:
            params["city"] = criteria.city

        # Search via API
        try:
            response = requests.get(
                f"{BASE_URL}/vendors/",
                params=params,
                timeout=10
            )
            response.raise_for_status()

            vendors = response.json()
            if not vendors:
                return f" No vendors found for: {criteria.vendor_type or 'any type'} in {criteria.city or 'any city'}"

            # Format results
            result_text = f" Found {len(vendors)} vendor(s):\n\n"
            for v in vendors[:5]:  # Show top 5
                rating = v.get('rating', 0) / 10
                result_text += f" {v['business_name']} ({v['vendor_type']})\n"
                result_text += f"    {rating}/5 | {v.get('city', 'N/A')} | €{v.get('base_rate', 0)/100:.2f}\n"

            if len(vendors) > 5:
                result_text += f"\n... e mais {len(vendors) - 5} fornecedores"

            return result_text

        except requests.exceptions.RequestException as e:
            return f" API Error: {str(e)}"


# ============================================================================
# AGENT WITH STRUCTURED EXTRACTION
# ============================================================================

def create_structured_agent():
    """Create agent with structured extraction"""

    # API key
    api_key = os.environ["GROQ_API_KEY"]

    # Create extractor
    extractor = StructuredExtractor(api_key=api_key)

    # Create model
    model = LiteLLMModel(
        model_id="groq/openai/gpt-oss-120b",
        temperature=0.7,
        api_key=api_key
    )

    # Create tools with structured extraction
    tools = [
        StructuredCreateEventTool(extractor),
        StructuredCreateTaskTool(extractor),
        StructuredSearchVendorsTool(extractor)
    ]

    # Create agent
    agent = CodeAgent(
        tools=tools,
        model=model,
        max_steps=8,
        additional_authorized_imports=["requests", "json"]
    )

    return agent


# ============================================================================
# GRADIO INTERFACE
# ============================================================================

def chat_with_agent(message, history):
    """Process user message with structured extraction agent"""
    if not message.strip():
        return history

    try:
        # Create agent
        agent = create_structured_agent()

        # Run agent
        result = agent.run(message)

        # Format response
        response = str(result) if result else "Processado com sucesso!"

        # Update history
        history.append((message, response))

    except Exception as e:
        history.append((message, f" Erro: {str(e)}"))

    return history


# Launch interface
if __name__ == "__main__":
    print("Starting EventFlow AI Agent with Structured Extraction...")
    print("Interface: http://localhost:7863")
    print("API Backend: http://localhost:8000")
    print()
    print("Now using Pydantic structured extraction for reliable data validation!")

    demo = gr.ChatInterface(
        fn=chat_with_agent,
        title=" EventFlow AI Agent (Structured Extraction)",
        description="""
        **AI Agent com Extração Estruturada**

        Uses Pydantic models matching API spec for reliable extraction.

        **Comandos disponíveis:**
        - "quero um casamento em junho de 2027 na quinta dos anjos"
        - "criar tarefa: reservar fotógrafo urgente"
        - "buscar caterers em Lisboa"
        - "procurar fotógrafos no Porto"
        """,
        examples=[
            "quero um casamento em julho de 2027 na quinta da azenha",
            "criar evento corporativo dia 15 de março em Lisboa",
            "buscar fotógrafos em Almeirim",
            "procurar caterers em Porto com boa avaliação"
        ],
        theme="soft"
    )

    demo.launch(server_name="0.0.0.0", server_port=7863, share=False)
