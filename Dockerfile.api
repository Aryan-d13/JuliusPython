# Dockerfile.api - Lightweight FastAPI Web Server for Render / Koyeb / Cloud Run
FROM python:3.12-slim

# Prevent Python from writing .pyc and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PORT=8000

WORKDIR /app

# Install minimal OS dependencies for healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy project manifest and install dependencies
COPY pyproject.toml README.md ./
RUN uv pip install --system --no-cache -r pyproject.toml

# Copy application source code and install package
COPY src/ ./src/
RUN uv pip install --system --no-cache -e .

# Non-root user for security
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Start Uvicorn bound to dynamic environment port
CMD ["sh", "-c", "uvicorn julius.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
