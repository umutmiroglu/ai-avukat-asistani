"""
muvekkil_rapor_db.py — Müvekkile paylaşılan ekonomi raporları (SQLite).

Tablo: muvekkil_rapor
    link_id         TEXT PK  (UUID — public URL'deki token)
    avukat_id       TEXT
    muvekkil        TEXT
    rapor_metni     TEXT
    hesaplamalar    TEXT  (JSON)
    olusturma       TEXT  (ISO-8601 UTC)
    gecerlilik_gun  INTEGER  (varsayılan 30)
    goruntulenme    INTEGER  (DEFAULT 0)
    aktif           INTEGER  (1=aktif, 0=devre dışı)
"""

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

_DB_DOSYA = Path(__file__).parent / "muvekkil_rapor.db"
_lock = threading.Lock()


def _baglanti() -> sqlite3.Connection:
    con = sqlite3.connect(_DB_DOSYA, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    with _lock:
        con = _baglanti()
        con.execute("""
            CREATE TABLE IF NOT EXISTS muvekkil_rapor (
                link_id         TEXT PRIMARY KEY,
                avukat_id       TEXT NOT NULL DEFAULT '',
                muvekkil        TEXT NOT NULL DEFAULT '',
                rapor_metni     TEXT NOT NULL,
                hesaplamalar    TEXT NOT NULL DEFAULT '{}',
                olusturma       TEXT NOT NULL,
                gecerlilik_gun  INTEGER NOT NULL DEFAULT 30,
                goruntulenme    INTEGER NOT NULL DEFAULT 0,
                aktif           INTEGER NOT NULL DEFAULT 1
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


def rapor_kaydet(
    link_id: str,
    avukat_id: str,
    muvekkil: str,
    rapor_metni: str,
    hesaplamalar: dict,
    olusturma: str,
    gecerlilik_gun: int = 30,
) -> None:
    with _db() as con:
        con.execute(
            """INSERT INTO muvekkil_rapor
               (link_id, avukat_id, muvekkil, rapor_metni, hesaplamalar, olusturma, gecerlilik_gun)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (link_id, avukat_id, muvekkil, rapor_metni, json.dumps(hesaplamalar, ensure_ascii=False), olusturma, gecerlilik_gun),
        )


def rapor_goruntulenme_artir(link_id: str) -> int:
    """Görüntülenme sayısını artırır, yeni değeri döner."""
    with _db() as con:
        con.execute(
            "UPDATE muvekkil_rapor SET goruntulenme = goruntulenme + 1 WHERE link_id=?",
            (link_id,),
        )
        row = con.execute("SELECT goruntulenme FROM muvekkil_rapor WHERE link_id=?", (link_id,)).fetchone()
    return row["goruntulenme"] if row else 0


def rapor_bul(link_id: str) -> dict | None:
    with _db() as con:
        row = con.execute("SELECT * FROM muvekkil_rapor WHERE link_id=?", (link_id,)).fetchone()
    if not row:
        return None
    r = dict(row)
    try:
        r["hesaplamalar"] = json.loads(r["hesaplamalar"])
    except Exception:
        r["hesaplamalar"] = {}
    return r


def avukat_raporlari(avukat_id: str, limit: int = 20) -> list[dict]:
    with _db() as con:
        rows = con.execute(
            "SELECT link_id, muvekkil, olusturma, gecerlilik_gun, goruntulenme, aktif "
            "FROM muvekkil_rapor WHERE avukat_id=? ORDER BY olusturma DESC LIMIT ?",
            (avukat_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def rapor_devre_disi(link_id: str, avukat_id: str) -> bool:
    with _db() as con:
        cur = con.execute(
            "UPDATE muvekkil_rapor SET aktif=0 WHERE link_id=? AND avukat_id=?",
            (link_id, avukat_id),
        )
    return cur.rowcount > 0
