"""
muvekkil_db.py — A4: Müvekkil Portal SQLite yöneticisi.

Tablolar:
    muvekkillerr      — müvekkil hesapları (avukat tarafından oluşturulur)
    muvekkil_davalar  — müvekkile atanmış dava kayıtları
    muvekkil_belgeler — avukattan müvekkile paylaşılan belgeler
"""

import contextlib
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

_DB_PATH = "muvekkil.db"


@contextlib.contextmanager
def _con():
    con = sqlite3.connect(_DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    with _con() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS muvekkillerr (
                id               TEXT PRIMARY KEY,
                avukat_id        TEXT NOT NULL,
                isim             TEXT NOT NULL,
                email            TEXT NOT NULL,
                davet_token      TEXT UNIQUE,
                davet_gonderildi TEXT,
                davet_kullanildi INTEGER DEFAULT 0,
                olusturuldu      TEXT NOT NULL,
                son_giris        TEXT,
                aktif            INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS muvekkil_davalar (
                id              TEXT PRIMARY KEY,
                muvekkil_id     TEXT NOT NULL REFERENCES muvekkillerr(id),
                avukat_id       TEXT NOT NULL,
                dava_adi        TEXT NOT NULL,
                dava_no         TEXT DEFAULT '',
                mahkeme         TEXT DEFAULT '',
                durum           TEXT DEFAULT 'devam',
                durum_notu      TEXT DEFAULT '',
                ai_aciklama     TEXT DEFAULT '',
                ai_aciklama_tar TEXT,
                olusturuldu     TEXT NOT NULL,
                guncellendi     TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS muvekkil_belgeler (
                id              TEXT PRIMARY KEY,
                muvekkil_id     TEXT NOT NULL REFERENCES muvekkillerr(id),
                dava_id         TEXT REFERENCES muvekkil_davalar(id),
                avukat_id       TEXT NOT NULL,
                dosya_adi       TEXT NOT NULL,
                dosya_yolu      TEXT NOT NULL,
                dosya_boyutu    INTEGER DEFAULT 0,
                aciklama        TEXT DEFAULT '',
                goruntulenme    INTEGER DEFAULT 0,
                yuklenme_tarihi TEXT NOT NULL,
                indirildi       INTEGER DEFAULT 0
            );
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Müvekkil CRUD
# ---------------------------------------------------------------------------

def muvekkil_olustur(avukat_id: str, isim: str, email: str) -> dict:
    """Yeni müvekkil kaydı açar ve tek kullanımlık davet token'ı oluşturur."""
    mid = str(uuid.uuid4())
    token = str(uuid.uuid4())
    now = _now()
    with _con() as con:
        con.execute(
            """INSERT INTO muvekkillerr
               (id, avukat_id, isim, email, davet_token, davet_gonderildi,
                olusturuldu, aktif)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
            (mid, avukat_id, isim, email, token, now, now),
        )
    return {"id": mid, "davet_token": token, "isim": isim, "email": email}


def muvekkil_token_dogrula(token: str) -> Optional[dict]:
    """Davet token'ını doğrular; geçerliyse müvekkil kaydını döner, kullanılmış işaretler."""
    with _con() as con:
        row = con.execute(
            "SELECT * FROM muvekkillerr WHERE davet_token = ? AND davet_kullanildi = 0 AND aktif = 1",
            (token,),
        ).fetchone()
        if not row:
            return None
        con.execute(
            "UPDATE muvekkillerr SET davet_kullanildi = 1, son_giris = ? WHERE id = ?",
            (_now(), row["id"]),
        )
    return dict(row)


def muvekkil_getir(muvekkil_id: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM muvekkillerr WHERE id = ? AND aktif = 1",
            (muvekkil_id,),
        ).fetchone()
    return dict(row) if row else None


def muvekkil_listele(avukat_id: str) -> list[dict]:
    """Avukatın tüm müvekkilleri + dava sayısı."""
    with _con() as con:
        rows = con.execute(
            """SELECT m.*,
                      (SELECT COUNT(*) FROM muvekkil_davalar d WHERE d.muvekkil_id = m.id) AS dava_sayisi
               FROM muvekkillerr m
               WHERE m.avukat_id = ? AND m.aktif = 1
               ORDER BY m.olusturuldu DESC""",
            (avukat_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def son_giris_guncelle(muvekkil_id: str) -> None:
    with _con() as con:
        con.execute(
            "UPDATE muvekkillerr SET son_giris = ? WHERE id = ?",
            (_now(), muvekkil_id),
        )


# ---------------------------------------------------------------------------
# Dava CRUD
# ---------------------------------------------------------------------------

def dava_ata(
    muvekkil_id: str,
    avukat_id: str,
    dava_adi: str,
    dava_no: str = "",
    mahkeme: str = "",
    durum: str = "devam",
    durum_notu: str = "",
) -> dict:
    did = str(uuid.uuid4())
    now = _now()
    with _con() as con:
        con.execute(
            """INSERT INTO muvekkil_davalar
               (id, muvekkil_id, avukat_id, dava_adi, dava_no, mahkeme,
                durum, durum_notu, olusturuldu, guncellendi)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (did, muvekkil_id, avukat_id, dava_adi, dava_no, mahkeme,
             durum, durum_notu, now, now),
        )
    return {"id": did, "dava_adi": dava_adi, "durum": durum}


def dava_listele(muvekkil_id: str) -> list[dict]:
    with _con() as con:
        rows = con.execute(
            "SELECT * FROM muvekkil_davalar WHERE muvekkil_id = ? ORDER BY guncellendi DESC",
            (muvekkil_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def dava_getir(dava_id: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM muvekkil_davalar WHERE id = ?",
            (dava_id,),
        ).fetchone()
    return dict(row) if row else None


_DAVA_IZINLI_SUTUNLAR: dict[str, str] = {
    "dava_adi": "dava_adi",
    "dava_no": "dava_no",
    "mahkeme": "mahkeme",
    "durum": "durum",
    "durum_notu": "durum_notu",
    "ai_aciklama": "ai_aciklama",
    "ai_aciklama_tar": "ai_aciklama_tar",
}


def dava_guncelle(dava_id: str, avukat_id: str, **kwargs) -> bool:
    """Avukat dava bilgilerini günceller."""
    gunceller = {_DAVA_IZINLI_SUTUNLAR[k]: v for k, v in kwargs.items() if k in _DAVA_IZINLI_SUTUNLAR}
    if not gunceller:
        return False
    gunceller["guncellendi"] = _now()
    set_clause = ", ".join(f"{col} = ?" for col in gunceller)
    values = list(gunceller.values()) + [dava_id, avukat_id]
    with _con() as con:
        cur = con.execute(
            f"UPDATE muvekkil_davalar SET {set_clause} WHERE id = ? AND avukat_id = ?",
            values,
        )
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Belge CRUD
# ---------------------------------------------------------------------------

def belge_ekle(
    muvekkil_id: str,
    avukat_id: str,
    dava_id: Optional[str],
    dosya_adi: str,
    dosya_yolu: str,
    dosya_boyutu: int = 0,
    aciklama: str = "",
) -> dict:
    bid = str(uuid.uuid4())
    with _con() as con:
        con.execute(
            """INSERT INTO muvekkil_belgeler
               (id, muvekkil_id, dava_id, avukat_id, dosya_adi, dosya_yolu,
                dosya_boyutu, aciklama, yuklenme_tarihi)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (bid, muvekkil_id, dava_id, avukat_id, dosya_adi, dosya_yolu,
             dosya_boyutu, aciklama, _now()),
        )
    return {"id": bid, "dosya_adi": dosya_adi}


def belge_listele(muvekkil_id: str) -> list[dict]:
    with _con() as con:
        rows = con.execute(
            "SELECT * FROM muvekkil_belgeler WHERE muvekkil_id = ? ORDER BY yuklenme_tarihi DESC",
            (muvekkil_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def belge_getir(belge_id: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM muvekkil_belgeler WHERE id = ?",
            (belge_id,),
        ).fetchone()
    return dict(row) if row else None


def belge_indirildi_isaretele(belge_id: str) -> None:
    with _con() as con:
        con.execute(
            "UPDATE muvekkil_belgeler SET indirildi = 1, goruntulenme = goruntulenme + 1 WHERE id = ?",
            (belge_id,),
        )
