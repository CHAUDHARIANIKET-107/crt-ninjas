FROM docker.io/library/python:3.11-slim

WORKDIR /app

# System dependencies (gcc for any wheels that need compilation)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Non-root user (OpenShift-friendly)
RUN useradd -m -u 1001 appuser && chown -R appuser:appuser /app
USER 1001

EXPOSE 8080

# Workload Identity Federation config is mounted here on OpenShift
ENV GOOGLE_APPLICATION_CREDENTIALS=/var/run/secrets/gcp/config.json
ENV PORT=8080

# Longer timeout: analysis requests fan out to multiple Gemini calls
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "300", "app:app"]
