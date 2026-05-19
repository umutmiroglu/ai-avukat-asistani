# Jussi — VPS Deployment

## Durum (2026-05-18)

**⚠️ jus-api ÇÖKMÜŞ** — site erişilemez  
jus-redis ✅ jus-worker ✅ jus-api ❌ (litellm eksikliği + requirements.txt uyumsuzlukları)

**Canlı URL:** `https://api.jussi.tr`

**Kurtarma komutu:**
```bash
cd ~/jus-digitalis/app && git pull && cd ~/jus-digitalis && docker-compose build --no-cache api worker && docker-compose up -d
```

## VPS Dizin Yapısı

```
~/jus-digitalis/
  app/            ← Python uygulama kodu (git repo)
  docker-compose.yml
  mevzuat/        ← PDF'ler (read-only mount)
  chromadb_data/  ← ChromaDB kalıcı volume
```

**Servis adları:** `redis`, `api` (port 8000→8080, container `jus-api`), `worker` (container `jus-worker`)  
**Restart:** `docker-compose restart api`  
**Güncelleme:** `cd ~/jus-digitalis/app && git pull && cd .. && docker-compose up -d --build`

VPS'teki `docker-compose.yml` **repo'dakinden ayrı** yönetilir (servis adları, port mapping ve API key'ler farklı).

## Docker Altyapı Dosyaları

- `requirements.txt` — 347 satır, chromadb 1.5.9 ✓
- `Dockerfile` — python:3.11-slim, chromadb pin satırı dahil
- `.dockerignore` — chroma_db/ ve .env hariç, fonts/ ve mevzuat/ dahil
- `docker-compose.yml` — chroma_data named volume, mevzuat/ read-only mount
- `.env.example` — TOGETHERAI_API_KEY + OPENAI_API_KEY=NA + JWT_SECRET şablonu

## VPS Docker Build Sorunları ve Çözümleri

1. **CPU torch zorunlu** — Dockerfile'da `requirements.txt`'ten önce CPU-only torch kur, aksi hâlde `sentence-transformers` CUDA torch (~1.5GB) çeker ve build timeout olur:
   ```dockerfile
   RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
   RUN pip install --no-cache-dir -r requirements.txt
   ```

2. **litellm ayrı kurulmalı** — crewai 1.14.4 artık litellm'i bundle etmiyor; Dockerfile'a ayrı satır ekle:
   ```dockerfile
   RUN pip install --no-cache-dir litellm
   ```

3. **mcpadapt Python sürümü** — `mcpadapt==0.1.20` Python >=3.12 gerektirir; VPS Python 3.11 için `mcpadapt==0.1.19` kullan:
   ```bash
   sudo sed -i 's/mcpadapt==0.1.20/mcpadapt==0.1.19/' requirements.txt
   ```

4. **pywin32 Linux'ta yok** — `pywin32==311` Windows-only; Linux VPS'te requirements.txt'ten kaldır:
   ```bash
   sudo sed -i '/pywin32/d' requirements.txt
   ```

5. **Docker daemon timeout** — uzun build'lerde `UnixHTTPConnectionPool Read timed out` hatası alınırsa:
   ```bash
   sudo systemctl restart docker
   COMPOSE_HTTP_TIMEOUT=300 docker-compose up -d --build
   ```

6. **VPS dosyaları root'a ait** — `~/jus-digitalis/app/` altındaki dosyalar root'a ait; tüm düzenlemelerde `sudo` gerekir.

7. **SSH terminal line wrapping** — uzun komutlar satır kırılmasıyla bozulabilir; shell değişkeni kullan:
   ```bash
   F=/home/ubuntu/jus-digitalis/app/Dockerfile
   sudo sed -i 's/eski/yeni/' $F
   ```

8. **pip dependency conflicts (aider-chat, chromadb, protobuf)** — `requirements.txt` Windows'ta `pip freeze` ile üretildiğinden Linux'ta çakışmalar çıkar:
   ```bash
   sudo sed -i '/aider-chat/d' $R       # geliştirme aracı, proje bağımlılığı değil
   sudo sed -i '/^chromadb/d' $R        # Dockerfile ayrıca kuruyor
   sudo sed -i '/^protobuf/d' $R        # google-ai-generativelanguage ile çakışır
   # Kalan çakışmalar için Dockerfile'a --no-deps ekle:
   RUN pip install --no-cache-dir --no-deps -r requirements.txt
   ```

9. **docker-compose 1.29.2 + yeni Docker Engine uyumsuzluğu** — `KeyError: 'ContainerConfig'` hatası; eski container'ı sil:
   ```bash
   docker rm -f $(docker ps -aq --filter name=api)
   COMPOSE_HTTP_TIMEOUT=300 docker-compose up -d
   ```

## Mobil Backend Deploy Notları (E36)

- `FIREBASE_KEY_PATH=/path/to/serviceAccountKey.json` → VPS `.env`'e ekle
- `docker-compose restart worker` — bildirim cron job worker'da çalışır
- Tarihler UTC ISO-8601 olarak gönderilmeli: `2026-06-15T09:00:00` (offset yok)
