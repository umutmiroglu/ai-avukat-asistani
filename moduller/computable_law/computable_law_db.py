"""
computable_law_db.py — B1: Computable Law Stüdyosu için SQLite kalıcı depolama.

Tablo: computable_law_agaclar
  id              TEXT PRIMARY KEY  (UUID)
  kullanici       TEXT
  ad              TEXT              (avukat tarafından verilen isim)
  kanun           TEXT              (TBK, HMK, TTK, vb.)
  madde           TEXT              (27, 347/1, vb.)
  madde_metni     TEXT              (orijinal kanun maddesi)
  dugumler        TEXT              (JSON — karar ağacı düğümleri)
  sonuclar        TEXT              (JSON — yaprak sonuç düğümleri)
  tarih           TEXT              (ISO-8601 UTC)
"""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

_DB_PATH = "computable_law.db"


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
        con.execute("""
            CREATE TABLE IF NOT EXISTS computable_law_agaclar (
                id          TEXT PRIMARY KEY,
                kullanici   TEXT NOT NULL,
                ad          TEXT NOT NULL,
                kanun       TEXT NOT NULL DEFAULT '',
                madde       TEXT NOT NULL DEFAULT '',
                madde_metni TEXT NOT NULL DEFAULT '',
                dugumler    TEXT NOT NULL DEFAULT '[]',
                sonuclar    TEXT NOT NULL DEFAULT '[]',
                tarih       TEXT NOT NULL
            )
        """)


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def agac_kaydet(
    kullanici: str,
    ad: str,
    kanun: str,
    madde: str,
    madde_metni: str,
    dugumler: list,
    sonuclar: list,
) -> dict:
    """Yeni karar ağacı kaydeder, kaydedilen satırı döner."""
    row_id = str(uuid.uuid4())
    tarih  = datetime.now(timezone.utc).isoformat()
    with _con() as con:
        con.execute(
            """INSERT INTO computable_law_agaclar
               (id, kullanici, ad, kanun, madde, madde_metni, dugumler, sonuclar, tarih)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row_id, kullanici, ad, kanun, madde, madde_metni,
                json.dumps(dugumler, ensure_ascii=False),
                json.dumps(sonuclar, ensure_ascii=False),
                tarih,
            ),
        )
    return agac_getir(row_id)  # type: ignore[return-value]


def agac_getir(agac_id: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM computable_law_agaclar WHERE id=?", (agac_id,)
        ).fetchone()
    return _row_to_dict(row) if row else None


def agac_listele(kullanici: str) -> list[dict]:
    """Kullanıcının ağaçlarını listeler (dugumler/sonuclar JSON'siz özet)."""
    with _con() as con:
        rows = con.execute(
            """SELECT id, kullanici, ad, kanun, madde, tarih
               FROM computable_law_agaclar
               WHERE kullanici=?
               ORDER BY id DESC""",
            (kullanici,),
        ).fetchall()
    return [dict(r) for r in rows]


def agac_sil(agac_id: str, kullanici: str) -> bool:
    with _con() as con:
        cur = con.execute(
            "DELETE FROM computable_law_agaclar WHERE id=? AND kullanici=?",
            (agac_id, kullanici),
        )
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Yardımcı
# ---------------------------------------------------------------------------

def _row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    for alan in ("dugumler", "sonuclar"):
        try:
            d[alan] = json.loads(d[alan])
        except Exception:
            d[alan] = []
    return d


init_db()
