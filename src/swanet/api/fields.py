"""Field management endpoints."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from swanet.api.config import get_settings
from swanet.api.schemas import FieldCreate, FieldResponse
from swanet.db.models import FieldRecord, build_sessionmaker

router = APIRouter(prefix="/fields", tags=["fields"])


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    settings = get_settings()
    engine = build_engine(settings.database_url)
    sessionmaker = build_sessionmaker(engine)
    async with sessionmaker() as session:
        yield session


def build_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, echo=False, pool_size=5)


@router.post("", response_model=FieldResponse, status_code=status.HTTP_201_CREATED)
async def create_field(
    payload: FieldCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FieldRecord:
    """Register a new field for monitoring."""
    field = FieldRecord(
        name=payload.name,
        crop=payload.crop,
        soil_type=payload.soil_type,
        latitude=payload.latitude,
        longitude=payload.longitude,
        area_ha=payload.area_ha,
    )
    db.add(field)
    await db.commit()
    await db.refresh(field)
    return field


@router.get("", response_model=list[FieldResponse])
async def list_fields(db: Annotated[AsyncSession, Depends(get_db)]) -> list[FieldRecord]:
    """List all registered fields."""
    stmt = select(FieldRecord).order_by(FieldRecord.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{field_id}", response_model=FieldResponse)
async def get_field(field_id: int, db: Annotated[AsyncSession, Depends(get_db)]) -> FieldRecord:
    """Get a single field by ID."""
    field = await db.get(FieldRecord, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    return field
