# Self-Servis Web Beta Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Avukat jussi.tr'den kayıt olup e-posta doğrulamasıyla 14 günlük deneme hesabı açar ve uygulamayı tarayıcıda (`/app`) kullanır.

**Architecture:** Backend'e `kayit.py` router'ı (kayıt/doğrulama/şifre sıfırlama, Redis'te 15 dk TTL'li kodlar, Brevo e-posta), `users` tablosuna `deneme` tier + `deneme_bitis` sütunu, JWT'de tembel deneme düşürme. Frontend'de ortam tespitli router (Tauri→MemoryRouter, web→BrowserRouter+basename) + `KayitPage`; statik build FastAPI'den `/app` altında SPA-fallback ile servis edilir. Dockerfile'a Node builder aşaması eklenir.

**Tech Stack:** FastAPI + PostgreSQL (psycopg2) + Redis, PyJWT, bcrypt, httpx (Brevo API), React 19 + react-router-dom + Vite, Docker multi-stage.

**Spec:** `docs/superpowers/specs/2026-07-07-self-servis-web-beta-design.md`

**Önemli ortam notu:** Backend pytest bu Mac'te ÇALIŞMAZ (psycopg2/arq/crewai kurulu değil — gerçek test ortamı diğer PC/VPS). Backend test adımlarında komutu çalıştırmayı dene; `No module named pytest` alırsan `python3 -m py_compile <dosyalar>` ile sözdizimi doğrula, testlerin gerçek ortamda koşulacağını commit mesajında belirtme (normal akış). Frontend vitest/tsc bu makinede çalışır.

---

## Dosya Haritası

| Dosya | İş |
|-------|-----|
| `db.py` (değişir) | `deneme` tier, `deneme_bitis` sütunu+migration, `get_user`'a alan, `create_deneme_kullanici`, `update_password` |
| `auth.py` (değişir) | `create_token`'a `deneme_bitis`, `verify_token_tier`'da tembel düşürme |
| `services/eposta.py` (yeni) | Brevo API / log-fallback tek fonksiyon |
| `kayit.py` (yeni, root — `paddle.py` gibi) | 4 endpoint'li APIRouter |
| `app.py` (değişir) | router include, login'de kalıcı düşürme, LIMITLER'e `deneme`, `/app` statik servis |
| `rate_limit.py` (değişir) | LIMITLER'e `deneme` |
| `tests/test_kayit.py` (yeni) | token + endpoint + statik servis testleri |
| `desktop/vite.config.ts` (değişir) | koşullu `base: "/app/"` |
| `desktop/package.json` (değişir) | `build:web` script |
| `desktop/src/App.tsx` (değişir) | router seçimi + `/kayit`, `/sifre-sifirla` route'ları |
| `desktop/src/AuthContext.tsx` (değişir) | `tokenIleGiris()` |
| `desktop/src/KayitPage.tsx` (yeni) | 2 adımlı kayıt |
| `desktop/src/SifreSifirlaPage.tsx` (yeni) | 2 adımlı sıfırlama |
| `desktop/src/LoginPage.tsx` (değişir) | kayıt + şifremi unuttum bağlantıları |
| `desktop/src/test/kayit_page.test.tsx` (yeni) | vitest smoke |
| `Dockerfile` + `.dockerignore` (değişir) | Node web-builder aşaması |
| `landing/index.html` (değişir) | mailto CTA → `/app/kayit` |
| `docs/claude/deployment.md` (değişir) | yeni env değişkenleri + build notu |

---

### Task 1: db.py — deneme tier'ı ve deneme_bitis sütunu

**Files:**
- Modify: `db.py:69` (TIERS), `db.py:71-105` (_SCHEMA), `db.py:116-132` (get_user), dosya sonuna 2 yeni fonksiyon

- [ ] **Step 1: TIERS'a "deneme" ekle**

`db.py:69`:
```python
TIERS = ("stajyer", "solo_pro", "buro_standard", "buro_pro", "deneme")
```

- [ ] **Step 2: _SCHEMA'ya migration satırı ekle**

`db.py`'de mevcut `ALTER TABLE users ADD COLUMN IF NOT EXISTS is_admin ...` satırının hemen altına:
```sql
ALTER TABLE users ADD COLUMN IF NOT EXISTS deneme_bitis TIMESTAMPTZ;
```

- [ ] **Step 3: get_user'a deneme_bitis alanı ekle**

SELECT listesine `deneme_bitis` (en sona), dict'e:
```python
            cur.execute(
                "SELECT id, username, email, password_hash, tier, is_active, is_admin, created_at, deneme_bitis "
                "FROM users WHERE username = %s",
                (username,),
            )
```
ve dönüş dict'ine (`"created_at"` satırından sonra):
```python
        "deneme_bitis": row[8].isoformat() if row[8] else None,
```

- [ ] **Step 4: create_deneme_kullanici + update_password fonksiyonlarını ekle**

`db.py`'de `set_admin`'den sonra:
```python
def create_deneme_kullanici(email: str, password_hash: str) -> dict:
    """14 günlük deneme hesabı açar; e-posta hem username hem email olur.

    password_hash bcrypt ile önceden hash'lenmiş olmalıdır (kayıt akışında
    şifre Redis'te yalnızca hash olarak bekletilir).
    """
    with _conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO users (username, email, password_hash, tier, deneme_bitis) "
                    "VALUES (%s, %s, %s, 'deneme', NOW() + INTERVAL '14 days') "
                    "RETURNING id, deneme_bitis",
                    (email, email, password_hash),
                )
                row = cur.fetchone()
            except psycopg2.errors.UniqueViolation:
                raise ValueError(f"E-posta zaten kayıtlı: {email}")
    return {"id": row[0], "username": email, "tier": "deneme",
            "deneme_bitis": row[1].isoformat()}


def update_password(username: str, yeni_sifre: str) -> None:
    """Kullanıcının şifresini günceller (şifre sıfırlama akışı)."""
    pw_hash = bcrypt.hashpw(yeni_sifre.encode(), bcrypt.gensalt()).decode()
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE username = %s",
                (pw_hash, username),
            )
```

- [ ] **Step 5: Sözdizimi doğrula**

Run: `python3 -m py_compile db.py`
Expected: sessiz çıkış (hata yok)

- [ ] **Step 6: Commit**

```bash
git add db.py
git commit -m "feat(db): deneme tier'ı + deneme_bitis sütunu + deneme hesabı/şifre fonksiyonları"
```

---

### Task 2: auth.py — token'da deneme_bitis + tembel düşürme (TDD)

**Files:**
- Modify: `auth.py:37-46` (create_token), `auth.py:49-76` (verify_token_tier)
- Test: `tests/test_kayit.py` (yeni dosya, token bölümü)

- [ ] **Step 1: Failing testleri yaz**

`tests/test_kayit.py` (yeni dosya):
```python
"""Self-servis kayıt + deneme tier'ı — birim testleri."""
from datetime import datetime, timedelta, timezone

import pytest

from auth import create_token, verify_token_tier


# ── Token: deneme_bitis + tembel düşürme ─────────────────────────────────────

def test_create_token_deneme_bitis_payload():
    """deneme_bitis verilirse token payload'unda taşınmalı."""
    bitis = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
    token = create_token("ali@ornek.com", "deneme", deneme_bitis=bitis)
    info = verify_token_tier(token)
    assert info["tier"] == "deneme"
    assert info["deneme_bitis"] == bitis


def test_create_token_deneme_bitis_yoksa_none():
    token = create_token("ali", "stajyer")
    info = verify_token_tier(token)
    assert info["deneme_bitis"] is None


def test_suresi_dolmus_deneme_stajyere_duser():
    """deneme_bitis geçmişse verify tier'ı stajyer olarak dönmeli."""
    bitis = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    token = create_token("ali@ornek.com", "deneme", deneme_bitis=bitis)
    info = verify_token_tier(token)
    assert info["tier"] == "stajyer"


def test_suresi_dolmamis_deneme_deneme_kalir():
    bitis = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    token = create_token("ali@ornek.com", "deneme", deneme_bitis=bitis)
    info = verify_token_tier(token)
    assert info["tier"] == "deneme"


def test_bozuk_deneme_bitis_tieri_dusurmez():
    """Parse edilemeyen deneme_bitis düşürme yapmamalı (fail-open)."""
    token = create_token("ali@ornek.com", "deneme", deneme_bitis="bozuk-tarih")
    info = verify_token_tier(token)
    assert info["tier"] == "deneme"
```

- [ ] **Step 2: Testlerin FAIL ettiğini doğrula**

Run: `python3 -m pytest tests/test_kayit.py -v` (gerçek ortamda)
Expected: FAIL — `create_token() got an unexpected keyword argument 'deneme_bitis'`
Bu Mac'te pytest yoksa: bu adımı atla, Step 4'te py_compile doğrulaması yap.

- [ ] **Step 3: auth.py'yi güncelle**

`create_token` (auth.py:37) şu hale gelir:
```python
def create_token(username: str, tier: str = "stajyer",
                 deneme_bitis: Optional[str] = None) -> str:
    """JWT access token üretir; payload'a tier, iat ve (varsa) deneme_bitis ekler."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "tier": tier,
        "iat": int(now.timestamp()),
        "exp": now + timedelta(days=TOKEN_EXPIRE_DAYS),
    }
    if deneme_bitis:
        payload["deneme_bitis"] = deneme_bitis
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)
```

`verify_token_tier` içinde `return { ... }` bloğu şu hale gelir (try'ın içinde, sub kontrolünden sonra):
```python
        tier = payload.get("tier", "stajyer")
        deneme_bitis = payload.get("deneme_bitis")
        # Tembel düşürme: deneme süresi geçmişse istek stajyer olarak işlenir.
        # Kalıcı DB düşürmesi login sırasında yapılır (app.py).
        if tier == "deneme" and deneme_bitis:
            try:
                if datetime.fromisoformat(deneme_bitis) < datetime.now(timezone.utc):
                    tier = "stajyer"
            except ValueError:
                pass
        return {
            "sub": sub,
            "tier": tier,
            "iat": payload.get("iat", 0),
            "deneme_bitis": deneme_bitis,
        }
```

- [ ] **Step 4: Testleri çalıştır / sözdizimi doğrula**

Run: `python3 -m pytest tests/test_kayit.py -v`
Expected: 5 PASS. Pytest yoksa: `python3 -m py_compile auth.py tests/test_kayit.py`

- [ ] **Step 5: Mevcut token testlerinin kırılmadığını kontrol et**

Run: `python3 -m pytest tests/test_blacklist.py -v` (gerçek ortamda)
Expected: hepsi PASS — `verify_token_tier` dönüşüne alan EKLENDİ, mevcut alanlar değişmedi.

- [ ] **Step 6: Commit**

```bash
git add auth.py tests/test_kayit.py
git commit -m "feat(auth): JWT'de deneme_bitis + süresi dolan denemede tembel tier düşürme"
```

---

### Task 3: services/eposta.py — Brevo gönderimi (TDD)

**Files:**
- Create: `services/eposta.py`
- Test: `tests/test_kayit.py` (bölüm ekle)

- [ ] **Step 1: Failing testleri yaz** — `tests/test_kayit.py` sonuna ekle:

```python
# ── E-posta servisi ──────────────────────────────────────────────────────────

def test_eposta_api_key_yoksa_loglar_ve_true(monkeypatch, caplog):
    monkeypatch.delenv("EPOSTA_API_KEY", raising=False)
    from services import eposta
    import logging
    with caplog.at_level(logging.INFO):
        sonuc = eposta.gonder("ali@ornek.com", "Konu", "Govde 123456")
    assert sonuc is True
    assert "123456" in caplog.text  # kod dev ortamında loglanır


def test_eposta_api_key_varsa_brevo_cagrilir(monkeypatch):
    monkeypatch.setenv("EPOSTA_API_KEY", "test-anahtar")
    from services import eposta
    cagrilar = {}

    class SahteYanit:
        status_code = 201
        text = ""

    def sahte_post(url, headers=None, json=None, timeout=None):
        cagrilar["url"] = url
        cagrilar["json"] = json
        cagrilar["api_key"] = headers.get("api-key")
        return SahteYanit()

    monkeypatch.setattr(eposta.httpx, "post", sahte_post)
    sonuc = eposta.gonder("ali@ornek.com", "Konu", "Govde")
    assert sonuc is True
    assert cagrilar["api_key"] == "test-anahtar"
    assert cagrilar["json"]["to"] == [{"email": "ali@ornek.com"}]
    assert cagrilar["json"]["subject"] == "Konu"


def test_eposta_brevo_hatasi_false(monkeypatch):
    monkeypatch.setenv("EPOSTA_API_KEY", "test-anahtar")
    from services import eposta

    def patlayan_post(*a, **k):
        raise ConnectionError("ağ yok")

    monkeypatch.setattr(eposta.httpx, "post", patlayan_post)
    assert eposta.gonder("ali@ornek.com", "Konu", "Govde") is False
```

- [ ] **Step 2: FAIL doğrula**

Run: `python3 -m pytest tests/test_kayit.py -k eposta -v`
Expected: FAIL — `No module named 'services.eposta'` (pytest yoksa atla)

- [ ] **Step 3: services/eposta.py'yi yaz**

```python
"""
services/eposta.py — E-posta gönderimi (Brevo API).

Ortam değişkenleri:
  EPOSTA_API_KEY   — Brevo API anahtarı; tanımlı değilse gönderim yapılmaz,
                     içerik logger.info ile loglanır (yerel geliştirme modu).
  EPOSTA_GONDEREN  — gönderen adres (varsayılan: no-reply@jussi.tr)
"""
import logging
import os

import httpx

logger = logging.getLogger(__name__)

_BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def gonder(alici: str, konu: str, govde: str) -> bool:
    """Düz metin e-posta gönderir. Başarıda True, hatada False döner (fırlatmaz)."""
    api_key = os.getenv("EPOSTA_API_KEY")
    if not api_key:
        logger.info(
            "EPOSTA_API_KEY tanımlı değil — e-posta gönderilmedi, loglandı: "
            "alici=%s konu=%s govde=%r", alici, konu, govde,
        )
        return True
    gonderen = os.getenv("EPOSTA_GONDEREN", "no-reply@jussi.tr")
    try:
        yanit = httpx.post(
            _BREVO_URL,
            headers={"api-key": api_key, "Content-Type": "application/json"},
            json={
                "sender": {"email": gonderen, "name": "Jussi"},
                "to": [{"email": alici}],
                "subject": konu,
                "textContent": govde,
            },
            timeout=10,
        )
        if yanit.status_code >= 400:
            logger.error("E-posta gönderilemedi: %s %s", yanit.status_code, yanit.text[:200])
            return False
        return True
    except Exception:
        logger.exception("E-posta gönderim hatası: alici=%s", alici)
        return False
```

- [ ] **Step 4: Testleri çalıştır**

Run: `python3 -m pytest tests/test_kayit.py -k eposta -v`
Expected: 3 PASS. (pytest yoksa `python3 -m py_compile services/eposta.py`)

- [ ] **Step 5: Commit**

```bash
git add services/eposta.py tests/test_kayit.py
git commit -m "feat(eposta): Brevo API gönderimi + anahtar yoksa log fallback"
```

---

### Task 4: kayit.py — kayıt/doğrulama/şifre sıfırlama router'ı (TDD)

**Files:**
- Create: `kayit.py` (repo kökü — `paddle.py` deseniyle)
- Test: `tests/test_kayit.py` (bölüm ekle)

- [ ] **Step 1: Failing testleri yaz** — `tests/test_kayit.py` sonuna ekle:

```python
# ── Kayıt endpoint'leri ──────────────────────────────────────────────────────
# kayit router'ı bağımsız mini-FastAPI'ye monte edilir; Redis ve db sahtelenir.

class SahteRedis:
    """Testte kullanılan minimal async Redis taklidi."""
    def __init__(self):
        self.veri: dict = {}

    async def incr(self, key):
        self.veri[key] = int(self.veri.get(key, 0)) + 1
        return self.veri[key]

    async def expire(self, key, sn):
        return True

    async def hset(self, key, mapping):
        self.veri[key] = dict(mapping)

    async def hgetall(self, key):
        return dict(self.veri.get(key, {}))

    async def set(self, key, value, ex=None):
        self.veri[key] = value

    async def get(self, key):
        return self.veri.get(key)

    async def delete(self, key):
        self.veri.pop(key, None)


class SahteDb:
    def __init__(self):
        self.kullanicilar: dict = {}
        self.sifre_guncellemeleri: list = []

    def get_user(self, username):
        return self.kullanicilar.get(username)

    def create_deneme_kullanici(self, email, password_hash):
        if email in self.kullanicilar:
            raise ValueError("var")
        from datetime import datetime, timedelta, timezone
        bitis = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
        self.kullanicilar[email] = {
            "username": email, "tier": "deneme", "is_active": True,
            "password_hash": password_hash, "deneme_bitis": bitis,
        }
        return {"id": 1, "username": email, "tier": "deneme", "deneme_bitis": bitis}

    def update_password(self, username, yeni_sifre):
        self.sifre_guncellemeleri.append((username, yeni_sifre))


@pytest.fixture()
def kayit_client(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import kayit as kayit_mod

    sahte_db = SahteDb()
    gonderilenler: list = []
    monkeypatch.setattr(kayit_mod, "_db", sahte_db)
    monkeypatch.setattr(
        kayit_mod._eposta, "gonder",
        lambda alici, konu, govde: gonderilenler.append((alici, govde)) or True,
    )

    test_app = FastAPI()
    test_app.include_router(kayit_mod.router)
    test_app.state.redis = SahteRedis()
    client = TestClient(test_app)
    client.sahte_db = sahte_db
    client.gonderilenler = gonderilenler
    client.sahte_redis = test_app.state.redis
    return client


def test_kayit_kod_gonderir(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "Ali@Ornek.com", "sifre": "gizli1234"})
    assert r.status_code == 200
    assert len(kayit_client.gonderilenler) == 1
    alici, govde = kayit_client.gonderilenler[0]
    assert alici == "ali@ornek.com"          # normalize edildi
    assert "kayit:ali@ornek.com" in kayit_client.sahte_redis.veri


def test_kayit_gecersiz_eposta_400(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "bozuk-adres", "sifre": "gizli1234"})
    assert r.status_code == 400


def test_kayit_kisa_sifre_400(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "ali@ornek.com", "sifre": "kisa"})
    assert r.status_code == 400


def test_kayit_mevcut_kullanici_409(kayit_client):
    kayit_client.sahte_db.kullanicilar["ali@ornek.com"] = {"username": "ali@ornek.com"}
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "ali@ornek.com", "sifre": "gizli1234"})
    assert r.status_code == 409


def test_dogrula_dogru_kod_hesap_acar_ve_token_doner(kayit_client):
    kayit_client.post("/api/auth/kayit",
                      json={"email": "ali@ornek.com", "sifre": "gizli1234"})
    kod = kayit_client.sahte_redis.veri["kayit:ali@ornek.com"]["kod"]
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "ali@ornek.com", "kod": kod})
    assert r.status_code == 200
    veri = r.json()
    assert veri["tier"] == "deneme"
    assert veri["username"] == "ali@ornek.com"
    from auth import verify_token_tier
    info = verify_token_tier(veri["token"])
    assert info["tier"] == "deneme"
    assert info["deneme_bitis"] is not None
    # kayıt anahtarı temizlendi
    assert "kayit:ali@ornek.com" not in kayit_client.sahte_redis.veri


def test_dogrula_yanlis_kod_400(kayit_client):
    kayit_client.post("/api/auth/kayit",
                      json={"email": "ali@ornek.com", "sifre": "gizli1234"})
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "ali@ornek.com", "kod": "000000"})
    assert r.status_code == 400
    assert "ali@ornek.com" not in kayit_client.sahte_db.kullanicilar


def test_dogrula_kod_yoksa_400(kayit_client):
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "hic@yok.com", "kod": "123456"})
    assert r.status_code == 400


def test_kayit_ip_limiti_429(kayit_client):
    for _ in range(5):
        kayit_client.post("/api/auth/kayit",
                          json={"email": "bozuk", "sifre": "x"})
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "ali@ornek.com", "sifre": "gizli1234"})
    assert r.status_code == 429


def test_sifre_sifirla_istek_hesap_yoksa_ayni_yanit(kayit_client):
    """Hesap var/yok bilgisi sızdırılmamalı — her iki durumda aynı mesaj."""
    r1 = kayit_client.post("/api/auth/sifre-sifirla-istek", json={"email": "yok@yok.com"})
    kayit_client.sahte_db.kullanicilar["var@ornek.com"] = {
        "username": "var@ornek.com", "is_active": True,
    }
    r2 = kayit_client.post("/api/auth/sifre-sifirla-istek", json={"email": "var@ornek.com"})
    assert r1.status_code == r2.status_code == 200
    assert r1.json() == r2.json()
    assert len(kayit_client.gonderilenler) == 1  # yalnız var olan hesaba gönderildi


def test_sifre_sifirla_dogru_kod_gunceller(kayit_client):
    kayit_client.sahte_db.kullanicilar["ali@ornek.com"] = {
        "username": "ali@ornek.com", "is_active": True,
    }
    kayit_client.post("/api/auth/sifre-sifirla-istek", json={"email": "ali@ornek.com"})
    kod = kayit_client.sahte_redis.veri["sifre:ali@ornek.com"]
    r = kayit_client.post("/api/auth/sifre-sifirla",
                          json={"email": "ali@ornek.com", "kod": kod,
                                "yeni_sifre": "yeni-gizli-123"})
    assert r.status_code == 200
    assert kayit_client.sahte_db.sifre_guncellemeleri == [("ali@ornek.com", "yeni-gizli-123")]


def test_sifre_sifirla_yanlis_kod_400(kayit_client):
    r = kayit_client.post("/api/auth/sifre-sifirla",
                          json={"email": "ali@ornek.com", "kod": "000000",
                                "yeni_sifre": "yeni-gizli-123"})
    assert r.status_code == 400
```

- [ ] **Step 2: FAIL doğrula**

Run: `python3 -m pytest tests/test_kayit.py -v`
Expected: yeni testler FAIL — `No module named 'kayit'` (pytest yoksa atla)

- [ ] **Step 3: kayit.py'yi yaz** (repo köküne, tam içerik):

```python
"""
kayit.py — Self-servis kayıt + e-posta doğrulama + şifre sıfırlama.

Akış:
  POST /api/auth/kayit               → kod üret, Redis'e yaz, e-posta gönder
  POST /api/auth/dogrula             → kod doğruysa hesap aç (deneme, 14 gün) + JWT
  POST /api/auth/sifre-sifirla-istek → sıfırlama kodu e-postayla
  POST /api/auth/sifre-sifirla       → kod + yeni şifre

Redis anahtarları:
  kayit:{email}   hash {kod, sifre_hash}   TTL 15 dk
  sifre:{email}   string kod               TTL 15 dk
  kayit_ip:{ip}   sayaç                    TTL 1 saat

Not: Bu yollar RateLimitMiddleware'den muaftır (/api/auth/ prefix'i);
kötüye kullanım koruması buradaki IP limitiyle sağlanır (login'deki desen).
"""
import logging
import re
import secrets

import bcrypt
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import db as _db
from auth import create_token
from services import eposta as _eposta

logger = logging.getLogger(__name__)
router = APIRouter()

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
KOD_TTL = 900          # 15 dk
IP_SAAT_LIMIT = 5      # IP başına saatte deneme
DENEME_GUN = 14


class KayitGirdi(BaseModel):
    email: str
    sifre: str


class DogrulaGirdi(BaseModel):
    email: str
    kod: str


class SifirlaIstekGirdi(BaseModel):
    email: str


class SifirlaGirdi(BaseModel):
    email: str
    kod: str
    yeni_sifre: str


def _norm(email: str) -> str:
    return email.strip().lower()


def _kod_uret() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _s(v) -> str:
    """Redis dönüşü bytes olabilir — string'e normalize eder."""
    return v.decode() if isinstance(v, (bytes, bytearray)) else v


async def _ip_limiti(request: Request) -> None:
    """IP başına saatlik deneme sınırı (login'deki desenle; Redis yoksa fail open)."""
    r = getattr(request.app.state, "redis", None)
    if r is None:
        return
    ip = request.client.host if request.client else "unknown"
    key = f"kayit_ip:{ip}"
    try:
        n = int(await r.incr(key))
        if n == 1:
            await r.expire(key, 3600)
        if n > IP_SAAT_LIMIT:
            raise HTTPException(
                status_code=429,
                detail="Çok fazla deneme. Lütfen bir saat sonra tekrar deneyin.",
            )
    except HTTPException:
        raise
    except Exception:
        logger.warning("Kayıt IP limiti Redis hatası — fail open")


@router.post("/api/auth/kayit")
async def kayit(girdi: KayitGirdi, request: Request):
    """E-posta + şifre alır, doğrulama kodunu e-postayla gönderir."""
    await _ip_limiti(request)
    email = _norm(girdi.email)
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Geçerli bir e-posta adresi girin.")
    if len(girdi.sifre) < 8:
        raise HTTPException(status_code=400, detail="Şifre en az 8 karakter olmalı.")

    try:
        mevcut = _db.get_user(email)
    except Exception:
        logger.exception("Kayıt DB kontrolü başarısız")
        raise HTTPException(
            status_code=503,
            detail="Kayıt şu anda yapılamıyor. Lütfen daha sonra tekrar deneyin.",
        )
    if mevcut is not None:
        raise HTTPException(
            status_code=409,
            detail="Bu e-posta ile bir hesap zaten var. Giriş yapmayı deneyin.",
        )

    r = request.app.state.redis
    kod = _kod_uret()
    # Şifre Redis'te yalnızca bcrypt hash olarak bekletilir
    sifre_hash = bcrypt.hashpw(girdi.sifre.encode(), bcrypt.gensalt()).decode()
    await r.hset(f"kayit:{email}", mapping={"kod": kod, "sifre_hash": sifre_hash})
    await r.expire(f"kayit:{email}", KOD_TTL)

    _eposta.gonder(
        email,
        "Jussi doğrulama kodunuz",
        f"Jussi kayıt doğrulama kodunuz: {kod}\nKod 15 dakika geçerlidir.",
    )
    return {"mesaj": "Doğrulama kodu e-posta adresinize gönderildi."}


@router.post("/api/auth/dogrula")
async def dogrula(girdi: DogrulaGirdi, request: Request):
    """Kod doğruysa 14 günlük deneme hesabı açar ve JWT ile otomatik giriş yapar."""
    email = _norm(girdi.email)
    r = request.app.state.redis
    kayit_verisi = await r.hgetall(f"kayit:{email}")
    kayit_verisi = { _s(k): _s(v) for k, v in (kayit_verisi or {}).items() }
    if not kayit_verisi:
        raise HTTPException(
            status_code=400,
            detail="Kod bulunamadı veya süresi doldu. Lütfen yeniden kayıt olun.",
        )
    if not secrets.compare_digest(kayit_verisi.get("kod", ""), girdi.kod.strip()):
        raise HTTPException(status_code=400, detail="Kod hatalı.")

    try:
        kullanici = _db.create_deneme_kullanici(email, kayit_verisi["sifre_hash"])
    except ValueError:
        raise HTTPException(
            status_code=409, detail="Bu e-posta ile bir hesap zaten var.",
        )
    await r.delete(f"kayit:{email}")

    token = create_token(email, "deneme", deneme_bitis=kullanici["deneme_bitis"])
    logger.info("Yeni deneme hesabı: %s (bitiş: %s)", email, kullanici["deneme_bitis"])
    return {
        "token": token,
        "username": email,
        "tier": "deneme",
        "deneme_bitis": kullanici["deneme_bitis"],
    }


@router.post("/api/auth/sifre-sifirla-istek")
async def sifre_sifirla_istek(girdi: SifirlaIstekGirdi, request: Request):
    """Sıfırlama kodu gönderir. Hesap var/yok bilgisi sızdırılmaz."""
    await _ip_limiti(request)
    email = _norm(girdi.email)
    GENEL_YANIT = {"mesaj": "Bu e-posta kayıtlıysa sıfırlama kodu gönderildi."}
    try:
        user = _db.get_user(email)
    except Exception:
        logger.exception("Şifre sıfırlama DB kontrolü başarısız")
        user = None
    if user is None:
        return GENEL_YANIT
    kod = _kod_uret()
    r = request.app.state.redis
    await r.set(f"sifre:{email}", kod, ex=KOD_TTL)
    _eposta.gonder(
        email,
        "Jussi şifre sıfırlama kodunuz",
        f"Şifre sıfırlama kodunuz: {kod}\nKod 15 dakika geçerlidir.",
    )
    return GENEL_YANIT


@router.post("/api/auth/sifre-sifirla")
async def sifre_sifirla(girdi: SifirlaGirdi, request: Request):
    """Kod doğruysa şifreyi günceller."""
    email = _norm(girdi.email)
    if len(girdi.yeni_sifre) < 8:
        raise HTTPException(status_code=400, detail="Şifre en az 8 karakter olmalı.")
    r = request.app.state.redis
    kod = await r.get(f"sifre:{email}")
    kod = _s(kod) if kod else None
    if not kod or not secrets.compare_digest(kod, girdi.kod.strip()):
        raise HTTPException(status_code=400, detail="Kod hatalı veya süresi doldu.")
    _db.update_password(email, girdi.yeni_sifre)
    await r.delete(f"sifre:{email}")
    return {"mesaj": "Şifreniz güncellendi. Giriş yapabilirsiniz."}
```

- [ ] **Step 4: Testleri çalıştır**

Run: `python3 -m pytest tests/test_kayit.py -v`
Expected: tüm testler PASS (pytest yoksa `python3 -m py_compile kayit.py`)

- [ ] **Step 5: Commit**

```bash
git add kayit.py tests/test_kayit.py
git commit -m "feat(kayit): self-servis kayıt + e-posta doğrulama + şifre sıfırlama router'ı"
```

---

### Task 5: app.py + rate_limit.py entegrasyonu

**Files:**
- Modify: `app.py` (~341 include_router bloğu, ~402 login, 453 + ~793 LIMITLER)
- Modify: `rate_limit.py:16-21`

- [ ] **Step 1: kayit router'ını app.py'ye ekle**

`app.py`'de diğer `include_router` çağrılarının olduğu bloğun sonuna (~line 350'den sonra):
```python
from kayit import router as kayit_router
app.include_router(kayit_router)
```
(İmport'u dosyanın üstündeki mevcut import bloğuna, `include_router`'ı bloğun sonuna koy.)

- [ ] **Step 2: login endpoint'inde kalıcı deneme düşürmesi**

`app.py` login fonksiyonunda (`tier = check_login(...)` ile `return` arasına):
```python
    tier = check_login(girdi.username, girdi.password)
    if tier is None:
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya şifre hatalı.")
    deneme_bitis = None
    if tier == "deneme":
        # Süresi geçmiş deneme: DB'de kalıcı olarak stajyer'e düşür
        try:
            user = _db.get_user(girdi.username)
            deneme_bitis = (user or {}).get("deneme_bitis")
            if deneme_bitis and datetime.fromisoformat(deneme_bitis) < datetime.now(timezone.utc):
                _db.update_user_tier(girdi.username, "stajyer")
                tier, deneme_bitis = "stajyer", None
        except Exception:
            logger.warning("Deneme süresi kontrolü başarısız — mevcut tier ile devam", exc_info=True)
    return {"token": create_token(girdi.username, tier, deneme_bitis),
            "username": girdi.username, "tier": tier}
```
Not: `datetime`/`timezone` app.py'de zaten import'lu (logout kullanıyor); `create_token` da import'lu.

- [ ] **Step 3: LIMITLER sözlüklerine "deneme" ekle (app.py'de 2 yer)**

`app.py:453` ve `app.py:~793` civarındaki her iki sözlük:
```python
    LIMITLER = {"stajyer": 5, "solo_pro": 150, "buro_standard": 300, "buro_pro": 9999, "deneme": 25}
```
(793'teki çok satırlı sözlüğe `"deneme": 25` girdisi eklenir.)

- [ ] **Step 4: rate_limit.py LIMITLER'e "deneme" ekle**

`rate_limit.py:16-21`:
```python
LIMITLER = {
    "stajyer":       {"llm": 2,  "genel": 10},
    "solo_pro":      {"llm": 5,  "genel": 30},
    "buro_standard": {"llm": 10, "genel": 60},
    "buro_pro":      {"llm": 30, "genel": 200},
    "deneme":        {"llm": 5,  "genel": 30},
}
```

- [ ] **Step 5: Sözdizimi + testler**

Run: `python3 -m py_compile app.py rate_limit.py` ve (gerçek ortamda) `python3 -m pytest tests/test_kayit.py tests/test_app.py -v`
Expected: derleme sessiz; testler PASS

- [ ] **Step 6: Commit**

```bash
git add app.py rate_limit.py
git commit -m "feat(app): kayit router + login'de kalıcı deneme düşürme + deneme tier limitleri"
```

---

### Task 6: /app statik servis + SPA fallback (TDD)

**Files:**
- Modify: `app.py` (yeni yardımcı + route; HTML_FORM'dan önce herhangi bir yere, örn. `/rapor/{link_id}` route'undan sonra)
- Test: `tests/test_kayit.py` (bölüm ekle)

- [ ] **Step 1: Failing testleri yaz** — `tests/test_kayit.py` sonuna:

```python
# ── /app statik servis — SPA fallback ────────────────────────────────────────

def test_web_dosya_coz_mevcut_dosya(tmp_path, monkeypatch):
    import app as app_mod
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "main.js").write_text("js")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path))
    assert app_mod._web_dosya_coz("/assets/main.js").endswith("main.js")


def test_web_dosya_coz_spa_fallback(tmp_path, monkeypatch):
    import app as app_mod
    (tmp_path / "index.html").write_text("<html>app</html>")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path))
    assert app_mod._web_dosya_coz("/kayit").endswith("index.html")


def test_web_dosya_coz_path_traversal_engellenir(tmp_path, monkeypatch):
    import app as app_mod
    (tmp_path / "index.html").write_text("<html>app</html>")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path))
    sonuc = app_mod._web_dosya_coz("/../../etc/passwd")
    assert sonuc.endswith("index.html")  # kök dışına çıkma → fallback


def test_web_dosya_coz_dist_yoksa_none(tmp_path, monkeypatch):
    import app as app_mod
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path / "yok"))
    assert app_mod._web_dosya_coz("/") is None
```

Not: `import app` tam uygulamayı yükler — bu testler yalnızca gerçek ortamda koşar
(conftest'teki mevcut stub düzeni test_app.py için zaten çalışıyor).

- [ ] **Step 2: app.py'ye yardımcı + route ekle**

```python
# ── Web uygulaması (self-servis beta) — /app altında SPA servis ─────────────

WEB_DIST_DIR = os.getenv(
    "WEB_DIST_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_dist"),
)


def _web_dosya_coz(tam_yol: str) -> Optional[str]:
    """/app isteğini web_dist içindeki dosyaya çözer; bilinmeyen yol → index.html.

    Kök dizin dışına çıkma (path traversal) denemeleri fallback'e düşer.
    Dist dizini yoksa None döner (web build bu sunucuda yok).
    """
    kok = os.path.abspath(WEB_DIST_DIR)
    if not os.path.isdir(kok):
        return None
    aday = os.path.abspath(os.path.join(kok, tam_yol.lstrip("/")))
    if aday != kok and not aday.startswith(kok + os.sep):
        return os.path.join(kok, "index.html")
    if os.path.isfile(aday):
        return aday
    return os.path.join(kok, "index.html")


@app.get("/app{tam_yol:path}", include_in_schema=False)
def web_uygulama(tam_yol: str):
    dosya = _web_dosya_coz(tam_yol)
    if dosya is None or not os.path.isfile(dosya):
        raise HTTPException(
            status_code=404,
            detail="Web uygulaması bu sunucuda derlenmemiş.",
        )
    return FileResponse(dosya)
```
Not: `os`, `Optional`, `FileResponse`, `HTTPException` app.py'de zaten import'lu — tekrar ekleme.

- [ ] **Step 3: Testleri çalıştır / doğrula**

Run: `python3 -m pytest tests/test_kayit.py -k web_dosya -v` (gerçek ortam) veya `python3 -m py_compile app.py`
Expected: 4 PASS / sessiz derleme

- [ ] **Step 4: Commit**

```bash
git add app.py tests/test_kayit.py
git commit -m "feat(app): /app altında web build statik servisi + SPA fallback"
```

---

### Task 7: Frontend — vite base, router seçimi, AuthContext.tokenIleGiris

**Files:**
- Modify: `desktop/vite.config.ts`, `desktop/package.json`, `desktop/src/App.tsx`, `desktop/src/AuthContext.tsx`

- [ ] **Step 1: vite.config.ts — koşullu base**

`defineConfig(async () => ({` satırını şu hale getir:
```ts
// Web production build → /app altında servis edilir; Tauri ve dev/test → kök.
// (Tauri CLI, tauri dev/build sırasında TAURI_ENV_PLATFORM'u set eder.)
export default defineConfig(async ({ command }) => ({
  base: process.env.TAURI_ENV_PLATFORM || command === "serve" ? "/" : "/app/",
  plugins: [react(), tailwindcss()],
```
(dosyanın geri kalanı aynen kalır)

- [ ] **Step 2: package.json — build:web script**

`"build": "tsc && vite build",` satırının altına:
```json
    "build:web": "vite build",
```
Not: `tsc` mevcut 872 satırlık test-tipi hatası yüzünden web build'de atlanır;
tip güvenliği vitest + mevcut `build` (Tauri) akışında korunur.

- [ ] **Step 3: AuthContext.tsx — tokenIleGiris ekle**

`AuthContextType` arayüzüne (logout'tan sonra):
```ts
    tokenIleGiris:   (token: string, username: string, tier: string) => Promise<void>;
```
`logout` fonksiyonundan sonra yeni fonksiyon:
```ts
    async function tokenIleGiris(t: string, user: string, tierValue: string): Promise<void> {
        await storeSet(TOKEN_KEY, t);
        await storeSet(USER_KEY, user);
        await storeSet(TIER_KEY, tierValue);
        setToken(t);
        setUsername(user);
        setTier(tierValue);
    }
```
Provider value'ya ekle:
```ts
        <AuthContext.Provider value={{ token, username, tier, isAuthenticated: !!token, login, logout, tokenIleGiris }}>
```

- [ ] **Step 4: App.tsx — router seçimi + yeni route'lar**

`desktop/src/App.tsx` tam yeni içerik:
```tsx
import { MemoryRouter, BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext";
import { ThemeProvider } from "./ThemeContext";
import LoginPage  from "./LoginPage";
import KayitPage  from "./KayitPage";
import SifreSifirlaPage from "./SifreSifirlaPage";
import Dashboard  from "./Dashboard";
import type { ReactNode } from "react";

const isTauri = typeof window !== "undefined"
    && !!(window as unknown as Record<string, unknown>).__TAURI_INTERNALS__;
// Web production build'de Vite base ("/app/") router basename olur; dev/test'te "/"
const basename = import.meta.env.BASE_URL.replace(/\/$/, "") || "/";

function ProtectedRoute({ children }: { children: ReactNode }) {
    const { isAuthenticated } = useAuth();
    return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
}

function AppRoutes() {
    const { isAuthenticated } = useAuth();
    return (
        <Routes>
            <Route
                path="/login"
                element={isAuthenticated ? <Navigate to="/" replace /> : <LoginPage />}
            />
            <Route
                path="/kayit"
                element={isAuthenticated ? <Navigate to="/" replace /> : <KayitPage />}
            />
            <Route
                path="/sifre-sifirla"
                element={isAuthenticated ? <Navigate to="/" replace /> : <SifreSifirlaPage />}
            />
            <Route
                path="/"
                element={
                    <ProtectedRoute>
                        <Dashboard />
                    </ProtectedRoute>
                }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
    );
}

export default function App() {
    return (
        <ThemeProvider>
            <AuthProvider>
                {isTauri ? (
                    <MemoryRouter initialEntries={["/"]}>
                        <AppRoutes />
                    </MemoryRouter>
                ) : (
                    <BrowserRouter basename={basename}>
                        <AppRoutes />
                    </BrowserRouter>
                )}
            </AuthProvider>
        </ThemeProvider>
    );
}
```
Not: KayitPage/SifreSifirlaPage henüz yok — Task 8'de yazılır; bu adımda import
hatası normaldir, Task 8 sonunda derleme doğrulanır.

- [ ] **Step 5: Commit**

```bash
git add desktop/vite.config.ts desktop/package.json desktop/src/App.tsx desktop/src/AuthContext.tsx
git commit -m "feat(web): koşullu vite base + ortam tespitli router + tokenIleGiris"
```

---

### Task 8: KayitPage + SifreSifirlaPage + LoginPage bağlantıları (vitest)

**Files:**
- Create: `desktop/src/KayitPage.tsx`, `desktop/src/SifreSifirlaPage.tsx`
- Modify: `desktop/src/LoginPage.tsx`
- Test: `desktop/src/test/kayit_page.test.tsx`

- [ ] **Step 1: Failing vitest smoke testini yaz**

`desktop/src/test/kayit_page.test.tsx`:
```tsx
/**
 * kayit_page.test.tsx — KayitPage smoke testleri
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../AuthContext";
import KayitPage from "../KayitPage";

beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(() =>
        Promise.resolve({ ok: true, json: () => Promise.resolve({}) })
    ));
});

function renderKayit() {
    return render(
        <AuthProvider>
            <MemoryRouter>
                <KayitPage />
            </MemoryRouter>
        </AuthProvider>
    );
}

describe("KayitPage", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderKayit()).not.toThrow();
    });

    it("e-posta ve şifre alanları ile kod gönder butonu mevcut", () => {
        renderKayit();
        expect(screen.getByLabelText(/e-posta/i)).toBeInTheDocument();
        expect(screen.getAllByLabelText(/şifre/i).length).toBeGreaterThanOrEqual(2);
        expect(screen.getByRole("button", { name: /kod gönder/i })).toBeInTheDocument();
    });

    it("KVKK onay kutusu mevcut", () => {
        renderKayit();
        expect(screen.getByRole("checkbox")).toBeInTheDocument();
    });
});
```

- [ ] **Step 2: FAIL doğrula**

Run: `cd desktop && npx vitest run src/test/kayit_page.test.tsx`
Expected: FAIL — `Cannot find module '../KayitPage'`

- [ ] **Step 3: KayitPage.tsx'i yaz**

```tsx
/**
 * KayitPage.tsx — Self-servis kayıt: e-posta + şifre → doğrulama kodu → otomatik giriş.
 * Login sayfasının Daylight Counsel stilini (login-* sınıfları) kullanır.
 */
import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_BASE, useAuth } from "./AuthContext";
import Wordmark from "./components/Wordmark";

type Adim = "form" | "kod";

export default function KayitPage() {
    const { tokenIleGiris } = useAuth();
    const navigate = useNavigate();

    const [adim,       setAdim]       = useState<Adim>("form");
    const [email,      setEmail]      = useState("");
    const [sifre,      setSifre]      = useState("");
    const [sifre2,     setSifre2]     = useState("");
    const [kvkkOnay,   setKvkkOnay]   = useState(false);
    const [kod,        setKod]        = useState("");
    const [loading,    setLoading]    = useState(false);
    const [error,      setError]      = useState<string | null>(null);

    async function kodGonder(e: FormEvent) {
        e.preventDefault();
        setError(null);
        if (sifre !== sifre2) { setError("Şifreler eşleşmiyor."); return; }
        if (!kvkkOnay) { setError("Devam etmek için aydınlatma metnini onaylayın."); return; }
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/kayit`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email, sifre }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Kayıt başarısız.");
            }
            setAdim("kod");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    async function dogrula(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/dogrula`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email, kod }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Doğrulama başarısız.");
            }
            const data = (await res.json()) as { token: string; username: string; tier: string };
            await tokenIleGiris(data.token, data.username, data.tier);
            navigate("/", { replace: true });
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="login-shell">
            <div className="login-card">
                <Wordmark className="login-mark" />
                <p className="login-tagline">
                    14 gün ücretsiz deneyin — kredi kartı gerekmez
                </p>

                {adim === "form" ? (
                    <form className="login-form" onSubmit={kodGonder}>
                        <div className="login-field">
                            <label className="login-label" htmlFor="e">E-posta</label>
                            <input
                                id="e" type="email" value={email}
                                onChange={e => setEmail(e.target.value)}
                                placeholder="avukat@buro.av.tr"
                                required autoFocus autoComplete="email"
                                className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="s1">Şifre</label>
                            <input
                                id="s1" type="password" value={sifre}
                                onChange={e => setSifre(e.target.value)}
                                placeholder="en az 8 karakter" required minLength={8}
                                autoComplete="new-password" className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="s2">Şifre (tekrar)</label>
                            <input
                                id="s2" type="password" value={sifre2}
                                onChange={e => setSifre2(e.target.value)}
                                placeholder="••••••••" required minLength={8}
                                autoComplete="new-password" className="login-input"
                            />
                        </div>
                        <label style={{ display: "flex", gap: "0.5rem", alignItems: "flex-start",
                                        fontSize: "0.78rem", color: "var(--muted)", cursor: "pointer" }}>
                            <input
                                type="checkbox" checked={kvkkOnay}
                                onChange={e => setKvkkOnay(e.target.checked)}
                                style={{ marginTop: "0.15rem" }}
                            />
                            <span>
                                KVKK aydınlatma metnini okudum; kişisel verilerimin belirtilen
                                amaçlarla işlenmesine onay veriyorum.
                            </span>
                        </label>

                        {error && <div className="login-error">{error}</div>}

                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Gönderiliyor…" : "Kod gönder →"}
                        </button>
                    </form>
                ) : (
                    <form className="login-form" onSubmit={dogrula}>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            <strong style={{ color: "var(--text)" }}>{email}</strong> adresine
                            6 haneli doğrulama kodu gönderdik. Spam klasörünü de kontrol edin.
                        </p>
                        <div className="login-field">
                            <label className="login-label" htmlFor="k">Doğrulama kodu</label>
                            <input
                                id="k" type="text" inputMode="numeric" value={kod}
                                onChange={e => setKod(e.target.value)}
                                placeholder="123456" required maxLength={6}
                                autoFocus className="login-input"
                            />
                        </div>

                        {error && <div className="login-error">{error}</div>}

                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Doğrulanıyor…" : "Hesabı oluştur →"}
                        </button>
                        <button
                            type="button" onClick={() => { setAdim("form"); setError(null); }}
                            style={{ background: "transparent", border: "none",
                                     color: "var(--muted)", fontSize: "0.78rem",
                                     cursor: "pointer", textDecoration: "underline" }}
                        >
                            ← Bilgileri düzelt
                        </button>
                    </form>
                )}

                <p className="login-foot">
                    Zaten hesabınız var mı? <Link to="/login" style={{ color: "var(--gold)" }}>Giriş yapın</Link>
                </p>
            </div>
        </div>
    );
}
```

- [ ] **Step 4: SifreSifirlaPage.tsx'i yaz**

```tsx
/**
 * SifreSifirlaPage.tsx — Şifre sıfırlama: e-posta → kod + yeni şifre.
 */
import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_BASE } from "./AuthContext";
import Wordmark from "./components/Wordmark";

type Adim = "istek" | "kod";

export default function SifreSifirlaPage() {
    const navigate = useNavigate();

    const [adim,      setAdim]      = useState<Adim>("istek");
    const [email,     setEmail]     = useState("");
    const [kod,       setKod]       = useState("");
    const [yeniSifre, setYeniSifre] = useState("");
    const [loading,   setLoading]   = useState(false);
    const [error,     setError]     = useState<string | null>(null);
    const [mesaj,     setMesaj]     = useState<string | null>(null);

    async function istekGonder(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/sifre-sifirla-istek`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "İstek başarısız.");
            }
            setAdim("kod");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    async function sifirla(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/sifre-sifirla`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email, kod, yeni_sifre: yeniSifre }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Sıfırlama başarısız.");
            }
            setMesaj("Şifreniz güncellendi. Giriş sayfasına yönlendiriliyorsunuz…");
            setTimeout(() => navigate("/login", { replace: true }), 1500);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="login-shell">
            <div className="login-card">
                <Wordmark className="login-mark" />
                <p className="login-tagline">Şifre sıfırlama</p>

                {adim === "istek" ? (
                    <form className="login-form" onSubmit={istekGonder}>
                        <div className="login-field">
                            <label className="login-label" htmlFor="e">E-posta</label>
                            <input
                                id="e" type="email" value={email}
                                onChange={e => setEmail(e.target.value)}
                                placeholder="kayıtlı e-posta adresiniz"
                                required autoFocus autoComplete="email"
                                className="login-input"
                            />
                        </div>
                        {error && <div className="login-error">{error}</div>}
                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Gönderiliyor…" : "Sıfırlama kodu gönder →"}
                        </button>
                    </form>
                ) : (
                    <form className="login-form" onSubmit={sifirla}>
                        <div className="login-field">
                            <label className="login-label" htmlFor="k">Doğrulama kodu</label>
                            <input
                                id="k" type="text" inputMode="numeric" value={kod}
                                onChange={e => setKod(e.target.value)}
                                placeholder="123456" required maxLength={6}
                                autoFocus className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="y">Yeni şifre</label>
                            <input
                                id="y" type="password" value={yeniSifre}
                                onChange={e => setYeniSifre(e.target.value)}
                                placeholder="en az 8 karakter" required minLength={8}
                                autoComplete="new-password" className="login-input"
                            />
                        </div>
                        {error && <div className="login-error">{error}</div>}
                        {mesaj && <div style={{ color: "var(--success)", fontSize: "0.82rem" }}>{mesaj}</div>}
                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Güncelleniyor…" : "Şifreyi güncelle →"}
                        </button>
                    </form>
                )}

                <p className="login-foot">
                    <Link to="/login" style={{ color: "var(--gold)" }}>← Girişe dön</Link>
                </p>
            </div>
        </div>
    );
}
```

- [ ] **Step 5: LoginPage.tsx'e bağlantıları ekle**

`import { useNavigate } from "react-router-dom";` → `import { Link, useNavigate } from "react-router-dom";`

`{error && <div className="login-error">{error}</div>}` satırından ÖNCE (şifre alanının hemen altına):
```tsx
                    <div style={{ textAlign: "right", marginTop: "-0.5rem" }}>
                        <Link to="/sifre-sifirla" style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                            Şifremi unuttum
                        </Link>
                    </div>
```

`</form>` kapanışından SONRA, `login-foot` paragrafından önce:
```tsx
                <p style={{ fontSize: "0.8rem", color: "var(--muted)", textAlign: "center", marginTop: "0.75rem" }}>
                    Hesabınız yok mu?{" "}
                    <Link to="/kayit" style={{ color: "var(--gold)" }}>14 gün ücretsiz deneyin</Link>
                </p>
```

- [ ] **Step 6: Testleri ve derlemeyi doğrula**

Run: `cd desktop && npx vitest run`
Expected: TÜM testler PASS (yeni kayit_page dahil; login.test.tsx ve app.test.tsx kırılmamalı — kırılırsa Link/route eklerini test beklentileriyle uzlaştır)

Run: `cd desktop && npx tsc --noEmit 2>&1 | wc -l`
Expected: 872 (mevcut sayı — yeni hata yok)

- [ ] **Step 7: Commit**

```bash
git add desktop/src/KayitPage.tsx desktop/src/SifreSifirlaPage.tsx desktop/src/LoginPage.tsx desktop/src/test/kayit_page.test.tsx
git commit -m "feat(web): kayıt + şifre sıfırlama sayfaları ve login bağlantıları"
```

---

### Task 9: Dockerfile web-builder aşaması + .dockerignore

**Files:**
- Modify: `Dockerfile`, `.dockerignore`

- [ ] **Step 1: .dockerignore'da desktop kaynağını build bağlamına al**

`desktop/` satırını şu üç satırla DEĞİŞTİR:
```
desktop/node_modules/
desktop/src-tauri/
desktop/dist/
```

- [ ] **Step 2: Dockerfile'a web-builder aşaması ekle**

Dosyanın EN BAŞINA (python builder'dan önce):
```dockerfile
# ─── Stage 0: web-builder ────────────────────────────────────────────────────
# React web build — çıktı yalnızca /web/dist olarak runtime'a kopyalanır.
FROM node:20-alpine AS web-builder

WORKDIR /web
COPY desktop/package.json desktop/package-lock.json ./
RUN npm ci
COPY desktop/ .
RUN npm run build:web
```

Runtime aşamasında `COPY . .` satırından SONRA, `RUN chown` satırından ÖNCE:
```dockerfile
# Web uygulaması build çıktısı (app.py /app altında servis eder)
COPY --from=web-builder /web/dist ./web_dist
```

- [ ] **Step 3: package-lock.json'ın varlığını doğrula**

Run: `ls desktop/package-lock.json`
Expected: dosya var. YOKSA: `COPY desktop/package.json ./` yap ve `npm ci` yerine `npm install` kullan.

- [ ] **Step 4: Lokal Docker build denemesi (Docker varsa)**

Run: `docker build --target web-builder -t jussi-web-test . 2>&1 | tail -5`
Expected: başarılı build. Docker yoksa bu adımı atla — VPS deploy'unda doğrulanır.

- [ ] **Step 5: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "build(docker): Node web-builder aşaması — web_dist imaja derlenir"
```

---

### Task 10: Landing CTA + dokümantasyon + son doğrulama

**Files:**
- Modify: `landing/index.html:1372`, `docs/claude/deployment.md`, `docs/claude/mimari-detay.md`

- [ ] **Step 1: Landing mailto CTA'sını değiştir**

`landing/index.html:1372`:
```html
<a href="https://api.jussi.tr/app/kayit" class="btn-gold" data-mag style="font-size:12px;padding:17px 44px;letter-spacing:0.22em">14 GÜN ÜCRETSİZ BAŞLA</a>
```
Not: `data-sayfa-hedef="11"` taşıyan üç "HESAP OLUŞTUR" bağlantısı kitap-içi
navigasyondur (CTA sayfasına götürür) — onlara DOKUNMA.

- [ ] **Step 2: deployment.md'ye env + build notu ekle**

`docs/claude/deployment.md`'de "## Docker Altyapı Dosyaları" bölümünün sonuna:
```markdown
- **Web beta (2026-07-07):** Dockerfile'da `web-builder` (node:20-alpine) aşaması
  `desktop/`'ı derler; çıktı `/app/web_dist` → `api.jussi.tr/app` altında servis edilir.
  Yeni env değişkenleri: `EPOSTA_API_KEY` (Brevo — kayıt/şifre sıfırlama kodları;
  yoksa kodlar log'a yazılır), `EPOSTA_GONDEREN` (varsayılan no-reply@jussi.tr),
  `WEB_DIST_DIR` (varsayılan ./web_dist).
```

- [ ] **Step 3: mimari-detay.md'ye kayıt akışı özeti ekle**

"### Auth — auth.py" bölümünün sonuna:
```markdown
- **Self-servis kayıt (kayit.py):** `POST /api/auth/kayit` → Redis'te 15 dk TTL'li
  6 haneli kod + bcrypt şifre hash'i → `POST /api/auth/dogrula` → `deneme` tier'lı
  hesap (`deneme_bitis = +14 gün`) + otomatik JWT. Şifre sıfırlama: `sifre-sifirla-istek`
  / `sifre-sifirla` çifti (hesap varlığı sızdırılmaz). Deneme süresi bitince
  `verify_token_tier` istekleri stajyer olarak işler (tembel), login kalıcı düşürür.
- **Web uygulaması:** `/app{path}` route'u `web_dist/` içinden SPA fallback ile servis
  eder; Vite `base:"/app/"` (yalnız web build), router web'de `BrowserRouter basename="/app"`.
```

- [ ] **Step 4: Tam doğrulama**

Run: `python3 -m py_compile app.py auth.py db.py kayit.py services/eposta.py`
Expected: sessiz

Run: `cd desktop && npx vitest run && npx tsc --noEmit 2>&1 | wc -l`
Expected: tüm testler PASS; tsc satır sayısı 872 (değişmemiş)

Run (gerçek ortamda): `python3 -m pytest tests/ -v --timeout=120 -x -q 2>&1 | tail -5`
Expected: yeni testler dahil hepsi PASS (LLM kalite skipleri normal)

- [ ] **Step 5: Commit**

```bash
git add landing/index.html docs/claude/deployment.md docs/claude/mimari-detay.md
git commit -m "feat(landing): CTA → /app/kayit + web beta deploy dokümantasyonu"
```

---

## Deploy Sonrası Manuel Doğrulama (VPS — ayrı oturum)

Kod dışı; deploy gününde:
1. `.env`'e `EPOSTA_API_KEY` ekle (Brevo hesabı aç, SPF/DKIM ayarla)
2. `docker-compose build api && docker-compose up -d`
3. Tarayıcıda `https://api.jussi.tr/app/kayit` → kayıt akışı uçtan uca
4. Tauri desktop build'inin etkilenmediğini doğrula (`npm run tauri dev`)
5. 27 sekme web smoke turu (özellikle SSE ilerleme + PDF/DOCX indirme)
