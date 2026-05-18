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
