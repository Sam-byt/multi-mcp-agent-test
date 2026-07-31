# Use Python 3.11 Slim image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# Set working directory
WORKDIR /app

# Install basic system utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy and install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend, frontend, and environment configuration
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY .env.example .env

# Copy startup script and make executable
COPY start.sh .
RUN chmod +x start.sh

# Expose ports: FastAPI (8000), Streamlit (8501)
EXPOSE 8000 8501

# Healthcheck to monitor FastAPI status
HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# Launch startup script
CMD ["/bin/bash", "./start.sh"]
