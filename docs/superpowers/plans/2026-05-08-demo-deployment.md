# Demo Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jus Digitalis FastAPI uygulamasını önce Cloudflare Tunnel ile anında HTTPS URL'ye açmak (Aşama 1a), ardından Hetzner CX21 VPS üzerinde kalıcı HTTPS deployment'a taşımak (Aşama 1b).

**Architecture:** Aşama 1a — uvicorn localhost:8080'de çalışır, cloudflared üzerinden dışarıya açılır, pilot avukatlara `trycloudflare.com` URL'si verilir. Aşama 1b — Hetzner CX21 (x86_64, Almanya DC) üzerinde Docker + Nginx + Let's Encrypt ile production ortamı kurulur, ChromaDB persistent volume'da yaşar.

**Tech Stack:** cloudflared, uvicorn 0.x, Docker 26+, docker-compose v2, Nginx, certbot (Let's Encrypt), Hetzner CX21 (~$6/ay, 2 vCPU / 4 GB RAM / Ubuntu 24.04 / x86_64).

---

## File Structure

**Aşama 1a:** Yeni dosya yok — sadece araç kurulumu ve çalıştırma.

**Aşama 1b — Yeni dosyalar:**
- `requirements.txt` — pip bağımlılık listesi (Docker build için)
- `Dockerfile` — Python 3.11-slim üzerine uygulama container'ı
- `.dockerignore` — Build context'ten çıkarılacaklar
- `docker-compose.yml` — App servisi + ChromaDB persistent volume
- `.env.example` — Ortam değişkeni şablonu (gerçek key'ler olmadan)
- `nginx.conf` — Reverse proxy config (repo'ya kaydedilir, referans için)

---

### Task 1: requirements.txt oluştur

**Files:**
- Create: `requirements.txt`

`requirements.txt` olmadan Docker build yapılamaz. `pip freeze` mevcut ortamın tam listesini verir.

- [ ] **Step 1: pip freeze çalıştır**

Proje dizininde, virtualenv aktifken:
```bash
pip freeze > requirements.txt
```

Expected: `requirements.txt` oluştu.

- [ ] **Step 2: Kritik paketleri doğrula**

```bash
grep -E "crewai|fastapi|uvicorn|chromadb|langchain" requirements.txt
```

Expected — bu satırlar olmalı (sürüm farklı olabilir):
```
crewai==1.14.4
fastapi==0.115.x
uvicorn==0.x.x
chromadb==1.5.x
langchain-chroma==0.x.x
```

Eğer `chromadb` versiyonu `1.1.x` ise crewai onu düşürmüş demektir. Düzelt:
```bash
pip install "chromadb>=1.3.5,<2.0.0"
pip freeze > requirements.txt
```

- [ ] **Step 3: Commit**

```bash
git add requirements.txt
git commit -m "chore: requirements.txt oluşturuldu (Docker build için)"
```

---

### Task 2: Cloudflare Tunnel ile anında HTTPS URL al (Aşama 1a)

**Files:** Yeni dosya yok.

Cloudflare hesabı gerekmez. `trycloudflare.com` subdomain'i otomatik ve ücretsizdir.

- [ ] **Step 1: uvicorn başlat**

Terminal 1 — proje dizininde:
```powershell
uvicorn app:app --port 8080
```

Expected: `INFO:     Application startup complete.`

Bu terminal açık kalacak. Terminal 2'yi aç.

- [ ] **Step 2: cloudflared indir**

PowerShell (admin değil, normal):
```powershell
winget install --id Cloudflare.cloudflared
```

`winget` yoksa: [https://github.com/cloudflare/cloudflared/releases/latest](https://github.com/cloudflare/cloudflared/releases/latest) adresinden `cloudflared-windows-amd64.exe` indir, `cloudflared.exe` olarak proje dizinine kaydet.

- [ ] **Step 3: Tunnel başlat**

Terminal 2:
```powershell
cloudflared tunnel --url http://localhost:8080
```

~20 saniye sonra expected çıktı:
```
INF +----------------------------+
INF |  Your quick Tunnel has been  |
INF |  created! Visit it at (it may|
INF |  take some time to be reachable)|
INF | https://abcd-1234.trycloudflare.com |
INF +----------------------------+
```

**Bu URL'yi kopyala** — pilot avukatlara bu link gönderilecek.

- [ ] **Step 4: Bağlantıyı doğrula**

Tarayıcıda `https://abcd-1234.trycloudflare.com` aç.

Expected: Jus Digitalis formu yükleniyor, 6 metin alanı görünüyor, kilit ikonu var.

- [ ] **Step 5: Uçtan uca test**

Formda doldur:
```
Davacı: Ahmet Yılmaz
Davalı: ABC Elektronik A.Ş.
Olay Özeti: 10.01.2026 tarihinde satın aldığım laptop ekranı 3 gün sonra bozuldu, iade talep ettim, reddedildi.
Talep: TKHK md. 11 uyarınca bedel iadesi veya yenisi
Deliller: Fatura, kargo takip, e-posta yazışması
Karşı Taraf Argümanları: Kullanıcı hatası iddiası
```

Expected: "Konsey toplanıyor..." → ~5-10 dakika → 4 sekme doluyor (Analiz / Dilekçe / Strateji / Emsal).

PDF İndir ve Word İndir butonları çalışıyor.

---

### Task 3: Dockerfile oluştur (Aşama 1b hazırlığı)

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`

- [ ] **Step 1: Dockerfile yaz**

`Dockerfile`:
```dockerfile
FROM python:3.11-slim

# ChromaDB derleme bağımlılıkları
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Bağımlılıkları önce kopyala (Docker layer cache — kod değişince yeniden pip install yapmaz)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# ChromaDB versiyon kilidi: crewai her güncellemede 1.1.1'e düşürür → pyo3 panic
RUN pip install "chromadb>=1.3.5,<2.0.0"

# Uygulama kodu ve font dosyaları
COPY . .

EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
```

- [ ] **Step 2: .dockerignore yaz**

`.dockerignore`:
```
chroma_db/
.venv/
venv/
__pycache__/
*.pyc
.env
.git/
```

Not: `fonts/` .dockerignore'a ekleme — DejaVuSans.ttf container içinde gerekli, `COPY . .` ile gelmeli.
Not: `mevzuat/` da ekleme — veri_yukleyici.py container içinde çalıştırılacak.
Not: `chroma_db/` hariç tutuldu — Oracle'da persistent volume olarak mount edilecek.

- [ ] **Step 3: Local Docker build testi**

```bash
docker build -t jus-digitalis .
```

Expected son satır: `Successfully built` veya `writing image sha256:...`

Hata alırsan `build-essential` eksik olabilir — Dockerfile'da `apt-get install` satırının doğru olduğundan emin ol.

- [ ] **Step 4: Container'ı test çalıştır**

```bash
docker run --rm -p 8081:8080 \
  -e TOGETHERAI_API_KEY=$(grep TOGETHERAI_API_KEY .env | cut -d= -f2) \
  -e OPENAI_API_KEY=NA \
  -v $(pwd)/chroma_db:/app/chroma_db \
  jus-digitalis
```

Expected: `INFO:     Application startup complete.`

Browser'da `http://localhost:8081` → form yükleniyor.

`Ctrl+C` ile durdur.

- [ ] **Step 5: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "chore: Dockerfile ve .dockerignore eklendi (Oracle VPS hazırlığı)"
```

---

### Task 4: docker-compose.yml ve .env.example oluştur

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.example`

- [ ] **Step 1: .env.example yaz**

`.env.example`:
```
# Together AI API anahtarı — https://api.together.xyz
TOGETHERAI_API_KEY=tgp_v1_buraya_yaz

# LiteLLM startup için gerekli dummy key — değiştirme
OPENAI_API_KEY=NA
```

- [ ] **Step 2: docker-compose.yml yaz**

`docker-compose.yml`:
```yaml
version: "3.9"

services:
  app:
    build: .
    restart: unless-stopped
    ports:
      - "8080:8080"
    env_file:
      - .env
    volumes:
      # ChromaDB kalıcı veri — container yeniden başlasa index kaybolmaz
      - chroma_data:/app/chroma_db
      # mevzuat PDF'leri — read-only, veri_yukleyici.py bunları okur
      - ./mevzuat:/app/mevzuat:ro

volumes:
  chroma_data:
    driver: local
```

- [ ] **Step 3: Local compose test**

```bash
docker compose up --build
```

Expected: `INFO:     Application startup complete.`

Browser'da `http://localhost:8080` → form yükleniyor.

`Ctrl+C` ile durdur.

- [ ] **Step 4: Commit**

```bash
git add docker-compose.yml .env.example
git commit -m "chore: docker-compose.yml ve .env.example eklendi"
```

---

### Task 5: Hetzner CX21 VPS kurulumu (Aşama 1b)

**Files:** Yeni dosya yok — Hetzner Console + SSH işlemleri.

> Ön koşul: Hetzner Cloud hesabı (cloud.hetzner.com) — kredi kartı veya PayPal. CX21: ~$6/ay (2 vCPU / 4 GB RAM / Ubuntu 24.04 / x86_64).

- [ ] **Step 1: Hetzner sunucu oluştur**

Hetzner Cloud Console → Projeler → Yeni Proje → `jus-digitalis` → Add Server:
- **Location:** Nuremberg (eu-central, KVKK için Almanya DC)
- **Image:** Ubuntu 24.04
- **Type:** Shared vCPU → **CX21** (2 vCPU, 4 GB RAM)
- **SSH Key:** "Add SSH Key" → local makinedeki `~/.ssh/id_rsa.pub` içeriğini yapıştır
  (yoksa: `ssh-keygen -t rsa -b 4096` ile oluştur)
- **Name:** `jus-digitalis-demo`
- Create Server'a tıkla

Expected: Sunucu `Running` durumuna geçer (~30 saniye).

Public IP'yi not al.

- [ ] **Step 2: SSH bağlantısı**

```bash
ssh root@<PUBLIC_IP>
```

Expected: `root@jus-digitalis-demo:~#` prompt.

- [ ] **Step 3: Docker kur**

```bash
curl -fsSL https://get.docker.com | sh
docker --version
```

Expected: `Docker version 26.x.x, build ...`

- [ ] **Step 4: Repo'yu clone'la**

```bash
git clone https://github.com/<KULLANICI_ADI>/ai-avukat-asistani.git
cd ai-avukat-asistani
```

- [ ] **Step 5: .env oluştur**

```bash
cp .env.example .env
nano .env
# TOGETHERAI_API_KEY satırını gerçek key ile güncelle
# Ctrl+X → Y → Enter ile kaydet
```

- [ ] **Step 6: Dosyaları yükle (local makineden)**

Yeni bir terminal aç:
```bash
# mevzuat PDF'leri (ChromaDB kaynağı)
scp -r mevzuat/ root@<PUBLIC_IP>:~/ai-avukat-asistani/

# Font dosyaları (PDF export için)
scp -r fonts/ root@<PUBLIC_IP>:~/ai-avukat-asistani/
```

Expected: Dosyalar aktarıldı mesajı, hata yok.

- [ ] **Step 7: ChromaDB index oluştur**

Sunucuda (SSH):
```bash
cd ~/ai-avukat-asistani
docker compose run --rm app python veri_yukleyici.py
```

Expected son satırlar:
```
... chunk yüklendi.
ChromaDB başarıyla oluşturuldu.
```

Bu işlem ~10 dakika sürebilir (PDF parsing + embedding).

- [ ] **Step 8: Uygulamayı başlat**

```bash
docker compose up -d
docker compose logs -f app
```

Expected: `INFO:     Application startup complete.`

`Ctrl+C` ile log takibinden çık (uygulama arka planda çalışmaya devam eder).

- [ ] **Step 9: Hetzner Firewall kur**

Hetzner Console → Firewalls → Create Firewall:
- **Name:** `jus-digitalis-fw`
- Inbound rules ekle:

| Protocol | Port | Source |
|---|---|---|
| TCP | 22 | Any |
| TCP | 80 | Any |
| TCP | 443 | Any |

Firewall'u sunucuya uygula: Apply to → `jus-digitalis-demo`.

- [ ] **Step 10: HTTP erişimini test et**

```bash
curl http://<PUBLIC_IP>:8080
```

Expected: HTML response (form içeriği görünüyor).

---

### Task 6: Nginx + Let's Encrypt SSL (Aşama 1b)

**Files:**
- Create: `nginx.conf` (referans için repo'ya kaydedilir)

> Ön koşul: Domain'in A kaydı Hetzner sunucusunun public IP'sine işaret ediyor olmalı. DNS yayılması ~5-30 dakika.

- [ ] **Step 1: Nginx ve certbot kur**

Hetzner sunucusunda:
```bash
sudo apt update
sudo apt install -y nginx certbot python3-certbot-nginx
```

- [ ] **Step 2: Nginx site config yaz**

```bash
sudo nano /etc/nginx/sites-available/jus-digitalis
```

İçerik:
```nginx
server {
    listen 80;
    server_name api.jusdigitalis.com;

    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        # CrewAI pipeline 5-10 dakika sürebilir — timeout uzun olmalı
        proxy_read_timeout 600s;
        proxy_send_timeout 600s;
        proxy_connect_timeout 60s;
        # SSE (polling) için buffer kapatılmalı
        proxy_buffering off;
    }
}
```

- [ ] **Step 3: Config aktif et ve nginx test**

```bash
sudo ln -s /etc/nginx/sites-available/jus-digitalis /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

Expected: `nginx: configuration file /etc/nginx/nginx.conf test is successful`

- [ ] **Step 4: SSL sertifikası al**

```bash
sudo certbot --nginx -d api.jusdigitalis.com
```

E-posta sor → gir. Şartları kabul et. "Redirect HTTP to HTTPS" → seç.

Expected:
```
Successfully received certificate.
Certificate is saved at: /etc/letsencrypt/live/api.jusdigitalis.com/fullchain.pem
```

- [ ] **Step 5: HTTPS'i doğrula**

```bash
curl https://api.jusdigitalis.com
```

Expected: HTML form response, SSL hatası yok.

Tarayıcıda `https://api.jusdigitalis.com` → form yükleniyor, kilit ikonu var.

- [ ] **Step 6: Uçtan uca test**

Task 2 Step 5'teki aynı form verisiyle test et. Expected: ~10 dakika içinde 4 bölümlü dossier, PDF + Word indirilebilir.

- [ ] **Step 7: nginx.conf'u repo'ya kaydet**

Local makinede:
```bash
scp root@<PUBLIC_IP>:/etc/nginx/sites-available/jus-digitalis nginx.conf
git add nginx.conf
git commit -m "chore: nginx.conf eklendi (Hetzner VPS Aşama 1b referans)"
```

---

## Self-Review

**Spec coverage:**
- Aşama 1a (Cloudflare Tunnel) → Task 2 ✓
- Aşama 1b (Hetzner CX21 VPS) → Tasks 3, 4, 5, 6 ✓
- requirements.txt → Task 1 ✓
- ChromaDB persistent volume → Task 4 docker-compose + Task 5 Step 7 ✓
- mevzuat + fonts SCP → Task 5 Step 6 ✓
- SSL → Task 6 ✓
- Uçtan uca test → Task 2 Step 5 + Task 6 Step 6 ✓

**Kapsam dışı (bu plan değil):**
- Basic auth / token — 2-3 tanıdık pilot için gerekli değil, URL bilinmiyorsa erişilemiyor
- KVKK Presidio — beta öncesi, bu planda yok
- Tauri masaüstü — ayrı plan
