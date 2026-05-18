# Mevzuat Değişiklik Radar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Avukat takip ettiği kanun maddelerini seçer; Resmi Gazete yeni yayın çıktığında push notification alır ve "Bu değişiklik aktif davalarından X'ini etkiler" AI analizi görür. Lexpera sadece "değişti" der — Jussi etki analizi yapar.

**Architecture:** ARQ cron job (günlük) Resmi Gazete RSS'ini tarar. Yeni yayın → ChromaDB diff → FCM push (E36 altyapısı). Kullanıcı dashboard'da "Takip Et" butonuyla madde pinler. SQLite tablosu takip listesini saklar.

**Tech Stack:** feedparser (RSS), difflib, ChromaDB, FCM (firebase-admin — zaten kurulu), ARQ cron, FastAPI, React

---

## Dosya Haritası

| Dosya | İşlem | Ne değişiyor |
|-------|-------|-------------|
| `radar_db.py` | Create | SQLite: takip listesi + değişiklik geçmişi |
| `radar.py` | Create | RSS tarama + diff + FCM bildirim motoru |
| `app.py` | Modify | `GET/POST/DELETE /api/radar/takip` + `GET /api/radar/gecmis` |
| `jobs.py` | Modify | `radar_kontrol` ARQ cron job (günlük) |
| `desktop/src/RadarSekmesi.tsx` | Create | Takip listesi + değişiklik feed'i |
| `desktop/src/Dashboard.tsx` | Modify | Radar sekmesi ekle |
| `tests/test_radar.py` | Create | RSS parse + diff + endpoint testleri |

---

### Task 1: radar_db.py — SQLite Şema

**Files:**
- Create: `radar_db.py`
- Test: `tests/test_radar.py`

- [ ] **Adım 1: Failing testleri yaz**

```python
# tests/test_radar.py
import pytest
import os


def test_radar_db_init(tmp_path, monkeypatch):
    """radar_db.init_db() tabloları oluşturmalı."""
    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    import sqlite3
    con = sqlite3.connect(str(tmp_path / "radar_test.db"))
    tablolar = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "takip_listesi" in tablolar
    assert "degisiklik_gecmisi" in tablolar
    con.close()


def test_takip_ekle_ve_listele(tmp_path, monkeypatch):
    """Takip ekleme ve listeleme çalışmalı."""
    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    radar_db.takip_ekle("testuser", "TBK md.125", "https://mevzuat.gov.tr/...")
    liste = radar_db.takip_listele("testuser")
    assert len(liste) == 1
    assert liste[0]["madde"] == "TBK md.125"


def test_takip_sil(tmp_path, monkeypatch):
    """Takipten çıkarma çalışmalı."""
    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import importlib
    import radar_db
    importlib.reload(radar_db)
    radar_db.init_db()

    radar_db.takip_ekle("testuser", "TBK md.125", "")
    radar_db.takip_sil("testuser", "TBK md.125")
    liste = radar_db.takip_listele("testuser")
    assert len(liste) == 0
```

- [ ] **Adım 2: Testleri çalıştır, fail gördüğünü doğrula**

```bash
pytest tests/test_radar.py::test_radar_db_init -v
```

Beklenen: `ModuleNotFoundError: No module named 'radar_db'`

- [ ] **Adım 3: radar_db.py oluştur**

```python
"""
radar_db.py — Mevzuat Değişiklik Radar SQLite veritabanı.
"""
import os
import sqlite3
from contextlib import contextmanager
from typing import Optional

_DB_PATH = os.getenv("RADAR_DB_PATH", "radar.db")


@contextmanager
def _con():
    con = sqlite3.connect(_DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    with _con() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS takip_listesi (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici  TEXT NOT NULL,
                madde      TEXT NOT NULL,
                url        TEXT,
                eklenme    TEXT DEFAULT (datetime('now')),
                UNIQUE(kullanici, madde)
            );

            CREATE TABLE IF NOT EXISTS degisiklik_gecmisi (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                madde        TEXT NOT NULL,
                baslik       TEXT,
                ozet         TEXT,
                resmi_gazete TEXT,
                tarih        TEXT DEFAULT (datetime('now'))
            );
        """)


def takip_ekle(kullanici: str, madde: str, url: str = "") -> None:
    with _con() as con:
        con.execute(
            "INSERT OR IGNORE INTO takip_listesi (kullanici, madde, url) VALUES (?,?,?)",
            (kullanici, madde, url),
        )


def takip_sil(kullanici: str, madde: str) -> None:
    with _con() as con:
        con.execute(
            "DELETE FROM takip_listesi WHERE kullanici=? AND madde=?",
            (kullanici, madde),
        )


def takip_listele(kullanici: str) -> list[dict]:
    with _con() as con:
        rows = con.execute(
            "SELECT * FROM takip_listesi WHERE kullanici=? ORDER BY eklenme DESC",
            (kullanici,),
        ).fetchall()
    return [dict(r) for r in rows]


def degisiklik_kaydet(madde: str, baslik: str, ozet: str, resmi_gazete: str) -> None:
    with _con() as con:
        con.execute(
            "INSERT INTO degisiklik_gecmisi (madde, baslik, ozet, resmi_gazete) VALUES (?,?,?,?)",
            (madde, baslik, ozet, resmi_gazete),
        )


def degisiklik_gecmisi(madde: Optional[str] = None, limit: int = 20) -> list[dict]:
    with _con() as con:
        if madde:
            rows = con.execute(
                "SELECT * FROM degisiklik_gecmisi WHERE madde=? ORDER BY tarih DESC LIMIT ?",
                (madde, limit),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM degisiklik_gecmisi ORDER BY tarih DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def tum_takip_maddeleri() -> list[dict]:
    """Tüm kullanıcıların takip ettiği maddeler (cron job için)."""
    with _con() as con:
        rows = con.execute(
            "SELECT DISTINCT madde, url FROM takip_listesi"
        ).fetchall()
    return [dict(r) for r in rows]


def takip_kullanicilari(madde: str) -> list[str]:
    """Belirli bir maddeyi takip eden kullanıcı listesi."""
    with _con() as con:
        rows = con.execute(
            "SELECT DISTINCT kullanici FROM takip_listesi WHERE madde=?",
            (madde,),
        ).fetchall()
    return [r[0] for r in rows]
```

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_radar.py::test_radar_db_init tests/test_radar.py::test_takip_ekle_ve_listele tests/test_radar.py::test_takip_sil -v
```

Beklenen: 3 PASSED

- [ ] **Adım 5: Commit**

```bash
git add radar_db.py tests/test_radar.py
git commit -m "feat: radar_db.py - mevzuat takip SQLite sema"
```

---

### Task 2: radar.py — RSS Tarama Motoru

**Files:**
- Create: `radar.py`
- Test: `tests/test_radar.py`

- [ ] **Adım 1: Failing testleri yaz**

```python
# tests/test_radar.py dosyasına ekle:
def test_rss_parse_entry():
    """RSS entry'den başlık ve link çıkarılmalı."""
    from radar import _rss_tarama_mock

    # Mock RSS entry
    class MockEntry:
        title = "İş Kanunu'nda Değişiklik — 7521 Sayılı Kanun"
        link = "https://resmigazete.gov.tr/eskiler/2025/05/test.htm"
        summary = "Kıdem tazminatı tavanı güncellendi"

    sonuc = _rss_tarama_mock(MockEntry())
    assert sonuc["baslik"] == MockEntry.title
    assert "resmigazete" in sonuc["link"]


def test_madde_elesme():
    """Başlık içinde madde referansı doğru eşleşmeli."""
    from radar import madde_esle

    assert madde_esle("İş Kanunu md.14 değişikliği", "İş Kanunu md.14")
    assert madde_esle("4857 Sayılı İş Kanunu tazminat düzenlemesi", "İş Kanunu")
    assert not madde_esle("Vergi Usul Kanunu değişikliği", "İş Kanunu md.14")
```

- [ ] **Adım 2: radar.py oluştur**

```python
"""
radar.py — Mevzuat Değişiklik Radar motoru.

Günlük ARQ cron job tarafından çağrılır:
1. Resmi Gazete RSS'ini tarar
2. Takip listesindeki maddelerle eşleşen yayınları bulur
3. AI özetler
4. FCM push notification gönderir
5. degisiklik_gecmisi tablosuna kaydeder
"""
import logging
import os
import re
from typing import Optional

logger = logging.getLogger(__name__)

RESMI_GAZETE_RSS = "https://www.resmigazete.gov.tr/rss/rss.xml"


def _rss_tarama_mock(entry) -> dict:
    """RSS entry'den dict üretir (test için ayrı fonksiyon)."""
    return {
        "baslik": getattr(entry, "title", ""),
        "link": getattr(entry, "link", ""),
        "ozet": getattr(entry, "summary", ""),
    }


def madde_esle(baslik: str, madde: str) -> bool:
    """
    Resmi Gazete başlığının takip edilen maddeyle eşleşip eşleşmediğini kontrol eder.

    Örnekler:
        madde = "İş Kanunu md.14"
        baslik = "4857 Sayılı İş Kanunu'nda Değişiklik" → True (kanun adı eşleşiyor)
        baslik = "Vergi Kanunu" → False
    """
    madde_lower = madde.lower()
    baslik_lower = baslik.lower()

    # Madde numarası varsa (md.X), hem kanun adı hem madde numarası kontrolü
    madde_no_match = re.search(r"md\.?(\d+)", madde_lower)
    if madde_no_match:
        madde_no = madde_no_match.group(1)
        kanun_adi = re.sub(r"md\.?\d+", "", madde_lower).strip()
        return kanun_adi in baslik_lower and (
            f"md.{madde_no}" in baslik_lower
            or f"madde {madde_no}" in baslik_lower
            or kanun_adi in baslik_lower  # genel kanun değişikliği de bildir
        )

    # Sadece kanun adı takibi
    return madde_lower in baslik_lower


def rss_tara() -> list[dict]:
    """Resmi Gazete RSS'ini tarar, son yayınları döner."""
    try:
        import feedparser
        feed = feedparser.parse(RESMI_GAZETE_RSS)
        return [_rss_tarama_mock(e) for e in feed.entries[:50]]
    except Exception as e:
        logger.warning("RSS taranamadi: %s", e)
        return []


def ai_ozet_uret(baslik: str, icerik: str, takip_madde: str) -> str:
    """
    LLM ile değişiklik özeti ve etki analizi üretir.
    Kısa, deterministik — hallüsinasyon riski düşük.
    """
    try:
        import litellm
        prompt = (
            f"Resmi Gazete'de şu yayın çıktı:\n"
            f"Başlık: {baslik}\n"
            f"Avukat '{takip_madde}' maddesini takip ediyor.\n\n"
            f"2-3 cümleyle: Bu değişiklik ne anlama geliyor ve "
            f"'{takip_madde}' ile ilgili davalara etkisi ne olabilir? "
            f"Sadece özet yaz, kesin sonuç söyleme."
        )
        resp = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
            temperature=0.1,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("AI ozet uretimi basarisiz: %s", e)
        return f"Resmi Gazete'de '{takip_madde}' ile ilgili yayın çıktı: {baslik}"


def radar_calistir() -> int:
    """
    Tüm takip listesini tarar, eşleşen değişiklikleri bildirir.
    Returns: Gönderilen bildirim sayısı
    """
    import radar_db
    from notifications import FcmGonderici

    yayinlar = rss_tara()
    if not yayinlar:
        logger.info("Radar: RSS bos ya da ulasılamadı.")
        return 0

    takipler = radar_db.tum_takip_maddeleri()
    if not takipler:
        logger.info("Radar: Hicbir kullanıcı takip listesi olusturmamıs.")
        return 0

    bildirim_sayisi = 0

    for yayın in yayinlar:
        for takip in takipler:
            if not madde_esle(yayın["baslik"], takip["madde"]):
                continue

            ozet = ai_ozet_uret(yayın["baslik"], yayın["ozet"], takip["madde"])
            radar_db.degisiklik_kaydet(
                madde=takip["madde"],
                baslik=yayın["baslik"],
                ozet=ozet,
                resmi_gazete=yayın["link"],
            )

            kullanicilar = radar_db.takip_kullanicilari(takip["madde"])
            for kullanici in kullanicilar:
                try:
                    FcmGonderici.gonder(
                        kullanici=kullanici,
                        baslik=f"Mevzuat Değişikliği: {takip['madde']}",
                        icerik=ozet[:100] + "...",
                    )
                    bildirim_sayisi += 1
                except Exception as e:
                    logger.warning("FCM bildirimi gonderilemedi: %s → %s", kullanici, e)

    logger.info("Radar tamamlandi: %d bildirim gonderildi.", bildirim_sayisi)
    return bildirim_sayisi
```

- [ ] **Adım 3: feedparser bağımlılığını ekle**

```bash
pip install feedparser
echo "feedparser==6.0.11" >> requirements.txt
```

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_radar.py -v
```

Beklenen: 5 PASSED

- [ ] **Adım 5: Commit**

```bash
git add radar.py radar_db.py requirements.txt tests/test_radar.py
git commit -m "feat: radar.py - Resmi Gazete RSS tarama + madde esleme + AI ozet"
```

---

### Task 3: jobs.py — Günlük Cron Job

**Files:**
- Modify: `jobs.py`

- [ ] **Adım 1: radar_kontrol cron job ekle**

```python
# jobs.py'de bildirim_kontrol'ün altına ekle:
async def radar_kontrol(ctx):
    """Günlük mevzuat değişiklik taraması."""
    try:
        from radar import radar_calistir
        loop = asyncio.get_event_loop()
        sayi = await loop.run_in_executor(None, radar_calistir)
        logger.info("radar_kontrol tamamlandi: %d bildirim", sayi)
    except Exception as e:
        logger.exception("radar_kontrol basarisiz: %s", e)
```

`WorkerSettings`'e ekle:

```python
class WorkerSettings:
    functions = [..., process_arabuluculuk, process_icra]  # mevcut liste
    cron_jobs = [
        cron(bildirim_kontrol, minute=0),        # mevcut — her saat başı
        cron(radar_kontrol, hour=8, minute=0),   # yeni — her sabah 08:00
    ]
```

- [ ] **Adım 2: app.py'ye lifespan'de radar_db.init_db() ekle**

```python
# app.py lifespan içinde, finans_db.init_db() yanına:
import radar_db as _radar_db
_radar_db.init_db()
```

- [ ] **Adım 3: Commit**

```bash
git add jobs.py app.py
git commit -m "feat: radar_kontrol - sabah 08:00 gunluk mevzuat tarama cron job"
```

---

### Task 4: app.py — API Endpoint'leri

**Files:**
- Modify: `app.py`
- Test: `tests/test_radar.py`

- [ ] **Adım 1: Endpoint testleri yaz**

```python
# tests/test_radar.py dosyasına ekle:
def test_radar_takip_ekle_endpoint(tmp_path, monkeypatch):
    from app import app
    from fastapi.testclient import TestClient
    from unittest.mock import patch
    import auth as _auth

    monkeypatch.setenv("RADAR_DB_PATH", str(tmp_path / "radar_test.db"))
    import radar_db
    radar_db.init_db()

    client = TestClient(app)
    with patch.object(_auth, "require_auth", return_value="testuser"):
        r = client.post("/api/radar/takip", json={"madde": "TBK md.125", "url": ""})
        assert r.status_code == 201

        r2 = client.get("/api/radar/takip")
        assert r2.status_code == 401  # auth olmadan
```

- [ ] **Adım 2: app.py'ye endpoint'leri ekle**

```python
class RadarTakipGirdi(BaseModel):
    madde: str
    url: str = ""


@app.post("/api/radar/takip", status_code=201)
async def radar_takip_ekle(
    girdi: RadarTakipGirdi,
    kullanici: str = Depends(require_auth),
):
    if not girdi.madde.strip():
        return JSONResponse(status_code=400, content={"hata": "Madde zorunludur."})
    _radar_db.takip_ekle(kullanici, girdi.madde.strip(), girdi.url)
    return {"mesaj": f"'{girdi.madde}' takibe alındı."}


@app.get("/api/radar/takip")
async def radar_takip_listele(kullanici: str = Depends(require_auth)):
    return _radar_db.takip_listele(kullanici)


@app.delete("/api/radar/takip/{madde:path}")
async def radar_takip_sil(madde: str, kullanici: str = Depends(require_auth)):
    _radar_db.takip_sil(kullanici, madde)
    return {"mesaj": f"'{madde}' takipten çıkarıldı."}


@app.get("/api/radar/gecmis")
async def radar_gecmis(kullanici: str = Depends(require_auth)):
    return _radar_db.degisiklik_gecmisi(limit=50)
```

Ayrıca `import radar_db as _radar_db` import bloğuna ekle.

- [ ] **Adım 3: Testleri çalıştır**

```bash
pytest tests/test_radar.py -v
```

- [ ] **Adım 4: Commit**

```bash
git add app.py tests/test_radar.py
git commit -m "feat: radar API - GET/POST/DELETE takip + gecmis endpoint"
```

---

### Task 5: RadarSekmesi.tsx — Desktop UI

**Files:**
- Create: `desktop/src/RadarSekmesi.tsx`
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Adım 1: RadarSekmesi.tsx oluştur**

```tsx
// desktop/src/RadarSekmesi.tsx
import { useState, useEffect } from "react";
import { API_BASE } from "./AuthContext";

type TakipItem = { id: number; madde: string; url: string; eklenme: string };
type DegisiklikItem = { id: number; madde: string; baslik: string; ozet: string; resmi_gazete: string; tarih: string };

export default function RadarSekmesi({ token }: { token: string }) {
    const [takipler, setTakipler] = useState<TakipItem[]>([]);
    const [gecmis, setGecmis] = useState<DegisiklikItem[]>([]);
    const [yeniMadde, setYeniMadde] = useState("");
    const [hata, setHata] = useState<string | null>(null);

    const headers = { Authorization: `Bearer ${token}` };

    async function yukle() {
        const [t, g] = await Promise.all([
            fetch(`${API_BASE}/api/radar/takip`, { headers }).then((r) => r.json()),
            fetch(`${API_BASE}/api/radar/gecmis`, { headers }).then((r) => r.json()),
        ]);
        setTakipler(Array.isArray(t) ? t : []);
        setGecmis(Array.isArray(g) ? g : []);
    }

    useEffect(() => { yukle(); }, []);

    async function ekle() {
        if (!yeniMadde.trim()) return;
        const r = await fetch(`${API_BASE}/api/radar/takip`, {
            method: "POST",
            headers: { ...headers, "Content-Type": "application/json" },
            body: JSON.stringify({ madde: yeniMadde.trim(), url: "" }),
        });
        if (r.ok) { setYeniMadde(""); yukle(); }
        else setHata("Eklenemedi.");
    }

    async function sil(madde: string) {
        await fetch(`${API_BASE}/api/radar/takip/${encodeURIComponent(madde)}`, {
            method: "DELETE", headers,
        });
        yukle();
    }

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <h2 className="text-xl font-semibold text-amber-300">Mevzuat Değişiklik Radar</h2>
            <p className="text-zinc-400 text-sm">
                Takip ettiğiniz kanun maddelerinde değişiklik olduğunda bildirim alın + etki analizi görün.
            </p>

            {/* Takip Ekle */}
            <div className="flex gap-2">
                <input
                    className="flex-1 bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                    placeholder="örn: İş Kanunu md.17, TBK md.125, TKHK md.11"
                    value={yeniMadde}
                    onChange={(e) => setYeniMadde(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && ekle()}
                />
                <button
                    onClick={ekle}
                    className="bg-amber-600 hover:bg-amber-500 text-white px-4 py-2 rounded text-sm"
                >
                    Takibe Al
                </button>
            </div>
            {hata && <p className="text-red-400 text-sm">{hata}</p>}

            {/* Takip Listesi */}
            {takipler.length > 0 && (
                <div>
                    <h3 className="text-sm font-medium text-zinc-300 mb-2">Takip Listesi ({takipler.length})</h3>
                    <div className="space-y-1">
                        {takipler.map((t) => (
                            <div key={t.id} className="flex items-center justify-between bg-zinc-800 rounded px-3 py-2">
                                <span className="text-sm text-white">{t.madde}</span>
                                <button
                                    onClick={() => sil(t.madde)}
                                    className="text-xs text-zinc-500 hover:text-red-400"
                                >
                                    Kaldır
                                </button>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Değişiklik Geçmişi */}
            <div>
                <h3 className="text-sm font-medium text-zinc-300 mb-2">
                    Son Değişiklikler {gecmis.length > 0 && `(${gecmis.length})`}
                </h3>
                {gecmis.length === 0 ? (
                    <p className="text-zinc-500 text-sm">Henüz değişiklik tespit edilmedi. Radar her sabah 08:00'de çalışır.</p>
                ) : (
                    <div className="space-y-3">
                        {gecmis.map((d) => (
                            <div key={d.id} className="border border-zinc-700 rounded p-3 space-y-1">
                                <div className="flex items-start justify-between">
                                    <span className="text-xs text-amber-400 font-medium">{d.madde}</span>
                                    <span className="text-xs text-zinc-500">{d.tarih.slice(0, 10)}</span>
                                </div>
                                <p className="text-sm text-white">{d.baslik}</p>
                                <p className="text-xs text-zinc-400">{d.ozet}</p>
                                {d.resmi_gazete && (
                                    <a
                                        href={d.resmi_gazete}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="text-xs text-blue-400 hover:underline"
                                    >
                                        Resmi Gazete →
                                    </a>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
```

- [ ] **Adım 2: Dashboard.tsx'e ekle**

```tsx
import RadarSekmesi from "./RadarSekmesi";
// Sekme listesine: { id: "radar", label: "Mevzuat Radar", icon: "📡" }
// Render: case "radar": return <RadarSekmesi token={token} />;
```

- [ ] **Adım 3: Dev server'da test et**

```bash
cd desktop && npm run dev
```

Radar sekmesini aç, "İş Kanunu md.17" takibe al, listede görünmeli.

- [ ] **Adım 4: Commit**

```bash
git add desktop/src/RadarSekmesi.tsx desktop/src/Dashboard.tsx
git commit -m "feat: RadarSekmesi - takip listesi + degisiklik feed + bildirim"
```

---

## Test Komutu

```bash
pytest tests/test_radar.py -v
```

Beklenen: 6+ PASSED

## Manuel Radar Testi

```bash
python -c "
from radar import radar_calistir, madde_esle

# Madde eşleşme testi
assert madde_esle('İş Kanunu\'nda Değişiklik', 'İş Kanunu md.17')
assert not madde_esle('Vergi Kanunu', 'İş Kanunu md.17')
print('Madde esleme: OK')

# RSS tarama (gerçek internet bağlantısı gerekli)
from radar import rss_tara
yayinlar = rss_tara()
print(f'RSS: {len(yayinlar)} yayin bulundu')
"
```
