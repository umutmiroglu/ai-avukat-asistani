"""
dava_dna_db.py — B4: Dava DNA Haritası SQLite yöneticisi.

Tablolar:
    dava_dna — timeline/taraf ağı/delil haritası JSON verileri
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone

_DB_PATH = "dava_dna.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS dava_dna (
                id             TEXT PRIMARY KEY,
                dava_id        TEXT NOT NULL,
                kullanici      TEXT NOT NULL,
                dava_adi       TEXT DEFAULT '',
                timeline       TEXT DEFAULT '[]',
                parties        TEXT DEFAULT '[]',
                evidence_map   TEXT DEFAULT '[]',
                kaynak_belgeler TEXT DEFAULT '[]',
                olusturuldu    TEXT NOT NULL,
                guncellendi    TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_dna_dava ON dava_dna(dava_id, kullanici);
        """)


def dna_kaydet(
    kullanici: str,
    dava_id: str,
    dava_adi: str,
    timeline: list,
    parties: list,
    evidence_map: list,
    kaynak_belgeler: list,
) -> str:
    aid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        # Varsa güncelle, yoksa ekle
        mevcut = c.execute(
            "SELECT id FROM dava_dna WHERE dava_id=? AND kullanici=?",
            (dava_id, kullanici),
        ).fetchone()
        if mevcut:
            c.execute(
                """UPDATE dava_dna SET dava_adi=?, timeline=?, parties=?,
                   evidence_map=?, kaynak_belgeler=?, guncellendi=? WHERE id=?""",
                (
                    dava_adi,
                    json.dumps(timeline, ensure_ascii=False),
                    json.dumps(parties, ensure_ascii=False),
                    json.dumps(evidence_map, ensure_ascii=False),
                    json.dumps(kaynak_belgeler, ensure_ascii=False),
                    now,
                    mevcut["id"],
                ),
            )
            return mevcut["id"]
        c.execute(
            """INSERT INTO dava_dna
               (id, dava_id, kullanici, dava_adi, timeline, parties, evidence_map,
                kaynak_belgeler, olusturuldu, guncellendi)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                aid, dava_id, kullanici, dava_adi,
                json.dumps(timeline, ensure_ascii=False),
                json.dumps(parties, ensure_ascii=False),
                json.dumps(evidence_map, ensure_ascii=False),
                json.dumps(kaynak_belgeler, ensure_ascii=False),
                now, now,
            ),
        )
    return aid


def dna_getir(dava_id: str, kullanici: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM dava_dna WHERE dava_id=? AND kullanici=?",
            (dava_id, kullanici),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    for alan in ("timeline", "parties", "evidence_map", "kaynak_belgeler"):
        try:
            d[alan] = json.loads(d[alan])
        except Exception:
            d[alan] = []
    return d


def dna_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """SELECT id, dava_id, dava_adi, olusturuldu, guncellendi
               FROM dava_dna WHERE kullanici=? ORDER BY guncellendi DESC""",
            (kullanici,),
        ).fetchall()
    return [dict(r) for r in rows]


def dna_sil(dava_id: str, kullanici: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "DELETE FROM dava_dna WHERE dava_id=? AND kullanici=?",
            (dava_id, kullanici),
        )
    return r.rowcount > 0


init_db()
