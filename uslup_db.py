"""
uslup_db.py — C22: Bespoke AI / Üslup Öğrenme (SQLite)

Örnek dilekçeler + çıkarılan üslup profili büro çapında global saklanır.
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone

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
                id         TEXT PRIMARY KEY,
                ozet       TEXT NOT NULL,
                ozellikler TEXT NOT NULL,
                talimat    TEXT NOT NULL,
                olusturuldu TEXT NOT NULL
            );
        """)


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

def profil_kaydet(ozet: str, ozellikler: list[str], talimat: str) -> dict:
    with _conn() as c:
        c.execute("DELETE FROM uslup_profil")   # tek profil tutulur
        pid   = str(uuid.uuid4())
        simdi = datetime.now(timezone.utc).isoformat()
        c.execute(
            "INSERT INTO uslup_profil (id, ozet, ozellikler, talimat, olusturuldu) VALUES (?,?,?,?,?)",
            (pid, ozet, json.dumps(ozellikler, ensure_ascii=False), talimat, simdi),
        )
    return {"id": pid, "ozet": ozet, "ozellikler": ozellikler, "talimat": talimat, "olusturuldu": simdi}


def profil_getir() -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM uslup_profil LIMIT 1").fetchone()
        if not row:
            return None
        d = dict(row)
        d["ozellikler"] = json.loads(d["ozellikler"])
        return d


def profil_sil() -> None:
    with _conn() as c:
        c.execute("DELETE FROM uslup_profil")
