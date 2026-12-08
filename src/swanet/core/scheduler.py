"""Irrigation scheduling engine based on soil water balance.

Implements a daily soil water balance model (FAO-56, Chapter 8) to
determine when and how much to irrigate, using the SWB (Soil Water
Budget) approach:

    D_i = D_{i-1} - (P_i - RO_i) - I_i - CR_i + ET_c_i

Where:
    D_i   = root zone depletion at end of day i (mm)
    P_i   = precipitation on day i (mm)
    RO_i  = runoff on day i (mm)
    I_i   = net irrigation depth on day i (mm)
    CR_i  = capillary rise (mm, treated as additional water)
    ET_c_i= crop evapotranspiration on day i (mm)

Irrigation is triggered when D_i reaches the readily available water
(RAW). We recommend refilling to field capacity.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum

from .et0 import WeatherInput, calculate_et0


class CropStage(Enum):
    """Growth stages for crop coefficient (Kc) adjustment."""

    INITIAL = "initial"
    DEVELOPMENT = "development"
    MID = "mid"
    LATE = "late"


@dataclass(frozen=True)
class CropProperties:
    """Crop parameters needed for scheduling."""

    crop_name: str
    rooting_depth_m: float  # effective rooting depth (m)
    depletion_fraction: float  # p (0..1), fraction of TAW usable
    kc_initial: float
    kc_mid: float
    kc_end: float
    # Stage lengths in days
    len_initial: int
    len_development: int
    len_mid: int
    len_late: int


@dataclass(frozen=True)
class SoilProperties:
    """Soil hydraulic properties."""

    soil_type: str
    field_capacity_m3_m3: float  # theta_FC
    wilting_point_m3_m3: float  # theta_WP
    # Available water capacity is computed from the above


# FAO-56 (Ch. 11) representative crop parameters keyed by name.
CROP_CATALOG: dict[str, CropProperties] = {
    "maize": CropProperties("maize", 1.0, 0.55, 0.30, 1.20, 0.35, 20, 35, 40, 30),
    "wheat": CropProperties("wheat", 1.2, 0.55, 0.30, 1.15, 0.40, 30, 50, 60, 40),
    "rice": CropProperties("rice", 0.6, 0.20, 1.05, 1.20, 0.75, 25, 35, 45, 30),
    "soybean": CropProperties("soybean", 0.9, 0.50, 0.40, 1.15, 0.50, 20, 30, 40, 25),
    "tomato": CropProperties("tomato", 0.7, 0.40, 0.60, 1.15, 0.80, 30, 40, 40, 25),
    "cotton": CropProperties("cotton", 1.0, 0.65, 0.35, 1.20, 0.70, 30, 50, 60, 55),
    "potato": CropProperties("potato", 0.5, 0.35, 0.50, 1.15, 0.75, 25, 30, 45, 30),
}

# Representative soil hydraulic properties (FAO-56, Table 19).
SOIL_CATALOG: dict[str, SoilProperties] = {
    "sand": SoilProperties("sand", 0.12, 0.05),
    "loamy sand": SoilProperties("loamy sand", 0.16, 0.07),
    "sandy loam": SoilProperties("sandy loam", 0.22, 0.10),
    "loam": SoilProperties("loam", 0.27, 0.12),
    "silt loam": SoilProperties("silt loam", 0.32, 0.15),
    "clay loam": SoilProperties("clay loam", 0.36, 0.19),
    "clay": SoilProperties("clay", 0.45, 0.28),
}


@dataclass
class IrrigationEvent:
    """A recommended irrigation action."""

    day_index: int
    date_iso: str
    amount_mm: float
    reason: str
    depletion_before_mm: float
    soil_moisture_before: float  # fraction of TAW remaining


@dataclass
class ScheduleResult:
    """Result of running the scheduler."""

    events: list[IrrigationEvent] = field(default_factory=list)
    daily_depletion_mm: list[float] = field(default_factory=list)
    daily_et_c_mm: list[float] = field(default_factory=list)
    total_water_applied_mm: float = 0.0
    crop_evapotranspiration_total_mm: float = 0.0

    def summary(self) -> dict[str, object]:
        return {
            "num_events": len(self.events),
            "total_water_applied_mm": round(self.total_water_applied_mm, 2),
            "crop_et_total_mm": round(self.crop_evapotranspiration_total_mm, 2),
            "efficiency": round(
                self.crop_evapotranspiration_total_mm / self.total_water_applied_mm, 3
            )
            if self.total_water_applied_mm > 0
            else 0.0,
        }


def _crop_coefficient(
    crop: CropProperties,
    days_since_planting: int,
    kc_stress: float = 1.0,
) -> float:
    """Determine crop coefficient Kc for a given day (FAO-56 Ch. 6).

    Uses piecewise linear interpolation across growth stages.
    """
    if days_since_planting < 0:
        return crop.kc_initial

    # Find stage boundaries (cumulative days)
    t_initial_end = crop.len_initial
    t_development_end = t_initial_end + crop.len_development
    t_mid_end = t_development_end + crop.len_mid
    t_total = t_mid_end + crop.len_late

    if days_since_planting < t_initial_end:
        return crop.kc_initial
    if days_since_planting < t_development_end:
        # Linear interpolation from Kc_initial -> Kc_mid
        progress = (days_since_planting - t_initial_end) / crop.len_development
        return crop.kc_initial + progress * (crop.kc_mid - crop.kc_initial)
    if days_since_planting < t_mid_end:
        return crop.kc_mid
    if days_since_planting < t_total:
        progress = (days_since_planting - t_mid_end) / crop.len_late
        return crop.kc_mid - progress * (crop.kc_mid - crop.kc_end)
    return crop.kc_end


def _total_available_water(soil: SoilProperties, rooting_depth_m: float) -> float:
    """Total available water (TAW) in mm (FAO-56, Eq. 82)."""
    # Convert volumetric water content to depth
    taw = (soil.field_capacity_m3_m3 - soil.wilting_point_m3_m3) * rooting_depth_m * 1000.0
    return max(0.0, taw)


def _readily_available_water(taw: float, depletion_fraction: float) -> float:
    """Readily available water (RAW) in mm (FAO-56, Eq. 83)."""
    return taw * depletion_fraction


def _effective_rainfall(precipitation_mm: float, max_effective: float = 25.0) -> float:
    """Convert total precipitation to effective rainfall.

    Simplified USDA SCS approach, capped at a per-day maximum.
    """
    if precipitation_mm <= 0:
        return 0.0
    return min(precipitation_mm, max_effective)


def run_schedule(
    *,
    weather_series: Sequence[WeatherInput],
    crop: CropProperties,
    soil: SoilProperties,
    planting_date_iso: str,
    max_irrigation_per_event_mm: float = 50.0,
    irrigation_efficiency: float = 0.9,
    days_offset: int = 0,
) -> ScheduleResult:
    """Run the daily scheduling simulation for a grow season.

    Args:
        weather_series: Daily weather inputs in chronological order.
        crop: Crop parameters influencing Kc and rooting depth.
        soil: Soil water-holding characteristics.
        planting_date_iso: ISO date of planting (start of simulation).
        max_irrigation_per_event_mm: Cap on a single irrigation depth.
        irrigation_efficiency: Fraction of applied water that stays in
            the root zone (0-1).
        days_offset: Offset for agriculture day-of-year if needed.

    Returns:
        ScheduleResult summarizing irrigation recommendations.
    """
    if irrigation_efficiency <= 0 or irrigation_efficiency > 1:
        msg = "irrigation_efficiency must be in (0, 1]"
        raise ValueError(msg)
    if max_irrigation_per_event_mm <= 0:
        msg = "max_irrigation_per_event_mm must be positive"
        raise ValueError(msg)

    result = ScheduleResult()

    if not weather_series:
        return result

    taw = _total_available_water(soil, crop.rooting_depth_m)
    raw = _readily_available_water(taw, crop.depletion_fraction)

    depletion_mm = 0.0  # start at field capacity
    total_applied = 0.0

    for i, weather in enumerate(weather_series):
        # Crop ET (FAO-56 Eq. 70): ETc = Kc * ET0
        et0 = calculate_et0(weather, day_of_year=(i + 1 + days_offset) % 366 + 1)
        kc = _crop_coefficient(crop, i)

        # Stress reduction if depletion is beyond RAW
        stress_factor = 1.0
        if depletion_mm > raw and taw > 0:
            stress_factor = max(0.0, 1.0 - (depletion_mm - raw) / (taw - raw))

        et_c = et0 * kc * stress_factor

        # Precipitation (with runoff reduction)
        precip = getattr(weather, "precipitation_mm", 0.0)
        effective_precip = _effective_rainfall(precip)

        # Update depletion (FAO-56 Eq. 85)
        depletion_mm = max(0.0, depletion_mm - effective_precip + et_c)

        # Irrigation trigger
        if depletion_mm >= raw:
            amount = min(max_irrigation_per_event_mm, depletion_mm / irrigation_efficiency)
            event = IrrigationEvent(
                day_index=i,
                date_iso=f"d{i}",
                amount_mm=round(amount, 1),
                reason=f"Depletion {depletion_mm:.1f}mm >= RAW {raw:.1f}mm",
                depletion_before_mm=round(depletion_mm, 1),
                soil_moisture_before=round(max(0.0, 1.0 - depletion_mm / taw), 3),
            )
            result.events.append(event)
            total_applied += amount
            depletion_mm = max(0.0, depletion_mm - amount * irrigation_efficiency)

        result.daily_depletion_mm.append(round(depletion_mm, 2))
        result.daily_et_c_mm.append(round(et_c, 2))
        result.crop_evapotranspiration_total_mm += et_c

    result.total_water_applied_mm = total_applied
    result.crop_evapotranspiration_total_mm = round(result.crop_evapotranspiration_total_mm, 2)
    return result
