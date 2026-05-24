"""
toplanti_db.py — Video toplantı kayıtları (SQLite).

Tablo: toplanti
    id          TEXT PK  (UUID)
    avukat_id   TEXT
    muvekkil    TEXT
    baslik      TEXT
    link        TEXT
    oda_adi     TEXT
    tarih       TEXT  (ISO-8601 UTC)
    sure_dk     INTEGER  (toplantı süresi — sonradan güncellenir)
    aktif       INTEGER  (1=aktif, 0=sona erdi)
"""

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

_DB_DOSYA = Path(__file__).parent / "toplanti.db"
_lock = threading.Lock()


def _baglanti() -> sqlite3.Connection:
    con = sqlite3.connect(_DB_DOSYA, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    with _lock:
        con = _baglanti()
        con.execute("""
            CREATE TABLE IF NOT EXISTS toplanti (
                id          TEXT PRIMARY KEY,
                avukat_id   TEXT NOT NULL DEFAULT '',
                muvekkil    TEXT NOT NULL DEFAULT '',
                baslik      TEXT NOT NULL DEFAULT '',
                link        TEXT NOT NULL,
                oda_adi     TEXT NOT NULL,
                tarih       TEXT NOT NULL,
                sure_dk     INTEGER NOT NULL DEFAULT 0,
                aktif       INTEGER NOT NULL DEFAULT 1
            )
        """)
        con.commit()
        con.close()


@contextmanager
def _db():
    with _lock:
        con = _baglanti()
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()


def toplanti_kaydet(
    toplanti_id: str,
    avukat_id: str,
    muvekkil: str,
    baslik: str,
    link: str,
    oda_adi: str,
    tarih: str,
) -> None:
    with _db() as con:
        con.execute(
            """INSERT INTO toplanti (id, avukat_id, muvekkil, baslik, link, oda_adi, tarih)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (toplanti_id, avukat_id, muvekkil, baslik, link, oda_adi, tarih),
        )


def toplanti_sonlandir(toplanti_id: str, sure_dk: int) -> None:
    with _db() as con:
        con.execute(
            "UPDATE toplanti SET aktif=0, sure_dk=? WHERE id=?",
            (sure_dk, toplanti_id),
        )


def gecmis_listele(avukat_id: str, limit: int = 20) -> list[dict]:
    with _db() as con:
        rows = con.execute(
            "SELECT * FROM toplanti WHERE avukat_id=? ORDER BY tarih DESC LIMIT ?",
            (avukat_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def toplanti_bul(toplanti_id: str) -> dict | None:
    with _db() as con:
        row = con.execute(
            "SELECT * FROM toplanti WHERE id=?", (toplanti_id,)
        ).fetchone()
    return dict(row) if row else None
