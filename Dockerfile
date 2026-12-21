FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install Python dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy application source, configuration, sample PDFs, and scripts
COPY src/ ./src/
COPY data/ ./data/
COPY scripts/ ./scripts/
COPY .streamlit/ ./.streamlit/
COPY .env.example ./.env.example

# Ensure sample policy PDFs exist and pre-create writable runtime folders
RUN python data/generate_sample_pdfs.py && \
    mkdir -p /app/data/chroma_db /app/data/checkpoints /app/data/runtime /app/n8n/files

EXPOSE 8000 8001 8501
