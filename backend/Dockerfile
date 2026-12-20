FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/root/.cache/huggingface \
    PORT=8000

WORKDIR /app

# System packages for healthcheck and native wheels (e.g. faster-whisper / av)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching.
# Set PYTORCH_CPU=true (used by Render/CPU hosts) to avoid multi-GB CUDA wheels.
ARG PYTORCH_CPU=false
COPY requirements.txt .
RUN pip install --upgrade pip \
    && if [ "$PYTORCH_CPU" = "true" ]; then \
         pip install --index-url https://download.pytorch.org/whl/cpu torch; \
       fi \
    && pip install -r requirements.txt

# Copy backend source code
COPY . .

# Ensure persistent runtime directories exist and normalize shell script line endings
RUN mkdir -p /app/data/uploads /app/data/extractions /app/data/chroma /app/data/benchmarks \
    && sed -i 's/\r$//' /app/entrypoint.sh \
    && chmod +x /app/entrypoint.sh

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
