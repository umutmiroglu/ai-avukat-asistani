# ─── Stage 0: web-builder ────────────────────────────────────────────────────
# React web build — çıktı yalnızca /web/dist olarak runtime'a kopyalanır.
FROM node:20-alpine AS web-builder

WORKDIR /web
COPY desktop/package.json desktop/package-lock.json ./
RUN npm ci
COPY desktop/ .
RUN npm run build:web

# ─── Stage 1: builder ────────────────────────────────────────────────────────
# build-essential (gcc, g++, make) yalnızca burada — final image'a taşınmaz.
FROM python:3.11-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements-prod.txt .

# CPU-only torch — CUDA paketleri (~2 GB) atlanır
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# --no-deps: pip freeze çıktısı, tüm geçişli bağımlılıkları içerir
RUN pip install --no-cache-dir --no-deps -r requirements-prod.txt

# chromadb: crewai her güncellemede 1.1.1'e düşürür → elle pin
RUN pip install --no-cache-dir "chromadb>=1.3.5,<2.0.0"

# litellm: crewai 1.14.4 artık bundle etmiyor
RUN pip install --no-cache-dir litellm

# ─── Stage 2: runtime ────────────────────────────────────────────────────────
# Yalnızca tesseract (OCR) + ca-certificates + derlenmiş venv kopyalanır.
# build-essential, gcc, header dosyaları final image'da yoktur.
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-tur \
    ca-certificates \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Non-root user (güvenlik gereksinimi — K-0)
RUN useradd --system --create-home --shell /bin/false appuser \
    && mkdir -p /home/appuser/.local/share \
    && chown -R appuser:appuser /home/appuser

# Builder aşamasında derlenmiş sanal ortamı kopyala
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY . .
# Web uygulaması build çıktısı (app.py /app altında servis eder)
COPY --from=web-builder /web/dist ./web_dist
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
