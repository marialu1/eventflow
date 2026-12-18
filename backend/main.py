"""EventFlow - Event Planning Platform API."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from pathlib import Path
import os
import secrets
import threading
import logging
from backend import models
from backend.database import engine
from backend.api import events, guests, vendors, tasks, validation, sharing, client_collaboration, monitoring, availability, vendor_web, planner_web, client_portal

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create database tables
models.Base.metadata.create_all(bind=engine)

# Initialize FastAPI app
app = FastAPI(
    title="EventFlow API",
    description="Professional event planning platform API with automatic validation",
    version="0.4.0"
)

# Session middleware (required for web UI)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET") or secrets.token_urlsafe(32)
)

# CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files (path relative to project root)
STATIC_DIR = Path(__file__).parent.parent / "frontend" / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include routers
app.include_router(events.router)
app.include_router(guests.router)
app.include_router(vendors.router)
app.include_router(tasks.router)
app.include_router(validation.router, tags=["Event Validation"])
app.include_router(sharing.router, tags=["Event Sharing"])
app.include_router(client_collaboration.router, tags=["Client Collaboration"])
app.include_router(monitoring.router, tags=["Monitoring"])
app.include_router(availability.router, tags=["Vendor Availability"])
app.include_router(vendor_web.router)  # Vendor Web UI
app.include_router(planner_web.router)  # Planner Web UI
app.include_router(client_portal.router)  # Client Portal UI


@app.get("/")
def root():
    """API root endpoint."""
    return {
        "message": "EventFlow API",
        "version": "0.1.0",
        "docs": "/docs",
        "status": "running"
    }


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.on_event("startup")
async def startup_event():
    """Start Caroline Telegram bot in background thread."""
    try:
        from utils.caroline_bot import start_caroline_bot
        bot_thread = threading.Thread(target=start_caroline_bot, daemon=True)
        bot_thread.start()
        logger.info("Caroline Telegram bot started in background")
    except ImportError as e:
        logger.warning(f"Caroline bot dependencies not installed: {e}")
        logger.info("To enable Caroline bot: pip install python-telegram-bot")
    except Exception as e:
        logger.warning(f"Caroline bot could not start: {e}")
