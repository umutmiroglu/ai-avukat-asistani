# buro_profil.py
"""
Büro Profili — Practice Profile Personalization.
Claude for Legal'deki CLAUDE.md + cold-start interview konseptinin
Jussi SQLite portu. Her avukat/büro kendi profilini saklar;
profil tüm crew sistem prompt'larına prefix olarak enjekte edilir.
"""
import sqlite3
from pathlib import Path
from typing import Optional

_DB_PATH = str(Path(__file__).parent / "buro_profil.db")


def init_db() -> None:
    """Büro profil tablosunu oluşturur (idempotent)."""
    with sqlite3.connect(_DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS buro_profiller (
                kullanici          TEXT PRIMARY KEY,
                buro_adi           TEXT DEFAULT '',
                uzmanlik_dallari   TEXT DEFAULT '',
                yargi_bolgesi      TEXT DEFAULT '',
                kirmizi_cizgiler   TEXT DEFAULT '',
                uslup_tercihi      TEXT DEFAULT '',
                guncellendi        TEXT DEFAULT (datetime('now'))
            )
        """)
        con.commit()


def profil_kaydet(
    kullanici: str,
    buro_adi: str = "",
    uzmanlik_dallari: str = "",
    yargi_bolgesi: str = "",
    kirmizi_cizgiler: str = "",
    uslup_tercihi: str = "",
) -> dict:
    """Büro profilini oluşturur veya günceller (upsert)."""
    with sqlite3.connect(_DB_PATH) as con:
        con.execute("""
            INSERT INTO buro_profiller
                (kullanici, buro_adi, uzmanlik_dallari, yargi_bolgesi,
                 kirmizi_cizgiler, uslup_tercihi, guncellendi)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(kullanici) DO UPDATE SET
                buro_adi         = excluded.buro_adi,
                uzmanlik_dallari = excluded.uzmanlik_dallari,
                yargi_bolgesi    = excluded.yargi_bolgesi,
                kirmizi_cizgiler = excluded.kirmizi_cizgiler,
                uslup_tercihi    = excluded.uslup_tercihi,
                guncellendi      = datetime('now')
        """, (kullanici, buro_adi, uzmanlik_dallari, yargi_bolgesi,
              kirmizi_cizgiler, uslup_tercihi))
        con.commit()
    return profil_getir(kullanici)


def profil_getir(kullanici: str) -> Optional[dict]:
    """Kullanıcının büro profilini döndürür; yoksa None."""
    with sqlite3.connect(_DB_PATH) as con:
        con.row_factory = sqlite3.Row
        satir = con.execute(
            "SELECT * FROM buro_profiller WHERE kullanici = ?", (kullanici,)
        ).fetchone()
    return dict(satir) if satir else None


def profil_sistem_prompt(kullanici: str) -> str:
    """
    Büro profilini sistem prompt prefix'ine dönüştürür.
    Boş profil varsa boş string döner — her zaman güvenli çağrılabilir.
    """
    profil = profil_getir(kullanici)
    if not profil:
        return ""

    satirlar = ["[BÜRO PROFİLİ — Bu oturumda aşağıdaki büro kısıtları geçerlidir]"]

    if profil.get("buro_adi"):
        satirlar.append(f"Büro: {profil['buro_adi']}")
    if profil.get("yargi_bolgesi"):
        satirlar.append(f"Yargı Bölgesi: {profil['yargi_bolgesi']}")
    if profil.get("uzmanlik_dallari"):
        satirlar.append(f"Uzmanlık Dalları: {profil['uzmanlik_dallari']}")
    if profil.get("kirmizi_cizgiler"):
        satirlar.append(f"Kırmızı Çizgiler (kabul etme): {profil['kirmizi_cizgiler']}")
    if profil.get("uslup_tercihi"):
        satirlar.append(f"Üslup Tercihi: {profil['uslup_tercihi']}")

    satirlar.append("[/BÜRO PROFİLİ]")
    return "\n".join(satirlar)
