"""
dava_kasasi_db.py — B10: Dava Kasası (Workspace/Vault) SQLite yöneticisi.
"""
import sqlite3
import uuid
from datetime import datetime, timezone

_DB_PATH = "dava_kasasi.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(_DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db() -> None:
    with _conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS davalar (
                id          TEXT PRIMARY KEY,
                kullanici   TEXT NOT NULL,
                ad          TEXT NOT NULL,
                aciklama    TEXT DEFAULT '',
                olusturuldu TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS belgeler (
                id               TEXT PRIMARY KEY,
                dava_id          TEXT NOT NULL REFERENCES davalar(id) ON DELETE CASCADE,
                kullanici        TEXT NOT NULL,
                dosya_adi        TEXT NOT NULL,
                dosya_yolu       TEXT NOT NULL,
                dosya_boyutu     INTEGER DEFAULT 0,
                yuklenme_tarihi  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS durusmalar (
                id           TEXT PRIMARY KEY,
                kullanici    TEXT NOT NULL,
                dava_adi     TEXT NOT NULL,
                mahkeme      TEXT NOT NULL,
                tarih        TEXT NOT NULL,
                aciklama     TEXT DEFAULT '',
                kaynak       TEXT DEFAULT 'manuel',
                bildirim_1g  INTEGER DEFAULT 0,
                bildirim_1s  INTEGER DEFAULT 0,
                olusturuldu  TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS fcm_tokenlar (
                kullanici    TEXT PRIMARY KEY,
                token        TEXT NOT NULL,
                guncellendi  TEXT NOT NULL
            );
        """)


def davalari_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT d.id, d.ad, d.aciklama, d.olusturuldu,
                   COUNT(b.id) AS belge_sayisi
            FROM davalar d
            LEFT JOIN belgeler b ON b.dava_id = d.id
            WHERE d.kullanici = ?
            GROUP BY d.id
            ORDER BY d.olusturuldu DESC
            """,
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def dava_olustur(kullanici: str, ad: str, aciklama: str = "") -> dict:
    did = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            "INSERT INTO davalar (id, kullanici, ad, aciklama, olusturuldu) VALUES (?,?,?,?,?)",
            (did, kullanici, ad, aciklama, simdi),
        )
    return {"id": did, "ad": ad, "aciklama": aciklama, "olusturuldu": simdi, "belge_sayisi": 0}


def dava_sil(dava_id: str, kullanici: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "DELETE FROM davalar WHERE id = ? AND kullanici = ?",
            (dava_id, kullanici),
        )
        return r.rowcount > 0


def dava_getir(dava_id: str, kullanici: str) -> dict | None:
    with _conn() as c:
        d = c.execute(
            "SELECT * FROM davalar WHERE id = ? AND kullanici = ?",
            (dava_id, kullanici),
        ).fetchone()
        if not d:
            return None
        belgeler = c.execute(
            "SELECT * FROM belgeler WHERE dava_id = ? ORDER BY yuklenme_tarihi DESC",
            (dava_id,),
        ).fetchall()
        return {**dict(d), "belgeler": [dict(b) for b in belgeler]}


def belge_ekle(dava_id: str, kullanici: str, dosya_adi: str,
               dosya_yolu: str, dosya_boyutu: int) -> dict:
    bid = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO belgeler
               (id, dava_id, kullanici, dosya_adi, dosya_yolu, dosya_boyutu, yuklenme_tarihi)
               VALUES (?,?,?,?,?,?,?)""",
            (bid, dava_id, kullanici, dosya_adi, dosya_yolu, dosya_boyutu, simdi),
        )
    return {
        "id": bid, "dosya_adi": dosya_adi, "dosya_yolu": dosya_yolu,
        "dosya_boyutu": dosya_boyutu, "yuklenme_tarihi": simdi,
    }


def belge_sil(belge_id: str, kullanici: str) -> str | None:
    """Siler ve fiziksel dosya yolunu döner."""
    with _conn() as c:
        row = c.execute(
            "SELECT dosya_yolu FROM belgeler WHERE id = ? AND kullanici = ?",
            (belge_id, kullanici),
        ).fetchone()
        if not row:
            return None
        c.execute("DELETE FROM belgeler WHERE id = ?", (belge_id,))
        return row["dosya_yolu"]


def dava_belge_yollari(dava_id: str, kullanici: str) -> list[str]:
    """Dava silinmeden önce tüm fiziksel yolları döner."""
    with _conn() as c:
        rows = c.execute(
            "SELECT dosya_yolu FROM belgeler WHERE dava_id = ? AND kullanici = ?",
            (dava_id, kullanici),
        ).fetchall()
        return [r["dosya_yolu"] for r in rows]


# ─── Duruşmalar ───────────────────────────────────────────────────────────────

def durusma_olustur(
    kullanici: str,
    dava_adi: str,
    mahkeme: str,
    tarih: str,
    aciklama: str = "",
    kaynak: str = "manuel",
) -> dict:
    did = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO durusmalar
               (id, kullanici, dava_adi, mahkeme, tarih, aciklama, kaynak,
                bildirim_1g, bildirim_1s, olusturuldu)
               VALUES (?,?,?,?,?,?,?,0,0,?)""",
            (did, kullanici, dava_adi, mahkeme, tarih, aciklama, kaynak, simdi),
        )
    return {
        "id": did, "kullanici": kullanici, "dava_adi": dava_adi,
        "mahkeme": mahkeme, "tarih": tarih, "aciklama": aciklama,
        "kaynak": kaynak, "bildirim_1g": 0, "bildirim_1s": 0,
        "olusturuldu": simdi,
    }


def durusmalari_listele(kullanici: str) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM durusmalar WHERE kullanici = ? ORDER BY tarih ASC",
            (kullanici,),
        ).fetchall()
        return [dict(r) for r in rows]


def durusma_getir(durusma_id: str, kullanici: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM durusmalar WHERE id = ? AND kullanici = ?",
            (durusma_id, kullanici),
        ).fetchone()
        return dict(row) if row else None


def durusma_guncelle(
    durusma_id: str,
    kullanici: str,
    dava_adi: str | None = None,
    mahkeme: str | None = None,
    tarih: str | None = None,
    aciklama: str | None = None,
) -> bool:
    mevcut = durusma_getir(durusma_id, kullanici)
    if not mevcut:
        return False
    yeni = {
        "dava_adi": dava_adi if dava_adi is not None else mevcut["dava_adi"],
        "mahkeme": mahkeme if mahkeme is not None else mevcut["mahkeme"],
        "tarih": tarih if tarih is not None else mevcut["tarih"],
        "aciklama": aciklama if aciklama is not None else mevcut["aciklama"],
    }
    with _conn() as c:
        c.execute(
            """UPDATE durusmalar
               SET dava_adi=?, mahkeme=?, tarih=?, aciklama=?
               WHERE id=? AND kullanici=?""",
            (yeni["dava_adi"], yeni["mahkeme"], yeni["tarih"],
             yeni["aciklama"], durusma_id, kullanici),
        )
    return True


def durusma_sil(durusma_id: str, kullanici: str) -> bool:
    with _conn() as c:
        r = c.execute(
            "DELETE FROM durusmalar WHERE id = ? AND kullanici = ?",
            (durusma_id, kullanici),
        )
        return r.rowcount > 0


_BILDIRIM_SUTUNLARI: frozenset[str] = frozenset({"bildirim_1g", "bildirim_1s"})


def bildirim_flag_guncelle(durusma_id: str, alan: str) -> None:
    """alan: 'bildirim_1g' veya 'bildirim_1s'"""
    if alan not in _BILDIRIM_SUTUNLARI:
        raise ValueError(f"Geçersiz alan: {alan}")
    # alan geldiği yer: iç iş mantığı (kullanıcı girdisi değil)
    with _conn() as c:
        c.execute(
            f"UPDATE durusmalar SET {alan} = 1 WHERE id = ?",
            (durusma_id,),
        )


def bildirim_bekleyen_durusmalar() -> list[dict]:
    """24 saat veya 1 saat bildirimi gönderilmemiş, gelecekteki duruşmaları döner."""
    with _conn() as c:
        rows = c.execute(
            """SELECT * FROM durusmalar
               WHERE (bildirim_1g = 0 OR bildirim_1s = 0)
               AND replace(tarih, 'T', ' ') >= datetime('now')
               ORDER BY tarih ASC""",
        ).fetchall()
        return [dict(r) for r in rows]


# ─── FCM Tokenlar ─────────────────────────────────────────────────────────────

def fcm_token_kaydet(kullanici: str, token: str) -> None:
    simdi = datetime.now(timezone.utc).isoformat()
    with _conn() as c:
        c.execute(
            """INSERT INTO fcm_tokenlar (kullanici, token, guncellendi)
               VALUES (?,?,?)
               ON CONFLICT(kullanici) DO UPDATE SET token=excluded.token,
               guncellendi=excluded.guncellendi""",
            (kullanici, token, simdi),
        )


def fcm_token_getir(kullanici: str) -> str | None:
    with _conn() as c:
        row = c.execute(
            "SELECT token FROM fcm_tokenlar WHERE kullanici = ?",
            (kullanici,),
        ).fetchone()
        return row["token"] if row else None
