"""Synthetic field sensor simulator for demo/portfolio use.

Generates realistic telemetry (temperature, humidity, solar radiation,
wind, precipitation) with diurnal patterns and daily weather variation.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta

from swanet.core.et0 import WeatherInput


class FieldSensorSimulator:
    """Simulates an IoT field sensor for demo purposes."""

    def __init__(
        self,
        *,
        latitude_deg: float = 20.0,
        base_temp_c: float = 28.0,
        temp_amplitude: float = 8.0,
        humidity_base_pct: float = 60.0,
        solar_peak_mj: float = 25.0,
        wind_base_ms: float = 2.0,
        seed: int | None = None,
    ) -> None:
        self.latitude_deg = latitude_deg
        self.base_temp_c = base_temp_c
        self.temp_amplitude = temp_amplitude
        self.humidity_base_pct = humidity_base_pct
        self.solar_peak_mj = solar_peak_mj
        self.wind_base_ms = wind_base_ms
        self._rng = random.Random(seed)

    def sample(self, dt: datetime) -> WeatherInput:
        """Sample a weather input for the given timestamp."""
        # Diurnal temperature curve (peak ~ 2pm, min ~ 5am)
        hour = dt.hour + dt.minute / 60.0
        diurnal = math.sin((hour - 9.0) / 24.0 * 2 * math.pi)
        temp = self.base_temp_c + self.temp_amplitude * diurnal

        # Random daily variation (slow)
        day_noise = math.sin(dt.timetuple().tm_yday / 365.0 * 2 * math.pi) * 2.0
        temp += day_noise

        # Humidity inversely related to temperature
        humidity = max(
            20.0,
            min(95.0, self.humidity_base_pct - 30.0 * diurnal + self._rng.uniform(-5, 5)),
        )

        # Solar radiation follows a bell curve peaking at noon
        solar = max(0.0, self.solar_peak_mj * math.exp(-((hour - 12.0) ** 2) / 18.0))
        solar *= self._rng.uniform(0.85, 1.15)

        # Wind
        wind = (
            self.wind_base_ms * (1.0 + 0.5 * math.sin(hour / 24.0 * 2 * math.pi))
            + self._rng.uniform(-0.3, 0.3)
        )

        # Rain: occasional bursts
        precip = 0.0
        if self._rng.random() < 0.07:
            precip = self._rng.uniform(1.0, 18.0)

        return WeatherInput(
            air_temp_max=temp + self.temp_amplitude * 0.5,
            air_temp_min=temp - self.temp_amplitude * 0.5,
            relative_humidity_max=min(100.0, humidity + 10.0),
            relative_humidity_min=max(10.0, humidity - 10.0),
            solar_radiation=round(solar, 2),
            wind_speed=round(max(0.0, wind), 2),
            elevation=100.0,
            latitude_deg=self.latitude_deg,
            precipitation_mm=round(precip, 1),
        )

    def generate_series(self, days: int, start: datetime | None = None) -> list[WeatherInput]:
        start = start or datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        series = []
        for i in range(days):
            series.append(self.sample(start + timedelta(days=i)))
        return series
