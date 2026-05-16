# Mobil Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FastAPI backend'e mobil uygulama için gerekli endpoint'leri, FCM bildirim servisini ve ARQ cron scheduler'ı ekle.

**Architecture:** `dava_kasasi_db.py`'e `durusmalar` ve `fcm_tokenlar` tabloları eklenir. `notifications.py` Firebase Admin SDK sarmalayıcı olarak oluşturulur. `app.py`'e 6 yeni endpoint eklenir. `jobs.py` WorkerSettings'e ARQ cron job eklenerek dakikada bir bildirim kontrolü yapılır.

**Tech Stack:** FastAPI, SQLite (dava_kasasi_db.py), firebase-admin, ARQ cron_jobs, pytest

---

## Dosya Haritası

| Dosya | Değişim | Sorumluluk |
|-------|---------|------------|
| `dava_kasasi_db.py` | Modify | `durusmalar` + `fcm_tokenlar` tabloları + CRUD fonksiyonları |
| `notifications.py` | Create | Firebase Admin SDK sarmalayıcı — `bildirim_gonder()` |
| `app.py` | Modify | 6 yeni mobil endpoint |
| `jobs.py` | Modify | `bildirim_kontrol` ARQ cron job + WorkerSettings |
| `requirements.txt` | Modify | `firebase-admin` eklenir |
| `tests/test_mobil_backend.py` | Create | Tüm yeni endpoint'ler için testler |

---

### Task 1: DB Tabloları ve CRUD Fonksiyonları

**Files:**
- Modify: `dava_kasasi_db.py`
- Test: `tests/test_mobil_backend.py`

- [ ] **Step 1: Failing test yaz**

```python
# tests/test_mobil_backend.py
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import pytest
import tempfile
from datetime import datetime, timezone

# Her testten önce geçici DB kullan
@pytest.fixture(autouse=True)
def gecici_db(tmp_path, monkeypatch):
    db_yolu = str(tmp_path / "test.db")
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", db_yolu)
    import dava_kasasi_db
    dava_kasasi_db.init_db()
    return db_yolu


def test_durusma_olustur():
    import dava_kasasi_db as db
    d = db.durusma_olustur(
        kullanici="jussi",
        dava_adi="Örnek Dava",
        mahkeme="İstanbul 3. İş Mah.",
        tarih="2026-06-15T09:00:00",
    )
    assert d["id"]
    assert d["dava_adi"] == "Örnek Dava"
    assert d["bildirim_1g"] == 0
    assert d["bildirim_1s"] == 0


def test_durusmalari_listele():
    import dava_kasasi_db as db
    db.durusma_olustur("jussi", "Dava A", "Mah A", "2026-06-15T09:00:00")
    db.durusma_olustur("jussi", "Dava B", "Mah B", "2026-06-16T10:00:00")
    db.durusma_olustur("baska", "Dava C", "Mah C", "2026-06-17T11:00:00")
    liste = db.durusmalari_listele("jussi")
    assert len(liste) == 2


def test_durusma_guncelle():
    import dava_kasasi_db as db
    d = db.durusma_olustur("jussi", "Eski Ad", "Mah", "2026-06-15T09:00:00")
    db.durusma_guncelle(d["id"], "jussi", dava_adi="Yeni Ad", mahkeme="Yeni Mah")
    guncellenen = db.durusma_getir(d["id"], "jussi")
    assert guncellenen["dava_adi"] == "Yeni Ad"
    assert guncellenen["mahkeme"] == "Yeni Mah"


def test_durusma_sil():
    import dava_kasasi_db as db
    d = db.durusma_olustur("jussi", "Silinecek", "Mah", "2026-06-15T09:00:00")
    assert db.durusma_sil(d["id"], "jussi") is True
    assert db.durusma_getir(d["id"], "jussi") is None


def test_fcm_token_kaydet_ve_getir():
    import dava_kasasi_db as db
    db.fcm_token_kaydet("jussi", "token_abc_123")
    token = db.fcm_token_getir("jussi")
    assert token == "token_abc_123"


def test_fcm_token_guncelle():
    import dava_kasasi_db as db
    db.fcm_token_kaydet("jussi", "eski_token")
    db.fcm_token_kaydet("jussi", "yeni_token")  # upsert
    assert db.fcm_token_getir("jussi") == "yeni_token"


def test_bildirim_flag_guncelle():
    import dava_kasasi_db as db
    d = db.durusma_olustur("jussi", "Dava", "Mah", "2026-06-15T09:00:00")
    db.bildirim_flag_guncelle(d["id"], alan="bildirim_1g")
    guncellenen = db.durusma_getir(d["id"], "jussi")
    assert guncellenen["bildirim_1g"] == 1
    assert guncellenen["bildirim_1s"] == 0
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
cd C:\Users\umutm\ai-avukat-asistanı
pytest tests/test_mobil_backend.py -v 2>&1 | head -30
```
Beklenen: `ImportError` veya `AttributeError` — fonksiyonlar henüz yok.

- [ ] **Step 3: `dava_kasasi_db.py`'e tabloları ve fonksiyonları ekle**

`init_db()` içindeki `executescript`'e eklenecek SQL (mevcut `davalar`/`belgeler` CREATE'lerinin sonuna):

```python
            CREATE TABLE IF NOT EXISTS durusmalar (
                id           TEXT PRIMARY KEY,
                kullanici    TEXT NOT NULL,
                dava_adi     TEXT NOT NULL,
                mahkeme      TEXT NOT NULL,
                tarih        TEXT NOT NULL,
                aciklama     TEXT DEFAULT '',
                kaynak       TEXT DEFAULT 'manuel',
                bildirim_1g  INTEGER DEFAULT 0,
                bildirim_1s  INTEGER DEFAULT 0,
                olusturuldu  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS fcm_tokenlar (
                kullanici    TEXT PRIMARY KEY,
                token        TEXT NOT NULL,
                guncellendi  TEXT NOT NULL
            );
```

Dosyanın sonuna eklenecek fonksiyonlar:

```python
# ─── Duruşmalar ───────────────────────────────────────────────────────────────

def durusma_olustur(
    kullanici: str,
    dava_adi: str,
    mahkeme: str,
    tarih: str,
    aciklama: str = "",
    kaynak: str = "manuel",
) -> dict:
    did = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO durusmalar
               (id, kullanici, dava_adi, mahkeme, tarih, aciklama, kaynak,
                bildirim_1g, bildirim_1s, olusturuldu)
               VALUES (?,?,?,?,?,?,?,0,0,?)""",
            (did, kullanici, dava_adi, mahkeme, tarih, aciklama, kaynak, simdi),
        )
    return {
        "id": did, "kullanici": kullanici, "dava_adi": dava_adi,
        "mahkeme": mahkeme, "tarih": tarih, "aciklama": aciklama,
        "kaynak": kaynak, "bildirim_1g": 0, "bildirim_1s": 0,
        "olusturuldu": simdi,
    }


def durusmalari_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM durusmalar WHERE kullanici = ? ORDER BY tarih ASC",
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def durusma_getir(durusma_id: str, kullanici: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM durusmalar WHERE id = ? AND kullanici = ?",
            (durusma_id, kullanici),
        ).fetchone()
        return dict(row) if row else None


def durusma_guncelle(
    durusma_id: str,
    kullanici: str,
    dava_adi: str | None = None,
    mahkeme: str | None = None,
    tarih: str | None = None,
    aciklama: str | None = None,
) -> bool:
    mevcut = durusma_getir(durusma_id, kullanici)
    if not mevcut:
        return False
    yeni = {
        "dava_adi": dava_adi if dava_adi is not None else mevcut["dava_adi"],
        "mahkeme": mahkeme if mahkeme is not None else mevcut["mahkeme"],
        "tarih": tarih if tarih is not None else mevcut["tarih"],
        "aciklama": aciklama if aciklama is not None else mevcut["aciklama"],
    }
    with _conn() as c:
        c.execute(
            """UPDATE durusmalar
               SET dava_adi=?, mahkeme=?, tarih=?, aciklama=?
               WHERE id=? AND kullanici=?""",
            (yeni["dava_adi"], yeni["mahkeme"], yeni["tarih"],
             yeni["aciklama"], durusma_id, kullanici),
        )
    return True


def durusma_sil(durusma_id: str, kullanici: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "DELETE FROM durusmalar WHERE id = ? AND kullanici = ?",
            (durusma_id, kullanici),
        )
        return r.rowcount > 0


def bildirim_flag_guncelle(durusma_id: str, alan: str) -> None:
    """alan: 'bildirim_1g' veya 'bildirim_1s'"""
    if alan not in ("bildirim_1g", "bildirim_1s"):
        raise ValueError(f"Geçersiz alan: {alan}")
    with _conn() as c:
        c.execute(
            f"UPDATE durusmalar SET {alan} = 1 WHERE id = ?",
            (durusma_id,),
        )


def bildirim_bekleyen_durusmalar() -> list[dict]:
    """24 saat veya 1 saat bildirimi gönderilmemiş tüm kullanıcıların duruşmaları."""
    with _conn() as c:
        rows = c.execute(
            """SELECT * FROM durusmalar
               WHERE bildirim_1g = 0 OR bildirim_1s = 0
               ORDER BY tarih ASC""",
        ).fetchall()
        return [dict(r) for r in rows]


# ─── FCM Tokenlar ─────────────────────────────────────────────────────────────

def fcm_token_kaydet(kullanici: str, token: str) -> None:
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO fcm_tokenlar (kullanici, token, guncellendi)
               VALUES (?,?,?)
               ON CONFLICT(kullanici) DO UPDATE SET token=excluded.token,
               guncellendi=excluded.guncellendi""",
            (kullanici, token, simdi),
        )


def fcm_token_getir(kullanici: str) -> str | None:
    with _conn() as c:
        row = c.execute(
            "SELECT token FROM fcm_tokenlar WHERE kullanici = ?",
            (kullanici,),
        ).fetchone()
        return row["token"] if row else None
```

- [ ] **Step 4: Testleri çalıştır, geç ettiğini doğrula**

```bash
pytest tests/test_mobil_backend.py::test_durusma_olustur tests/test_mobil_backend.py::test_durusmalari_listele tests/test_mobil_backend.py::test_durusma_guncelle tests/test_mobil_backend.py::test_durusma_sil tests/test_mobil_backend.py::test_fcm_token_kaydet_ve_getir tests/test_mobil_backend.py::test_fcm_token_guncelle tests/test_mobil_backend.py::test_bildirim_flag_guncelle -v
```
Beklenen: 7/7 PASSED

- [ ] **Step 5: Commit**

```bash
git add dava_kasasi_db.py tests/test_mobil_backend.py
git commit -m "feat: B36 — durusmalar + fcm_tokenlar tabloları ve CRUD fonksiyonları"
```

---

### Task 2: notifications.py — Firebase FCM Sarmalayıcı

**Files:**
- Create: `notifications.py`
- Test: `tests/test_mobil_backend.py` (mock ile)

- [ ] **Step 1: Failing test yaz — `test_mobil_backend.py`'e ekle**

```python
def test_bildirim_gonder_mock(monkeypatch):
    """Firebase initialize olmadan mock ile gönderim testi."""
    import notifications

    gonderilen = []

    class FakeMessaging:
        @staticmethod
        def send(mesaj):
            gonderilen.append(mesaj)
            return "projects/test/messages/abc"

    monkeypatch.setattr(notifications, "_get_app", lambda: None)
    monkeypatch.setattr("firebase_admin.messaging", FakeMessaging())

    sonuc = notifications.bildirim_gonder("token_abc", "Başlık", "Mesaj")
    assert sonuc is True
    assert len(gonderilen) == 1


def test_bildirim_gonder_hata(monkeypatch):
    """Firebase hatası — False döner, exception fırlatmaz."""
    import notifications

    def mock_send(_):
        raise Exception("FCM bağlantı hatası")

    monkeypatch.setattr(notifications, "_get_app", lambda: None)

    class FakeMessaging:
        @staticmethod
        def send(_):
            raise Exception("FCM bağlantı hatası")

    monkeypatch.setattr("firebase_admin.messaging", FakeMessaging())

    sonuc = notifications.bildirim_gonder("token_abc", "Başlık", "Mesaj")
    assert sonuc is False
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
pytest tests/test_mobil_backend.py::test_bildirim_gonder_mock tests/test_mobil_backend.py::test_bildirim_gonder_hata -v
```
Beklenen: `ModuleNotFoundError: No module named 'notifications'`

- [ ] **Step 3: `notifications.py` oluştur**

```python
"""
notifications.py — Firebase Cloud Messaging (FCM) bildirim servisi.

Kullanım:
  bildirim_gonder(fcm_token, baslik, mesaj) → bool

Ortam değişkeni:
  FIREBASE_KEY_PATH — serviceAccountKey.json yolu (opsiyonel; eksikse FCM devre dışı)
"""
import os

import firebase_admin
from firebase_admin import credentials, messaging

_app = None


def _get_app():
    global _app
    if _app is None:
        key_path = os.getenv("FIREBASE_KEY_PATH")
        if not key_path:
            raise RuntimeError("FIREBASE_KEY_PATH env değişkeni tanımlı değil.")
        cred = credentials.Certificate(key_path)
        _app = firebase_admin.initialize_app(cred)
    return _app


def bildirim_gonder(fcm_token: str, baslik: str, mesaj: str) -> bool:
    """FCM bildirimi gönderir. Başarılıysa True, hata varsa False döner."""
    try:
        _get_app()
        messaging.send(
            messaging.Message(
                notification=messaging.Notification(title=baslik, body=mesaj),
                token=fcm_token,
            )
        )
        return True
    except Exception:
        return False
```

- [ ] **Step 4: `firebase-admin` requirements.txt'e ekle**

`requirements.txt` sonuna ekle:
```
firebase-admin
```

Paketi kur:
```bash
pip install firebase-admin
```

- [ ] **Step 5: Testleri çalıştır**

```bash
pytest tests/test_mobil_backend.py::test_bildirim_gonder_mock tests/test_mobil_backend.py::test_bildirim_gonder_hata -v
```
Beklenen: 2/2 PASSED

- [ ] **Step 6: Commit**

```bash
git add notifications.py requirements.txt
git commit -m "feat: B36 — notifications.py FCM sarmalayıcı"
```

---

### Task 3: /api/mobil/fcm-token Endpoint

**Files:**
- Modify: `app.py`
- Test: `tests/test_mobil_backend.py`

- [ ] **Step 1: Failing test yaz — `test_mobil_backend.py`'e ekle**

```python
import pytest
from fastapi.testclient import TestClient
from auth import create_token


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db
    dava_kasasi_db.init_db()
    from app import app
    return TestClient(app)


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {create_token('jussi')}"}


def test_fcm_token_endpoint_kaydeder(client, auth_headers):
    r = client.post(
        "/api/mobil/fcm-token",
        json={"token": "fcm_test_token_xyz"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["durum"] == "kaydedildi"


def test_fcm_token_endpoint_auth_zorunlu(client):
    r = client.post("/api/mobil/fcm-token", json={"token": "xyz"})
    assert r.status_code == 401
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
pytest tests/test_mobil_backend.py::test_fcm_token_endpoint_kaydeder tests/test_mobil_backend.py::test_fcm_token_endpoint_auth_zorunlu -v
```
Beklenen: 404 veya 422

- [ ] **Step 3: `app.py`'e endpoint ekle**

`app.py`'de en üstteki import bloğuna `dava_kasasi_db as _dkdb` importu zaten varsa kullan, yoksa ekle. Ardından mevcut endpoint'lerin sonuna şunu ekle:

```python
# ─── Mobil: FCM Token ─────────────────────────────────────────────────────────

class FcmTokenGirdi(BaseModel):
    token: str


@app.post("/api/mobil/fcm-token")
async def mobil_fcm_token(
    girdi: FcmTokenGirdi,
    kullanici: str = Depends(require_auth),
):
    _dkdb.fcm_token_kaydet(kullanici, girdi.token)
    return {"durum": "kaydedildi"}
```

- [ ] **Step 4: Testleri çalıştır**

```bash
pytest tests/test_mobil_backend.py::test_fcm_token_endpoint_kaydeder tests/test_mobil_backend.py::test_fcm_token_endpoint_auth_zorunlu -v
```
Beklenen: 2/2 PASSED

- [ ] **Step 5: Commit**

```bash
git add app.py tests/test_mobil_backend.py
git commit -m "feat: B36 — POST /api/mobil/fcm-token endpoint"
```

---

### Task 4: /api/mobil/takvim CRUD Endpoint'leri

**Files:**
- Modify: `app.py`
- Test: `tests/test_mobil_backend.py`

- [ ] **Step 1: Failing test yaz**

```python
def test_takvim_listele_bos(client, auth_headers):
    r = client.get("/api/mobil/takvim", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


def test_takvim_durusma_ekle(client, auth_headers):
    r = client.post(
        "/api/mobil/takvim",
        json={
            "dava_adi": "Test Dava",
            "mahkeme": "İstanbul 3. İş Mah.",
            "tarih": "2026-06-15T09:00:00",
            "aciklama": "Ön inceleme",
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["dava_adi"] == "Test Dava"
    assert data["id"]


def test_takvim_guncelle(client, auth_headers):
    ekle = client.post(
        "/api/mobil/takvim",
        json={"dava_adi": "Eski", "mahkeme": "Mah", "tarih": "2026-06-15T09:00:00"},
        headers=auth_headers,
    )
    did = ekle.json()["id"]
    r = client.put(
        f"/api/mobil/takvim/{did}",
        json={"dava_adi": "Yeni Ad"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["dava_adi"] == "Yeni Ad"


def test_takvim_sil(client, auth_headers):
    ekle = client.post(
        "/api/mobil/takvim",
        json={"dava_adi": "Silinecek", "mahkeme": "Mah", "tarih": "2026-06-15T09:00:00"},
        headers=auth_headers,
    )
    did = ekle.json()["id"]
    r = client.delete(f"/api/mobil/takvim/{did}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["durum"] == "silindi"
    # Listede görünmemeli
    liste = client.get("/api/mobil/takvim", headers=auth_headers).json()
    assert all(d["id"] != did for d in liste)


def test_takvim_auth_zorunlu(client):
    r = client.get("/api/mobil/takvim")
    assert r.status_code == 401
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
pytest tests/test_mobil_backend.py::test_takvim_listele_bos tests/test_mobil_backend.py::test_takvim_durusma_ekle tests/test_mobil_backend.py::test_takvim_guncelle tests/test_mobil_backend.py::test_takvim_sil tests/test_mobil_backend.py::test_takvim_auth_zorunlu -v
```
Beklenen: 404

- [ ] **Step 3: `app.py`'e CRUD endpoint'leri ekle**

```python
# ─── Mobil: Takvim CRUD ───────────────────────────────────────────────────────

class DurusmaEkleGirdi(BaseModel):
    dava_adi: str
    mahkeme: str
    tarih: str
    aciklama: str = ""


class DurusmaGuncelleGirdi(BaseModel):
    dava_adi: str | None = None
    mahkeme: str | None = None
    tarih: str | None = None
    aciklama: str | None = None


@app.get("/api/mobil/takvim")
async def mobil_takvim_listele(kullanici: str = Depends(require_auth)):
    return _dkdb.durusmalari_listele(kullanici)


@app.post("/api/mobil/takvim")
async def mobil_takvim_ekle(
    girdi: DurusmaEkleGirdi,
    kullanici: str = Depends(require_auth),
):
    return _dkdb.durusma_olustur(
        kullanici=kullanici,
        dava_adi=girdi.dava_adi,
        mahkeme=girdi.mahkeme,
        tarih=girdi.tarih,
        aciklama=girdi.aciklama,
    )


@app.put("/api/mobil/takvim/{durusma_id}")
async def mobil_takvim_guncelle(
    durusma_id: str,
    girdi: DurusmaGuncelleGirdi,
    kullanici: str = Depends(require_auth),
):
    guncellendi = _dkdb.durusma_guncelle(
        durusma_id, kullanici,
        dava_adi=girdi.dava_adi,
        mahkeme=girdi.mahkeme,
        tarih=girdi.tarih,
        aciklama=girdi.aciklama,
    )
    if not guncellendi:
        raise HTTPException(status_code=404, detail="Duruşma bulunamadı.")
    return _dkdb.durusma_getir(durusma_id, kullanici)


@app.delete("/api/mobil/takvim/{durusma_id}")
async def mobil_takvim_sil(
    durusma_id: str,
    kullanici: str = Depends(require_auth),
):
    silindi = _dkdb.durusma_sil(durusma_id, kullanici)
    if not silindi:
        raise HTTPException(status_code=404, detail="Duruşma bulunamadı.")
    return {"durum": "silindi"}
```

`app.py` üst kısımda `HTTPException` importu zaten var — yeni import gerekmez.

- [ ] **Step 4: Testleri çalıştır**

```bash
pytest tests/test_mobil_backend.py::test_takvim_listele_bos tests/test_mobil_backend.py::test_takvim_durusma_ekle tests/test_mobil_backend.py::test_takvim_guncelle tests/test_mobil_backend.py::test_takvim_sil tests/test_mobil_backend.py::test_takvim_auth_zorunlu -v
```
Beklenen: 5/5 PASSED

- [ ] **Step 5: Commit**

```bash
git add app.py tests/test_mobil_backend.py
git commit -m "feat: B36 — GET/POST/PUT/DELETE /api/mobil/takvim CRUD endpoint'leri"
```

---

### Task 5: /api/mobil/takvim/sync — Dava Kasası Sync

**Files:**
- Modify: `app.py`
- Test: `tests/test_mobil_backend.py`

**Not:** Bu endpoint `davalar` tablosundaki `aciklama` alanını regex ile tarar. ISO 8601 tarih bulunamazsa `tarih_bulunamayan` sayacı artar, kayıt eklenmez.

- [ ] **Step 1: Failing test yaz**

```python
def test_sync_kasadan_durusma_aktar(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db as db
    db.init_db()
    # Tarih içeren dava ekle
    db.dava_olustur(
        "jussi", "İş Davası",
        aciklama="Duruşma tarihi: 2026-07-10T10:00:00 saat 10.00"
    )
    # Tarih içermeyen dava ekle
    db.dava_olustur("jussi", "Boş Dava", aciklama="Tarih belirsiz")

    r = client.get("/api/mobil/takvim/sync", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["aktarilan"] == 1
    assert data["tarih_bulunamayan"] == 1


def test_sync_duplicate_atlar(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db as db
    db.init_db()
    db.dava_olustur("jussi", "Dava A", aciklama="tarih: 2026-07-10T10:00:00")

    # İlk sync
    client.get("/api/mobil/takvim/sync", headers=auth_headers)
    # İkinci sync — duplicate olmalı
    r = client.get("/api/mobil/takvim/sync", headers=auth_headers)
    data = r.json()
    assert data["zaten_mevcut"] == 1
    assert data["aktarilan"] == 0
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
pytest tests/test_mobil_backend.py::test_sync_kasadan_durusma_aktar tests/test_mobil_backend.py::test_sync_duplicate_atlar -v
```
Beklenen: 404

- [ ] **Step 3: `app.py`'e sync endpoint ekle**

```python
# ─── Mobil: Dava Kasası Sync ──────────────────────────────────────────────────

import re as _re

_ISO_TARIH_DESENI = _re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


@app.get("/api/mobil/takvim/sync")
async def mobil_takvim_sync(kullanici: str = Depends(require_auth)):
    davalar = _dkdb.davalari_listele(kullanici)
    aktarilan = 0
    zaten_mevcut = 0
    tarih_bulunamayan = 0

    mevcut_durusmalar = _dkdb.durusmalari_listele(kullanici)
    mevcut_eslesme = {
        (d["dava_adi"], d["tarih"]) for d in mevcut_durusmalar
    }

    for dava in davalar:
        # Dava detayını çek (aciklama alanı için)
        detay = _dkdb.dava_getir(dava["id"], kullanici)
        aciklama = detay.get("aciklama", "") if detay else ""

        eslesme = _ISO_TARIH_DESENI.search(aciklama)
        if not eslesme:
            tarih_bulunamayan += 1
            continue

        tarih = eslesme.group(0)
        anahtar = (dava["ad"], tarih)

        if anahtar in mevcut_eslesme:
            zaten_mevcut += 1
            continue

        _dkdb.durusma_olustur(
            kullanici=kullanici,
            dava_adi=dava["ad"],
            mahkeme="",
            tarih=tarih,
            aciklama=f"Dava Kasası'ndan aktarıldı",
            kaynak="kasam_sync",
        )
        mevcut_eslesme.add(anahtar)
        aktarilan += 1

    return {
        "aktarilan": aktarilan,
        "zaten_mevcut": zaten_mevcut,
        "tarih_bulunamayan": tarih_bulunamayan,
    }
```

**Önemli:** Bu route `GET /api/mobil/takvim/sync` — `GET /api/mobil/takvim/{durusma_id}` ile çakışmaması için `sync` route'u FastAPI'ye **önce** register edilmeli. `app.py`'e eklerken `GET /api/mobil/takvim` route'unun hemen altına yaz (PUT/DELETE'den önce).

- [ ] **Step 4: Testleri çalıştır**

```bash
pytest tests/test_mobil_backend.py::test_sync_kasadan_durusma_aktar tests/test_mobil_backend.py::test_sync_duplicate_atlar -v
```
Beklenen: 2/2 PASSED

- [ ] **Step 5: Commit**

```bash
git add app.py tests/test_mobil_backend.py
git commit -m "feat: B36 — GET /api/mobil/takvim/sync Dava Kasası sync endpoint"
```

---

### Task 6: ARQ Cron Job — Bildirim Scheduler

**Files:**
- Modify: `jobs.py`
- Test: `tests/test_mobil_backend.py`

**Mantık:** Dakikada bir çalışır. `bildirim_bekleyen_durusmalar()` ile tüm kullanıcıların bekleyen duruşmalarını alır. Zaman farkı hesaplar:
- 23-25 saat arası + `bildirim_1g == 0` → 24h bildirim gönder
- 50-70 dakika arası + `bildirim_1s == 0` → 1h bildirim gönder

- [ ] **Step 1: Failing test yaz**

```python
def test_bildirim_kontrol_24h(tmp_path, monkeypatch):
    """24 saat önceki duruşma için bildirim gönderir."""
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db as db
    db.init_db()

    from datetime import datetime, timezone, timedelta
    tarih_24h = (datetime.now(timezone.utc) + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
    d = db.durusma_olustur("jussi", "Test Dava", "İstanbul 3. İş Mah.", tarih_24h)
    db.fcm_token_kaydet("jussi", "token_abc")

    gonderilen = []

    import notifications
    monkeypatch.setattr(notifications, "bildirim_gonder",
                        lambda token, baslik, mesaj: gonderilen.append((token, baslik, mesaj)) or True)

    from jobs import bildirim_kontrol
    import asyncio
    asyncio.run(bildirim_kontrol({}))

    assert len(gonderilen) == 1
    assert gonderilen[0][0] == "token_abc"
    assert "yarın" in gonderilen[0][1].lower() or "duruşma" in gonderilen[0][1].lower()

    guncellenen = db.durusma_getir(d["id"], "jussi")
    assert guncellened["bildirim_1g"] == 1


def test_bildirim_kontrol_1h(tmp_path, monkeypatch):
    """1 saat önceki duruşma için bildirim gönderir."""
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db as db
    db.init_db()

    from datetime import datetime, timezone, timedelta
    tarih_1h = (datetime.now(timezone.utc) + timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M:%S")
    d = db.durusma_olustur("jussi", "Test Dava", "İstanbul 3. İş Mah.", tarih_1h)
    db.fcm_token_kaydet("jussi", "token_abc")

    gonderilen = []
    import notifications
    monkeypatch.setattr(notifications, "bildirim_gonder",
                        lambda token, baslik, mesaj: gonderilen.append((token, baslik, mesaj)) or True)

    from jobs import bildirim_kontrol
    import asyncio
    asyncio.run(bildirim_kontrol({}))

    assert len(gonderilen) == 1
    guncellenen = db.durusma_getir(d["id"], "jussi")
    assert guncellened["bildirim_1s"] == 1


def test_bildirim_kontrol_token_yoksa_atlar(tmp_path, monkeypatch):
    """FCM token kaydedilmemiş kullanıcı için bildirim gönderilmez."""
    monkeypatch.setattr("dava_kasasi_db._DB_PATH", str(tmp_path / "test.db"))
    import dava_kasasi_db as db
    db.init_db()

    from datetime import datetime, timezone, timedelta
    tarih_24h = (datetime.now(timezone.utc) + timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
    db.durusma_olustur("jussi", "Test", "Mah", tarih_24h)
    # fcm_token kaydetme

    gonderilen = []
    import notifications
    monkeypatch.setattr(notifications, "bildirim_gonder",
                        lambda *a: gonderilen.append(a) or True)

    from jobs import bildirim_kontrol
    import asyncio
    asyncio.run(bildirim_kontrol({}))

    assert len(gonderilen) == 0
```

- [ ] **Step 2: Testi çalıştır, fail ettiğini doğrula**

```bash
pytest tests/test_mobil_backend.py::test_bildirim_kontrol_24h tests/test_mobil_backend.py::test_bildirim_kontrol_1h tests/test_mobil_backend.py::test_bildirim_kontrol_token_yoksa_atlar -v
```
Beklenen: `ImportError` — `bildirim_kontrol` henüz yok

- [ ] **Step 3: `jobs.py`'e `bildirim_kontrol` fonksiyonu ve WorkerSettings'e `cron_jobs` ekle**

`jobs.py`'de `process_job` fonksiyonunun altına şunu ekle:

```python
async def bildirim_kontrol(ctx) -> None:
    """
    ARQ cron job — dakikada bir çalışır.
    Yaklaşan duruşmalar için FCM push bildirimi gönderir.
    """
    from datetime import datetime, timezone
    import dava_kasasi_db as _dkdb
    import notifications

    simdi = datetime.now(timezone.utc)
    durusmalar = _dkdb.bildirim_bekleyen_durusmalar()

    for d in durusmalar:
        try:
            durusma_tarihi = datetime.fromisoformat(d["tarih"]).replace(
                tzinfo=timezone.utc if datetime.fromisoformat(d["tarih"]).tzinfo is None else None
            ) if datetime.fromisoformat(d["tarih"]).tzinfo is None else datetime.fromisoformat(d["tarih"])
        except ValueError:
            continue

        # tzinfo düzeltmesi
        try:
            durusma_tarihi = datetime.fromisoformat(d["tarih"])
            if durusma_tarihi.tzinfo is None:
                durusma_tarihi = durusma_tarihi.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

        fark_dk = (durusma_tarihi - simdi).total_seconds() / 60

        token = _dkdb.fcm_token_getir(d["kullanici"])
        if not token:
            continue

        if d["bildirim_1g"] == 0 and 23 * 60 <= fark_dk <= 25 * 60:
            gonderildi = notifications.bildirim_gonder(
                token,
                "Yarın duruşmanız var",
                f"{d['mahkeme']} — {durusma_tarihi.strftime('%H:%M')}",
            )
            if gonderildi:
                _dkdb.bildirim_flag_guncelle(d["id"], "bildirim_1g")

        elif d["bildirim_1s"] == 0 and 50 <= fark_dk <= 70:
            gonderildi = notifications.bildirim_gonder(
                token,
                "Duruşmanıza 1 saat kaldı",
                f"{d['mahkeme']} — {durusma_tarihi.strftime('%H:%M')}",
            )
            if gonderildi:
                _dkdb.bildirim_flag_guncelle(d["id"], "bildirim_1s")
```

`WorkerSettings` sınıfına `cron_jobs` ekle:

```python
from arq import cron

class WorkerSettings:
    functions = [process_job]
    cron_jobs = [
        cron(bildirim_kontrol, minute={i for i in range(60)})  # her dakika
    ]
    redis_settings = RedisSettings(host=REDIS_HOST, port=REDIS_PORT)
    max_jobs = 2
    job_timeout = 1200
    max_tries = 1
```

- [ ] **Step 4: `bildirim_kontrol` fonksiyonunu sadeleştir — tz bloğunda tekrar var**

`jobs.py`'deki `bildirim_kontrol` içindeki fazla `try/except` bloğunu temizle:

```python
async def bildirim_kontrol(ctx) -> None:
    """
    ARQ cron job — dakikada bir çalışır.
    Yaklaşan duruşmalar için FCM push bildirimi gönderir.
    """
    from datetime import datetime, timezone
    import dava_kasasi_db as _dkdb
    import notifications

    simdi = datetime.now(timezone.utc)
    durusmalar = _dkdb.bildirim_bekleyen_durusmalar()

    for d in durusmalar:
        try:
            durusma_tarihi = datetime.fromisoformat(d["tarih"])
            if durusma_tarihi.tzinfo is None:
                durusma_tarihi = durusma_tarihi.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

        fark_dk = (durusma_tarihi - simdi).total_seconds() / 60

        token = _dkdb.fcm_token_getir(d["kullanici"])
        if not token:
            continue

        if d["bildirim_1g"] == 0 and 23 * 60 <= fark_dk <= 25 * 60:
            gonderildi = notifications.bildirim_gonder(
                token,
                "Yarın duruşmanız var",
                f"{d['mahkeme']} — {durusma_tarihi.strftime('%H:%M')}",
            )
            if gonderildi:
                _dkdb.bildirim_flag_guncelle(d["id"], "bildirim_1g")

        elif d["bildirim_1s"] == 0 and 50 <= fark_dk <= 70:
            gonderildi = notifications.bildirim_gonder(
                token,
                "Duruşmanıza 1 saat kaldı",
                f"{d['mahkeme']} — {durusma_tarihi.strftime('%H:%M')}",
            )
            if gonderildi:
                _dkdb.bildirim_flag_guncelle(d["id"], "bildirim_1s")
```

- [ ] **Step 5: Testleri çalıştır**

```bash
pytest tests/test_mobil_backend.py::test_bildirim_kontrol_24h tests/test_mobil_backend.py::test_bildirim_kontrol_1h tests/test_mobil_backend.py::test_bildirim_kontrol_token_yoksa_atlar -v
```

Not: Test'teki `guncellened` yazım hatasını düzelt → `guncellenen` olacak.

Beklenen: 3/3 PASSED

- [ ] **Step 6: Tüm testleri çalıştır — regresyon kontrolü**

```bash
pytest tests/ -v 2>&1 | tail -20
```
Beklenen: Tüm testler PASSED (mevcut 42 + yeni ~17 = ~59 PASSED)

- [ ] **Step 7: Commit**

```bash
git add jobs.py tests/test_mobil_backend.py
git commit -m "feat: B36 — ARQ cron job bildirim_kontrol + WorkerSettings cron_jobs"
```

---

## Geliştirme Notları

**Firebase kurulumu (VPS'e deploy öncesi):**
1. Firebase Console → proje oluştur → `serviceAccountKey.json` indir
2. VPS `.env`'e ekle: `FIREBASE_KEY_PATH=/path/to/serviceAccountKey.json`
3. `docker-compose restart worker` — cron job worker'da çalışır

**`GET /api/mobil/takvim/sync` route sırası:** FastAPI'de `/takvim/sync` route'u `/takvim/{id}` route'undan önce tanımlanmalı, yoksa `sync` string'i `id` parametresi olarak parse edilir. `app.py`'e eklerken sırayı şöyle yap:
1. `GET /api/mobil/takvim`
2. `GET /api/mobil/takvim/sync`  ← sync önce gelir
3. `POST /api/mobil/takvim`
4. `PUT /api/mobil/takvim/{durusma_id}`
5. `DELETE /api/mobil/takvim/{durusma_id}`
