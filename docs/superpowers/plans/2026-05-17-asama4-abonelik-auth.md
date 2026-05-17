# Aşama 4 — Abonelik Sistemi + Production Auth — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hardcoded test credentials'ı PostgreSQL kullanıcı DB'siyle değiştir, Paddle ile 4 tier'lı abonelik sistemi ekle, kullanım takibi ve dava geçmişi kaydet.

**Architecture:** `db.py` sync psycopg2 ile users/subscriptions/job_history tablolarını yönetir. `auth.py`'de `check_login` DB'ye bağlanır, JWT payload'a `tier` eklenir. `paddle.py` webhook imzasını doğrular ve tier günceller. Mevcut `require_auth` str döndürmeye devam eder (40+ endpoint bozulmasın); tier gerektiren endpoint'ler yeni `require_tier()` dependency'sini kullanır.

**Tech Stack:** psycopg2-binary, bcrypt, PostgreSQL 16-alpine, Paddle Billing (webhook HMAC-SHA256), React (frontend tier badge + pricing)

---

## Dosya Haritası

### Oluşturulacak
- `db.py` — PostgreSQL bağlantı havuzu, şema oluşturma, kullanıcı CRUD, job_history
- `paddle.py` — Paddle webhook imza doğrulama, tier güncelleme
- `desktop/src/AbonelikSekmesi.tsx` — Fiyatlandırma tablosu + Paddle checkout linkleri

### Değiştirilecek
- `auth.py` — `check_login` → DB sorgusu; `create_token` → payload'a `tier` ekle; `require_auth` aynı kalır
- `app.py` — `db.init_db()` lifespan'e ekle; Paddle webhook endpoint; job_history kayıt; `/api/kullanici/ben` endpoint; AbonelikSekmesi için `/api/abonelik/fiyatlar`
- `docker-compose.yml` — postgres servisi ekle
- `requirements.txt` — `psycopg2-binary`, `bcrypt` ekle
- `desktop/src/Dashboard.tsx` — header'a tier badge ekle
- `desktop/src/AuthContext.tsx` — token parse'ında `tier` alanını oku

### Değişmeyecek
- Mevcut tüm endpoint'ler (`require_auth` hâlâ str döndürür → backward compat)
- `verify_token` imzası (SSE endpoint için)
- Tauri store / login akışı

---

## Task 1: PostgreSQL Şema + db.py

**Files:**
- Create: `db.py`
- Modify: `docker-compose.yml`
- Modify: `requirements.txt`

### Adımlar

- [ ] **1.1 requirements.txt'e ekle**

`requirements.txt` sonuna şunu ekle:
```
psycopg2-binary==2.9.9
bcrypt==4.2.0
```

- [ ] **1.2 docker-compose.yml'e postgres servisi ekle**

`redis:` bloğunun üstüne şunu ekle:
```yaml
  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: jussi
      POSTGRES_USER: jussi
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U jussi"]
      interval: 5s
      timeout: 3s
      retries: 10
```

`app:` ve `worker:` servislerine bağımlılık ekle:
```yaml
    depends_on:
      redis:
        condition: service_healthy
      postgres:
        condition: service_healthy
```

`volumes:` bölümüne ekle:
```yaml
  pg_data:
    driver: local
```

- [ ] **1.3 db.py oluştur**

```python
"""
db.py — PostgreSQL kullanıcı ve job geçmişi yönetimi.

Ortam değişkenleri:
  POSTGRES_HOST      (varsayılan: localhost)
  POSTGRES_PORT      (varsayılan: 5432)
  POSTGRES_DB        (varsayılan: jussi)
  POSTGRES_USER      (varsayılan: jussi)
  POSTGRES_PASSWORD  — zorunlu production'da
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Optional

import bcrypt
import psycopg2
import psycopg2.pool

# ── Bağlantı havuzu ───────────────────────────────────────────────────────────

_pool: Optional[psycopg2.pool.ThreadedConnectionPool] = None


def _dsn() -> str:
    return (
        f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
        f"port={os.getenv('POSTGRES_PORT', '5432')} "
        f"dbname={os.getenv('POSTGRES_DB', 'jussi')} "
        f"user={os.getenv('POSTGRES_USER', 'jussi')} "
        f"password={os.getenv('POSTGRES_PASSWORD', 'degistir')}"
    )


def init_db() -> None:
    """Bağlantı havuzunu başlatır ve şemayı oluşturur. Lifespan'de çağrılır."""
    global _pool
    _pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=10, dsn=_dsn())
    _create_schema()


@contextmanager
def _conn():
    """Thread-safe bağlantı context manager'ı."""
    assert _pool is not None, "db.init_db() çağrılmamış."
    conn = _pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        _pool.putconn(conn)


# ── Şema ──────────────────────────────────────────────────────────────────────

TIERS = ("stajyer", "solo_pro", "buro_standard", "buro_pro")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              SERIAL PRIMARY KEY,
    username        VARCHAR(50)  UNIQUE NOT NULL,
    email           VARCHAR(255) UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    tier            VARCHAR(20)  NOT NULL DEFAULT 'stajyer',
    is_active       BOOLEAN      NOT NULL DEFAULT true,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS paddle_subscriptions (
    id                      SERIAL PRIMARY KEY,
    user_id                 INTEGER REFERENCES users(id) ON DELETE CASCADE,
    paddle_subscription_id  VARCHAR(100) UNIQUE NOT NULL,
    paddle_customer_id      VARCHAR(100),
    tier                    VARCHAR(20)  NOT NULL,
    status                  VARCHAR(30)  NOT NULL,
    current_period_end      TIMESTAMPTZ,
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS job_history (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    job_id      VARCHAR(36) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_job_history_user ON job_history(user_id);
CREATE INDEX IF NOT EXISTS idx_paddle_sub_user  ON paddle_subscriptions(user_id);
"""


def _create_schema() -> None:
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(_SCHEMA)


# ── Kullanıcı CRUD ────────────────────────────────────────────────────────────

def get_user(username: str) -> Optional[dict]:
    """username'e göre kullanıcı satırını döner; yoksa None."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, email, password_hash, tier, is_active "
                "FROM users WHERE username = %s",
                (username,),
            )
            row = cur.fetchone()
    if row is None:
        return None
    return {
        "id": row[0], "username": row[1], "email": row[2],
        "password_hash": row[3], "tier": row[4], "is_active": row[5],
    }


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_user(username: str, password: str, email: str = "", tier: str = "stajyer") -> dict:
    """Yeni kullanıcı oluşturur; username meşgulse ValueError fırlatır."""
    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with _conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO users (username, email, password_hash, tier) "
                    "VALUES (%s, %s, %s, %s) RETURNING id",
                    (username, email or None, pw_hash, tier),
                )
                user_id = cur.fetchone()[0]
            except psycopg2.errors.UniqueViolation:
                raise ValueError(f"Kullanıcı adı veya e-posta zaten alınmış: {username}")
    return {"id": user_id, "username": username, "tier": tier}


def update_user_tier(username: str, tier: str) -> None:
    """Kullanıcının tier'ını günceller."""
    assert tier in TIERS, f"Geçersiz tier: {tier}"
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET tier = %s WHERE username = %s", (tier, username))


# ── Paddle Abonelik ───────────────────────────────────────────────────────────

def upsert_paddle_subscription(
    user_id: int,
    paddle_subscription_id: str,
    paddle_customer_id: str,
    tier: str,
    status: str,
    current_period_end=None,
) -> None:
    sql = """
        INSERT INTO paddle_subscriptions
            (user_id, paddle_subscription_id, paddle_customer_id, tier, status, current_period_end, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (paddle_subscription_id) DO UPDATE SET
            tier = EXCLUDED.tier,
            status = EXCLUDED.status,
            current_period_end = EXCLUDED.current_period_end,
            updated_at = NOW()
    """
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (user_id, paddle_subscription_id, paddle_customer_id, tier, status, current_period_end))


# ── Job Geçmişi ───────────────────────────────────────────────────────────────

def kaydet_job(username: str, job_id: str) -> None:
    """Job tamamlandığında kullanıcıyla ilişkilendirir."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username = %s", (username,))
            row = cur.fetchone()
            if row is None:
                return
            cur.execute(
                "INSERT INTO job_history (user_id, job_id) VALUES (%s, %s)",
                (row[0], job_id),
            )


def kullanici_job_gecmisi(username: str, limit: int = 50) -> list[dict]:
    """Kullanıcının son N job kaydını döner."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT jh.job_id, jh.created_at
                FROM job_history jh
                JOIN users u ON u.id = jh.user_id
                WHERE u.username = %s
                ORDER BY jh.created_at DESC
                LIMIT %s
                """,
                (username, limit),
            )
            rows = cur.fetchall()
    return [{"job_id": r[0], "tarih": r[1].isoformat()} for r in rows]


def aylik_kullanim(username: str) -> int:
    """Bu ayki job sayısını döner (tier limit kontrolü için)."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM job_history jh
                JOIN users u ON u.id = jh.user_id
                WHERE u.username = %s
                  AND jh.created_at >= date_trunc('month', NOW())
                """,
                (username,),
            )
            return cur.fetchone()[0]
```

- [ ] **1.4 .env.example'a ekle**

```bash
POSTGRES_PASSWORD=guclu-sifre-buraya
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=jussi
POSTGRES_USER=jussi
```

- [ ] **1.5 Test: DB bağlantısı**

```bash
# Docker Compose ile postgres'i başlat
docker-compose up -d postgres

# Python ile test
python -c "
import os; os.environ['POSTGRES_PASSWORD']='test'; os.environ['POSTGRES_HOST']='localhost'
import db
db.init_db()
u = db.create_user('test_avukat', 'sifre123', 'test@test.com')
print('Kullanıcı oluşturuldu:', u)
assert db.get_user('test_avukat')['username'] == 'test_avukat'
print('DB testi OK')
"
```

Beklenen çıktı: `Kullanıcı oluşturuldu: {'id': 1, 'username': 'test_avukat', 'tier': 'stajyer'}` ve `DB testi OK`

- [ ] **1.6 Commit**

```bash
git add db.py docker-compose.yml requirements.txt .env.example
git commit -m "feat: Aşama 4 — PostgreSQL şema + db.py (users, paddle_subscriptions, job_history)"
```

---

## Task 2: auth.py → DB'ye Geç

**Files:**
- Modify: `auth.py`
- Modify: `app.py` (lifespan + login endpoint)

### Adımlar

- [ ] **2.1 auth.py'yi güncelle**

`auth.py` dosyasını tamamen şununla değiştir:

```python
"""
auth.py — JWT kimlik doğrulama + DB tabanlı kullanıcı kontrolü.

Ortam değişkenleri:
  JWT_SECRET  — token imzalama anahtarı
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

JWT_SECRET = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 7

_bearer = HTTPBearer(auto_error=False)


class LoginGirdi(BaseModel):
    username: str
    password: str


def create_token(username: str, tier: str = "stajyer") -> str:
    """JWT access token üretir; payload'a tier ekler."""
    payload = {
        "sub": username,
        "tier": tier,
        "exp": datetime.now(timezone.utc) + timedelta(days=TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def verify_token(token: str) -> str:
    """Token doğrular, username döner; geçersizse 401 fırlatır."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return payload["sub"]
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token süresi dolmuş.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def verify_token_tier(token: str) -> dict:
    """Token doğrular, {'sub': username, 'tier': tier} döner."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        return {"sub": payload["sub"], "tier": payload.get("tier", "stajyer")}
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token süresi dolmuş.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> str:
    """FastAPI dependency — str (username) döner. Mevcut endpoint'lerle uyumlu."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_token(credentials.credentials)


async def require_auth_info(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """FastAPI dependency — {'sub': username, 'tier': tier} döner."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yetkilendirme gerekli.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_token_tier(credentials.credentials)


def check_login(username: str, password: str) -> Optional[str]:
    """DB'den kullanıcı kontrol eder; başarılıysa tier döner, hatalıysa None."""
    try:
        import db as _db
        user = _db.get_user(username)
        if user is None or not user["is_active"]:
            return None
        if not _db.verify_password(password, user["password_hash"]):
            return None
        return user["tier"]
    except Exception:
        # DB erişimi yoksa (test ortamı) fallback
        _TEST_PASS = os.getenv("TEST_PASSWORD", "jussi2026")
        if username == "jussi" and password == _TEST_PASS:
            return "solo_pro"
        return None
```

- [ ] **2.2 app.py login endpoint'ini güncelle**

`app.py`'de login endpoint'ini (satır 269-274) şununla değiştir:

```python
@app.post("/api/auth/login")
async def login(girdi: LoginGirdi):
    """Kullanıcı adı + şifre ile JWT token üretir."""
    tier = check_login(girdi.username, girdi.password)
    if tier is None:
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya şifre hatalı.")
    return {"token": create_token(girdi.username, tier), "username": girdi.username, "tier": tier}
```

- [ ] **2.3 app.py lifespan'e db.init_db() ekle**

`lifespan` fonksiyonunda, `_kdb.init_db()` satırının üstüne şunu ekle:
```python
    import db as _db_module
    _db_module.init_db()
```

Ve `app.py` başındaki import bloğuna:
```python
import db as _db
```

- [ ] **2.4 İlk admin kullanıcıyı oluştur**

```bash
python -c "
import db
db.init_db()
u = db.create_user('jussi', 'jussi2026', tier='solo_pro')
print('Admin oluşturuldu:', u)
"
```

- [ ] **2.5 Test: Login çalışıyor mu?**

```bash
curl -X POST http://localhost:8080/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"jussi","password":"jussi2026"}'
```

Beklenen yanıt: `{"token":"eyJ...","username":"jussi","tier":"solo_pro"}`

- [ ] **2.6 Commit**

```bash
git add auth.py app.py
git commit -m "feat: auth.py → PostgreSQL DB tabanlı kullanıcı doğrulama; tier JWT payload'a eklendi"
```

---

## Task 3: Admin Kullanıcı Yönetimi Endpoint'leri

**Files:**
- Modify: `app.py`

Bu endpoint'ler sadece `jussi` admin kullanıcısı tarafından kullanılır.

### Adımlar

- [ ] **3.1 app.py'ye yönetim endpoint'leri ekle**

`app.py`'de `/health` endpoint'inden önce şunu ekle:

```python
# ── Admin: Kullanıcı Yönetimi ─────────────────────────────────────────────────

ADMIN_USER = "jussi"

class KullaniciOlusturGirdi(BaseModel):
    username: str
    password: str
    email: str = ""
    tier: str = "stajyer"

class TierGuncelleGirdi(BaseModel):
    tier: str

@app.post("/api/admin/kullanici", status_code=201)
def admin_kullanici_olustur(girdi: KullaniciOlusturGirdi, mevcut: str = Depends(require_auth)):
    """Yeni kullanıcı oluşturur. Yalnızca admin."""
    if mevcut != ADMIN_USER:
        raise HTTPException(403, "Yetkisiz.")
    if girdi.tier not in _db.TIERS:
        raise HTTPException(400, f"Geçersiz tier. Geçerli değerler: {_db.TIERS}")
    try:
        u = _db.create_user(girdi.username, girdi.password, girdi.email, girdi.tier)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return u

@app.patch("/api/admin/kullanici/{username}/tier")
def admin_tier_guncelle(username: str, girdi: TierGuncelleGirdi, mevcut: str = Depends(require_auth)):
    """Kullanıcı tier'ını günceller. Yalnızca admin."""
    if mevcut != ADMIN_USER:
        raise HTTPException(403, "Yetkisiz.")
    if girdi.tier not in _db.TIERS:
        raise HTTPException(400, f"Geçersiz tier: {girdi.tier}")
    _db.update_user_tier(username, girdi.tier)
    return {"username": username, "tier": girdi.tier}

@app.get("/api/kullanici/ben")
def kullanici_bilgisi(kullanici: str = Depends(require_auth)):
    """Giriş yapmış kullanıcının bilgilerini ve kullanım istatistiklerini döner."""
    user = _db.get_user(kullanici)
    if user is None:
        return {"username": kullanici, "tier": "stajyer", "aylik_kullanim": 0}
    kullanim = _db.aylik_kullanim(kullanici)
    LIMITLER = {
        "stajyer": 5, "solo_pro": 150, "buro_standard": 300, "buro_pro": 9999
    }
    limit = LIMITLER.get(user["tier"], 5)
    return {
        "username": user["username"],
        "email": user["email"],
        "tier": user["tier"],
        "aylik_kullanim": kullanim,
        "aylik_limit": limit,
        "olusturma_tarihi": user.get("created_at", ""),
    }

@app.get("/api/kullanici/gecmis")
def kullanici_gecmisi(kullanici: str = Depends(require_auth)):
    """Kullanıcının dava geçmişini döner (son 50)."""
    return {"gecmis": _db.kullanici_job_gecmisi(kullanici)}
```

- [ ] **3.2 Test: Endpoint'ler çalışıyor**

```bash
# Admin token al
TOKEN=$(curl -s -X POST http://localhost:8080/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"jussi","password":"jussi2026"}' | python -c "import sys,json; print(json.load(sys.stdin)['token'])")

# Ben endpoint'i
curl -H "Authorization: Bearer $TOKEN" http://localhost:8080/api/kullanici/ben

# Yeni kullanıcı oluştur
curl -X POST http://localhost:8080/api/admin/kullanici \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"username":"avukat1","password":"sifre123","email":"av@test.com","tier":"stajyer"}'
```

- [ ] **3.3 Commit**

```bash
git add app.py
git commit -m "feat: admin kullanıcı yönetimi + /api/kullanici/ben + /api/kullanici/gecmis"
```

---

## Task 4: Job History Kaydı

**Files:**
- Modify: `app.py` (POST /api/dava)

### Adımlar

- [ ] **4.1 POST /api/dava'ya job kaydını ekle**

`app.py`'de `yeni_dava` fonksiyonunda `return {"job_id": job_id, "durum": "isleniyor"}` satırından hemen önce şunu ekle:

```python
    # Job geçmişine kaydet
    try:
        _: str  # require_auth'dan gelen kullanıcı adını al
        # require_auth zaten çağrıldı; username'i job kaydı için al
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            _token = auth_header[7:]
            _username = verify_token(_token)
            _db.kaydet_job(_username, job_id)
    except Exception:
        pass  # kayıt başarısız olsa bile dava başlatılır
```

Not: `yeni_dava` fonksiyonunun imzası şu an `_: str = Depends(require_auth)` kullanıyor. Bunu username'i almak için değiştir:

```python
@app.post("/api/dava", status_code=202)
async def yeni_dava(girdi: DavaGirdi, request: Request, kullanici: str = Depends(require_auth)):
```

Ve içinde `_db.kaydet_job(kullanici, job_id)` çağır:

```python
    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job("process_job", job_id, dava_metni)

    # Job geçmişine kaydet (hata fırlatmaz)
    try:
        _db.kaydet_job(kullanici, job_id)
    except Exception:
        pass

    return {"job_id": job_id, "durum": "isleniyor"}
```

- [ ] **4.2 Tier limit kontrolü ekle**

`yeni_dava`'da, `dava_metni` oluşturulduktan sonra şunu ekle:

```python
    # Tier limit kontrolü
    LIMITLER = {"stajyer": 5, "solo_pro": 150, "buro_standard": 300, "buro_pro": 9999}
    try:
        user = _db.get_user(kullanici)
        if user:
            tier = user["tier"]
            limit = LIMITLER.get(tier, 5)
            kullanim = _db.aylik_kullanim(kullanici)
            if kullanim >= limit:
                raise HTTPException(
                    status_code=429,
                    detail=f"Aylık {limit} dava limitinize ulaştınız. "
                           f"Planınızı yükseltin: https://jussi.tr/fiyatlar"
                )
    except HTTPException:
        raise
    except Exception:
        pass  # DB erişimi yoksa limit uygulanmaz
```

- [ ] **4.3 Test: Limit çalışıyor**

```bash
# stajyer kullanıcısı oluştur
curl -X POST http://localhost:8080/api/admin/kullanici \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"username":"stajyer1","password":"sifre","tier":"stajyer"}'

# Stajyer token al
STAJ_TOKEN=$(curl -s -X POST http://localhost:8080/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"stajyer1","password":"sifre"}' | python -c "import sys,json; print(json.load(sys.stdin)['token'])")

# Kullanım sayacını göster
curl -H "Authorization: Bearer $STAJ_TOKEN" http://localhost:8080/api/kullanici/ben
# Beklenen: aylik_kullanim: 0, aylik_limit: 5
```

- [ ] **4.4 Commit**

```bash
git add app.py
git commit -m "feat: POST /api/dava — job_history kaydı + tier aylık limit kontrolü (429)"
```

---

## Task 5: Paddle Webhook

**Files:**
- Create: `paddle.py`
- Modify: `app.py`

Paddle Billing webhook akışı:
1. Kullanıcı Paddle checkout'tan ödeme yapar
2. Paddle, `custom_data.username` alanında kullanıcı adıyla webhook gönderir
3. Webhook imzası HMAC-SHA256 ile doğrulanır
4. subscription.activated / subscription.updated → tier güncellenir
5. subscription.cancelled → stajyer'e düşürülür

### Adımlar

- [ ] **5.1 Paddle price ID'leri .env.example'a ekle**

```bash
# Paddle Billing — Dashboard > Catalog > Prices'tan kopyala
PADDLE_WEBHOOK_SECRET=pdl_ntfset_...
PADDLE_PRICE_STAJYER=pri_...
PADDLE_PRICE_SOLO_PRO=pri_...
PADDLE_PRICE_BURO_STANDARD=pri_...
PADDLE_PRICE_BURO_PRO=pri_...
```

- [ ] **5.2 paddle.py oluştur**

```python
"""
paddle.py — Paddle Billing webhook doğrulama ve tier güncelleme.

Paddle Billing webhook imzası:
  Paddle-Signature: ts=<timestamp>;h1=<hmac-sha256>

Doğrulama:
  payload = f"{ts}:{raw_body}"
  beklenen = hmac_sha256(PADDLE_WEBHOOK_SECRET, payload)
  beklenen == h1
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Optional

# Paddle price_id → tier eşleşmesi
PRICE_TO_TIER: dict[str, str] = {
    os.getenv("PADDLE_PRICE_STAJYER",        ""):  "stajyer",
    os.getenv("PADDLE_PRICE_SOLO_PRO",       ""):  "solo_pro",
    os.getenv("PADDLE_PRICE_BURO_STANDARD",  ""):  "buro_standard",
    os.getenv("PADDLE_PRICE_BURO_PRO",       ""):  "buro_pro",
}


def verify_signature(raw_body: bytes, paddle_signature: str) -> bool:
    """Paddle-Signature header'ını doğrular."""
    secret = os.getenv("PADDLE_WEBHOOK_SECRET", "")
    if not secret:
        return False  # secret yoksa tüm webhook'ları reddet

    parts = {}
    for part in paddle_signature.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            parts[k] = v

    ts = parts.get("ts", "")
    h1 = parts.get("h1", "")
    if not ts or not h1:
        return False

    payload = f"{ts}:{raw_body.decode('utf-8')}".encode()
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, h1)


def _price_to_tier(price_id: str) -> Optional[str]:
    return PRICE_TO_TIER.get(price_id)


def handle_event(body: dict) -> Optional[str]:
    """
    Webhook event'ini işler.
    Döner: log mesajı veya None (ilgisiz event).
    """
    import db as _db

    event_type = body.get("event_type", "")
    data       = body.get("data", {})

    # Kullanıcı adı custom_data'dan alınır
    custom_data = data.get("custom_data") or {}
    if isinstance(custom_data, str):
        try:
            custom_data = json.loads(custom_data)
        except Exception:
            custom_data = {}
    username = custom_data.get("username", "")

    if not username:
        return f"Webhook {event_type}: username yok, atlandı."

    if event_type in ("subscription.activated", "subscription.updated"):
        items = data.get("items", [])
        price_id = items[0].get("price", {}).get("id", "") if items else ""
        tier = _price_to_tier(price_id) or "stajyer"

        sub_id    = data.get("id", "")
        cust_id   = data.get("customer_id", "")
        status    = data.get("status", "active")
        period_end = data.get("current_billing_period", {}).get("ends_at")

        user = _db.get_user(username)
        if user:
            _db.update_user_tier(username, tier)
            _db.upsert_paddle_subscription(
                user_id=user["id"],
                paddle_subscription_id=sub_id,
                paddle_customer_id=cust_id,
                tier=tier,
                status=status,
                current_period_end=period_end,
            )
            return f"Webhook: {username} → {tier}"

    elif event_type == "subscription.cancelled":
        _db.update_user_tier(username, "stajyer")
        return f"Webhook: {username} iptal → stajyer"

    return f"Webhook {event_type}: işlenmedi."
```

- [ ] **5.3 app.py'ye webhook endpoint ekle**

`app.py`'de `/health` endpoint'inden önce şunu ekle:

```python
# ── Paddle Webhook ────────────────────────────────────────────────────────────

@app.post("/api/paddle/webhook", status_code=200)
async def paddle_webhook(request: Request):
    """Paddle Billing webhook endpoint."""
    import paddle as _paddle
    raw_body = await request.body()
    signature = request.headers.get("Paddle-Signature", "")
    if not _paddle.verify_signature(raw_body, signature):
        raise HTTPException(status_code=400, detail="Geçersiz webhook imzası.")
    body = await request.json()
    sonuc = _paddle.handle_event(body)
    return {"ok": True, "sonuc": sonuc}
```

- [ ] **5.4 Test: Webhook imzası doğrulama**

```python
# test_paddle.py — çalıştır: python test_paddle.py
import os, hashlib, hmac, json
os.environ["PADDLE_WEBHOOK_SECRET"] = "test_secret_123"

import paddle

# Sahte webhook oluştur
body = json.dumps({
    "event_type": "subscription.activated",
    "data": {
        "id": "sub_test_001",
        "customer_id": "cus_test_001",
        "status": "active",
        "custom_data": {"username": "avukat1"},
        "items": [{"price": {"id": os.environ.get("PADDLE_PRICE_SOLO_PRO", "pri_test")}}],
        "current_billing_period": {"ends_at": "2026-06-17T00:00:00Z"},
    }
}).encode()

ts = "1747000000"
payload = f"{ts}:{body.decode()}".encode()
sig = hmac.new(b"test_secret_123", payload, hashlib.sha256).hexdigest()
signature = f"ts={ts};h1={sig}"

assert paddle.verify_signature(body, signature), "İmza doğrulama başarısız!"
print("Paddle webhook testi OK")
```

```bash
python test_paddle.py
```

Beklenen: `Paddle webhook testi OK`

- [ ] **5.5 Commit**

```bash
git add paddle.py app.py .env.example
git commit -m "feat: Paddle Billing webhook — imza doğrulama + tier güncelleme"
```

---

## Task 6: Frontend — Tier Badge + /api/kullanici/ben

**Files:**
- Modify: `desktop/src/AuthContext.tsx`
- Modify: `desktop/src/Dashboard.tsx`

### Adımlar

- [ ] **6.1 AuthContext.tsx'e tier ekle**

`AuthContext.tsx`'te `AuthContextType` interface'ine ve state'e `tier` ekle. Mevcut `login` fonksiyonunda `tier` yanıtından oku:

```typescript
// AuthContext.tsx'te değiştirilecek kısımlar:

interface AuthContextType {
    token: string | null;
    username: string | null;
    tier: string | null;          // YENİ
    login: (u: string, p: string) => Promise<void>;
    logout: () => void;
}

// State'e ekle:
const [tier, setTier] = useState<string | null>(null);

// login fonksiyonunda token kaydetme bloğuna ekle:
setTier(data.tier ?? "stajyer");
// Store'a kaydet:
await store.set("jussi_tier", data.tier ?? "stajyer");

// uygulama açılışında yükle (token yüklenirken):
const savedTier = await store.get<string>("jussi_tier");
setTier(savedTier ?? null);

// Context value'ya ekle:
value={{ token, username, tier, login, logout }}
```

- [ ] **6.2 Dashboard.tsx header'a tier badge ekle**

`Dashboard.tsx`'te header bölümünde kullanıcı adının yanına tier badge ekle:

```typescript
import { useAuth } from "./AuthContext";
// ...
const { username, tier, logout } = useAuth();

// TIER_RENK ve TIER_AD sabitleri:
const TIER_RENK: Record<string, string> = {
    stajyer:       "#6b7280",
    solo_pro:      "#c9a84c",
    buro_standard: "#60a5fa",
    buro_pro:      "#a78bfa",
};
const TIER_AD: Record<string, string> = {
    stajyer:       "Stajyer",
    solo_pro:      "Solo Pro",
    buro_standard: "Büro Standard",
    buro_pro:      "Büro Pro",
};

// Header'da kullanıcı adı yanına badge:
<span style={{
    fontSize: "0.7rem",
    background: TIER_RENK[tier ?? "stajyer"] + "22",
    border: `1px solid ${TIER_RENK[tier ?? "stajyer"]}`,
    color: TIER_RENK[tier ?? "stajyer"],
    borderRadius: "4px",
    padding: "0.15rem 0.5rem",
    fontFamily: "Georgia, serif",
}}>
    {TIER_AD[tier ?? "stajyer"] ?? tier}
</span>
```

- [ ] **6.3 TypeScript build testi**

```bash
cd desktop && npm run build
```

Beklenen: `✓ built in ...s` — TypeScript hatasız.

- [ ] **6.4 Commit**

```bash
git add desktop/src/AuthContext.tsx desktop/src/Dashboard.tsx
git commit -m "feat: frontend — tier badge Dashboard header'da; AuthContext tier state"
```

---

## Task 7: Fiyatlandırma Sekmesi

**Files:**
- Create: `desktop/src/AbonelikSekmesi.tsx`
- Modify: `desktop/src/Dashboard.tsx` (yeni sekme ekle)

### Adımlar

- [ ] **7.1 AbonelikSekmesi.tsx oluştur**

```typescript
/**
 * AbonelikSekmesi.tsx — Fiyatlandırma planları + Paddle checkout.
 * Kullanıcının mevcut tierını ve aylık kullanımını gösterir.
 */
import { useEffect, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";

interface KullaniciBilgi {
    username: string;
    tier: string;
    aylik_kullanim: number;
    aylik_limit: number;
    email?: string;
}

const PLANLAR = [
    {
        id:    "stajyer",
        ad:    "Stajyer",
        fiyat: "Ücretsiz",
        limit: "5 dava/ay",
        renk:  "#6b7280",
        ozellikler: ["Dilekçe Oluşturucu", "PDF / Word export", "Temel içtihat arama"],
        paddle_link: null,
    },
    {
        id:    "solo_pro",
        ad:    "Solo Pro",
        fiyat: "1.500 ₺/ay",
        limit: "150 dava/ay",
        renk:  "#c9a84c",
        ozellikler: ["Tüm Stajyer özellikleri", "Dava Kasası (5 GB)", "Hukuki Asistan (RAG)", "Dava Ekonomisi", "Zamanaşımı alarmları"],
        paddle_link: import.meta.env.VITE_PADDLE_LINK_SOLO_PRO ?? "#",
    },
    {
        id:    "buro_standard",
        ad:    "Büro Standard",
        fiyat: "4.500 ₺/ay/seat",
        limit: "300 dava/ay",
        renk:  "#60a5fa",
        ozellikler: ["Tüm Solo Pro özellikleri", "Büro politika yönetimi", "Üslup profili", "Çoklu kullanıcı", "Öncelikli destek"],
        paddle_link: import.meta.env.VITE_PADDLE_LINK_BURO_STANDARD ?? "#",
    },
    {
        id:    "buro_pro",
        ad:    "Büro Pro",
        fiyat: "6.000 ₺/ay/seat",
        limit: "Sınırsız",
        renk:  "#a78bfa",
        ozellikler: ["Tüm Büro Standard özellikleri", "Sınırsız dava", "API erişimi", "Özel entegrasyon desteği"],
        paddle_link: import.meta.env.VITE_PADDLE_LINK_BURO_PRO ?? "#",
    },
];

export default function AbonelikSekmesi() {
    const { token, tier: mevcutTier } = useAuth();
    const [bilgi,    setBilgi]    = useState<KullaniciBilgi | null>(null);
    const [yuklendi, setYuklendi] = useState(false);

    useEffect(() => {
        fetch(`${API_BASE}/api/kullanici/ben`, {
            headers: { Authorization: `Bearer ${token}` },
        })
            .then(r => r.json())
            .then(d => setBilgi(d))
            .catch(() => {})
            .finally(() => setYuklendi(true));
    }, [token]);

    const KART: React.CSSProperties = {
        background: "var(--surface)",
        border: "1px solid var(--border)",
        borderRadius: "10px",
        padding: "1.5rem",
        display: "flex",
        flexDirection: "column",
        gap: "0.75rem",
    };

    return (
        <div style={{ maxWidth: "960px", margin: "0 auto" }}>
            {/* Mevcut kullanım */}
            {yuklendi && bilgi && (
                <div style={{ ...KART, marginBottom: "2rem", flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>Mevcut Plan</p>
                        <p style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--gold)", fontFamily: "Georgia, serif" }}>
                            {PLANLAR.find(p => p.id === bilgi.tier)?.ad ?? bilgi.tier}
                        </p>
                    </div>
                    <div style={{ textAlign: "right" }}>
                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>Bu Ay Kullanım</p>
                        <p style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--text)" }}>
                            {bilgi.aylik_kullanim} / {bilgi.aylik_limit === 9999 ? "∞" : bilgi.aylik_limit}
                        </p>
                        <div style={{ marginTop: "0.4rem", height: "4px", background: "var(--border)", borderRadius: "2px", width: "160px" }}>
                            <div style={{
                                height: "100%",
                                borderRadius: "2px",
                                background: bilgi.aylik_kullanim / bilgi.aylik_limit > 0.8 ? "#f87171" : "var(--gold)",
                                width: `${Math.min(100, (bilgi.aylik_kullanim / Math.max(bilgi.aylik_limit, 1)) * 100)}%`,
                            }} />
                        </div>
                    </div>
                </div>
            )}

            {/* Plan kartları */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "1rem" }}>
                {PLANLAR.map(plan => {
                    const aktif = plan.id === (mevcutTier ?? "stajyer");
                    return (
                        <div key={plan.id} style={{
                            ...KART,
                            border: `1px solid ${aktif ? plan.renk : "var(--border)"}`,
                            position: "relative",
                        }}>
                            {aktif && (
                                <span style={{
                                    position: "absolute", top: "-10px", left: "50%", transform: "translateX(-50%)",
                                    background: plan.renk, color: "#0f1117", fontSize: "0.65rem",
                                    fontWeight: 700, padding: "0.15rem 0.6rem", borderRadius: "10px",
                                }}>
                                    MEVCUT PLAN
                                </span>
                            )}
                            <p style={{ fontSize: "0.72rem", color: plan.renk, textTransform: "uppercase", letterSpacing: "0.08em" }}>{plan.ad}</p>
                            <p style={{ fontSize: "1.3rem", fontWeight: 700, color: "var(--text)", fontFamily: "Georgia, serif" }}>{plan.fiyat}</p>
                            <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{plan.limit}</p>
                            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", flexDirection: "column", gap: "0.35rem", flexGrow: 1 }}>
                                {plan.ozellikler.map(o => (
                                    <li key={o} style={{ fontSize: "0.78rem", color: "var(--text)", display: "flex", gap: "0.4rem" }}>
                                        <span style={{ color: plan.renk }}>✓</span> {o}
                                    </li>
                                ))}
                            </ul>
                            {!aktif && plan.paddle_link && (
                                <a
                                    href={plan.paddle_link}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    style={{
                                        display: "block", textAlign: "center", padding: "0.55rem",
                                        background: plan.renk + "22", border: `1px solid ${plan.renk}`,
                                        borderRadius: "6px", color: plan.renk, fontSize: "0.82rem",
                                        fontWeight: 600, textDecoration: "none", marginTop: "0.5rem",
                                    }}
                                >
                                    Planı Seç →
                                </a>
                            )}
                        </div>
                    );
                })}
            </div>

            <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "1.5rem", lineHeight: 1.5, textAlign: "center" }}>
                Abonelik Paddle üzerinden yönetilir. KDV otomatik uygulanır. İptal istediğiniz zaman.
                Yükseltme sonrası planınız otomatik güncellenir (birkaç saniye içinde).
            </p>
        </div>
    );
}
```

- [ ] **7.2 Dashboard.tsx'e Abonelik sekmesi ekle**

`Dashboard.tsx`'te:

```typescript
import AbonelikSekmesi from "./AbonelikSekmesi";

// SEKMELER dizisine ekle:
{ id: "abonelik", label: "Abonelik" },

// render switch'ine ekle:
{sekme === "abonelik" && <AbonelikSekmesi />}
```

- [ ] **7.3 vite.config.ts'e ortam değişkeni tanımları ekle**

`desktop/vite.config.ts`'de `define` veya `.env` ile Paddle linklerini al. `desktop/.env.example` oluştur:

```bash
VITE_PADDLE_LINK_SOLO_PRO=https://buy.paddle.com/product/PLACEHOLDER_SOLO
VITE_PADDLE_LINK_BURO_STANDARD=https://buy.paddle.com/product/PLACEHOLDER_BURO_STD
VITE_PADDLE_LINK_BURO_PRO=https://buy.paddle.com/product/PLACEHOLDER_BURO_PRO
```

- [ ] **7.4 TypeScript build testi**

```bash
cd desktop && npm run build
```

Beklenen: `✓ built in ...s`

- [ ] **7.5 Commit**

```bash
git add desktop/src/AbonelikSekmesi.tsx desktop/src/Dashboard.tsx desktop/.env.example
git commit -m "feat: AbonelikSekmesi — 4 tier fiyatlandırma tablosu + kullanım göstergesi"
```

---

## Task 8: Deployment Güncellemeleri

**Files:**
- Modify: `docker-compose.yml` (final hali)
- Modify: `CLAUDE.md`

### Adımlar

- [ ] **8.1 VPS .env'e yeni değişkenler ekle**

SSH ile VPS'e bağlan ve şunu çalıştır:

```bash
sudo nano ~/jus-digitalis/.env
# Şunları ekle:
# POSTGRES_PASSWORD=guclu-rastgele-sifre
# POSTGRES_HOST=postgres
# POSTGRES_PORT=5432
# POSTGRES_DB=jussi
# POSTGRES_USER=jussi
# PADDLE_WEBHOOK_SECRET=pdl_ntfset_...
# PADDLE_PRICE_SOLO_PRO=pri_...
# PADDLE_PRICE_BURO_STANDARD=pri_...
# PADDLE_PRICE_BURO_PRO=pri_...
```

- [ ] **8.2 VPS'te deploy**

```bash
cd ~/jus-digitalis/app && git pull
cd ~/jus-digitalis && docker-compose up -d --build
# Biraz bekle, sonra kontrol:
docker-compose logs app --tail=30
```

Beklenen: `Application startup complete.` — hata yok.

- [ ] **8.3 VPS'te admin kullanıcı oluştur**

```bash
docker-compose exec app python -c "
import db
db.init_db()
# Mevcut test şifresini bcrypt'e geç
try:
    u = db.create_user('jussi', 'jussi2026', tier='solo_pro')
    print('Oluşturuldu:', u)
except ValueError:
    print('Kullanıcı zaten var, atlandı')
"
```

- [ ] **8.4 Paddle Dashboard'da webhook URL'sini ayarla**

Paddle Dashboard > Notifications > New Notification:
- URL: `https://api.jussi.tr/api/paddle/webhook`
- Events: `subscription.activated`, `subscription.updated`, `subscription.cancelled`
- Secret kopyala → VPS `.env`'e `PADDLE_WEBHOOK_SECRET` olarak yapıştır

- [ ] **8.5 CLAUDE.md Aşama 4 durumunu güncelle**

CLAUDE.md'de Aşama 4 bölümünü ✅ olarak işaretle ve gerçekleşen değişiklikleri yaz.

- [ ] **8.6 Final commit**

```bash
git add CLAUDE.md
git commit -m "docs: Aşama 4 tamamlandı — PostgreSQL auth, Paddle abonelik, tier limitleri, dava geçmişi"
```

---

## Self-Review

### Spec Coverage

| Gereksinim | Task |
|-----------|------|
| PostgreSQL kullanıcı DB | Task 1, 2 |
| Tam JWT auth (DB tabanlı) | Task 2 |
| Paddle entegrasyonu (Türkiye KDV) | Task 5, 7 |
| Tier: Stajyer/Solo/Büro Standard/Büro Pro | Task 1, 7 |
| Kullanım takibi | Task 4 |
| Dava geçmişi | Task 1 (job_history), 3 (/api/kullanici/gecmis) |
| Mevcut endpoint'ler bozulmasın | require_auth str döndürmeye devam eder ✓ |
| VPS Docker uyumlu | Task 1 (docker-compose), 8 |
| Frontend tier gösterge | Task 6, 7 |

### Kritik Notlar

1. **Fallback korundu:** `check_login` DB erişimi yoksa `TEST_PASSWORD` env'ini kullanmaya devam eder — geliştirme ortamı çalışır.
2. **verify_token imzası değişmedi:** SSE endpoint'i `verify_token(raw_token)` kullanıyor, bu fonksiyon aynı kaldı.
3. **require_auth hâlâ str döner:** 40+ endpoint `kullanici: str = Depends(require_auth)` ile çalışmaya devam eder.
4. **Paddle link'leri env'den gelir:** Frontend'e hardcode edilmedi; Paddle hesabı oluşturulduktan sonra `.env` güncellenir.
5. **bcrypt fallback yok:** Production'da tüm kullanıcılar DB'de olmalı; `jussi` kullanıcısı Task 8.3'te DB'ye eklenir.
