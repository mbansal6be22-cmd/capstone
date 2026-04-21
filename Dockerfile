FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies (including Tesseract OCR)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (better caching)
COPY requirements.txt .

# Install Python dependencies (split for better caching)
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Install dependencies in layers (faster rebuilds if requirements change)
RUN pip install --no-cache-dir -r requirements.txt

# Copy full project (IMPORTANT: avoids missing files)
COPY . .

# Create required runtime files
RUN mkdir -p chroma_db && \
    echo "[]" > claims_data.json

# Make script executable
RUN chmod +x start.sh

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Expose ports
EXPOSE 8000 8501

# Health check (optional but useful)
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/ || exit 1

# Start both services
CMD ["./start.sh"]