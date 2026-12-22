"""
FastAPI application entry point.

Run with:
    uvicorn api.main:app --reload --port 8000

API docs available at:
    http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from api.routes import emails, approvals, fte

app = FastAPI(
    title="Autonomous Email Agent API",
    description="Human-in-the-loop email processing system with FTE savings tracking.",
    version="1.0.0",
)

# CORS — allow Streamlit dashboard and any frontend to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route groups
app.include_router(emails.router)
app.include_router(approvals.router)
app.include_router(fte.router)


@app.get("/health")
def health_check():
    """Simple liveness probe for Docker / Railway."""
    return {"status": "ok", "service": "email-agent-api"}


@app.on_event("startup")
async def startup_event():
    logger.info("Email Agent API starting up")
