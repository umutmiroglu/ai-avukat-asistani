FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    build-essential \
    ca-certificates \
    curl \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# CPU-only torch — önce kur; sonraki adımlarda sentence-transformers CUDA sürümünü çekmesin
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install "chromadb>=1.3.5,<2.0.0"
RUN pip install litellm

COPY . .

EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
