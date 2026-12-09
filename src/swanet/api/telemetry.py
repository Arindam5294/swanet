"""Telemetry ingestion endpoints."""

from __future__ import annotations
from typing import Annotated

from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from swanet.api.config import get_settings
from swanet.api.schemas import TelemetryIngest
from swanet.db.models import FieldRecord, TelemetryRecord, build_sessionmaker

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessionmaker = build_sessionmaker(engine)
    async with sessionmaker() as session:
        yield session


def build_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, echo=False, pool_size=5)


@router.post("", status_code=status.HTTP_201_CREATED)
async def ingest_telemetry(
    payload: TelemetryIngest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, object]:
    """Ingest a single telemetry point from a field sensor."""
    # Verify field exists
    field = await db.get(FieldRecord, payload.field_id)
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field {payload.field_id} not found",
        )

    record = TelemetryRecord(
        field_id=payload.field_id,
        ts=payload.ts,
        soil_moisture_pct=payload.soil_moisture_pct,
        air_temp_c=payload.air_temp_c,
        relative_humidity_pct=payload.relative_humidity_pct,
        solar_radiation_mj=payload.solar_radiation_mj,
        wind_speed_ms=payload.wind_speed_ms,
        precipitation_mm=payload.precipitation_mm or 0.0,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return {"id": record.id, "status": "ingested"}


@router.get("/{field_id}/latest")
async def latest_telemetry(
    field_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 10,
) -> list[dict[str, object]]:
    """Get latest telemetry for a field."""
    field = await db.get(FieldRecord, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")

    stmt = (
        select(TelemetryRecord)
        .where(TelemetryRecord.field_id == field_id)
        .order_by(TelemetryRecord.ts.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    records = result.scalars().all()

    return [
        {
            "id": r.id,
            "ts": r.ts.isoformat(),
            "soil_moisture_pct": r.soil_moisture_pct,
            "air_temp_c": r.air_temp_c,
            "relative_humidity_pct": r.relative_humidity_pct,
            "solar_radiation_mj": r.solar_radiation_mj,
            "wind_speed_ms": r.wind_speed_ms,
            "precipitation_mm": r.precipitation_mm,
        }
        for r in reversed(records)
    ]
