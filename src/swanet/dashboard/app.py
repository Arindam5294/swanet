"""SwanET Interactive Dashboard (Streamlit)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from swanet.core.et0 import WeatherInput, calculate_et0
from swanet.core.reference_tables import CROP_CATALOG, SOIL_CATALOG
from swanet.core.scheduler import run_schedule
from swanet.ml.et0_forecast import forecast_et0
from swanet.simulation.field_sim import FieldSensorSimulator

st.set_page_config(page_title="SwanET", page_icon="🌱", layout="wide")

st.title("🌱 SwanET — Precision Irrigation Intelligence Engine")
st.caption("FAO-56 Penman-Monteith · Soil water balance · ML ET0 forecast")

tab1, tab2, tab3 = st.tabs(["ET0 Calculator", "Irrigation Schedule", "ET0 Forecast"])

with tab1:
    st.subheader("Reference Evapotranspiration (ET0)")
    c1, c2, c3 = st.columns(3)
    with c1:
        lat = st.number_input("Latitude (°)", value=20.0, min_value=-90.0, max_value=90.0)
        elev = st.number_input("Elevation (m)", value=100.0, min_value=0.0)
    with c2:
        tmax = st.number_input("Max temp (°C)", value=32.0)
        tmin = st.number_input("Min temp (°C)", value=20.0)
    with c3:
        rhmax = st.number_input("Max RH (%)", value=80.0, min_value=0.0, max_value=100.0)
        rhmin = st.number_input("Min RH (%)", value=45.0, min_value=0.0, max_value=100.0)
        rs = st.number_input("Solar radiation (MJ/m²/day)", value=22.0, min_value=0.0)
        wind = st.number_input("Wind speed @2m (m/s)", value=2.5, min_value=0.0)

    weather = WeatherInput(
        air_temp_max=tmax,
        air_temp_min=tmin,
        relative_humidity_max=rhmax,
        relative_humidity_min=rhmin,
        solar_radiation=rs,
        wind_speed=wind,
        elevation=elev,
        latitude_deg=lat,
    )
    et0 = calculate_et0(weather)
    st.metric("Reference ET0 (mm/day)", f"{et0:.2f}")

with tab2:
    st.subheader("Irrigation Schedule")
    c1, c2, c3 = st.columns(3)
    with c1:
        crop = st.selectbox("Crop", options=list(CROP_CATALOG.keys()))
        soil = st.selectbox("Soil type", options=list(SOIL_CATALOG.keys()))
    with c2:
        days = st.slider("Simulation days", 10, 120, 60)
    with c3:
        max_irr = st.number_input("Max irrigation/event (mm)", value=40.0, min_value=5.0)
        eff = st.slider("Irrigation efficiency", 0.5, 1.0, 0.9)

    sim = FieldSensorSimulator(latitude_deg=lat)
    series = sim.generate_series(days)
    result = run_schedule(
        weather_series=series,
        crop=CROP_CATALOG[crop],
        soil=SOIL_CATALOG[soil],
        planting_date_iso="2026-01-01",
        max_irrigation_per_event_mm=max_irr,
        irrigation_efficiency=eff,
    )

    if result.events:
        ev_df = pd.DataFrame([e.__dict__ for e in result.events])
        st.dataframe(ev_df, use_container_width=True)
        st.metric("Total water applied (mm)", f"{result.total_water_applied_mm:.1f}")
        st.metric("Crop ET total (mm)", f"{result.crop_evapotranspiration_total_mm:.1f}")
    else:
        st.info("No irrigation needed in the simulated period.")

    st.subheader("Daily root-zone depletion (mm)")
    st.line_chart(pd.Series(result.daily_depletion_mm, name="Depletion"))

with tab3:
    st.subheader("7-day ET0 forecast")
    hist_days = st.slider("Historical days", 15, 60, 30)
    sim3 = FieldSensorSimulator(latitude_deg=lat)
    hist_series = sim3.generate_series(hist_days)
    et0_hist = [calculate_et0(w) for w in hist_series]
    days_idx = [i + 1 for i in range(hist_days)]

    fc = forecast_et0(et0_hist, 7, days_idx)
    fc_df = pd.DataFrame(
        {
            "Day": fc.days_ahead,
            "ET0 forecast": fc.et0_forecast_mm,
            "Lower": fc.confidence_lower,
            "Upper": fc.confidence_upper,
        }
    )
    st.dataframe(fc_df, use_container_width=True)
    st.line_chart(fc_df.set_index("Day")[["ET0 forecast", "Lower", "Upper"]])
    st.caption(f"Method: {fc.method}")
