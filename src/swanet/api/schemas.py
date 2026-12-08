"""Pydantic schemas for API requests/responses."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class WeatherInputSchema(BaseModel):
    """Weather data for ET0 calculation."""

    air_temp_max: float = Field(..., description="Max air temperature (°C)")
    air_temp_min: float = Field(..., description="Min air temperature (°C)")
    relative_humidity_max: float = Field(..., ge=0, le=100, description="Max RH (%)")
    relative_humidity_min: float = Field(..., ge=0, le=100, description="Min RH (%)")
    solar_radiation: float = Field(..., ge=0, description="Solar radiation (MJ m⁻² day⁻¹)")
    wind_speed: float = Field(..., ge=0, description="Wind speed at 2m (m/s)")
    elevation: float = Field(default=100.0, description="Elevation (m)")
    latitude_deg: float = Field(default=20.0, ge=-90, le=90, description="Latitude (deg)")
    precipitation_mm: float = Field(default=0.0, ge=0, description="Precipitation (mm)")

    @field_validator("air_temp_max")
    @classmethod
    def check_temp(cls, v: float, info: ValidationInfo) -> float:
        if info.data.get("air_temp_min") is not None and v < info.data["air_temp_min"]:
            raise ValueError("air_temp_max must be >= air_temp_min")
        return v


class TelemetryIngest(BaseModel):
    """Single telemetry point from a field sensor."""

    field_id: int
    ts: datetime
    soil_moisture_pct: Optional[float] = Field(None, ge=0, le=100)
    air_temp_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = Field(None, ge=0, le=100)
    solar_radiation_mj: Optional[float] = Field(None, ge=0)
    wind_speed_ms: Optional[float] = Field(None, ge=0)
    precipitation_mm: Optional[float] = Field(None, ge=0)


class FieldCreate(BaseModel):
    """Create a new field."""

    name: str = Field(..., min_length=1, max_length=128)
    crop: str = Field(..., min_length=1, max_length=64)
    soil_type: str = Field(..., min_length=1, max_length=64)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    area_ha: float = Field(..., gt=0)


class FieldResponse(BaseModel):
    """Field with ID."""

    id: int
    name: str
    crop: str
    soil_type: str
    latitude: float
    longitude: float
    area_ha: float
    created_at: datetime

    model_config = {"from_attributes": True}


class ET0Response(BaseModel):
    """ET0 calculation result."""

    et0_mm_day: float
    inputs: WeatherInputSchema


class ScheduleRequest(BaseModel):
    """Request to generate irrigation schedule."""

    field_id: int
    max_irrigation_per_event_mm: float = Field(default=50.0, gt=0)
    irrigation_efficiency: float = Field(default=0.9, gt=0, le=1)
    days_ahead: int = Field(default=30, gt=0, le=365)


class IrrigationEventResponse(BaseModel):
    """Single irrigation event."""

    day_index: int
    date_iso: str
    amount_mm: float
    reason: str
    depletion_before_mm: float
    soil_moisture_before: float


class ScheduleResponse(BaseModel):
    """Full schedule response."""

    events: list[IrrigationEventResponse]
    summary: dict[str, object]


class ForecastRequest(BaseModel):
    """Request ET0 forecast."""

    field_id: int
    horizon_days: int = Field(default=7, gt=0, le=30)


class ForecastResponse(BaseModel):
    """ET0 forecast response."""

    days_ahead: list[int]
    et0_forecast_mm: list[float]
    confidence_lower: list[float]
    confidence_upper: list[float]
    method: str
