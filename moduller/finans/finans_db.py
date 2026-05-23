"""
finans_db.py — E39: Büro Finans & Ön Muhasebe (SQLite).

Tablolar:
  muvekkiller  — müvekkil kaydı
  gelirler     — vekalet ücreti / tahsilat takibi
  giderler     — dava veya büro giderleri
"""
import sqlite3
import uuid
from datetime import datetime, timezone

_DB_PATH = "finans.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS muvekkiller (
                id          TEXT PRIMARY KEY,
                kullanici   TEXT NOT NULL,
                ad_soyad    TEXT NOT NULL,
                telefon     TEXT DEFAULT '',
                email       TEXT DEFAULT '',
                notlar      TEXT DEFAULT '',
                olusturuldu TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS gelirler (
                id            TEXT PRIMARY KEY,
                kullanici     TEXT NOT NULL,
                muvekkil_id   TEXT REFERENCES muvekkiller(id) ON DELETE SET NULL,
                dava_adi      TEXT NOT NULL,
                dava_turu     TEXT DEFAULT '',
                toplam_ucret  REAL NOT NULL DEFAULT 0,
                tahsil_edilen REAL NOT NULL DEFAULT 0,
                durum         TEXT DEFAULT 'beklemede',
                notlar        TEXT DEFAULT '',
                olusturuldu   TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS giderler (
                id          TEXT PRIMARY KEY,
                kullanici   TEXT NOT NULL,
                muvekkil_id TEXT REFERENCES muvekkiller(id) ON DELETE SET NULL,
                tur         TEXT NOT NULL,
                aciklama    TEXT DEFAULT '',
                tutar       REAL NOT NULL DEFAULT 0,
                tarih       TEXT NOT NULL,
                fatura_var  INTEGER DEFAULT 0,
                olusturuldu TEXT NOT NULL
            );
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Müvekkiller ───────────────────────────────────────────────────────────────

def muvekkilleri_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT m.id, m.ad_soyad, m.telefon, m.email, m.notlar, m.olusturuldu,
                   COUNT(DISTINCT g.id) AS dava_sayisi,
                   COALESCE(SUM(g.toplam_ucret), 0) AS toplam_ucret,
                   COALESCE(SUM(g.tahsil_edilen), 0) AS tahsil_edilen
            FROM muvekkiller m
            LEFT JOIN gelirler g ON g.muvekkil_id = m.id
            WHERE m.kullanici = ?
            GROUP BY m.id
            ORDER BY m.olusturuldu DESC
            """,
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def muvekkil_olustur(kullanici: str, ad_soyad: str, telefon: str = "",
                     email: str = "", notlar: str = "") -> dict:
    rid = str(uuid.uuid4())
    simdi = _now()
    with _conn() as c:
        c.execute(
            "INSERT INTO muvekkiller (id, kullanici, ad_soyad, telefon, email, notlar, olusturuldu) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rid, kullanici, ad_soyad, telefon, email, notlar, simdi),
        )
    return {"id": rid, "ad_soyad": ad_soyad, "olusturuldu": simdi}


_MUVEKKIL_IZIN: frozenset = frozenset({"ad_soyad", "telefon", "email", "notlar"})


def muvekkil_guncelle(kullanici: str, muvekkil_id: str, **alanlar) -> bool:
    bilinmeyen = alanlar.keys() - _MUVEKKIL_IZIN
    if bilinmeyen:
        raise ValueError(f"Geçersiz muvekkil alanları: {bilinmeyen}")
    gunceller = {k: v for k, v in alanlar.items() if k in _MUVEKKIL_IZIN}
    if not gunceller:
        return False
    set_clause = ", ".join(k + " = ?" for k in _MUVEKKIL_IZIN if k in gunceller)
    vals = [gunceller[k] for k in _MUVEKKIL_IZIN if k in gunceller] + [kullanici, muvekkil_id]
    with _conn() as c:
        cur = c.execute(
            "UPDATE muvekkiller SET " + set_clause + " WHERE kullanici = ? AND id = ?", vals
        )
    return cur.rowcount > 0


def muvekkil_sil(kullanici: str, muvekkil_id: str) -> bool:
    with _conn() as c:
        cur = c.execute(
            "DELETE FROM muvekkiller WHERE kullanici = ? AND id = ?",
            (kullanici, muvekkil_id),
        )
    return cur.rowcount > 0


# ── Gelirler ──────────────────────────────────────────────────────────────────

def gelirleri_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT g.id, g.muvekkil_id, m.ad_soyad AS muvekkil_adi,
                   g.dava_adi, g.dava_turu, g.toplam_ucret, g.tahsil_edilen,
                   g.durum, g.notlar, g.olusturuldu
            FROM gelirler g
            LEFT JOIN muvekkiller m ON m.id = g.muvekkil_id
            WHERE g.kullanici = ?
            ORDER BY g.olusturuldu DESC
            """,
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def gelir_olustur(kullanici: str, dava_adi: str, toplam_ucret: float,
                  muvekkil_id: str = "", dava_turu: str = "",
                  tahsil_edilen: float = 0.0, durum: str = "beklemede",
                  notlar: str = "") -> dict:
    rid = str(uuid.uuid4())
    simdi = _now()
    with _conn() as c:
        c.execute(
            "INSERT INTO gelirler "
            "(id, kullanici, muvekkil_id, dava_adi, dava_turu, toplam_ucret, "
            " tahsil_edilen, durum, notlar, olusturuldu) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rid, kullanici, muvekkil_id or None, dava_adi, dava_turu,
             toplam_ucret, tahsil_edilen, durum, notlar, simdi),
        )
    return {"id": rid, "dava_adi": dava_adi, "olusturuldu": simdi}


_GELIR_IZIN: frozenset = frozenset({"dava_adi", "dava_turu", "toplam_ucret",
                                    "tahsil_edilen", "durum", "notlar", "muvekkil_id"})


def gelir_guncelle(kullanici: str, gelir_id: str, **alanlar) -> bool:
    bilinmeyen = alanlar.keys() - _GELIR_IZIN
    if bilinmeyen:
        raise ValueError(f"Geçersiz gelir alanları: {bilinmeyen}")
    gunceller = {k: v for k, v in alanlar.items() if k in _GELIR_IZIN}
    if not gunceller:
        return False
    set_clause = ", ".join(k + " = ?" for k in _GELIR_IZIN if k in gunceller)
    vals = [gunceller[k] for k in _GELIR_IZIN if k in gunceller] + [kullanici, gelir_id]
    with _conn() as c:
        cur = c.execute(
            "UPDATE gelirler SET " + set_clause + " WHERE kullanici = ? AND id = ?", vals
        )
    return cur.rowcount > 0


def gelir_sil(kullanici: str, gelir_id: str) -> bool:
    with _conn() as c:
        cur = c.execute(
            "DELETE FROM gelirler WHERE kullanici = ? AND id = ?",
            (kullanici, gelir_id),
        )
    return cur.rowcount > 0


# ── Giderler ──────────────────────────────────────────────────────────────────

GIDER_TURLERI = [
    "mahkeme_harci", "tebligat", "bilirkisi", "fotokopi",
    "posta", "tercume", "yol_konaklama", "diger",
]


def giderleri_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT g.id, g.muvekkil_id, m.ad_soyad AS muvekkil_adi,
                   g.tur, g.aciklama, g.tutar, g.tarih, g.fatura_var, g.olusturuldu
            FROM giderler g
            LEFT JOIN muvekkiller m ON m.id = g.muvekkil_id
            WHERE g.kullanici = ?
            ORDER BY g.tarih DESC, g.olusturuldu DESC
            """,
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def gider_olustur(kullanici: str, tur: str, tutar: float, tarih: str,
                  muvekkil_id: str = "", aciklama: str = "",
                  fatura_var: bool = False) -> dict:
    rid = str(uuid.uuid4())
    simdi = _now()
    with _conn() as c:
        c.execute(
            "INSERT INTO giderler "
            "(id, kullanici, muvekkil_id, tur, aciklama, tutar, tarih, fatura_var, olusturuldu) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rid, kullanici, muvekkil_id or None, tur, aciklama,
             tutar, tarih, int(fatura_var), simdi),
        )
    return {"id": rid, "tur": tur, "tutar": tutar, "olusturuldu": simdi}


_GIDER_IZIN: frozenset = frozenset({"tur", "aciklama", "tutar", "tarih",
                                    "fatura_var", "muvekkil_id"})


def gider_guncelle(kullanici: str, gider_id: str, **alanlar) -> bool:
    bilinmeyen = alanlar.keys() - _GIDER_IZIN
    if bilinmeyen:
        raise ValueError(f"Geçersiz gider alanları: {bilinmeyen}")
    gunceller = {k: v for k, v in alanlar.items() if k in _GIDER_IZIN}
    if not gunceller:
        return False
    set_clause = ", ".join(k + " = ?" for k in _GIDER_IZIN if k in gunceller)
    vals = [gunceller[k] for k in _GIDER_IZIN if k in gunceller] + [kullanici, gider_id]
    with _conn() as c:
        cur = c.execute(
            "UPDATE giderler SET " + set_clause + " WHERE kullanici = ? AND id = ?", vals
        )
    return cur.rowcount > 0


def gider_sil(kullanici: str, gider_id: str) -> bool:
    with _conn() as c:
        cur = c.execute(
            "DELETE FROM giderler WHERE kullanici = ? AND id = ?",
            (kullanici, gider_id),
        )
    return cur.rowcount > 0


# ── Rapor ─────────────────────────────────────────────────────────────────────

def rapor_ozet(kullanici: str) -> dict:
    with _conn() as c:
        g = c.execute(
            """
            SELECT
                COUNT(*) AS toplam_dava,
                COALESCE(SUM(toplam_ucret), 0)   AS toplam_ucret,
                COALESCE(SUM(tahsil_edilen), 0)  AS tahsil_edilen,
                COALESCE(SUM(toplam_ucret - tahsil_edilen), 0) AS bekleyen_alacak
            FROM gelirler WHERE kullanici = ?
            """,
            (kullanici,),
        ).fetchone()
        gid = c.execute(
            "SELECT COALESCE(SUM(tutar), 0) AS toplam_gider FROM giderler WHERE kullanici = ?",
            (kullanici,),
        ).fetchone()
        muv = c.execute(
            "SELECT COUNT(*) AS muvekkil_sayisi FROM muvekkiller WHERE kullanici = ?",
            (kullanici,),
        ).fetchone()
        aylik = c.execute(
            """
            SELECT
                strftime('%Y-%m', olusturuldu) AS ay,
                SUM(toplam_ucret)  AS ucret,
                SUM(tahsil_edilen) AS tahsilat
            FROM gelirler WHERE kullanici = ?
            GROUP BY ay ORDER BY ay DESC LIMIT 12
            """,
            (kullanici,),
        ).fetchall()
        aylik_gider = c.execute(
            """
            SELECT strftime('%Y-%m', tarih) AS ay, SUM(tutar) AS tutar
            FROM giderler WHERE kullanici = ?
            GROUP BY ay ORDER BY ay DESC LIMIT 12
            """,
            (kullanici,),
        ).fetchall()

    tahsilat = float(g["tahsil_edilen"])
    toplam = float(g["toplam_ucret"])
    tahsilat_orani = round(tahsilat / toplam * 100, 1) if toplam > 0 else 0.0

    return {
        "muvekkil_sayisi":  int(muv["muvekkil_sayisi"]),
        "toplam_dava":      int(g["toplam_dava"]),
        "toplam_ucret":     round(toplam, 2),
        "tahsil_edilen":    round(tahsilat, 2),
        "bekleyen_alacak":  round(float(g["bekleyen_alacak"]), 2),
        "tahsilat_orani":   tahsilat_orani,
        "toplam_gider":     round(float(gid["toplam_gider"]), 2),
        "net_kar":          round(tahsilat - float(gid["toplam_gider"]), 2),
        "aylik_gelir":      [dict(r) for r in aylik],
        "aylik_gider":      [dict(r) for r in aylik_gider],
    }
