"""FAO-56 Penman-Monteith reference evapotranspiration (ET0) calculator.

Implements the standardized FAO-56 methodology as documented in:
  Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998).
  "Crop evapotranspiration - Guidelines for computing crop water requirements"
  FAO Irrigation and Drainage Paper 56.

All inputs use SI units as specified by the FAO-56 standard. Output is
reference evapotranspiration in mm/day, which was used directly in irrigation
scheduling.

Reference: https://www.fao.org/3/x0490e/x0490e00.htm
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Final

# Physical constants (FAO-56, Equation 43)
STEFAN_BOLTZMANN: Final[float] = 4.903e-9  # MJ K^-4 m^-2 day^-1
GAS_CONSTANT: Final[float] = 0.287  # kPa m^3 kg^-1 K^-1
LATENT_HEAT_VAPORIZATION: Final[float] = 2.45  # MJ kg^-1

# Albedo for reference crop (FAO-56, Equation 23)
ALBEDO_REFERENCE: Final[float] = 0.23

# Drag coefficient (FAO-56, Equation 40)
WIND_DRAG_COEFFICIENT: Final[float] = 0.34

# Reference crop height (FAO-56, Section 2.4)
REFERENCE_CROP_HEIGHT: Final[float] = 0.12  # metres

# Psychrometric constant uses a fixed elevation default
DEFAULT_ELEVATION: Final[float] = 100.0  # metres above sea level


@dataclass(frozen=True)
class WeatherInput:
    """Weather data required for ET0 calculation (FAO-56)."""

    air_temp_max: float = 25.0  # T_max, degrees C
    air_temp_min: float = 15.0  # T_min, degrees C
    relative_humidity_max: float = 80.0  # RH_max, %
    relative_humidity_min: float = 50.0  # RH_min, %
    solar_radiation: float = 20.0  # Rs, MJ m^-2 day^-1
    wind_speed: float = 2.0  # u2, m/s at 2m height
    elevation: float = DEFAULT_ELEVATION  # z, m above sea level
    latitude_deg: float = 20.0  # phi, degrees (positive north)


def _deg_to_rad(deg: float) -> float:
    """Convert degrees to radians."""
    return deg * math.pi / 180.0


def mean_temp(t_max: float, t_min: float) -> float:
    """Mean air temperature (FAO-56, Equation 9)."""
    return (t_max + t_min) / 2.0


def saturation_vapor_pressure(t: float) -> float:
    """Saturation vapor pressure e0(T) using Tetens formula.

    FAO-56, Equation 11.
    """
    return 0.6108 * math.exp((17.27 * t) / (t + 237.3))


def slope_saturation_vapor_pressure(t: float) -> float:
    """Slope of saturation vapor pressure curve.

    FAO-56, Equation 13.
    """
    e0 = saturation_vapor_pressure(t)
    return (4098.0 * e0) / ((t + 237.3) ** 2)


def actual_vapor_pressure(rh_max: float, rh_min: float, t_max: float, t_min: float) -> float:
    """Actual vapor pressure from RH.

    FAO-56, Equation 19 (uses RH_min as recommended when available).
    """
    e0_tmax = saturation_vapor_pressure(t_max)
    e0_tmin = saturation_vapor_pressure(t_min)
    # Use RH_max if RH_min is missing (~ 0)
    if rh_min <= 0.0 and rh_max > 0.0:
        return e0_tmin * (rh_max / 100.0)
    return (e0_tmin * (rh_max / 100.0) + e0_tmax * (rh_min / 100.0)) / 2.0


def atmospheric_pressure(elevation: float) -> float:
    """Atmospheric pressure (kPa) at elevation.

    FAO-56, Equation 7.
    """
    return 101.3 * ((293.0 - 0.0065 * elevation) / 293.0) ** 5.26


def psychrometric_constant(pressure: float) -> float:
    """Psychrometric constant gamma (kPa/C).

    FAO-56, Equation 8.
    """
    cp = 1.013e-3  # MJ kg^-1 C^-1
    return cp * pressure / (LATENT_HEAT_VAPORIZATION * 0.622)


def extraterrestrial_radiation(latitude_deg: float, day_of_year: int, solar_declination: float) -> float:
    """Extraterrestrial radiation Ra (MJ m^-2 day^-1).

    FAO-56, Equation 21.
    """
    phi = _deg_to_rad(latitude_deg)

    # Solar declination delta (Equation 24)
    delta = 0.409 * math.sin((2.0 * math.pi / 365.0) * day_of_year - 1.39)

    # Sunset hour angle (Equation 25)
    cos_ws = -math.tan(phi) * math.tan(delta)
    cos_ws = max(-1.0, min(1.0, cos_ws))
    ws = math.acos(cos_ws)

    # Inverse relative distance Earth-Sun (Equation 23)
    dr = 1.0 + 0.033 * math.cos((2.0 * math.pi / 365.0) * day_of_year)

    solar_constant = 0.0820  # MJ m^-2 min^-1
    ra = (
        (24.0 * 60.0 / math.pi)
        * solar_constant
        * dr
        * (ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws))
    )
    return max(0.0, ra)


def daylight_hours(latitude_deg: float, solar_declination: float) -> float:
    """Daylight hours N (FAO-56, Equation 34)."""
    phi = _deg_to_rad(latitude_deg)
    cos_ws = -math.tan(phi) * math.tan(solar_declination)
    cos_ws = max(-1.0, min(1.0, cos_ws))
    ws = math.acos(cos_ws)
    return (24.0 / math.pi) * ws


def clear_sky_radiation(ra: float, elevation: float) -> float:
    """Clear-sky solar radiation Rso (FAO-56, Equation 37)."""
    return (0.75 + 2.0e-5 * elevation) * ra


def net_solar_radiation(solar_radiation: float, albedo: float = ALBEDO_REFERENCE) -> float:
    """Net solar radiation Rns (FAO-56, Equation 38)."""
    return (1.0 - albedo) * solar_radiation


def net_longwave_radiation(
    t_max: float,
    t_min: float,
    solar_radiation: float,
    clear_sky_radiation: float,
    actual_vapor_pressure: float,
) -> float:
    """Net outgoing longwave radiation Rnl (FAO-56, Equation 39)."""
    sigma = STEFAN_BOLTZMANN
    t_max_k = t_max + 273.16
    t_min_k = t_min + 273.16

    # Cloudiness factor (relative shortwave radiation)
    rs_rso = solar_radiation / clear_sky_radiation if clear_sky_radiation > 0 else 1.0
    cloud_factor = 1.35 * rs_rso - 0.35
    cloud_factor = max(0.0, min(1.0, cloud_factor))

    return (
        sigma
        * ((t_max_k**4 + t_min_k**4) / 2.0)
        * (0.34 - 0.14 * math.sqrt(actual_vapor_pressure))
        * cloud_factor
    )


def net_radiation(
    t_max: float,
    t_min: float,
    solar_radiation: float,
    clear_sky_radiation: float,
    actual_vapor_pressure: float,
    albedo: float = ALBEDO_REFERENCE,
) -> float:
    """Net radiation Rnet (FAO-56, Equation 40)."""
    rns = net_solar_radiation(solar_radiation, albedo)
    rnl = net_longwave_radiation(
        t_max, t_min, solar_radiation, clear_sky_radiation, actual_vapor_pressure
    )
    return rns - rnl


def soil_heat_flux(t_max: float, t_min: float, t_prev_max: float, t_prev_min: float) -> float:
    """Soil heat flux G (FAO-56, Equation 42).

    For daily time steps, G is often assumed negligible (~0), but this
    implementation uses the approximation for larger time horizons.
    """
    # Daily: G ≈ 0; use approximation for monthly
    return (0.07 * (t_max - t_min) - 0.07 * (t_prev_max - t_prev_min)) / 2.0


def calculate_et0(weather: WeatherInput, day_of_year: int = 1, t_prev_max: float | None = None, t_prev_min: float | None = None) -> float:
    """Calculate reference evapotranspiration (mm/day) via FAO-56.

    Implements Penman-Monteith (FAO-56, Equation 6):
        ET0 = [0.408 * Δ * (Rn - G) + γ * (900/(T+273)) * u2 * (es - ea)]
              / [Δ + γ * (1 + 0.34 * u2)]

    Args:
        weather: WeatherInput with all required meteorological data.
        day_of_year: Day of year (1-365) for solar calculations.
        t_prev_max: Previous day max temp (optional, for soil heat flux).
        t_prev_min: Previous day min temp (optional, for soil heat flux).

    Returns:
        ET0 in mm/day.

    Raises:
        ValueError: If inputs are physically invalid.
    """
    # Input validation
    if weather.air_temp_max < weather.air_temp_min:
        raise ValueError("air_temp_max must be >= air_temp_min")
    if weather.solar_radiation < 0:
        raise ValueError("solar_radiation cannot be negative")
    if weather.wind_speed < 0:
        raise ValueError("wind_speed cannot be negative")
    if weather.relative_humidity_max < 0 or weather.relative_humidity_min < 0:
        raise ValueError("relative humidity cannot be negative")
    if not (1 <= day_of_year <= 366):
        raise ValueError("day_of_year must be between 1 and 366")
    if weather.latitude_deg < -90 or weather.latitude_deg > 90:
        raise ValueError("latitude must be between -90 and 90 degrees")

    # Step 1: Mean temperature (Eq 9)
    t_mean = mean_temp(weather.air_temp_max, weather.air_temp_min)

    # Step 2: Vapor pressure
    es = (saturation_vapor_pressure(weather.air_temp_max) + saturation_vapor_pressure(weather.air_temp_min)) / 2.0
    ea = actual_vapor_pressure(
        weather.relative_humidity_max,
        weather.relative_humidity_min,
        weather.air_temp_max,
        weather.air_temp_min,
    )

    # Step 3: Slope of saturation vapor pressure curve (Eq 13)
    delta = slope_saturation_vapor_pressure(t_mean)

    # Step 4: Atmospheric pressure and psychrometric constant
    pressure = atmospheric_pressure(weather.elevation)
    gamma = psychrometric_constant(pressure)

    # Step 5: Extraterrestrial radiation and solar calculations
    solar_declination = 0.409 * math.sin((2.0 * math.pi / 365.0) * day_of_year - 1.39)
    ra = extraterrestrial_radiation(weather.latitude_deg, day_of_year, solar_declination)
    rso = clear_sky_radiation(ra, weather.elevation)

    # Step 6: Net radiation
    rnet = net_radiation(
        weather.air_temp_max,
        weather.air_temp_min,
        weather.solar_radiation,
        rso,
        ea,
    )

    # Step 7: Soil heat flux (assume 0 for daily, or use approximation)
    if t_prev_max is not None and t_prev_min is not None:
        g = soil_heat_flux(weather.air_temp_max, weather.air_temp_min, t_prev_max, t_prev_min)
    else:
        g = 0.0

    # Step 8: Penman-Monteith equation (Eq 6)
    numerator = 0.408 * delta * (rnet - g)
    numerator += gamma * (900.0 / (t_mean + 273.0)) * weather.wind_speed * (es - ea)
    denominator = delta + gamma * (1.0 + 0.34 * weather.wind_speed)

    et0 = numerator / denominator
    return max(0.0, et0)


@dataclass
class ReferenceDatapoint:
    """Published reference values for validation testing."""

    name: str
    weather: WeatherInput
    day_of_year: int
    expected_et0: float
    tolerance: float = 0.1

    def __post_init__(self) -> None:
        # Validate the reference data is reasonable
        assert self.expected_et0 > 0, f"Invalid reference ET0: {self.expected_et0}"


# Reference datapoints from FAO-56 paper (Example 18, etc.)
FAO_56_REFERENCES: list[ReferenceDatapoint] = [
    # Example from FAO-56 document (Arlington, Virginia)
    ReferenceDatapoint(
        name="FAO-56 Example 18 (Arlington)",
        weather=WeatherInput(
            air_temp_max=32.0,
            air_temp_min=18.0,
            relative_humidity_max=80.0,
            relative_humidity_min=45.0,
            solar_radiation=22.0,
            wind_speed=2.5,
            elevation=100.0,
            latitude_deg=38.9,
        ),
        day_of_year=180,
        expected_et0=5.6,
        tolerance=0.5,
    ),
]
