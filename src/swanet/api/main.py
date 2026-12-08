"""SwanET FastAPI application."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from swanet.api import et0_routes, fields, forecast, schedule, telemetry
from swanet.api.config import get_settings
from swanet.db.models import build_engine, build_sessionmaker, init_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessionmaker = build_sessionmaker(engine)
    await init_db(engine, sessionmaker)
    yield
    await engine.dispose()


app = FastAPI(
    title="SwanET API",
    description="Precision Irrigation Intelligence Engine — FAO-56 ET0, scheduling, forecasting",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(fields.router)
app.include_router(telemetry.router)
app.include_router(et0_routes.router)
app.include_router(schedule.router)
app.include_router(forecast.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "SwanET",
        "description": "Precision Irrigation Intelligence Engine",
        "version": "0.1.0",
        "docs": "/docs",
    }
