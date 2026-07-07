# Jussi — VPS Deployment

## Durum (2026-05-21)

**⚠️ VPS SORUNU ÇÖZÜLMEDI** — Sunucu firması tarafından düzeltilecek (firma hatası)  
- jus-redis ✅  
- jus-worker ✅  
- jus-api ❌

**Canlı URL:** `https://api.jussi.tr` (şu an erişilemez)

**Deploy edilmeyi bekleyen değişiklikler (git pull + `docker-compose up -d` yeterli, rebuild gerekmez):**
- RateLimitMiddleware (rate_limit.py)
- A1 Kazanma Olasılığı (kazanma_db.py, api_kazanma.py + B3/B4 modülleri)
- K-5 KVKK anonimize düzeltmeleri (5 modül)

**Kurtarma komutu (SSH ile):**
```bash
ssh ubuntu@<VPS-IP>
cd ~/jus-digitalis/app && sudo git pull
cd ~/jus-digitalis
sudo COMPOSE_HTTP_TIMEOUT=300 docker-compose build --no-cache api worker
sudo docker-compose up -d
sudo docker-compose logs -f api
```

> Bu pull ile gelen yeni paketler (`feedparser`, `firebase-admin`, `pytesseract`) `requirements.txt`'te mevcut. `Dockerfile`'da `tesseract-ocr` apt paketi zaten var. Ek bir değişikliğe gerek yok — doğrudan build alınabilir.

## Mevcut Test Durumu (2026-05-19)

| | Durum |
|--|-------|
| Backend (`pytest tests/`) | ✅ 161/161 PASSED, 3 skipped |
| Flutter (`flutter test`) | ✅ 12/12 PASSED |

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

- `requirements.txt` — chromadb 1.5.9, pytesseract, feedparser, firebase-admin dahil
- `Dockerfile` — python:3.11-slim; CPU torch → `--no-deps requirements.txt` → chromadb pin → litellm; apt: tesseract-ocr + tesseract-ocr-tur
- `.dockerignore` — chroma_db/ ve .env hariç, fonts/ ve mevzuat/ dahil
- `docker-compose.yml` — chroma_data named volume, mevzuat/ read-only mount
- `.env.example` — TOGETHERAI_API_KEY + OPENAI_API_KEY=NA + JWT_SECRET + FIREBASE_KEY_PATH şablonu
- **Web beta (2026-07-07):** Dockerfile'da `web-builder` (node:20-alpine) aşaması
  `desktop/`'ı derler; çıktı `/app/web_dist` → `api.jussi.tr/app` altında servis edilir.
  Yeni env değişkenleri: `EPOSTA_API_KEY` (Brevo — kayıt/şifre sıfırlama kodları;
  yoksa kodlar log'a yazılır), `EPOSTA_GONDEREN` (varsayılan no-reply@jussi.tr),
  `WEB_DIST_DIR` (varsayılan ./web_dist).

## VPS Docker Build Sorunları ve Çözümleri

1. **CPU torch zorunlu** — Dockerfile'da `requirements.txt`'ten önce CPU-only torch kur:
   ```dockerfile
   RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
   RUN pip install --no-cache-dir --no-deps -r requirements.txt
   ```

2. **litellm ayrı kurulmalı** — crewai 1.14.4 artık litellm'i bundle etmiyor:
   ```dockerfile
   RUN pip install --no-cache-dir litellm
   ```

3. **mcpadapt Python sürümü** — `mcpadapt==0.1.20` Python >=3.12 gerektirir; VPS Python 3.11 için:
   ```bash
   sudo sed -i 's/mcpadapt==0.1.20/mcpadapt==0.1.19/' requirements.txt
   ```

4. **pywin32 Linux'ta yok** — Windows-only; VPS'te requirements.txt'ten kaldır:
   ```bash
   sudo sed -i '/pywin32/d' requirements.txt
   ```

5. **Docker daemon timeout** — uzun build'lerde:
   ```bash
   sudo systemctl restart docker
   COMPOSE_HTTP_TIMEOUT=300 docker-compose up -d --build
   ```

6. **VPS dosyaları root'a ait** — tüm düzenlemelerde `sudo` gerekir.

7. **SSH terminal line wrapping** — shell değişkeni kullan:
   ```bash
   F=/home/ubuntu/jus-digitalis/app/Dockerfile
   sudo sed -i 's/eski/yeni/' $F
   ```

8. **pip dependency conflicts** — `aider-chat` kaldır, `chromadb` pinini kaldır (Dockerfile kuruyor), `protobuf` pinini kaldır:
   ```bash
   sudo sed -i '/aider-chat/d' $R
   sudo sed -i '/^chromadb/d' $R
   sudo sed -i '/^protobuf/d' $R
   ```

9. **docker-compose 1.29.2 + yeni Docker Engine uyumsuzluğu** — `KeyError: 'ContainerConfig'`:
   ```bash
   docker rm -f $(docker ps -aq --filter name=api)
   COMPOSE_HTTP_TIMEOUT=300 docker-compose up -d
   ```

## Mobil Backend Deploy Notları (E36)

- `FIREBASE_KEY_PATH=/path/to/serviceAccountKey.json` → VPS `.env`'e ekle
- `docker-compose restart worker` — bildirim cron job worker'da çalışır
- Tarihler UTC ISO-8601 olarak gönderilmeli: `2026-06-15T09:00:00` (offset yok)
