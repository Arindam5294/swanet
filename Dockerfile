
FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --upgrade pip && pip install -e ".[dashboard]"

EXPOSE 8000 8501
CMD ["uvicorn", "swanet.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
