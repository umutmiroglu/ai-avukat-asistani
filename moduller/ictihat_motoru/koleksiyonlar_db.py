"""
koleksiyonlar_db.py — B9: İçtihat koleksiyonları + not sistemi (SQLite).
"""
import sqlite3
import uuid
from datetime import datetime, timezone

_DB_PATH = "koleksiyonlar.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS koleksiyonlar (
                id          TEXT PRIMARY KEY,
                kullanici   TEXT NOT NULL,
                ad          TEXT NOT NULL,
                olusturuldu TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS koleksiyon_kararlar (
                id            TEXT PRIMARY KEY,
                koleksiyon_id TEXT NOT NULL REFERENCES koleksiyonlar(id) ON DELETE CASCADE,
                kullanici     TEXT NOT NULL,
                esas_no       TEXT DEFAULT '',
                karar_no      TEXT DEFAULT '',
                daire         TEXT DEFAULT '',
                tarih         TEXT DEFAULT '',
                ozet          TEXT DEFAULT '',
                link          TEXT DEFAULT '',
                not_metni     TEXT DEFAULT '',
                eklendi       TEXT NOT NULL
            );
        """)


def koleksiyonlari_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT k.id, k.ad, k.olusturuldu,
                   COUNT(kk.id) AS karar_sayisi
            FROM koleksiyonlar k
            LEFT JOIN koleksiyon_kararlar kk ON kk.koleksiyon_id = k.id
            WHERE k.kullanici = ?
            GROUP BY k.id
            ORDER BY k.olusturuldu DESC
            """,
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def koleksiyon_olustur(kullanici: str, ad: str) -> dict:
    kid = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            "INSERT INTO koleksiyonlar (id, kullanici, ad, olusturuldu) VALUES (?,?,?,?)",
            (kid, kullanici, ad, simdi),
        )
    return {"id": kid, "ad": ad, "olusturuldu": simdi, "karar_sayisi": 0}


def koleksiyon_sil(koleksiyon_id: str, kullanici: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "DELETE FROM koleksiyonlar WHERE id = ? AND kullanici = ?",
            (koleksiyon_id, kullanici),
        )
        return r.rowcount > 0


def koleksiyon_getir(koleksiyon_id: str, kullanici: str) -> dict | None:
    with _conn() as c:
        k = c.execute(
            "SELECT * FROM koleksiyonlar WHERE id = ? AND kullanici = ?",
            (koleksiyon_id, kullanici),
        ).fetchone()
        if not k:
            return None
        kararlar = c.execute(
            "SELECT * FROM koleksiyon_kararlar WHERE koleksiyon_id = ? ORDER BY eklendi DESC",
            (koleksiyon_id,),
        ).fetchall()
        return {**dict(k), "kararlar": [dict(r) for r in kararlar]}


def karar_ekle(koleksiyon_id: str, kullanici: str,
               esas_no: str, karar_no: str, daire: str,
               tarih: str, ozet: str, link: str) -> dict:
    kid = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO koleksiyon_kararlar
               (id, koleksiyon_id, kullanici, esas_no, karar_no,
                daire, tarih, ozet, link, not_metni, eklendi)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (kid, koleksiyon_id, kullanici,
             esas_no, karar_no, daire, tarih, ozet, link, "", simdi),
        )
    return {
        "id": kid, "esas_no": esas_no, "karar_no": karar_no,
        "daire": daire, "tarih": tarih, "ozet": ozet,
        "link": link, "not_metni": "", "eklendi": simdi,
    }


def karar_sil(karar_id: str, kullanici: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "DELETE FROM koleksiyon_kararlar WHERE id = ? AND kullanici = ?",
            (karar_id, kullanici),
        )
        return r.rowcount > 0


def not_guncelle(karar_id: str, kullanici: str, not_metni: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "UPDATE koleksiyon_kararlar SET not_metni = ? WHERE id = ? AND kullanici = ?",
            (not_metni, karar_id, kullanici),
        )
        return r.rowcount > 0
