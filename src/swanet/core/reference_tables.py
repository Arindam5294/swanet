"""Reference crop and soil data tables (FAO-56)."""

from __future__ import annotations

from .scheduler import CropProperties, SoilProperties

# Common crop properties (FAO-56, Table 12/17 values)
CROP_CATALOG: dict[str, CropProperties] = {
    "maize": CropProperties(
        crop_name="Maize (field)",
        rooting_depth_m=1.0,
        depletion_fraction=0.55,
        kc_initial=0.30,
        kc_mid=1.20,
        kc_end=0.60,
        len_initial=20,
        len_development=35,
        len_mid=40,
        len_late=30,
    ),
    "rice": CropProperties(
        crop_name="Rice (paddy)",
        rooting_depth_m=0.8,
        depletion_fraction=0.20,
        kc_initial=1.05,
        kc_mid=1.20,
        kc_end=1.05,
        len_initial=30,
        len_development=30,
        len_mid=60,
        len_late=30,
    ),
    "wheat": CropProperties(
        crop_name="Wheat (winter)",
        rooting_depth_m=1.2,
        depletion_fraction=0.55,
        kc_initial=0.40,
        kc_mid=1.15,
        kc_end=0.40,
        len_initial=30,
        len_development=40,
        len_mid=50,
        len_late=30,
    ),
    "soybean": CropProperties(
        crop_name="Soybean",
        rooting_depth_m=1.0,
        depletion_fraction=0.50,
        kc_initial=0.40,
        kc_mid=1.15,
        kc_end=0.50,
        len_initial=20,
        len_development=30,
        len_mid=60,
        len_late=25,
    ),
    "tomato": CropProperties(
        crop_name="Tomato",
        rooting_depth_m=1.0,
        depletion_fraction=0.40,
        kc_initial=0.60,
        kc_mid=1.15,
        kc_end=0.80,
        len_initial=30,
        len_development=40,
        len_mid=40,
        len_late=25,
    ),
    "cotton": CropProperties(
        crop_name="Cotton",
        rooting_depth_m=1.2,
        depletion_fraction=0.65,
        kc_initial=0.35,
        kc_mid=1.18,
        kc_end=0.70,
        len_initial=30,
        len_development=50,
        len_mid=60,
        len_late=55,
    ),
}

# Common soil types (representative values)
SOIL_CATALOG: dict[str, SoilProperties] = {
    "sand": SoilProperties(
        soil_type="Sand",
        field_capacity_m3_m3=0.12,
        wilting_point_m3_m3=0.04,
    ),
    "loamy_sand": SoilProperties(
        soil_type="Loamy sand",
        field_capacity_m3_m3=0.16,
        wilting_point_m3_m3=0.06,
    ),
    "sandy_loam": SoilProperties(
        soil_type="Sandy loam",
        field_capacity_m3_m3=0.22,
        wilting_point_m3_m3=0.10,
    ),
    "loam": SoilProperties(
        soil_type="Loam",
        field_capacity_m3_m3=0.30,
        wilting_point_m3_m3=0.15,
    ),
    "silty_loam": SoilProperties(
        soil_type="Silty loam",
        field_capacity_m3_m3=0.34,
        wilting_point_m3_m3=0.18,
    ),
    "clay_loam": SoilProperties(
        soil_type="Clay loam",
        field_capacity_m3_m3=0.38,
        wilting_point_m3_m3=0.22,
    ),
    "clay": SoilProperties(
        soil_type="Clay",
        field_capacity_m3_m3=0.45,
        wilting_point_m3_m3=0.30,
    ),
}
