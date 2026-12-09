"""7-day ET0 forecasting module.

Provides a lightweight, dependency-optional forecasting pipeline. If
``xgboost`` or ``scikit-learn`` is installed it trains a small gradient
boosting model on lag features; otherwise a pure-numpy seasonal naive /
linear trend baseline is used. This keeps the core runnable in minimal
environments (e.g. CI) while still producing meaningful output.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np


@dataclass
class ForecastResult:
    """Output of an ET0 forecast."""

    days_ahead: list[int]
    et0_forecast_mm: list[float]
    confidence_lower: list[float] = field(default_factory=list)
    confidence_upper: list[float] = field(default_factory=list)
    method: str = "seasonal_naive"

    def to_dict(self) -> dict[str, object]:
        return {
            "days_ahead": self.days_ahead,
            "et0_forecast_mm": [round(v, 2) for v in self.et0_forecast_mm],
            "confidence_lower": [round(v, 2) for v in self.confidence_lower],
            "confidence_upper": [round(v, 2) for v in self.confidence_upper],
            "method": self.method,
        }


@dataclass(frozen=True)
class ForecastFeatures:
    """Features extracted from historical ET0 series."""

    et0_series: tuple[float, ...]
    day_of_year: tuple[int, ...]
    lag_1: float
    lag_7: float
    mean_7: float
    std_7: float
    trend: float
    seasonal_avg: dict[int, float]


def _build_features(series: Sequence[float], days: Sequence[int] | None = None) -> ForecastFeatures:
    """Extract a fixed feature vector from a window of historical ET0."""
    arr = np.asarray(series, dtype=float)
    n = len(arr)
    if n < 8:
        msg = "Need at least 8 historical points to forecast"
        raise ValueError(msg)

    lag_1 = float(arr[-1])
    lag_7 = float(arr[-7]) if n >= 7 else float(arr[0])
    mean_7 = float(np.mean(arr[-7:]))
    std_7 = float(np.std(arr[-7:])) if len(arr[-7:]) > 1 else 0.0

    # Simple linear trend over last 14 points
    if n >= 14:
        window = arr[-14:]
        x = np.arange(14.0)
        trend = float(np.polyfit(x, window, 1)[0])
    else:
        trend = 0.0

    # Seasonal averages by day-of-year (mod 7 for weekly seasonality)
    seasonal_avg: dict[int, float] = {}
    if days:
        base = days[-1] % 7
        for i in range(7):
            idx = base - i
            mask = [d % 7 == idx for d in days]
            if any(mask):
                seasonal_avg[i] = float(np.mean(arr[np.array(mask)]))
    if not seasonal_avg:
        seasonal_avg = {i: float(mean_7) for i in range(7)}

    return ForecastFeatures(
        et0_series=tuple(arr),
        day_of_year=tuple(days or []),
        lag_1=lag_1,
        lag_7=lag_7,
        mean_7=mean_7,
        std_7=std_7,
        trend=trend,
        seasonal_avg=seasonal_avg,
    )


def _seasonal_naive(features: ForecastFeatures, horizon: int) -> list[float]:
    """Baseline forecast: damped trend + seasonal average."""
    out: list[float] = []
    last = features.lag_1
    for h in range(1, horizon + 1):
        seasonal = features.seasonal_avg.get(h % 7, features.mean_7)
        # Blend recent value with seasonal average
        pred = 0.6 * last + 0.4 * seasonal + features.trend
        out.append(max(0.0, pred))
        last = pred
    return out


def _try_gradient_boosting(features: ForecastFeatures, horizon: int) -> list[float] | None:
    """Use XGBoost/sklearn if available, else return None."""
    try:
        import xgboost as xgb

        # Build lag features for training
        arr = np.asarray(features.et0_series, dtype=float)
        n = len(arr)
        if n < 15:
            return None
        X: list[list[float]] = []
        y: list[float] = []
        for i in range(7, n - 1):
            X.append(
                [
                    arr[i - 1],
                    arr[i - 7],
                    float(np.mean(arr[i - 7 : i])),
                    float(np.std(arr[i - 7 : i])),
                    features.trend,
                ]
            )
            y.append(arr[i + 1])
        if len(y) < 5:
            return None

        model = xgb.XGBRegressor(
            n_estimators=60, max_depth=3, learning_rate=0.1, n_jobs=1
        )
        model.fit(np.array(X), np.array(y))
        last_feats = [
            features.lag_1,
            features.lag_7,
            features.mean_7,
            features.std_7,
            features.trend,
        ]
        preds = []
        feats = list(last_feats)
        for _ in range(horizon):
            p = float(model.predict([feats])[0])
            preds.append(max(0.0, p))
            # Slide features
            feats[0] = p
            feats[1] = feats[0]
            feats[2] = 0.9 * feats[2] + 0.1 * p
        return preds
    except Exception:
        return None


def forecast_et0(
    et0_history: Sequence[float],
    horizon_days: int = 7,
    days: Sequence[int] | None = None,
    method: str | None = None,
) -> ForecastResult:
    """Forecast ET0 for the next ``horizon_days`` days.

    Args:
        et0_history: Historical daily ET0 values (oldest first).
        horizon_days: How many days ahead to forecast (default 7).
        days: Optional day-of-year values matching the history.
        method: Force a specific method ('gradient_boosting' or
            'seasonal_naive'). If None, gradient boosting is tried first.

    Returns:
        ForecastResult.
    """
    if horizon_days <= 0:
        msg = "horizon_days must be positive"
        raise ValueError(msg)
    if len(et0_history) < 8:
        msg = "Need at least 8 historical ET0 points"
        raise ValueError(msg)

    features = _build_features(et0_history, days)

    if method is None or method == "gradient_boosting":
        gb = _try_gradient_boosting(features, horizon_days)
        if gb is not None:
            return ForecastResult(
                days_ahead=list(range(1, horizon_days + 1)),
                et0_forecast_mm=gb,
                confidence_lower=[round(max(0.0, v - features.std_7 * 1.5), 2) for v in gb],
                confidence_upper=[round(v + features.std_7 * 1.5, 2) for v in gb],
                method="gradient_boosting",
            )

    # Fallback
    preds = _seasonal_naive(features, horizon_days)
    return ForecastResult(
        days_ahead=list(range(1, horizon_days + 1)),
        et0_forecast_mm=preds,
        confidence_lower=[round(max(0.0, v - features.std_7), 2) for v in preds],
        confidence_upper=[round(v + features.std_7, 2) for v in preds],
        method="seasonal_naive",
    )


def evaluate_forecast(
    et0_full: Sequence[float], horizon_days: int = 7, loss: str = "mae"
) -> dict[str, object]:
    """Walk-forward style quality check on historical data.

    Splits the series and measures forecast error using either MAE or RMSE.
    """
    if len(et0_full) < 2 * horizon_days + 8:
        msg = "Not enough data for evaluation"
        raise ValueError(msg)

    train_n = len(et0_full) - horizon_days
    train = et0_full[:train_n]
    actual = et0_full[train_n:]

    result = forecast_et0(train, horizon_days)
    pred = result.et0_forecast_mm

    errs = np.array([a - p for a, p in zip(actual, pred, strict=False)])
    score = float(np.sqrt(np.mean(errs ** 2))) if loss == "rmse" else float(np.mean(np.abs(errs)))

    return {
        "loss": loss,
        "value": round(score, 3),
        "method": result.method,
        "horizon_days": horizon_days,
        "actual": [round(float(a), 2) for a in actual],
        "predicted": [round(float(p), 2) for p in pred],
    }
