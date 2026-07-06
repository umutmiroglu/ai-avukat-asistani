"""
kazanma_db.py — A1: Kazanma Olasılığı Analizi SQLite yöneticisi.

Tablo: kazanma_tahminler
  - id (UUID), kullanici, dava_ozeti, dava_turu
  - kazanma_olasiligi, guven_araligi_alt, guven_araligi_ust
  - kritik_faktorler (JSON), risk_faktorleri (JSON)
  - ictihat_referanslari (JSON), strateji_onerisi
  - gercek_sonuc: "kazandi" | "kaybetti" | "uzlasma" | "bekliyor"
  - tahmin_dogru: 1/0/NULL (gerçek sonuç girilince hesaplanır)
  - tarih
"""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

_DB_PATH = os.getenv("KAZANMA_DB_PATH", "kazanma.db")


@contextmanager
def _con():
    con = sqlite3.connect(_DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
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
            CREATE TABLE IF NOT EXISTS kazanma_tahminler (
                id                   TEXT PRIMARY KEY,
                kullanici            TEXT NOT NULL,
                dava_ozeti           TEXT NOT NULL,
                dava_turu            TEXT DEFAULT '',
                kazanma_olasiligi    INTEGER NOT NULL,
                guven_araligi_alt    INTEGER NOT NULL,
                guven_araligi_ust    INTEGER NOT NULL,
                kritik_faktorler     TEXT DEFAULT '[]',
                risk_faktorleri      TEXT DEFAULT '[]',
                ictihat_referanslari TEXT DEFAULT '[]',
                strateji_onerisi     TEXT DEFAULT '',
                genel_degerlendirme  TEXT DEFAULT '',
                gercek_sonuc         TEXT DEFAULT 'bekliyor',
                tahmin_dogru         INTEGER,
                tarih                TEXT NOT NULL
            );
        """)
        # Migration: eski tablolara kaynak/tier sütunları ekle (idempotent).
        # kaynak: "manuel" (A1 formu) | "konsey" (dossier RİSK TİERİ kalibrasyonu)
        # tier: konsey kaynaklıysa GREEN/YELLOW/RED, manuel kayıtlarda NULL
        try:
            con.execute("ALTER TABLE kazanma_tahminler ADD COLUMN kaynak TEXT DEFAULT 'manuel'")
        except Exception:
            pass  # Sütun zaten varsa hata — görmezden gel
        try:
            con.execute("ALTER TABLE kazanma_tahminler ADD COLUMN tier TEXT")
        except Exception:
            pass  # Sütun zaten varsa hata — görmezden gel


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def tahmin_kaydet(
    kullanici: str,
    dava_ozeti: str,
    dava_turu: str,
    kazanma_olasiligi: int,
    guven_araligi_alt: int,
    guven_araligi_ust: int,
    kritik_faktorler: list,
    risk_faktorleri: list,
    ictihat_referanslari: list,
    strateji_onerisi: str,
    genel_degerlendirme: str,
    kaynak: str = "manuel",
    tier: Optional[str] = None,
) -> dict:
    """
    kaynak: "manuel" (A1 formu, varsayılan — geriye dönük uyumlu) |
            "konsey" (dossier pipeline'ı, RİSK TİERİ kalibrasyonu — jobs.py)
    tier:   konsey kaynaklıysa GREEN/YELLOW/RED; manuel kayıtlarda genelde None.
    """
    tid = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _con() as con:
        con.execute(
            """INSERT INTO kazanma_tahminler
               (id, kullanici, dava_ozeti, dava_turu,
                kazanma_olasiligi, guven_araligi_alt, guven_araligi_ust,
                kritik_faktorler, risk_faktorleri, ictihat_referanslari,
                strateji_onerisi, genel_degerlendirme, kaynak, tier, tarih)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                tid, kullanici,
                dava_ozeti[:500],  # özet kırp
                dava_turu,
                kazanma_olasiligi, guven_araligi_alt, guven_araligi_ust,
                json.dumps(kritik_faktorler, ensure_ascii=False),
                json.dumps(risk_faktorleri,  ensure_ascii=False),
                json.dumps(ictihat_referanslari, ensure_ascii=False),
                strateji_onerisi,
                genel_degerlendirme,
                kaynak,
                tier,
                simdi,
            ),
        )
    return tahmin_getir(tid)


def tahmin_getir(tahmin_id: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM kazanma_tahminler WHERE id=?", (tahmin_id,)
        ).fetchone()
    if not row:
        return None
    return _row_to_dict(row)


def tahmin_listele(kullanici: str, limit: int = 20) -> list[dict]:
    with _con() as con:
        rows = con.execute(
            "SELECT * FROM kazanma_tahminler WHERE kullanici=? ORDER BY tarih DESC LIMIT ?",
            (kullanici, limit),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def gercek_sonuc_kaydet(tahmin_id: str, kullanici: str, gercek_sonuc: str) -> Optional[dict]:
    """
    Dava sonuçlandığında gerçek sonucu kaydeder.
    tahmin_dogru: 1 (doğru) | 0 (yanlış) — tahmin ≥50 → "kazandi" doğru, <50 → "kaybetti" doğru
    """
    tahmin = tahmin_getir(tahmin_id)
    if not tahmin or tahmin["kullanici"] != kullanici:
        return None

    olasilik = tahmin["kazanma_olasiligi"]
    if gercek_sonuc in ("kazandi", "uzlasma"):
        dogru = 1 if olasilik >= 50 else 0
    elif gercek_sonuc == "kaybetti":
        dogru = 1 if olasilik < 50 else 0
    else:
        dogru = None  # bekliyor

    with _con() as con:
        con.execute(
            "UPDATE kazanma_tahminler SET gercek_sonuc=?, tahmin_dogru=? WHERE id=? AND kullanici=?",
            (gercek_sonuc, dogru, tahmin_id, kullanici),
        )
    return tahmin_getir(tahmin_id)


def dogruluk_istatistigi(kullanici: str) -> dict:
    """Son 20 tahmin için model doğruluk istatistiği."""
    with _con() as con:
        rows = con.execute(
            """SELECT tahmin_dogru FROM kazanma_tahminler
               WHERE kullanici=? AND tahmin_dogru IS NOT NULL
               ORDER BY tarih DESC LIMIT 20""",
            (kullanici,),
        ).fetchall()
    if not rows:
        return {"toplam": 0, "dogru": 0, "oran": 0.0}
    toplam = len(rows)
    dogru  = sum(1 for r in rows if r["tahmin_dogru"] == 1)
    return {
        "toplam": toplam,
        "dogru":  dogru,
        "oran":   round(dogru / toplam * 100, 1),
    }


# ---------------------------------------------------------------------------
# Yardımcı
# ---------------------------------------------------------------------------

def _row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["kritik_faktorler"]     = json.loads(d["kritik_faktorler"] or "[]")
    d["risk_faktorleri"]      = json.loads(d["risk_faktorleri"]  or "[]")
    d["ictihat_referanslari"] = json.loads(d["ictihat_referanslari"] or "[]")
    return d


init_db()
