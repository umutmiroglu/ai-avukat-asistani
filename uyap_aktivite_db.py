"""
uyap_aktivite_db.py — B3: UYAP Zeka Katmanı aktivite kaydı.

Tablolar:
    uyap_aktiviteler — Chrome extension'dan gelen UYAP olayları
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone

_DB_PATH = "uyap_aktivite.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS uyap_aktiviteler (
                id            TEXT PRIMARY KEY,
                kullanici     TEXT NOT NULL,
                olay_tipi     TEXT NOT NULL,
                dava_no       TEXT DEFAULT '',
                mahkeme       TEXT DEFAULT '',
                aciklama      TEXT DEFAULT '',
                ham_veri      TEXT DEFAULT '{}',
                pipeline_job  TEXT DEFAULT '',
                durum         TEXT DEFAULT 'beklemede',
                olusturuldu   TEXT NOT NULL
            );
        """)


def aktivite_kaydet(
    kullanici: str,
    olay_tipi: str,
    dava_no: str = "",
    mahkeme: str = "",
    aciklama: str = "",
    ham_veri: dict | None = None,
) -> str:
    aid = str(uuid.uuid4())
    with _conn() as c:
        c.execute(
            """INSERT INTO uyap_aktiviteler
               (id, kullanici, olay_tipi, dava_no, mahkeme, aciklama, ham_veri, olusturuldu)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                aid, kullanici, olay_tipi, dava_no, mahkeme, aciklama,
                json.dumps(ham_veri or {}, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return aid


def pipeline_job_guncelle(aktivite_id: str, job_id: str, durum: str = "isleniyor") -> None:
    with _conn() as c:
        c.execute(
            "UPDATE uyap_aktiviteler SET pipeline_job=?, durum=? WHERE id=?",
            (job_id, durum, aktivite_id),
        )


def durum_guncelle(aktivite_id: str, durum: str) -> None:
    with _conn() as c:
        c.execute(
            "UPDATE uyap_aktiviteler SET durum=? WHERE id=?",
            (durum, aktivite_id),
        )


def aktiviteleri_listele(kullanici: str, limit: int = 50) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """SELECT * FROM uyap_aktiviteler
               WHERE kullanici=? ORDER BY olusturuldu DESC LIMIT ?""",
            (kullanici, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def aktivite_getir(aktivite_id: str, kullanici: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM uyap_aktiviteler WHERE id=? AND kullanici=?",
            (aktivite_id, kullanici),
        ).fetchone()
    return dict(row) if row else None


init_db()
