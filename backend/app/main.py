"""Main FastAPI application."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from app.api.v1 import api_router
from app.core.config import settings
from app.db.session import (
    check_database_connection,
    close_database_connection,
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Starting Healthcare AI Agent API...")

    yield

    print("Shutting down Healthcare AI Agent API...")

    await close_database_connection()


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Multi-Agent Healthcare AI Platform "
        "for Patients, Doctors and Hospitals"
    ),
    version="0.1.0",
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# Serve frontend static files (HTML dashboards)
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend")
if os.path.exists(frontend_path):
    app.mount("/frontend", StaticFiles(directory=frontend_path, html=True), name="frontend")


@app.get("/")
async def root():

    return {
        "message": "Welcome to Healthcare AI Agent Platform",
        "application": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "version": "0.1.0",
    }


@app.get("/health")
async def health_check():

    return {
        "status": "ok",
        "service": "Healthcare AI Agent API",
    }


@app.get("/health/ready")
async def readiness_check():

    try:

        await check_database_connection()

        return {
            "status": "ready",
            "api": "available",
            "database": "connected",
        }

    except Exception as exc:

        print(f"Database health check failed: {exc}")

        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "database": "unavailable",
            },
        )