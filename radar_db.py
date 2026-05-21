"""
radar_db.py — Mevzuat Değişiklik Radar SQLite veritabanı.
"""
import os
import sqlite3
from contextlib import contextmanager
from typing import Optional

_DB_PATH = os.getenv("RADAR_DB_PATH", "radar.db")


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
        con.executescript("""
            CREATE TABLE IF NOT EXISTS takip_listesi (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici  TEXT NOT NULL,
                madde      TEXT NOT NULL,
                url        TEXT,
                eklenme    TEXT DEFAULT (datetime('now')),
                UNIQUE(kullanici, madde)
            );

            CREATE TABLE IF NOT EXISTS degisiklik_gecmisi (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                madde        TEXT NOT NULL,
                baslik       TEXT,
                ozet         TEXT,
                resmi_gazete TEXT,
                tarih        TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS etki_analizi (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                degisiklik_id    INTEGER NOT NULL REFERENCES degisiklik_gecmisi(id),
                kullanici        TEXT NOT NULL,
                dava_id          TEXT DEFAULT '',
                dava_adi         TEXT DEFAULT '',
                etki_seviyesi    TEXT NOT NULL,
                etki_aciklama    TEXT DEFAULT '',
                onerilen_aksiyon TEXT DEFAULT '',
                tarih            TEXT DEFAULT (datetime('now'))
            );
        """)


def takip_ekle(kullanici: str, madde: str, url: str = "") -> None:
    with _con() as con:
        con.execute(
            "INSERT OR IGNORE INTO takip_listesi (kullanici, madde, url) VALUES (?,?,?)",
            (kullanici, madde, url),
        )


def takip_sil(kullanici: str, madde: str) -> None:
    with _con() as con:
        con.execute(
            "DELETE FROM takip_listesi WHERE kullanici=? AND madde=?",
            (kullanici, madde),
        )


def takip_listele(kullanici: str) -> list[dict]:
    with _con() as con:
        rows = con.execute(
            "SELECT * FROM takip_listesi WHERE kullanici=? ORDER BY eklenme DESC",
            (kullanici,),
        ).fetchall()
    return [dict(r) for r in rows]


def degisiklik_kaydet(madde: str, baslik: str, ozet: str, resmi_gazete: str) -> None:
    with _con() as con:
        con.execute(
            "INSERT INTO degisiklik_gecmisi (madde, baslik, ozet, resmi_gazete) VALUES (?,?,?,?)",
            (madde, baslik, ozet, resmi_gazete),
        )


def degisiklik_gecmisi(madde: Optional[str] = None, limit: int = 20) -> list[dict]:
    with _con() as con:
        if madde:
            rows = con.execute(
                "SELECT * FROM degisiklik_gecmisi WHERE madde=? ORDER BY tarih DESC LIMIT ?",
                (madde, limit),
            ).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM degisiklik_gecmisi ORDER BY tarih DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def tum_takip_maddeleri() -> list[dict]:
    """Tüm kullanıcıların takip ettiği maddeler (cron job için)."""
    with _con() as con:
        rows = con.execute(
            "SELECT DISTINCT madde, url FROM takip_listesi"
        ).fetchall()
    return [dict(r) for r in rows]


def takip_kullanicilari(madde: str) -> list[str]:
    """Belirli bir maddeyi takip eden kullanıcı listesi."""
    with _con() as con:
        rows = con.execute(
            "SELECT DISTINCT kullanici FROM takip_listesi WHERE madde=?",
            (madde,),
        ).fetchall()
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# Etki Analizi — B8
# ---------------------------------------------------------------------------

def etki_analizi_kaydet(
    degisiklik_id: int,
    kullanici: str,
    dava_id: str,
    dava_adi: str,
    etki_seviyesi: str,
    etki_aciklama: str,
    onerilen_aksiyon: str,
) -> None:
    """Bir değişikliğin belirli bir kullanıcı davası üzerindeki etkisini kaydeder."""
    with _con() as con:
        con.execute(
            """INSERT INTO etki_analizi
               (degisiklik_id, kullanici, dava_id, dava_adi,
                etki_seviyesi, etki_aciklama, onerilen_aksiyon)
               VALUES (?,?,?,?,?,?,?)""",
            (degisiklik_id, kullanici, dava_id, dava_adi,
             etki_seviyesi, etki_aciklama, onerilen_aksiyon),
        )


def etki_analizi_listele(kullanici: str, limit: int = 50) -> list[dict]:
    """Kullanıcının davaları için tüm etki analizlerini döndürür."""
    with _con() as con:
        rows = con.execute(
            """SELECT ea.id, ea.degisiklik_id, ea.dava_id, ea.dava_adi,
                      ea.etki_seviyesi, ea.etki_aciklama, ea.onerilen_aksiyon, ea.tarih,
                      dg.madde, dg.baslik, dg.ozet, dg.resmi_gazete,
                      dg.tarih AS degisiklik_tarihi
               FROM etki_analizi ea
               JOIN degisiklik_gecmisi dg ON dg.id = ea.degisiklik_id
               WHERE ea.kullanici = ?
               ORDER BY
                 CASE ea.etki_seviyesi WHEN 'kritik' THEN 0 WHEN 'onemli' THEN 1 ELSE 2 END,
                 ea.tarih DESC
               LIMIT ?""",
            (kullanici, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def degisiklik_etki_seviyesi(degisiklik_id: int, kullanici: str) -> Optional[str]:
    """Bir değişikliğin kullanıcı için en yüksek öncelikli etki seviyesini döndürür."""
    with _con() as con:
        row = con.execute(
            """SELECT etki_seviyesi FROM etki_analizi
               WHERE degisiklik_id=? AND kullanici=?
               ORDER BY
                 CASE etki_seviyesi WHEN 'kritik' THEN 0 WHEN 'onemli' THEN 1 ELSE 2 END
               LIMIT 1""",
            (degisiklik_id, kullanici),
        ).fetchone()
    return row[0] if row else None


def degisiklik_etkilenen_davalar(degisiklik_id: int, kullanici: str) -> list[dict]:
    """Belirli bir değişiklikten etkilenen davaları döndürür."""
    with _con() as con:
        rows = con.execute(
            """SELECT dava_id, dava_adi, etki_seviyesi, etki_aciklama, onerilen_aksiyon
               FROM etki_analizi
               WHERE degisiklik_id=? AND kullanici=?
               ORDER BY CASE etki_seviyesi WHEN 'kritik' THEN 0 WHEN 'onemli' THEN 1 ELSE 2 END""",
            (degisiklik_id, kullanici),
        ).fetchall()
    return [dict(r) for r in rows]
