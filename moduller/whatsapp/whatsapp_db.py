"""
moduller/whatsapp/whatsapp_db.py — A5: WhatsApp AI Asistanı (SQLite).

Tablolar:
  wa_konusmalar — Müvekkil/kişi konuşma başlıkları
  wa_mesajlar   — Mesaj geçmişi + AI önerileri
  wa_ayarlar    — Kullanıcı başına otomatik mod + sistem prompt ayarı
"""
import sqlite3
import uuid
from datetime import datetime, timezone

_DB_PATH = "whatsapp.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS wa_konusmalar (
                id              TEXT PRIMARY KEY,
                kullanici       TEXT NOT NULL,
                whatsapp_id     TEXT NOT NULL,
                ad              TEXT DEFAULT '',
                telefon         TEXT DEFAULT '',
                son_mesaj       TEXT DEFAULT '',
                son_tarih       TEXT DEFAULT '',
                bekleyen_sayisi INTEGER DEFAULT 0,
                UNIQUE (kullanici, whatsapp_id)
            );

            CREATE TABLE IF NOT EXISTS wa_mesajlar (
                id          TEXT PRIMARY KEY,
                konusma_id  TEXT NOT NULL REFERENCES wa_konusmalar(id) ON DELETE CASCADE,
                kullanici   TEXT NOT NULL,
                yon         TEXT NOT NULL,
                icerik      TEXT NOT NULL,
                ai_onerisi  TEXT DEFAULT '',
                durum       TEXT DEFAULT 'bekliyor',
                tarih       TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS wa_ayarlar (
                kullanici       TEXT PRIMARY KEY,
                otomatik_mod    INTEGER DEFAULT 0,
                sistem_prompt   TEXT DEFAULT ''
            );
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Konuşmalar ─────────────────────────────────────────────────────────────────

def konusma_bul_veya_olustur(
    kullanici: str,
    whatsapp_id: str,
    ad: str = "",
    telefon: str = "",
) -> dict:
    """
    whatsapp_id için mevcut konuşmayı döndürür; yoksa yeni kaydeder.
    Her iki durumda da dict döner.
    """
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM wa_konusmalar WHERE kullanici = ? AND whatsapp_id = ?",
            (kullanici, whatsapp_id),
        ).fetchone()
        if row:
            return dict(row)

        yeni_id = str(uuid.uuid4())
        c.execute(
            """
            INSERT INTO wa_konusmalar (id, kullanici, whatsapp_id, ad, telefon, son_tarih)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (yeni_id, kullanici, whatsapp_id, ad, telefon, _now()),
        )
        return {
            "id": yeni_id,
            "kullanici": kullanici,
            "whatsapp_id": whatsapp_id,
            "ad": ad,
            "telefon": telefon,
            "son_mesaj": "",
            "son_tarih": _now(),
            "bekleyen_sayisi": 0,
        }


def konusmalari_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT * FROM wa_konusmalar
            WHERE kullanici = ?
            ORDER BY son_tarih DESC
            """,
            (kullanici,),
        ).fetchall()
    return [dict(r) for r in rows]


# ── Mesajlar ───────────────────────────────────────────────────────────────────

def mesaj_kaydet(
    kullanici: str,
    konusma_id: str,
    yon: str,
    icerik: str,
    ai_onerisi: str = "",
    durum: str = "bekliyor",
) -> str:
    """Yeni mesaj kaydeder; mesaj id'sini döner."""
    mesaj_id = str(uuid.uuid4())
    tarih = _now()
    with _conn() as c:
        c.execute(
            """
            INSERT INTO wa_mesajlar
                (id, konusma_id, kullanici, yon, icerik, ai_onerisi, durum, tarih)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (mesaj_id, konusma_id, kullanici, yon, icerik, ai_onerisi, durum, tarih),
        )
        # Konuşmanın son_mesaj / son_tarih güncelle
        c.execute(
            """
            UPDATE wa_konusmalar
            SET son_mesaj = ?, son_tarih = ?
            WHERE id = ?
            """,
            (icerik[:120], tarih, konusma_id),
        )
    return mesaj_id


def mesajlari_listele(kullanici: str, konusma_id: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT * FROM wa_mesajlar
            WHERE kullanici = ? AND konusma_id = ?
            ORDER BY tarih ASC
            """,
            (kullanici, konusma_id),
        ).fetchall()
    return [dict(r) for r in rows]


def mesaj_guncelle(mesaj_id: str, durum: str) -> bool:
    """Mesaj durumunu günceller; etkilenen satır varsa True döner."""
    with _conn() as c:
        cur = c.execute(
            "UPDATE wa_mesajlar SET durum = ? WHERE id = ?",
            (durum, mesaj_id),
        )
    return cur.rowcount > 0


def bekleyen_sayisi_guncelle(konusma_id: str, delta: int) -> None:
    """bekleyen_sayisi'ni delta kadar artırır/azaltır; 0'ın altına düşürmez."""
    with _conn() as c:
        c.execute(
            """
            UPDATE wa_konusmalar
            SET bekleyen_sayisi = MAX(0, bekleyen_sayisi + ?)
            WHERE id = ?
            """,
            (delta, konusma_id),
        )


# ── Ayarlar ────────────────────────────────────────────────────────────────────

def ayar_getir(kullanici: str) -> dict:
    """Kullanıcı ayarlarını döner; kayıt yoksa varsayılan oluşturur."""
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM wa_ayarlar WHERE kullanici = ?",
            (kullanici,),
        ).fetchone()
        if row:
            return dict(row)
        # İlk kez erişimde varsayılan kaydı oluştur
        c.execute(
            "INSERT OR IGNORE INTO wa_ayarlar (kullanici) VALUES (?)",
            (kullanici,),
        )
    return {"kullanici": kullanici, "otomatik_mod": 0, "sistem_prompt": ""}


def eski_mesajlari_temizle(gun: int = 90) -> int:
    """
    Belirtilen günden eski gönderilmiş/iptal mesajları siler.
    Bekleyen (avukat onayı bekleyen) mesajlar silinmez.
    Silinen satır sayısını döner.
    """
    from datetime import timedelta
    sinir = (datetime.now(timezone.utc) - timedelta(days=gun)).isoformat()
    with _conn() as c:
        cur = c.execute(
            """
            DELETE FROM wa_mesajlar
            WHERE tarih < ?
              AND durum IN ('gonderildi', 'iptal', 'otomatik')
            """,
            (sinir,),
        )
    return cur.rowcount


def ayar_guncelle(kullanici: str, **kwargs) -> bool:
    """
    Belirtilen alanları günceller (otomatik_mod, sistem_prompt).
    Kayıt yoksa INSERT OR IGNORE ile oluşturur, ardından günceller.
    """
    _AYAR_IZINLI_SUTUNLAR: dict[str, str] = {
        "otomatik_mod": "otomatik_mod",
        "sistem_prompt": "sistem_prompt",
    }
    alanlar = {_AYAR_IZINLI_SUTUNLAR[k]: v for k, v in kwargs.items() if k in _AYAR_IZINLI_SUTUNLAR}
    if not alanlar:
        return False

    set_cumlesi = ", ".join(f"{col} = ?" for col in alanlar)
    degerler = list(alanlar.values()) + [kullanici]

    with _conn() as c:
        c.execute(
            "INSERT OR IGNORE INTO wa_ayarlar (kullanici) VALUES (?)",
            (kullanici,),
        )
        cur = c.execute(
            f"UPDATE wa_ayarlar SET {set_cumlesi} WHERE kullanici = ?",
            degerler,
        )
    return cur.rowcount > 0
