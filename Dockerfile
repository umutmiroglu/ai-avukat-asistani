FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    build-essential \
    ca-certificates \
    curl \
    tesseract-ocr \
    tesseract-ocr-tur \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Container escape = yalnızca appuser, VPS root değil
RUN useradd --system --no-create-home --shell /bin/false appuser

WORKDIR /app

COPY requirements.txt .
# CPU-only torch — CUDA paketlerini (~2GB) atlar; requirements.txt'te pin yok
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir --no-deps -r requirements.txt
RUN pip install --no-cache-dir "chromadb>=1.3.5,<2.0.0"
RUN pip install --no-cache-dir litellm

COPY . .
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
