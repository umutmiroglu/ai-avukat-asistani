"""
etebligat_db.py — A6: E-Tebligat Yönetimi SQLite deposu.

Tablolar:
    etebligatlar      — gelen/giden tebligatlar, süre takibi
    etebligat_loglar  — gönderim/okuma olayları
"""

import contextlib
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Optional

_DB_PATH = "etebligat.db"


@contextlib.contextmanager
def _con():
    con = sqlite3.connect(_DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    with _con() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS etebligatlar (
                id                TEXT PRIMARY KEY,
                avukat_id         TEXT NOT NULL,
                yon               TEXT NOT NULL,     -- 'gelen' | 'giden'
                durum             TEXT DEFAULT 'bekliyor',
                -- 'bekliyor' | 'islendi' | 'gonderildi' | 'iptal'
                ptt_id            TEXT DEFAULT '',   -- PTT sistemindeki ID
                gonderen          TEXT DEFAULT '',
                alici             TEXT DEFAULT '',
                konu              TEXT DEFAULT '',
                icerik_ozet       TEXT DEFAULT '',   -- AI özeti
                icerik_tam        TEXT DEFAULT '',   -- ham metin
                kategori          TEXT DEFAULT '',
                -- AI ile: 'itiraz' | 'temyiz' | 'bilirkisi' | 'karar' | 'diger'
                oncelik           TEXT DEFAULT 'bilgi',
                -- AI ile: 'kritik' | 'onemli' | 'bilgi'
                ilgili_dava_id    TEXT DEFAULT '',
                tebligat_tarihi   TEXT NOT NULL,
                son_gün           TEXT DEFAULT '',   -- HMK süre hesabı
                son_gun_uyari     TEXT DEFAULT '',   -- '7gün' | '2gün' | 'gecikti'
                islendi_tarihi    TEXT DEFAULT '',
                olusturuldu       TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS etebligat_loglar (
                id            TEXT PRIMARY KEY,
                tebligat_id   TEXT NOT NULL REFERENCES etebligatlar(id),
                olay          TEXT NOT NULL,
                -- 'alindi' | 'gonderildi' | 'islendi' | 'hata'
                detay         TEXT DEFAULT '',
                tarih         TEXT NOT NULL
            );
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Tebligat CRUD
# ---------------------------------------------------------------------------

def tebligat_ekle(
    avukat_id: str,
    yon: str,
    konu: str = "",
    gonderen: str = "",
    alici: str = "",
    icerik_tam: str = "",
    tebligat_tarihi: Optional[str] = None,
    ptt_id: str = "",
) -> dict:
    tid = str(uuid.uuid4())
    now = _now()
    tarih = tebligat_tarihi or now
    with _con() as con:
        con.execute(
            """INSERT INTO etebligatlar
               (id, avukat_id, yon, konu, gonderen, alici, icerik_tam,
                tebligat_tarihi, ptt_id, olusturuldu)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (tid, avukat_id, yon, konu, gonderen, alici, icerik_tam,
             tarih, ptt_id, now),
        )
    return {"id": tid, "konu": konu, "yon": yon}


_TEBLIGAT_IZINLI_SUTUNLAR: dict[str, str] = {
    "durum": "durum",
    "icerik_ozet": "icerik_ozet",
    "kategori": "kategori",
    "oncelik": "oncelik",
    "ilgili_dava_id": "ilgili_dava_id",
    "son_gün": "son_gün",
    "son_gun_uyari": "son_gun_uyari",
    "islendi_tarihi": "islendi_tarihi",
    "ptt_id": "ptt_id",
}


def tebligat_guncelle(tid: str, avukat_id: str, **kwargs) -> bool:
    guncel = {_TEBLIGAT_IZINLI_SUTUNLAR[k]: v for k, v in kwargs.items() if k in _TEBLIGAT_IZINLI_SUTUNLAR}
    if not guncel:
        return False
    set_clause = ", ".join(f"{col} = ?" for col in guncel)
    vals = list(guncel.values()) + [tid, avukat_id]
    with _con() as con:
        cur = con.execute(
            f"UPDATE etebligatlar SET {set_clause} WHERE id = ? AND avukat_id = ?",
            vals,
        )
    return cur.rowcount > 0


def tebligat_getir(tid: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM etebligatlar WHERE id = ?", (tid,)
        ).fetchone()
    return dict(row) if row else None


def tebligat_listele(
    avukat_id: str,
    yon: Optional[str] = None,
    durum: Optional[str] = None,
    limit: int = 50,
) -> list[dict]:
    q = "SELECT * FROM etebligatlar WHERE avukat_id = ?"
    params: list = [avukat_id]
    if yon:
        q += " AND yon = ?"; params.append(yon)
    if durum:
        q += " AND durum = ?"; params.append(durum)
    q += " ORDER BY tebligat_tarihi DESC LIMIT ?"
    params.append(limit)
    with _con() as con:
        rows = con.execute(q, params).fetchall()
    return [dict(r) for r in rows]


def log_ekle(tebligat_id: str, olay: str, detay: str = "") -> None:
    lid = str(uuid.uuid4())
    with _con() as con:
        con.execute(
            "INSERT INTO etebligat_loglar (id, tebligat_id, olay, detay, tarih) VALUES (?,?,?,?,?)",
            (lid, tebligat_id, olay, detay, _now()),
        )


def bekleyen_sureler(avukat_id: str) -> list[dict]:
    """Son günü olan, henüz işlenmemiş tebligatlar."""
    with _con() as con:
        rows = con.execute(
            """SELECT * FROM etebligatlar
               WHERE avukat_id = ?
                 AND yon = 'gelen'
                 AND durum = 'bekliyor'
                 AND son_gün != ''
               ORDER BY son_gün ASC""",
            (avukat_id,),
        ).fetchall()
    return [dict(r) for r in rows]
