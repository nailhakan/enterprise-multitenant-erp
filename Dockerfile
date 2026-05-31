# ==========================================
# STAGE 1: Builder
# ==========================================
FROM python:3.11-slim AS builder

WORKDIR /build

# Install system compilation dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Generate wheels for dependencies to minimize build time and final size
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ==========================================
# STAGE 2: Runtime (Production Grade)
# ==========================================
FROM python:3.11-slim AS runtime

WORKDIR /app

# Install runtime dependencies (like libpq for postgres connection)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create a non-privileged system user for running the application
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser

# Copy installed packages from the builder stage
COPY --from=builder /root/.local /home/appuser/.local
COPY . /app

# Grant appuser ownership over application directory
RUN chown -R appuser:appgroup /app /home/appuser

# Configure environment path to load user-installed python binary packages
ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Swap execution context to the non-root system user
USER appuser

EXPOSE 8000

# Healthcheck configuration for container orchestration (Docker/K8s)
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/global-health || exit 1

# Start uvicorn server in production mode
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
