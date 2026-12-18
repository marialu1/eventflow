"""
Caroline Extraction Review System
==================================

Handles extraction ambiguity and planner approval workflow.

Two approaches:
1. Create multiple task options when client is undecided
2. Show extraction to planner for review before creating in DB
"""

from pydantic import BaseModel, Field
from typing import Optional, Literal
from enum import Enum
from caroline_schemas import CreateEventInput, CreateTaskInput


# ============================================================================
# APPROACH 1: Multiple Options for Ambiguous Cases
# ============================================================================

class TaskOption(BaseModel):
    """Represents one option when client is undecided."""
    option_label: str = Field(..., description="Label like 'Option A: DJ' or 'Option B: Band'")
    task: CreateTaskInput
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence 0-1")

    # NEW: Traceability
    excerpt: str = Field(..., description="Original text from meeting notes that led to this option")
    justification: str = Field(..., description="Why LLM chose this option/value")


class ExtractedTaskWithOptions(BaseModel):
    """Task extraction that might have multiple options."""
    decision_required: bool = Field(
        ...,
        description="True if client hasn't decided and planner needs to choose"
    )

    # If decision_required = False, use main_task
    main_task: Optional[CreateTaskInput] = None

    # If decision_required = True, use options
    options: Optional[list[TaskOption]] = None

    ambiguity_reason: Optional[str] = Field(
        None,
        description="Why this needs decision (e.g., 'Client said: não sei se DJ ou banda')"
    )

    # NEW: Traceability for all tasks
    excerpt: str = Field(..., description="Original text from meeting notes that led to this task")
    justification: str = Field(..., description="Why LLM extracted this task and these values")


def extract_music_task_with_options(meeting_notes: str) -> ExtractedTaskWithOptions:
    """
    Example: Extract music task when client is undecided.

    Input: "música... hmm... não sei se DJ ou banda"

    Output: TWO options for planner to choose:
    - Option A: Book DJ
    - Option B: Book live band
    """

    # This would be called by LLM, but here's the structure
    return ExtractedTaskWithOptions(
        decision_required=True,
        main_task=None,
        options=[
            TaskOption(
                option_label="Option A: DJ",
                task=CreateTaskInput(
                    event_id=1,
                    title="Book DJ for event",
                    category="Música",
                    priority="medium",
                    status="todo",
                    description="Client considering DJ as music option"
                ),
                confidence=0.5,
                excerpt="João: música... hmm... não sei se DJ ou banda",
                justification="Client mentioned 'DJ' as one of two options being considered for music entertainment."
            ),
            TaskOption(
                option_label="Option B: Live Band",
                task=CreateTaskInput(
                    event_id=1,
                    title="Book live band for event",
                    category="Música",
                    priority="medium",
                    status="todo",
                    description="Client considering live band as music option"
                ),
                confidence=0.5,
                excerpt="João: música... hmm... não sei se DJ ou banda",
                justification="Client mentioned 'banda' (band) as one of two options being considered for music entertainment."
            )
        ],
        ambiguity_reason="Client said: 'não sei se DJ ou banda' - decision pending",
        excerpt="João: música... hmm... não sei se DJ ou banda",
        justification="Client expressed uncertainty between two music options. Both extracted as alternatives for planner to review."
    )


# ============================================================================
# APPROACH 2: Full Extraction Review Before DB Commit
# ============================================================================

class ExtractionReviewStatus(str, Enum):
    """Status of extraction review."""
    PENDING = "pending"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"


class FieldExtraction(BaseModel):
    """Details about how a specific field was extracted."""
    field_name: str
    value: str
    excerpt: str = Field(..., description="Original text from meeting notes")
    justification: str = Field(..., description="Why this value was chosen")
    confidence: float = Field(..., ge=0.0, le=1.0)


class EventExtractionReview(BaseModel):
    """Event extraction waiting for planner approval."""

    extraction_id: str = Field(..., description="Unique ID for this extraction")

    # Source
    meeting_notes: str = Field(..., description="Original meeting notes")
    extracted_at: str = Field(..., description="Timestamp of extraction")

    # Extracted data
    extracted_event: CreateEventInput
    extracted_tasks: list[ExtractedTaskWithOptions]

    # NEW: Field-level traceability
    field_extractions: dict[str, FieldExtraction] = Field(
        default_factory=dict,
        description="Traceability for each event field (name, date, budget, etc.)"
    )

    # Review status
    review_status: ExtractionReviewStatus = ExtractionReviewStatus.PENDING
    planner_notes: Optional[str] = None

    # Confidence scores
    event_confidence: float = Field(..., ge=0.0, le=1.0)
    overall_confidence: float = Field(..., ge=0.0, le=1.0)

    # Flags for planner attention
    needs_attention: list[str] = Field(
        default_factory=list,
        description="List of items needing planner review",
        examples=[
            "Budget estimated from range (25-30k)",
            "Date inferred from 'próxima semana'",
            "Vegan requirement critical - mentioned at end"
        ]
    )


class ExtractionReviewAction(BaseModel):
    """Planner action on extraction review."""

    extraction_id: str
    action: Literal["approve", "edit", "reject"]

    # If action = "edit"
    edited_event: Optional[CreateEventInput] = None
    edited_tasks: Optional[list[CreateTaskInput]] = None

    # Planner notes
    notes: Optional[str] = None


def create_extraction_review(
    meeting_notes: str,
    extracted_event: CreateEventInput,
    extracted_tasks: list[ExtractedTaskWithOptions],
    field_extractions: dict[str, FieldExtraction],
    needs_attention: list[str]
) -> EventExtractionReview:
    """
    Create extraction review for planner approval.

    This is shown to planner BEFORE creating anything in DB.
    Planner can:
    - Approve → creates event + tasks
    - Edit → modify data → creates event + tasks
    - Reject → nothing created, back to manual entry
    """
    from datetime import datetime
    import uuid

    return EventExtractionReview(
        extraction_id=str(uuid.uuid4()),
        meeting_notes=meeting_notes,
        extracted_at=datetime.utcnow().isoformat(),
        extracted_event=extracted_event,
        extracted_tasks=extracted_tasks,
        field_extractions=field_extractions,
        review_status=ExtractionReviewStatus.PENDING,
        event_confidence=0.87,  # From LLM
        overall_confidence=0.85,
        needs_attention=needs_attention
    )


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

def example_extraction_with_review():
    """
    Example: Full extraction review workflow for João's messy meeting.
    """

    print("\n" + "="*70)
    print("EXTRACTION REVIEW: João's Corporate Event")
    print("="*70)

    # Event extraction
    event = CreateEventInput(
        name="Corporate event and birthday celebration",
        event_date="2026-01-17",
        event_type="corporate",
        venue_name=None,
        expected_guests=80,
        budget="20000.00",
        description="10 years of the company and also João's birthday, requires vegan options"
    )

    # Field-level extraction details
    field_extractions = {
        "event_date": FieldExtraction(
            field_name="event_date",
            value="2026-01-17",
            excerpt="João: então acho que janeiro... tipo 18? não wait, 18 é domingo\nJoão: faz no sábado 17 então\nMaria: janeiro 2026?\nJoão: sim sim 2026",
            justification="Client changed mind multiple times: december (rejected - staff on vacation) → november (rejected - client has trip) → january 18 (rejected - sunday) → january 17 (saturday). Final decision: 2026-01-17.",
            confidence=1.0
        ),
        "expected_guests": FieldExtraction(
            field_name="expected_guests",
            value="80",
            excerpt="João: quantas pessoas... hmm... equipa são 45\nJoão: mas vou convidar clientes também... uns 30? wait não, 30 é muito, tipo 20\nJoão: ah e parceiros, mais uns 15\nJoão: então... 45 + 20 + 15 = ... quanto é isso? 80!",
            justification="Client calculated guest count: team (45) + clients (changed from 30 to 20) + partners (15) = 80. Client explicitly confirmed the math.",
            confidence=1.0
        ),
        "budget": FieldExtraction(
            field_name="budget",
            value="20000.00",
            excerpt="João: orçamento?\nJoão: sei lá... 15k? ou é pouco?\nJoão: talvez 20k então\nJoão: wait, a sócia disse que temos 25k\nJoão: mas vamos gastar tudo? idk, deixa em 20k safe",
            justification="Client discussed budget progression: 15k (initial thought) → 20k (considered) → 25k available (from partner) → 20k (final conservative choice). Selected 20k as client explicitly said 'deixa em 20k safe'.",
            confidence=0.85
        ),
        "venue_name": FieldExtraction(
            field_name="venue_name",
            value="null",
            excerpt="João: local... não faço ideia\nJoão: tem que ser em Lisboa\nJoão: nada muito fancy mas também não pode ser cheap\nJoão: algo tipo... nice but chill?",
            justification="Client hasn't decided on specific venue. Only specified: Lisboa location, 'nice but chill' atmosphere. Set to null pending venue search.",
            confidence=1.0
        ),
        "vegan_requirement": FieldExtraction(
            field_name="description (vegan)",
            value="requires vegan options",
            excerpt="[chamada cai, volta depois de 5 min]\nJoão: sorry, caiu\nJoão: ah, esqueci: tem que ter opções vegan\nJoão: CEO novo é vegan, não pode falhar isso\nJoão: super importante",
            justification="CRITICAL requirement mentioned after call dropped. New CEO is vegan - client emphasized 'super importante' and 'não pode falhar isso'. Flagged as critical priority for catering.",
            confidence=1.0
        )
    }

    # Tasks with options
    tasks_with_options = [
        # Task 1: Venue (clear)
        ExtractedTaskWithOptions(
            decision_required=False,
            main_task=CreateTaskInput(
                event_id=1,
                title="Send venue options to João",
                category="Venue",
                priority="high",
                status="todo",
                due_date="2025-10-25",
                assigned_to="planner"
            ),
            options=None,
            ambiguity_reason=None,
            excerpt="João: ok, manda opções até... sexta que vem?\nMaria: pode ser",
            justification="Client requested venue options by 'sexta que vem' (next Friday). Given meeting date 2025-10-20 (Monday), next Friday = 2025-10-25."
        ),

        # Task 2: Music (AMBIGUOUS - needs planner choice!)
        ExtractedTaskWithOptions(
            decision_required=True,
            main_task=None,
            options=[
                TaskOption(
                    option_label="Option A: DJ",
                    task=CreateTaskInput(
                        event_id=1,
                        title="Book DJ for event",
                        category="Música",
                        priority="medium",
                        status="todo",
                        description="Client considering DJ"
                    ),
                    confidence=0.5,
                    excerpt="João: música... hmm... não sei se DJ ou banda",
                    justification="Client mentioned 'DJ' as one of two options being considered. Equal confidence with band option."
                ),
                TaskOption(
                    option_label="Option B: Live Band",
                    task=CreateTaskInput(
                        event_id=1,
                        title="Book live band for event",
                        category="Música",
                        priority="medium",
                        status="todo",
                        description="Client considering live band"
                    ),
                    confidence=0.5,
                    excerpt="João: música... hmm... não sei se DJ ou banda",
                    justification="Client mentioned 'banda' (live band) as one of two options being considered. Equal confidence with DJ option."
                )
            ],
            ambiguity_reason="Client said: 'não sei se DJ ou banda'",
            excerpt="João: música... hmm... não sei se DJ ou banda",
            justification="Client explicitly expressed uncertainty ('não sei') between two music options. Created both as alternatives for planner review and client follow-up."
        ),

        # Task 3: Vegan catering (clear but flagged as critical)
        ExtractedTaskWithOptions(
            decision_required=False,
            main_task=CreateTaskInput(
                event_id=1,
                title="Ensure vegan catering options",
                category="Catering",
                priority="critical",
                status="todo",
                description="New CEO is vegan - cannot fail this!"
            ),
            options=None,
            ambiguity_reason=None,
            excerpt="[chamada cai, volta depois de 5 min]\nJoão: ah, esqueci: tem que ter opções vegan\nJoão: CEO novo é vegan, não pode falhar isso\nJoão: super importante",
            justification="CRITICAL requirement mentioned after call reconnected. Client emphasized: 'não pode falhar isso' (cannot fail this) + 'super importante' (super important). New CEO is vegan, making this non-negotiable. Priority set to CRITICAL."
        ),
    ]

    # Flags for planner attention
    attention_items = [
        " Budget: Client mentioned 15k, then 20k, then 25k available. Picked conservative 20k.",
        " Date: Client changed date 3 times (nov → jan 18 → jan 17). Final: 2026-01-17.",
        " Music: Client undecided between DJ and live band. Need to follow up.",
        " CRITICAL: Vegan options required (new CEO). Mentioned after call dropped.",
        " Guest count: Calculated from team(45) + clients(20) + partners(15) = 80"
    ]

    # Create review
    review = create_extraction_review(
        meeting_notes="[João's messy call transcript...]",
        extracted_event=event,
        extracted_tasks=tasks_with_options,
        field_extractions=field_extractions,
        needs_attention=attention_items
    )

    # Show review to planner
    print("\n EXTRACTION REVIEW (Waiting for Planner Approval)")
    print("="*70)

    print("\n EVENT EXTRACTED:")
    print(f"Name: {review.extracted_event.name}")
    print(f"Date: {review.extracted_event.event_date}")
    print(f"Guests: {review.extracted_event.expected_guests}")
    print(f"Budget: €{review.extracted_event.budget}")
    print(f"Confidence: {review.event_confidence*100:.0f}%")

    print("\n FIELD TRACEABILITY (Examples):")
    if "event_date" in review.field_extractions:
        date_field = review.field_extractions["event_date"]
        print(f"\n    event_date = {date_field.value}")
        print(f"Excerpt: \"{date_field.excerpt[:80]}...\"")
        print(f"Justification: {date_field.justification[:100]}...")

    if "budget" in review.field_extractions:
        budget_field = review.field_extractions["budget"]
        print(f"\n    budget = €{budget_field.value}")
        print(f"Excerpt: \"{budget_field.excerpt[:80]}...\"")
        print(f"Justification: {budget_field.justification[:100]}...")

    print("\n TASKS EXTRACTED:")
    for i, task_item in enumerate(review.extracted_tasks, 1):
        if task_item.decision_required:
            print(f"\n   Task {i}:  DECISION REQUIRED")
            print(f"Reason: {task_item.ambiguity_reason}")
            print(f"Excerpt: \"{task_item.excerpt}\"")
            print(f"Justification: {task_item.justification[:80]}...")
            for option in task_item.options:
                print(f"\n      {option.option_label}: {option.task.title}")
                print(f"{option.justification}")
        else:
            print(f"\n   Task {i}:  {task_item.main_task.title}")
            print(f"Priority: {task_item.main_task.priority.value}, Due: {task_item.main_task.due_date or 'TBD'}")
            print(f"Excerpt: \"{task_item.excerpt[:60]}...\"")
            print(f"Justification: {task_item.justification[:80]}...")

    print("\n NEEDS ATTENTION:")
    for item in review.needs_attention:
        print(f"{item}")

    print("\n PLANNER ACTIONS:")
    print("[ Approve All ] - Create event + all clear tasks + both music options")
    print("[ Edit & Approve ] - Modify data then create")
    print("[ Reject ] - Discard extraction, enter manually")

    return review


def example_planner_approval():
    """
    Example: Planner approves with edits.
    """

    print("\n" + "="*70)
    print("PLANNER APPROVAL")
    print("="*70)

    # Planner decides to:
    # 1. Approve event as-is
    # 2. Choose "DJ" option (not band)
    # 3. Bump budget to 25k (since it's available)

    action = ExtractionReviewAction(
        extraction_id="abc-123",
        action="edit",
        edited_event=CreateEventInput(
            name="10 Anos da Empresa + Aniversário João",  # Better name
            event_date="2026-01-17",
            event_type="corporate",
            venue_name=None,
            expected_guests=80,
            budget="25000.00",  # Changed: use full budget
            description="10 years company anniversary + João's birthday. Requires vegan options (new CEO)."
        ),
        edited_tasks=[
            CreateTaskInput(
                event_id=1,
                title="Send venue options to João",
                category="Venue",
                priority="high",
                status="todo",
                due_date="2025-10-25",
                assigned_to="planner"
            ),
            CreateTaskInput(
                event_id=1,
                title="Book DJ for event",  # Planner chose DJ
                category="Música",
                priority="medium",
                status="todo",
                description="João will decide between DJ and band - following up"
            ),
            CreateTaskInput(
                event_id=1,
                title="CRITICAL: Ensure vegan catering",
                category="Catering",
                priority="critical",
                status="todo",
                description="New CEO is vegan - CANNOT FAIL"
            ),
        ],
        notes="Changed budget to 25k since available. Chose DJ pending João's confirmation. Emphasized vegan requirement."
    )

    print("\n APPROVED WITH EDITS:")
    print(f"Event: {action.edited_event.name}")
    print(f"Budget: €{action.edited_event.budget} (changed from 20k to 25k)")
    print(f"Tasks: {len(action.edited_tasks)} tasks")
    print(f"Notes: {action.notes}")

    print("\n NOW CREATING IN DATABASE...")
    print("- Event created with ID: 123")
    print("- 3 tasks created")
    print("- Extraction marked as approved")

    return action


# ============================================================================
# UI MOCKUP
# ============================================================================

def show_ui_mockup():
    """Show what the UI would look like."""

    print("\n" + "="*70)
    print("UI MOCKUP: Extraction Review Screen")
    print("="*70)

    print("""

┌────────────────────────────────────────────────────────────────┐
│  Extraction Review: João's Corporate Event                   │
│                                                                │
│ Source: Phone call - 20 Oct 2025, 15:30                       │
│ Confidence: 87%                                              │
└────────────────────────────────────────────────────────────────┘

┌─ EVENT DETAILS ─────────────────────────────────────────────────┐
│                                                                 │
│ Name:  [Corporate event and birthday celebration          ]  │
│ Date:  [2026-01-17]   Confirmed by client                    │
│ Type:  [Corporate ▼]                                           │
│ Venue: [Not decided yet]                                     │
│ Guests: [80]  Calculated: 45 + 20 + 15                       │
│ Budget: [20000.00]  Client said 15k→20k→25k available        │
│                                                                 │
│ Description:                                                    │
│ [10 years of company + João's birthday. Requires vegan    ]  │
│ [options (new CEO - critical!).                           ]    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─ TASKS (3) ─────────────────────────────────────────────────────┐
│                                                                 │
│  Task 1: Send venue options to João                          │
│    Category: Venue | Priority: High | Due: 2025-10-25         │
│    [ Edit ] [ Remove ]                                          │
│                                                                 │
│  Task 2: Music Decision Required                             │
│    Client said: "não sei se DJ ou banda"                      │
│                                                                 │
│    Choose one or create both:                                  │
│    ○ Option A: Book DJ                                         │
│    ○ Option B: Book live band                                  │
│    ○ Create both options (client to decide later)             │
│                                                                 │
│  Task 3: CRITICAL - Ensure vegan catering                   │
│    Category: Catering | Priority: Critical                    │
│     New CEO is vegan - mentioned after call dropped          │
│    [ Edit ] [ Remove ]                                          │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─ ATTENTION ITEMS ───────────────────────────────────────────────┐
│                                                                 │
│  Budget: Client mentioned 15k→20k→25k. Picked conservative.  │
│  Date: Changed 3 times. Final: 2026-01-17.                   │
│  Music: Undecided between DJ/band. Need follow-up.           │
│  Vegan: CRITICAL requirement (new CEO).                      │
│  Guest count calculated from conversation.                   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─ ACTIONS ───────────────────────────────────────────────────────┐
│                                                                 │
│ [ Approve All]  [ Edit & Approve]  [ Reject & Manual]    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

    """)


if __name__ == "__main__":
    print("="*70)
    print("CAROLINE EXTRACTION REVIEW SYSTEM")
    print("="*70)

    # Show full workflow
    review = example_extraction_with_review()
    action = example_planner_approval()
    show_ui_mockup()

    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    print("""
This system solves ambiguity in two ways:

1. MULTIPLE OPTIONS:
   - When client says "DJ or banda", create BOTH as options
   - Planner chooses which one(s) to create
   - Or create both and mark one as "alternative"

2. REVIEW WORKFLOW:
   - All extractions go through planner review
   - Planner sees confidence scores + attention items
   - Can approve, edit, or reject
   - Nothing hits DB until approved

BENEFITS:
 Handles ambiguity gracefully
 Planner stays in control
 No bad data in DB
 Captures LLM uncertainty
 Education for planner (shows what was inferred)

NEXT STEPS:
1. Build review UI (frontend/templates/planner/review_extraction.html)
2. Add API endpoint: POST /api/extraction/review
3. Store pending extractions in DB (new table: extraction_reviews)
4. Add approval/edit/reject actions
    """)
