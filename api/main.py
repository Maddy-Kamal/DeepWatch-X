# =============================================================
# DeepWatch-Pro — api/main.py
# Module 6: FastAPI Application Entry Point
# =============================================================
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import sys, os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api.routes import router
import config


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=" * 55)
    print("  DeepWatch-Pro API - Starting Up")
    print(f"  Docs available at: http://{config.API_HOST}:{config.API_PORT}/docs")
    print("=" * 55)
    yield
    print("\n[API] DeepWatch-Pro API shutting down.")


app = FastAPI(
    title       = "DeepWatch-Pro API",
    description = (
        "REST API for the DeepWatch-Pro AI-Based Intelligent Surveillance System. "
        "Provides endpoints for alert logging, session management, and live status. "
        "Built with FastAPI, YOLOv8, SQLite."
    ),
    version     = "1.0.0",
    lifespan    = lifespan,
    docs_url    = "/docs",
    redoc_url   = "/redoc"
)

CORS_ALLOW_ORIGINS = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins  = CORS_ALLOW_ORIGINS,
    allow_methods  = ["*"],
    allow_headers  = ["*"],
)

app.include_router(router, prefix="/api/v1")
