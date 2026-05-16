"""
Jussi — Notion Yazıcı (v0.4)

Yargı arama modülünden dönen bir kararı, Notion'da profesyonel bir
"Hukuki Mütalaa" sayfası olarak yazar.

Sayfa şablonu (PLAN.md Aşama 3):
    1.  H1 — Hukuki Mütalaa başlığı
    2.  Callout — KVKK disclaimer
    3.  H2 "Karar Künyesi" + tablo (Daire, E/K, Tarih, Link)
    4.  H2 "Olay" + paragraph (karar metninden çıkarılan I. DAVA bölümü)
    5.  H2 "Özet (Anonim)" + paragraph (karar.ozet)
    6.  H2 "KVKK Maskeli Karar (Tam Metin)" + toggle, 1900-char parçalı
    7.  Divider + Toggle "Audit / Metadata"

KVKK son kontrol (Aşama 4):
    Notion'a yazma çağrısından önce metin TC/telefon/IBAN/e-posta/kart
    regex'lerinden geçirilir. Bir kategori bile match ederse yazma iptal
    edilir; çıktıya `kvkk_alarm` alanı eklenir.

Token: `NOTION_TOKEN` env değişkeni veya `notion_token` parametresi.
"""

from __future__ import annotations

import hashlib
import os
import re
from typing import Any

from notion_client import Client


# -----------------------------------------------------------------------------
# KVKK son kontrol (Aşama 4) — Notion'a hiçbir kişisel veri sızmasın diye
# yazma öncesi nihai tarayıcı.
# -----------------------------------------------------------------------------
_KVKK_TARAYICILAR: dict[str, re.Pattern[str]] = {
    "TC_KIMLIK": re.compile(r"\b[1-9][0-9]{10}\b"),
    "TR_TELEFON": re.compile(
        r"(?:\+90[\s\-]?|0)?(?:\(?5\d{2}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2})"
    ),
    "IBAN_TR": re.compile(r"\bTR\d{2}[\s]?(?:\d{4}[\s]?){5}\d{2}\b"),
    "EMAIL": re.compile(r"\b[\w.+\-]+@[\w\-]+\.[\w.\-]+\b"),
    "KREDI_KARTI": re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b"),
}


def kvkk_son_kontrol(metin: str) -> dict[str, Any]:
    """Notion'a giden metnin son güvenlik tarayıcısı.

    Returns:
        {
            "gecti": bool,
            "ihlaller": [{"kategori": str, "ornek": str}, ...],
            "maske_sayisi": int,
            "metin_hash_sha1": str,
        }
    """
    ihlaller: list[dict[str, str]] = []
    for kategori, desen in _KVKK_TARAYICILAR.items():
        m = desen.search(metin)
        if m:
            ornek = m.group(0)
            kismi = ornek[:2] + "***" if len(ornek) >= 4 else "***"
            ihlaller.append({"kategori": kategori, "ornek": kismi})

    return {
        "gecti": len(ihlaller) == 0,
        "ihlaller": ihlaller,
        "maske_sayisi": metin.count("[GİZLENDİ]"),
        "metin_hash_sha1": hashlib.sha1(metin.encode("utf-8")).hexdigest()[:16],
    }


# -----------------------------------------------------------------------------
# Metin yardımcıları
# -----------------------------------------------------------------------------
_RICH_TEXT_SINIR = 1900  # Notion 2000 — güvenlik payı
_BLOCK_APPEND_SINIR = 100  # Notion blocks.children.append başına


def _metin_parcalari(metin: str, sinir: int = _RICH_TEXT_SINIR) -> list[str]:
    """Uzun metni Notion'un rich_text sınırına göre parçalara böler."""
    if not metin:
        return [""]
    if len(metin) <= sinir:
        return [metin]
    parcalar: list[str] = []
    kalan = metin
    while len(kalan) > sinir:
        kesim = kalan.rfind(" ", 0, sinir)
        if kesim == -1 or kesim < sinir // 2:
            kesim = sinir
        parcalar.append(kalan[:kesim].rstrip())
        kalan = kalan[kesim:].lstrip()
    if kalan:
        parcalar.append(kalan)
    return parcalar


def _olay_cikar(metin: str) -> str:
    """Karar metninden 'Olay' bölümünü çıkarır.

    Türk yargı kararı yapısı: 'I. DAVA' / 'MAHKEMESİ' ile başlar, 'II. GEREKÇE'
    veya 'II. UYUŞMAZLIK' geldiğinde Olay biter. Bulunamazsa metnin ilk 800
    karakteri özet olarak döner.
    """
    if not metin:
        return ""
    bitis_isaretleri = [
        r"\nII\.\s*GEREKÇE",
        r"\nII\.\s*UYUŞMAZLIK",
        r"\nII\.\s*İNCELEME",
        r"\nGEREKÇE\b",
    ]
    en_erken = len(metin)
    for desen in bitis_isaretleri:
        m = re.search(desen, metin, flags=re.IGNORECASE)
        if m and m.start() < en_erken:
            en_erken = m.start()
    olay = metin[:en_erken].strip()
    olay = re.sub(r"\s+", " ", olay)
    if len(olay) > 1800:
        olay = olay[:1800].rsplit(" ", 1)[0] + "…"
    return olay


# -----------------------------------------------------------------------------
# Block üreticiler
# -----------------------------------------------------------------------------
def _rich_text(content: str) -> list[dict[str, Any]]:
    return [{"type": "text", "text": {"content": content}}]


def _paragraph(content: str) -> dict[str, Any]:
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": _rich_text(content)}}


def _heading_2(content: str) -> dict[str, Any]:
    return {"object": "block", "type": "heading_2",
            "heading_2": {"rich_text": _rich_text(content)}}


def _karar_baslik(karar: dict[str, Any], sorgu: str) -> str:
    parts = []
    parts.append(f"Hukuki Mütalaa — {sorgu}" if sorgu else "Hukuki Mütalaa")
    parts.append(f"{karar.get('daire', '')} E. {karar.get('esas_no', '')} / K. {karar.get('karar_no', '')}")
    return " • ".join(p for p in parts if p.strip())


def _kunye_tablosu(karar: dict[str, Any]) -> dict[str, Any]:
    """2-sütunlu tablo: Alan / Değer."""
    satirlar = [
        ("Daire", karar.get("daire", "—")),
        ("Esas No", karar.get("esas_no", "—")),
        ("Karar No", karar.get("karar_no", "—")),
        ("Karar Tarihi", karar.get("karar_tarihi", "—")),
        ("Kaynak Link", karar.get("orijinal_link", "—")),
    ]
    tablo_satirlari = [
        {
            "object": "block",
            "type": "table_row",
            "table_row": {"cells": [_rich_text(alan), _rich_text(deger or "—")]},
        }
        for alan, deger in satirlar
    ]
    return {
        "object": "block",
        "type": "table",
        "table": {
            "table_width": 2,
            "has_column_header": False,
            "has_row_header": True,
            "children": tablo_satirlari,
        },
    }


def _kvkk_maskeli_karar_toggle(metin_anonim: str) -> dict[str, Any]:
    parcalar = _metin_parcalari(metin_anonim)
    cocuk_paragraflari = [_paragraph(p) for p in parcalar]
    return {
        "object": "block",
        "type": "toggle",
        "toggle": {
            "rich_text": _rich_text(f"KVKK Maskeli Karar — Tam Metin ({len(parcalar)} parça)"),
            "children": cocuk_paragraflari[:99],  # toggle altına 100 limit
        },
    }


def _audit_toggle(karar: dict[str, Any], meta: dict[str, Any], kvkk_rapor: dict[str, Any]) -> dict[str, Any]:
    satirlar = [
        f"Tool: yargitay_emsal_ara v0.3.0 → notion_yazici v0.4",
        f"Daire: {karar.get('daire', '-')}",
        f"E. {karar.get('esas_no', '-')} / K. {karar.get('karar_no', '-')}",
        f"Karar Tarihi: {karar.get('karar_tarihi', '-')}",
        f"Anonimleştirme: {meta.get('anonimlestirme', '-')} (Presidio: {meta.get('presidio')}, Legal-NER: {meta.get('legal_ner')})",
        f"Oluşturma (UTC): {meta.get('zaman_utc', '-')}",
        f"KVKK Son Kontrol: gecti={kvkk_rapor['gecti']}, maske_sayisi={kvkk_rapor['maske_sayisi']}, hash={kvkk_rapor['metin_hash_sha1']}",
    ]
    return {
        "object": "block",
        "type": "toggle",
        "toggle": {
            "rich_text": _rich_text("Audit / Metadata"),
            "children": [_paragraph(s) for s in satirlar],
        },
    }


def _icerik_bloklari(karar: dict[str, Any], sorgu: str, meta: dict[str, Any],
                     kvkk_rapor: dict[str, Any]) -> list[dict[str, Any]]:
    """Tam sayfa içerik blokları."""
    bloklar: list[dict[str, Any]] = [
        {
            "object": "block",
            "type": "callout",
            "callout": {
                "icon": {"type": "emoji", "emoji": "⚖️"},
                "rich_text": _rich_text(
                    "Bu mütalaa Yargıtay resmi içtihat veritabanından otomatik çekilen, "
                    "KVKK sıkı modunda anonimleştirilmiş kararlara dayanır. "
                    "Profesyonel hukuki tavsiye yerine geçmez."
                ),
            },
        },
        _heading_2("Karar Künyesi"),
        _kunye_tablosu(karar),
        _heading_2("Olay"),
        _paragraph(_olay_cikar(karar.get("karar_metni_anonim", "")) or "—"),
        _heading_2("Özet (Anonim)"),
        _paragraph(karar.get("ozet", "—")),
        _heading_2("KVKK Maskeli Karar (Tam Metin)"),
        _kvkk_maskeli_karar_toggle(karar.get("karar_metni_anonim", "")),
    ]

    if karar.get("orijinal_link"):
        bloklar.append(_heading_2("Kaynak"))
        bloklar.append({
            "object": "block",
            "type": "bookmark",
            "bookmark": {"url": karar["orijinal_link"]},
        })

    bloklar.append({"object": "block", "type": "divider", "divider": {}})
    bloklar.append(_audit_toggle(karar, meta, kvkk_rapor))
    return bloklar


# -----------------------------------------------------------------------------
# Notion API yardımcıları
# -----------------------------------------------------------------------------
def notion_parent_kesfet(token: str) -> dict[str, Any]:
    """Token'la erişilebilir bir page/database bul.

    Returns:
        {"tip": "database"|"page"|None, "id": str|None, "baslik": str|None}
    """
    client = Client(auth=token)
    sonuc = client.search()
    aday_db = None
    aday_page = None
    for item in sonuc.get("results", []):
        if item.get("object") == "database" and aday_db is None:
            aday_db = item
        elif item.get("object") == "page" and aday_page is None:
            aday_page = item

    def _baslik(item: dict[str, Any]) -> str:
        prop = item.get("properties", {})
        for v in prop.values():
            if v.get("type") == "title" and v["title"]:
                return "".join(t.get("plain_text", "") for t in v["title"])
        return item.get("id", "")[:8]

    if aday_db:
        return {"tip": "database", "id": aday_db["id"], "baslik": _baslik(aday_db)}
    if aday_page:
        return {"tip": "page", "id": aday_page["id"], "baslik": _baslik(aday_page)}
    return {"tip": None, "id": None, "baslik": None}


def mutalaa_yaz_notion(
    karar: dict[str, Any],
    sorgu: str,
    meta: dict[str, Any],
    *,
    database_id: str | None = None,
    parent_page_id: str | None = None,
    notion_token: str | None = None,
) -> dict[str, Any]:
    """Tek bir kararı Notion'a Hukuki Mütalaa sayfası olarak yazar.

    Yazma öncesi KVKK son kontrolünden geçer.

    Returns:
        {ok, url, page_id, hata, kvkk_son_kontrol}
    """
    token = notion_token or os.getenv("NOTION_TOKEN")
    if not token:
        return {"ok": False, "url": None, "page_id": None,
                "hata": "NOTION_TOKEN yok", "kvkk_son_kontrol": None}

    if not (database_id or parent_page_id):
        return {"ok": False, "url": None, "page_id": None,
                "hata": "database_id veya parent_page_id zorunlu",
                "kvkk_son_kontrol": None}

    # === KVKK son kontrol (Aşama 4) ===
    tam_metin = (karar.get("karar_metni_anonim") or "") + "\n" + (karar.get("ozet") or "")
    kvkk_rapor = kvkk_son_kontrol(tam_metin)
    if not kvkk_rapor["gecti"]:
        return {
            "ok": False, "url": None, "page_id": None,
            "hata": f"kvkk_son_kontrol_basarisiz: {[i['kategori'] for i in kvkk_rapor['ihlaller']]}",
            "kvkk_son_kontrol": kvkk_rapor,
        }

    client = Client(auth=token)
    cocuklar = _icerik_bloklari(karar, sorgu, meta, kvkk_rapor)

    # Notion API çağrı başına 100 child block limiti. İlk 100'ünü create ile,
    # kalanını blocks.children.append ile gönder.
    ilk_grup = cocuklar[:100]
    artan = cocuklar[100:]

    try:
        if database_id:
            sayfa = client.pages.create(
                parent={"database_id": database_id},
                properties=_db_property_payload(karar, sorgu, meta),
                children=ilk_grup,
            )
        else:
            baslik = _karar_baslik(karar, sorgu)
            sayfa = client.pages.create(
                parent={"page_id": parent_page_id},
                properties={"title": [{"text": {"content": baslik}}]},
                children=ilk_grup,
            )

        # Kalan block'ları 100'erli paketler halinde append et
        if artan:
            page_id = sayfa["id"]
            for i in range(0, len(artan), _BLOCK_APPEND_SINIR):
                client.blocks.children.append(
                    block_id=page_id, children=artan[i:i + _BLOCK_APPEND_SINIR]
                )
    except Exception as e:
        return {"ok": False, "url": None, "page_id": None,
                "hata": f"{type(e).__name__}: {e}",
                "kvkk_son_kontrol": kvkk_rapor}

    return {
        "ok": True,
        "url": sayfa.get("url"),
        "page_id": sayfa.get("id"),
        "hata": None,
        "kvkk_son_kontrol": kvkk_rapor,
    }


def _db_property_payload(karar: dict[str, Any], sorgu: str, meta: dict[str, Any]) -> dict[str, Any]:
    """`skills/notion-mutalaa-sablonu.md` şemasıyla uyumlu DB property payload."""
    return {
        "Başlık": {"title": [{"text": {"content": _karar_baslik(karar, sorgu)}}]},
        "Sorgu": {"rich_text": [{"text": {"content": sorgu}}]},
        "Daire": {"select": {"name": karar.get("daire") or "—"}},
        "Esas No": {"rich_text": [{"text": {"content": karar.get("esas_no", "")}}]},
        "Karar No": {"rich_text": [{"text": {"content": karar.get("karar_no", "")}}]},
        "Karar Tarihi": {"rich_text": [{"text": {"content": karar.get("karar_tarihi", "")}}]},
        "Kaynak Link": {"url": karar.get("orijinal_link") or None},
        "Anonimleştirme": {"select": {"name": meta.get("anonimlestirme", "sıkı")}},
    }
