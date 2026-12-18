# EventFlow

An event-planning platform for independent planners, with an AI assistant that turns messy meeting notes and chat messages into structured events, tasks and guest lists.

**Stack:** Python, FastAPI, SQLAlchemy and Alembic, Jinja templates, Gradio, Pydantic, an LLM through LiteLLM (Groq), a Telegram bot, pytest.

> A working prototype built to learn how far an assistant can be trusted to write into a real database. It is not a production service, and the demo data is invented.

## The problem
A planner's work arrives as a stream of unstructured things: a voice note after a call, a forwarded email, "add Alex to the VIP table". Turning that into tasks, dates and guests by hand is slow, and an assistant that writes to the database directly gets things wrong in ways that are hard to see.

## How it works
```mermaid
flowchart LR
  P[Planner<br/>web, chat, Telegram] --> C[Caroline<br/>LLM assistant]
  C -->|free text| X[Structured extraction<br/>Pydantic schemas]
  X --> V{Valid?}
  V -- no --> Q[Ask a question<br/>or reject]
  V -- yes --> R[Review step<br/>proposed tasks and changes]
  R -->|planner approves| API[FastAPI<br/>events, guests, tasks, vendors]
  API --> DB[(SQLite or PostgreSQL)]
  DB --> UI[Planner dashboard<br/>client portal<br/>vendor marketplace]
```

**Principle: the model proposes, the planner approves.** The design goal is that Caroline does not write free text straight into the database. Her output has to fit a typed schema first (event types, dates, categories are closed lists), and proposals from meeting notes land in a review step (`TaskProposal`) before they change anything.

## What is in it
| Area | What it does | Where |
|---|---|---|
| Events and tasks | CRUD, categories, priorities, task templates | `backend/api/events.py`, `tasks.py` |
| Guests | Categories, plus-ones, per-guest RSVP token, check-in, CSV import | `backend/api/guests.py` |
| Planner web app | Register, login, dashboard, calendar, leads, meetings, finances | `backend/api/planner_web.py`, `frontend/templates/planner/` |
| Client portal | Token link for the client to follow their event | `backend/api/client_portal.py` |
| Vendor marketplace | Vendor profiles, availability, pricing packages, inquiries | `backend/api/vendor_web.py`, `vendors.py` |
| Caroline | Schemas for every tool the model can call, extraction, retry on bad JSON | `utils/caroline_schemas.py`, `utils/agent_chat_structured.py`, `utils/groq_retry.py` |
| Meetings to tasks | Notes in, proposed tasks and decisions out, reviewed before saving | `backend/models.py` (`Meeting`, `TaskProposal`) |
| Telegram | Notifications and a planner bot | `backend/services/notification_service.py`, `backend/telegram_bot_agent.py` |
| Data model | 27 tables, Alembic migrations | `backend/models.py`, `alembic/` |

## Run it
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # every key is optional
uvicorn backend.main:app --reload # API and planner web app on http://localhost:8000 (docs at /docs)
python frontend/app.py            # optional Gradio chat UI with Caroline on :7860 (needs GROQ_API_KEY)
```
Without an API key everything except Caroline works.

## Tests
```bash
pytest
```
19 tests run in process against a throwaway SQLite database: no server, no network, no keys. They cover event and guest validation, the RSVP token, registration and login (wrong password, weak password, duplicate email, terms), a protected dashboard, a check that passwords are stored hashed, and a check that no API key or bot token is in the repository.

## Decisions worth knowing about
- **Typed boundaries around the model.** Closed lists and validators sit between the LLM and the database, so a hallucinated category is rejected instead of saved.
- **Review before write.** Anything that comes out of free text is a proposal first.
- **No keys in code.** Everything secret comes from environment variables (`.env.example`). The test suite scans the repository for key patterns.
- **Optional AI.** The app starts and passes its tests with no model configured.

## Limits and honest notes
- Prototype: no production hardening, no rate limiting beyond a basic setup, and the planner login is meant to be tightened before any real use.
- `planner_web.py` is large and should be split into routers.
- Part of the interface text is in Portuguese, since the first planner it was built for works in Portuguese.
- Telegram, email and Zoom integrations need your own credentials and were only exercised in development.
- The sample data and the names in the placeholders are invented.

## License
MIT, see [LICENSE](LICENSE).

By Maria Luís Martins. More projects: [dominatedbycline.github.io](https://dominatedbycline.github.io) · [GitHub](https://github.com/marialu1) · [LinkedIn](https://www.linkedin.com/in/marialuismartins)
