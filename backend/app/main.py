"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .routes import router

settings = get_settings()

app = FastAPI(
    title="Automated Health Insurance Policy Verification & Risk Simulation API",
    description=(
        "Rule-based policy verification, step-by-step claim calculation, "
        "Python Z3 formal constraint verification, and hospitalization cost simulation."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def root():
    return {
        "service": "Health Insurance Verification & Risk Simulation API",
        "docs": "/docs",
        "health": "/api/health",
    }
