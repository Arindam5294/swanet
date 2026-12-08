"""Irrigation schedule generation endpoint."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from swanet.api.config import get_settings
from swanet.api.schemas import ScheduleRequest, ScheduleResponse, IrrigationEventResponse
from swanet.core.et0 import WeatherInput
from swanet.core.scheduler import (
    run_schedule,
    CropProperties,
    SoilProperties,
    CROP_CATALOG,
    SOIL_CATALOG,
)
from swanet.db.models import FieldRecord, TelemetryRecord, ScheduleRecord, build_sessionmaker

router = APIRouter(prefix="/schedule", tags=["schedule"])


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessionmaker = build_sessionmaker(engine)
    async with sessionmaker() as session:
        yield session


def build_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, echo=False, pool_size=5)


def _weather_from_telemetry(t: TelemetryRecord, latitude_deg: float) -> WeatherInput:
    return WeatherInput(
        air_temp_max=t.air_temp_c or 25.0,
        air_temp_min=(t.air_temp_c or 25.0) - 5.0,
        relative_humidity_max=t.relative_humidity_pct or 80.0,
        relative_humidity_min=(t.relative_humidity_pct or 80.0) - 30.0,
        solar_radiation=t.solar_radiation_mj or 20.0,
        wind_speed=t.wind_speed_ms or 2.0,
        elevation=100.0,
        latitude_deg=latitude_deg,
    )


@router.post("/generate", response_model=ScheduleResponse)
async def generate_schedule(
    payload: ScheduleRequest,
    db: AsyncSession = Depends(get_db),
) -> ScheduleResponse:
    """Generate irrigation schedule for a field."""
    field = await db.get(FieldRecord, payload.field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")

    # Get crop/soil properties
    crop = CROP_CATALOG.get(field.crop.lower())
    if not crop:
        raise HTTPException(status_code=400, detail=f"Unknown crop: {field.crop}")
    soil = SOIL_CATALOG.get(field.soil_type.lower())
    if not soil:
        raise HTTPException(status_code=400, detail=f"Unknown soil type: {field.soil_type}")

    # Fetch recent telemetry to build weather series
    stmt = (
        select(TelemetryRecord)
        .where(TelemetryRecord.field_id == field.id)
        .order_by(TelemetryRecord.ts.desc())
        .limit(payload.days_ahead)
    )
    result = await db.execute(stmt)
    telemetry = list(reversed(result.scalars().all()))

    if not telemetry:
        raise HTTPException(status_code=400, detail="No telemetry data for this field")

    # Build weather series (latitude passed via constructor — WeatherInput is frozen)
    weather_series = [
        _weather_from_telemetry(t, field.latitude) for t in telemetry
    ]

    # Run scheduler
    schedule = run_schedule(
        weather_series=weather_series,
        crop=crop,
        soil=soil,
        planting_date_iso=datetime.now().date().isoformat(),
        max_irrigation_per_event_mm=payload.max_irrigation_per_event_mm,
        irrigation_efficiency=payload.irrigation_efficiency,
    )

    # Persist events
    for ev in schedule.events:
        db.add(
            ScheduleRecord(
                field_id=field.id,
                day_index=ev.day_index,
                amount_mm=ev.amount_mm,
                reason=ev.reason,
            )
        )
    await db.commit()

    return ScheduleResponse(
        events=[
            IrrigationEventResponse(
                day_index=ev.day_index,
                date_iso=ev.date_iso,
                amount_mm=ev.amount_mm,
                reason=ev.reason,
                depletion_before_mm=ev.depletion_before_mm,
                soil_moisture_before=ev.soil_moisture_before,
            )
            for ev in schedule.events
        ],
        summary=schedule.summary(),
    )
