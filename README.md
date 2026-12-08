# swanet
SwanET — Precision Irrigation Intelligence Engine. FAO-56 Penman-Monteith ET0 calculator, IoT telemetry ingestion, irrigation scheduling, ML forecasting, and interactive dashboard.


---

## 🚀 Cloud Deployment

### Render (One-Click Blueprint)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Arindam5294/swanet)

The `render.yaml` blueprint provisions:
- **PostgreSQL** (TimescaleDB-compatible) free tier
- **swanet-api** — FastAPI service on port 10000
- **swanet-dashboard** — Streamlit service on port 10000

### Streamlit Community Cloud

1. Fork this repo
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. New app → select repo → `src/swanet/dashboard/app.py`
4. Add secrets in Advanced settings:
   ```toml
   DATABASE_URL = "postgresql+asyncpg://..."
   API_URL = "https://your-api.onrender.com"
   ```

### Hugging Face Spaces

```bash
# Create a Space with Docker SDK
# Add Dockerfile and requirements
```

---

## 🤖 Telegram Alerts

Get real-time irrigation triggers on Telegram.

### Setup

1. Create a bot via [@BotFather](https://t.me/BotFather) → `/newbot`
2. Get your `chat_id` (message [@userinfobot](https://t.me/userinfobot))
3. Add to `.env`:
   ```bash
   SWANET_TELEGRAM_TOKEN=123456:ABC-DEF...
   SWANET_TELEGRAM_CHAT_ID=123456789
   ```

### Alert Format

```
💧 *SwanET Irrigation Alert*
- Field: `wheat-field-1`
- Root zone depletion: **63.4%** (threshold reached)
- Recommended net depth: **12.3 mm**

Action: schedule irrigation. Not Financial Advice.
```

---

## 📡 MQTT IoT Ingestion

Stream real sensor data directly into SwanET.

### Topic Schema

```
swanet/{field_id}/telemetry
```

### Payload (JSON)

```json
{
  "timestamp": "2025-01-15T06:00:00Z",
  "temp_c": 24.5,
  "rh_pct": 68,
  "wind_ms": 2.1,
  "solar_rad_mj_m2": 18.2,
  "soil_vwc": 0.22
}
```

### Run Subscriber

```python
from swanet.iot.mqtt import MQTTConfig, MQTTTelemetrySubscriber
from swanet.api.telemetry import ingest_telemetry  # your handler

async def handler(field_id: str, payload: dict):
    await ingest_telemetry(field_id, payload)

sub = MQTTTelemetrySubscriber(MQTTConfig(), handler)
sub.set_loop(asyncio.get_event_loop())
sub.start()
```

Configure via `.env`:
```bash
SWANET_MQTT_HOST=broker.hivemq.com
SWANET_MQTT_PORT=1883
SWANET_MQTT_TOPIC_ROOT=swanet
```

---

## 🔧 CI/CD Pipeline

GitHub Actions (`.github/workflows/ci.yml`) runs on every push:
- ✅ Ruff lint
- ✅ Mypy type-check
- ✅ Pytest with coverage (alerts + iot modules ≥ 50%)

```bash
# Local CI
make lint
make typecheck
make test
```

---

## 📊 Architecture Diagram

```mermaid
flowchart LR
    subgraph Field[Field Layer]
        S1[Soil Sensor] -->|MQTT| B
        S2[Weather Station] -->|MQTT| B
    end

    subgraph Ingestion[Ingestion Layer]
        B[MQTT Broker] -->|swanet/{field}/telemetry| SUB[MQTT Subscriber]
        SUB --> API[FastAPI /telemetry]
    end

    subgraph Core[Core Engine]
        API --> DB[(TimescaleDB)]
        API --> ET0[FAO-56 ET0 Engine]
        ET0 --> SCHED[Soil Water Balance Scheduler]
        SCHED -->|depletion > RAW| ALERT[Telegram Notifier]
        API --> ML[ML ET0 Forecaster]
    end

    subgraph UI[Visualization]
        DB --> DASH[Streamlit Dashboard]
        API --> DASH
    end

    style ALERT fill:#ff6b6b,color:#fff
    style ET0 fill:#4ecdc4,color:#fff
    style ML fill:#ffe66d,color:#000
```

---

## 📝 License

MIT — see [LICENSE](LICENSE).

---

> **SwanET** — Precision Irrigation Intelligence Engine  
> Built by [Swanix](https://github.com/Arindam5294) | [@swanixcrypto](https://x.com/swanixcrypto)
