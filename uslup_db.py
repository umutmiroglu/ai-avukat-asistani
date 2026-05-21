"""
uslup_db.py — C22: Bespoke AI / Üslup Öğrenme (SQLite)

Örnek dilekçeler + çıkarılan üslup profili büro çapında global saklanır.
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Optional

_DB_PATH = "uslup.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS uslup_ornekler (
                id       TEXT PRIMARY KEY,
                baslik   TEXT NOT NULL,
                metin    TEXT NOT NULL,
                eklenme  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS uslup_profil (
                id          TEXT PRIMARY KEY,
                ozet        TEXT NOT NULL,
                ozellikler  TEXT NOT NULL,
                talimat     TEXT NOT NULL,
                derin_metrik TEXT DEFAULT '{}',
                olusturuldu TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS uslup_metrik_gecmisi (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                profil_ozet TEXT NOT NULL,
                metrikler   TEXT NOT NULL,
                tarih       TEXT DEFAULT (datetime('now'))
            );
        """)
        # Migration: eski tablolara derin_metrik sütunu ekle (idempotent)
        try:
            c.execute("ALTER TABLE uslup_profil ADD COLUMN derin_metrik TEXT DEFAULT '{}'")
        except Exception:
            pass  # Sütun zaten varsa hata — görmezden gel


# ── Örnekler ──────────────────────────────────────────────────────────────────

def ornek_ekle(baslik: str, metin: str) -> dict:
    oid   = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            "INSERT INTO uslup_ornekler (id, baslik, metin, eklenme) VALUES (?,?,?,?)",
            (oid, baslik.strip(), metin.strip(), simdi),
        )
    return {"id": oid, "baslik": baslik, "eklenme": simdi, "metin_uzunlugu": len(metin)}


def ornek_listele() -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT id, baslik, LENGTH(metin) AS metin_uzunlugu, eklenme FROM uslup_ornekler ORDER BY eklenme DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def ornek_metinleri() -> list[str]:
    with _conn() as c:
        rows = c.execute("SELECT metin FROM uslup_ornekler").fetchall()
        return [r["metin"] for r in rows]


def ornek_sil(ornek_id: str) -> bool:
    with _conn() as c:
        n = c.execute("DELETE FROM uslup_ornekler WHERE id = ?", (ornek_id,)).rowcount
    return n > 0


# ── Profil ────────────────────────────────────────────────────────────────────

def profil_kaydet(
    ozet: str,
    ozellikler: list[str],
    talimat: str,
    derin_metrik: Optional[dict] = None,
) -> dict:
    with _conn() as c:
        c.execute("DELETE FROM uslup_profil")
        pid   = str(uuid.uuid4())
        simdi = datetime.now(timezone.utc).isoformat()
        c.execute(
            """INSERT INTO uslup_profil
               (id, ozet, ozellikler, talimat, derin_metrik, olusturuldu)
               VALUES (?,?,?,?,?,?)""",
            (
                pid, ozet,
                json.dumps(ozellikler, ensure_ascii=False),
                talimat,
                json.dumps(derin_metrik or {}, ensure_ascii=False),
                simdi,
            ),
        )
    return {
        "id": pid, "ozet": ozet, "ozellikler": ozellikler,
        "talimat": talimat, "derin_metrik": derin_metrik or {},
        "olusturuldu": simdi,
    }


def profil_getir() -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM uslup_profil LIMIT 1").fetchone()
        if not row:
            return None
        d = dict(row)
        d["ozellikler"] = json.loads(d["ozellikler"] or "[]")
        d["derin_metrik"] = json.loads(d.get("derin_metrik") or "{}")
        return d


def profil_sil() -> None:
    with _conn() as c:
        c.execute("DELETE FROM uslup_profil")


# ---------------------------------------------------------------------------
# B9 — Derin Metrik ve Evrim Takibi
# ---------------------------------------------------------------------------

def derin_metrik_guncelle(derin_metrik: dict) -> bool:
    """Mevcut profile derin_metrik JSON'ını günceller."""
    with _conn() as c:
        n = c.execute(
            "UPDATE uslup_profil SET derin_metrik=?",
            (json.dumps(derin_metrik, ensure_ascii=False),),
        ).rowcount
    return n > 0


def metrik_snapshot_kaydet(profil_ozet: str, metrikler: dict) -> None:
    """Üslup evrimini izlemek için periyodik metrik snapshot'ı kaydeder."""
    with _conn() as c:
        c.execute(
            "INSERT INTO uslup_metrik_gecmisi (profil_ozet, metrikler) VALUES (?,?)",
            (profil_ozet, json.dumps(metrikler, ensure_ascii=False)),
        )


def metrik_gecmisi() -> list[dict]:
    """Son 12 metrik snapshot'ını döndürür (evrim grafiği için)."""
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM uslup_metrik_gecmisi ORDER BY id DESC LIMIT 12"
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["metrikler"] = json.loads(d["metrikler"] or "{}")
        result.append(d)
    return result
