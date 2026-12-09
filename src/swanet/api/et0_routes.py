"""ET0 calculation endpoint."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from swanet.api.config import get_settings
from swanet.api.schemas import ET0Response, WeatherInputSchema
from swanet.core.et0 import WeatherInput, calculate_et0
from swanet.db.models import build_sessionmaker

router = APIRouter(prefix="/et0", tags=["et0"])


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessionmaker = build_sessionmaker(engine)
    async with sessionmaker() as session:
        yield session


def build_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, echo=False, pool_size=5)


@router.post("/calculate", response_model=ET0Response)
async def calculate_et0_endpoint(
    payload: WeatherInputSchema,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ET0Response:
    """Calculate reference evapotranspiration (ET0) using FAO-56 Penman-Monteith."""
    weather = WeatherInput(
        air_temp_max=payload.air_temp_max,
        air_temp_min=payload.air_temp_min,
        relative_humidity_max=payload.relative_humidity_max,
        relative_humidity_min=payload.relative_humidity_min,
        solar_radiation=payload.solar_radiation,
        wind_speed=payload.wind_speed,
        elevation=payload.elevation,
        latitude_deg=payload.latitude_deg,
    )

    try:
        et0 = calculate_et0(weather)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    return ET0Response(et0_mm_day=round(et0, 2), inputs=payload)
