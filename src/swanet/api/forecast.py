"""ET0 forecast endpoint."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from swanet.api.config import get_settings
from swanet.api.schemas import ForecastRequest, ForecastResponse
from swanet.core.et0 import WeatherInput, calculate_et0
from swanet.core.scheduler import CROP_CATALOG, SOIL_CATALOG
from swanet.ml.et0_forecast import forecast_et0
from swanet.db.models import FieldRecord, TelemetryRecord, ForecastRecord, build_sessionmaker

router = APIRouter(prefix="/forecast", tags=["forecast"])


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessionmaker = build_sessionmaker(engine)
    async with sessionmaker() as session:
        yield session


def build_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, echo=False, pool_size=5)


def _weather_from_telemetry(t: TelemetryRecord) -> WeatherInput:
    return WeatherInput(
        air_temp_max=t.air_temp_c or 25.0,
        air_temp_min=(t.air_temp_c or 25.0) - 5.0,
        relative_humidity_max=t.relative_humidity_pct or 80.0,
        relative_humidity_min=(t.relative_humidity_pct or 80.0) - 30.0,
        solar_radiation=t.solar_radiation_mj or 20.0,
        wind_speed=t.wind_speed_ms or 2.0,
        elevation=100.0,
        latitude_deg=0.0,
    )


@router.post("/generate", response_model=ForecastResponse)
async def generate_forecast(
    payload: ForecastRequest,
    db: AsyncSession = Depends(get_db),
) -> ForecastResponse:
    """Generate 7-day ET0 forecast for a field."""
    field = await db.get(FieldRecord, payload.field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")

    # Fetch historical telemetry
    stmt = (
        select(TelemetryRecord)
        .where(TelemetryRecord.field_id == field.id)
        .order_by(TelemetryRecord.ts.desc())
        .limit(30)
    )
    result = await db.execute(stmt)
    telemetry = list(reversed(result.scalars().all()))

    if len(telemetry) < 8:
        raise HTTPException(status_code=400, detail="Need at least 8 days of telemetry for forecast")

    # Build ET0 history
    et0_history = []
    days = []
    for t in telemetry:
        w = _weather_from_telemetry(t)
        w.latitude_deg = field.latitude
        et0 = calculate_et0(w)
        et0_history.append(et0)
        days.append(t.ts.timetuple().tm_yday)

    # Forecast
    result = forecast_et0(et0_history, payload.horizon_days, days)

    # Persist
    db.add(
        ForecastRecord(
            field_id=field.id,
            generated_at=datetime.now(),
            horizon_days=payload.horizon_days,
            values_json=result.to_dict().__str__(),
        )
    )
    await db.commit()

    return ForecastResponse(
        days_ahead=result.days_ahead,
        et0_forecast_mm=result.et0_forecast_mm,
        confidence_lower=result.confidence_lower,
        confidence_upper=result.confidence_upper,
        method=result.method,
    )
