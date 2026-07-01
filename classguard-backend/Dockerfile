# ClassGuard AI backend — production image.
FROM python:3.13-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy the application.
COPY . .

EXPOSE 8000

# Single worker is fine for the async event loop; scale with replicas behind a
# load balancer. Increase --workers for CPU-bound multi-core hosts.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
