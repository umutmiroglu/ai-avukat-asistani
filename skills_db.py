"""
skills_db.py — A3: Skills / Beceri Sistemi SQLite yöneticisi.

Tablo: skills
  - id, kullanici, ad, aciklama, tip, prompt_sablonu,
    parametreler (JSON list), adimlar (JSON list),
    kullanim_sayisi, son_kullanim, aktif, olusturuldu

Skill tipleri:
  "prompt"   — AI prompt şablonu ({param} ile parametreli)
  "template" — Statik metin şablonu, AI çağrısı yok
  "kural"    — Büro politikası / standart madde metni
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

_DB_PATH = os.getenv("SKILLS_DB_PATH", "skills.db")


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
            CREATE TABLE IF NOT EXISTS skills (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici       TEXT NOT NULL,
                ad              TEXT NOT NULL,
                aciklama        TEXT DEFAULT '',
                tip             TEXT NOT NULL DEFAULT 'prompt',
                prompt_sablonu  TEXT DEFAULT '',
                parametreler    TEXT DEFAULT '[]',
                adimlar         TEXT DEFAULT '[]',
                kullanim_sayisi INTEGER DEFAULT 0,
                son_kullanim    TEXT,
                aktif           INTEGER DEFAULT 1,
                olusturuldu     TEXT DEFAULT (datetime('now'))
            );
        """)


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def skill_olustur(
    kullanici: str,
    ad: str,
    aciklama: str = "",
    tip: str = "prompt",
    prompt_sablonu: str = "",
    parametreler: Optional[list[str]] = None,
) -> dict:
    parametreler = parametreler or []
    with _con() as con:
        cur = con.execute(
            """INSERT INTO skills
               (kullanici, ad, aciklama, tip, prompt_sablonu, parametreler)
               VALUES (?,?,?,?,?,?)""",
            (kullanici, ad, aciklama, tip, prompt_sablonu, json.dumps(parametreler)),
        )
        son_id = cur.lastrowid
    # commit with bloğu bittikten sonra gerçekleşir — skill_getir'i dışarıda çağır
    return skill_getir(son_id, kullanici)


def skill_getir(skill_id: int, kullanici: str) -> Optional[dict]:
    with _con() as con:
        row = con.execute(
            "SELECT * FROM skills WHERE id=? AND kullanici=? AND aktif=1",
            (skill_id, kullanici),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["parametreler"] = json.loads(d["parametreler"] or "[]")
    d["adimlar"] = json.loads(d["adimlar"] or "[]")
    return d


def skill_listele(kullanici: str) -> list[dict]:
    with _con() as con:
        rows = con.execute(
            """SELECT * FROM skills WHERE kullanici=? AND aktif=1
               ORDER BY kullanim_sayisi DESC, olusturuldu DESC""",
            (kullanici,),
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["parametreler"] = json.loads(d["parametreler"] or "[]")
        d["adimlar"] = json.loads(d["adimlar"] or "[]")
        result.append(d)
    return result


def skill_guncelle(
    skill_id: int,
    kullanici: str,
    ad: Optional[str] = None,
    aciklama: Optional[str] = None,
    tip: Optional[str] = None,
    prompt_sablonu: Optional[str] = None,
    parametreler: Optional[list[str]] = None,
) -> Optional[dict]:
    mevcut = skill_getir(skill_id, kullanici)
    if not mevcut:
        return None
    with _con() as con:
        con.execute(
            """UPDATE skills SET
               ad=?, aciklama=?, tip=?, prompt_sablonu=?, parametreler=?
               WHERE id=? AND kullanici=?""",
            (
                ad if ad is not None else mevcut["ad"],
                aciklama if aciklama is not None else mevcut["aciklama"],
                tip if tip is not None else mevcut["tip"],
                prompt_sablonu if prompt_sablonu is not None else mevcut["prompt_sablonu"],
                json.dumps(parametreler) if parametreler is not None else json.dumps(mevcut["parametreler"]),
                skill_id,
                kullanici,
            ),
        )
    return skill_getir(skill_id, kullanici)


def skill_sil(skill_id: int, kullanici: str) -> bool:
    """Soft delete — aktif=0 yapar."""
    with _con() as con:
        affected = con.execute(
            "UPDATE skills SET aktif=0 WHERE id=? AND kullanici=?",
            (skill_id, kullanici),
        ).rowcount
    return affected > 0


def kullanim_guncelle(skill_id: int) -> None:
    """Skill çalıştırıldığında çağrılır."""
    simdi = datetime.now(timezone.utc).isoformat()
    with _con() as con:
        con.execute(
            """UPDATE skills
               SET kullanim_sayisi = kullanim_sayisi + 1, son_kullanim = ?
               WHERE id=?""",
            (simdi, skill_id),
        )


# ---------------------------------------------------------------------------
# Hazır Kütüphane
# ---------------------------------------------------------------------------

_HAZIR_SKILLLAR = [
    {
        "ad": "Kira Davası İlk Analiz",
        "aciklama": "Kira uyuşmazlığı davası için hızlı hukuki analiz ve strateji.",
        "tip": "prompt",
        "prompt_sablonu": (
            "Kira davası analizi:\n"
            "Müvekkil: {musteri_adi}\n"
            "Dava konusu: {dava_konusu}\n"
            "Kira miktarı: {kira_miktari} TL\n\n"
            "TBK ve İcra İflas Kanunu kapsamında bu davayı analiz et. "
            "Kazanma olasılığı, delil durumu ve önerilen stratejiyi belirt."
        ),
        "parametreler": ["musteri_adi", "dava_konusu", "kira_miktari"],
    },
    {
        "ad": "İş Davası Tazminat Özeti",
        "aciklama": "İşe iade ve tazminat davası için hızlı özet üret.",
        "tip": "prompt",
        "prompt_sablonu": (
            "İş davası tazminat analizi:\n"
            "İşçi: {isci_adi}\n"
            "Hizmet süresi: {hizmet_suresi}\n"
            "Fesih sebebi: {fesih_sebebi}\n\n"
            "4857 sayılı İş Kanunu kapsamında kıdem ve ihbar tazminatı haklarını, "
            "işe iade talebinin koşullarını ve dava stratejisini özetle."
        ),
        "parametreler": ["isci_adi", "hizmet_suresi", "fesih_sebebi"],
    },
    {
        "ad": "Standart Reddi Miras Metni",
        "aciklama": "Reddi miras dilekçesi için standart metin şablonu.",
        "tip": "template",
        "prompt_sablonu": (
            "… Sulh Hukuk Mahkemesi Hâkimliğine\n\n"
            "DAVACI: {musteri_adi}\n\n"
            "KONU: Miras Reddinin Tescili Talebi\n\n"
            "Muris {miras_birakan_adi}'nin vefatından doğan mirası, "
            "TMK'nın 605. maddesi uyarınca reddediyorum. "
            "Mirasın hükmen reddedilmesine karar verilmesini arz ederim.\n\n"
            "Saygılarımla,\n{musteri_adi}"
        ),
        "parametreler": ["musteri_adi", "miras_birakan_adi"],
    },
    {
        "ad": "Dava Özeti Büro Politikası",
        "aciklama": "Her yeni dava kabulünde uygulanacak büro değerlendirme kriteri.",
        "tip": "kural",
        "prompt_sablonu": (
            "YENİ DAVA KABUL POLİTİKASI:\n"
            "1. Dava türü büro uzmanlığımızla örtüşmeli.\n"
            "2. Müvekkil ön ödeme yapmadan dava kabul edilmez.\n"
            "3. Çıkar çatışması kontrolü zorunludur.\n"
            "4. Dava açılış öncesi risk analizi yapılır.\n"
            "5. Tahmini dava süresi müvekkile bildirilir."
        ),
        "parametreler": [],
    },
]


def hazir_skilllar_yukle(kullanici: str) -> int:
    """
    Kullanıcının ilk skill'i yoksa hazır şablonları yükler.
    Dönüş: yüklenen skill sayısı
    """
    mevcut = skill_listele(kullanici)
    if mevcut:
        return 0
    for s in _HAZIR_SKILLLAR:
        skill_olustur(
            kullanici=kullanici,
            ad=s["ad"],
            aciklama=s["aciklama"],
            tip=s["tip"],
            prompt_sablonu=s["prompt_sablonu"],
            parametreler=s["parametreler"],
        )
    return len(_HAZIR_SKILLLAR)
