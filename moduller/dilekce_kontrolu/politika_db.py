"""
politika_db.py — C25: Büro Politikası & Kırmızı Çizgi Yönetimi (SQLite)

Politikalar büro çapında globaldir — kullanıcıya bağlı değil.
"""
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

_DB_PATH = "politika.db"


@contextmanager
def _conn():
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def init_db() -> None:
    with _conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS politikalar (
                id      TEXT PRIMARY KEY,
                baslik  TEXT NOT NULL,
                kural   TEXT NOT NULL,
                tur     TEXT NOT NULL DEFAULT 'yasak',
                onem    TEXT NOT NULL DEFAULT 'uyari',
                eklenme TEXT NOT NULL
            )
        """)


def politika_listele() -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM politikalar ORDER BY eklenme DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def politika_ekle(baslik: str, kural: str, tur: str = "yasak", onem: str = "uyari") -> dict:
    pid   = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            "INSERT INTO politikalar (id, baslik, kural, tur, onem, eklenme) VALUES (?,?,?,?,?,?)",
            (pid, baslik.strip(), kural.strip(), tur, onem, simdi),
        )
    return {"id": pid, "baslik": baslik, "kural": kural, "tur": tur, "onem": onem, "eklenme": simdi}


def politika_sil(politika_id: str) -> bool:
    with _conn() as c:
        n = c.execute("DELETE FROM politikalar WHERE id = ?", (politika_id,)).rowcount
    return n > 0
