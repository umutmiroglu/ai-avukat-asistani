"""
Jussi — İçtihat Motoru: Yargı Arama Aracı (Tool)

Hukuki Zeka Katmanı + İş Akışı/Araç Katmanı vizyonuna uygun, eyleme dayalı
(action-oriented) bir tool olarak yapılandırılmıştır. Çıktı; Slack mesajına,
Notion sayfasına veya Google Drive belgesine doğrudan basılabilecek
structured JSON formatındadır.

Referanslar
-----------
- Hukuki NLP: https://github.com/agmmnn/turkish-nlp-resources
  - Mecellem (ModernBERT, Türk hukuk alanı):
    https://huggingface.co/collections/newmindai/mecellem-models
  - Türk Legal NER: aynı koleksiyondan token-classification modeli
- Plugin/Tool yapısı: https://github.com/anthropics/knowledge-work-plugins
  (MCP + manifest tabanlı; bu modül manifest-uyumlu bir Python aracı sunar)
"""

from __future__ import annotations

import re
import json
import asyncio
from datetime import datetime, timezone
from typing import Any

try:
    from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
    from presidio_anonymizer import AnonymizerEngine
    from presidio_anonymizer.entities import OperatorConfig
    PRESIDIO_MEVCUT = True
except ImportError:
    PRESIDIO_MEVCUT = False

try:
    from yargitay_mcp_module.client import YargitayOfficialApiClient
    from yargitay_mcp_module.models import YargitayDetailedSearchRequest
    YARGI_MCP_MEVCUT = True
except ImportError:
    YARGI_MCP_MEVCUT = False

try:
    from transformers import pipeline as _hf_pipeline  # type: ignore
    TRANSFORMERS_MEVCUT = True
except ImportError:
    TRANSFORMERS_MEVCUT = False


MASKE = "[GİZLENDİ]"

# Mecellem / Legal-NER entegrasyonu için yer tutucu. Model ID set edilir ve
# transformers kuruluysa otomatik aktive olur.
LEGAL_NER_MODEL_ID: str | None = None  # örn. "newmindai/legal-ner-tr"


YARGI_DAIRELERI: list[str] = [
    "Hukuk Genel Kurulu",
    *[f"{i}. Hukuk Dairesi" for i in range(1, 24)],
    "Hukuk Daireleri Başkanlar Kurulu",
    "Ceza Genel Kurulu",
    *[f"{i}. Ceza Dairesi" for i in range(1, 24)],
    "Ceza Daireleri Başkanlar Kurulu",
    "Büyük Genel Kurulu",
]


TOOL_MANIFEST: dict[str, Any] = {
    "name": "yargitay_emsal_ara",
    "version": "0.3.0",
    "description": (
        "Yargıtay içtihat veritabanında basit ve gelişmiş (Daire, Esas/Karar No "
        "aralığı, Tarih aralığı) arama yapar; her kararı KVKK sıkı modunda "
        "anonimleştirir ve Slack/Notion/Drive için hazır yapılandırılmış JSON "
        "döndürür. Notion tablolarındaki 'Daire' ve 'Yıl' alanları doğrudan "
        "parametre olarak geçilebilir."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sorgu": {
                "type": "string",
                "description": "Serbest metin sorgu. `+kelime -hariç \"tam ifade\"` operatörlerini destekler.",
                "default": "",
            },
            "daire": {
                "type": ["string", "null"],
                "enum": [None, "", "ALL", *YARGI_DAIRELERI],
                "description": "Yargıtay dairesi. None / '' / 'ALL' tümünü ifade eder (Yargıtay API'sinde boş string ile gönderilir).",
                "default": None,
            },
            "esas_yil": {"type": ["string", "null"], "pattern": "^[0-9]{4}$"},
            "esas_ilk_sira": {"type": ["string", "null"]},
            "esas_son_sira": {"type": ["string", "null"]},
            "karar_yil": {"type": ["string", "null"], "pattern": "^[0-9]{4}$"},
            "karar_ilk_sira": {"type": ["string", "null"]},
            "karar_son_sira": {"type": ["string", "null"]},
            "baslangic_tarihi": {
                "type": ["string", "null"],
                "pattern": "^[0-9]{2}\\.[0-9]{2}\\.[0-9]{4}$",
                "description": "DD.MM.YYYY",
            },
            "bitis_tarihi": {
                "type": ["string", "null"],
                "pattern": "^[0-9]{2}\\.[0-9]{2}\\.[0-9]{4}$",
                "description": "DD.MM.YYYY",
            },
            "sayfa_boyutu": {"type": "integer", "minimum": 1, "maximum": 10, "default": 10},
            "sayfa_no": {"type": "integer", "minimum": 1, "default": 1},
            "sikilastirma": {"type": "boolean", "default": True},
        },
        "required": [],
    },
    "downstream_integrations": ["slack", "notion", "google_drive"],
}


# -----------------------------------------------------------------------------
# Türkçe regex desenleri — Sıkılaştırma modunda genişletilmiş kapsam.
# -----------------------------------------------------------------------------
TR_REGEX_DESENLERI: dict[str, re.Pattern[str]] = {
    "TC_KIMLIK": re.compile(r"\b[1-9][0-9]{10}\b"),
    "VERGI_NO": re.compile(r"\b\d{10}\b"),
    "TELEFON": re.compile(
        r"(?:\+90[\s\-]?|0)?(?:\(?5\d{2}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}"
        r"|\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2})"
    ),
    "EMAIL": re.compile(r"\b[\w.+\-]+@[\w\-]+\.[\w.\-]+\b"),
    "IBAN_TR": re.compile(r"\bTR\d{2}[\s]?(?:\d{4}[\s]?){5}\d{2}\b"),
    "KREDI_KARTI": re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b"),
    "PLAKA": re.compile(r"\b\d{2}[\s]?[A-ZÇĞİÖŞÜ]{1,3}[\s]?\d{2,4}\b"),
    "DOSYA_NO": re.compile(r"\b\d{4}/\d{1,6}\b"),
    "ADRES": re.compile(
        r"\b[\w\sÇĞİÖŞÜçğıöşü]*?(?:Mah(?:\.|allesi)|Cad(?:\.|desi)|Sok(?:\.|ak|ağı)|"
        r"Blv|Bulvar[ıi]|Apt|Daire|No[:\s]?\d+|Kat[:\s]?\d+)[\w\s\d/:.,ÇĞİÖŞÜçğıöşü\-]*",
        re.IGNORECASE,
    ),
    "POSTA_KODU": re.compile(r"\b\d{5}\b"),
    "URL": re.compile(r"https?://[^\s\]\)]+"),
    "TARIH_TAMAMI": re.compile(r"\b\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4}\b"),
}

TR_ISIM_DESENI = re.compile(
    r"\b(?:[A-ZÇĞİÖŞÜ][a-zçğıöşü]+)(?:\s+(?:[A-ZÇĞİÖŞÜ][a-zçğıöşü]+)){1,3}\b"
)

# Sıkılaştırma modunda hariç tutulan hukuk terimleri — isim deseni bunlara
# çarparsa maskelenmez (Mecellem'in glossary mantığının küçük bir yerel
# yansıması; ileride Mecellem yüklendiğinde bu liste oradan zenginleştirilir).
HUKUK_TERIM_BEYAZ_LISTE = {
    "Yargıtay", "Hukuk Genel Kurulu", "Ceza Genel Kurulu", "Daire",
    "Mahkeme", "Mahkemesi", "Anayasa", "Anayasası", "Türk", "Türkiye",
    "Cumhuriyeti", "Cumhurbaşkanı", "Cumhurbaşkanına", "Kanun", "Kanunu",
    "Madde", "Maddesi", "Esas", "Karar", "İlam", "Hüküm", "Bozma", "Onama",
    "Sözleşme", "Avrupa", "İnsan", "Hakları", "Kıdem", "Tazminat",
    "Zamanaşımı", "İş", "Kanunu",
}


# -----------------------------------------------------------------------------
# Presidio + Legal NER anonimleştirme katmanı
# -----------------------------------------------------------------------------
def _presidio_analyzer_olustur() -> AnalyzerEngine | None:
    if not PRESIDIO_MEVCUT:
        return None

    analyzer = AnalyzerEngine()

    yerli_taniyicilar = [
        ("TC_KIMLIK", TR_REGEX_DESENLERI["TC_KIMLIK"].pattern, 0.95),
        ("TR_VERGI_NO", TR_REGEX_DESENLERI["VERGI_NO"].pattern, 0.6),
        ("TR_TELEFON", TR_REGEX_DESENLERI["TELEFON"].pattern, 0.85),
        ("TR_IBAN", TR_REGEX_DESENLERI["IBAN_TR"].pattern, 0.95),
        ("TR_KREDI_KARTI", TR_REGEX_DESENLERI["KREDI_KARTI"].pattern, 0.8),
        ("TR_PLAKA", TR_REGEX_DESENLERI["PLAKA"].pattern, 0.7),
        ("TR_ADRES", TR_REGEX_DESENLERI["ADRES"].pattern, 0.6),
        ("TR_EMAIL", TR_REGEX_DESENLERI["EMAIL"].pattern, 0.9),
    ]
    for entity_adi, desen, skor in yerli_taniyicilar:
        analyzer.registry.add_recognizer(
            PatternRecognizer(
                supported_entity=entity_adi,
                patterns=[Pattern(name=entity_adi.lower(), regex=desen, score=skor)],
                supported_language="en",
            )
        )
    return analyzer


def _regex_ile_maskele(metin: str) -> str:
    sonuc = metin
    for desen in TR_REGEX_DESENLERI.values():
        sonuc = desen.sub(MASKE, sonuc)

    def _isim_degistirici(eslesme: re.Match[str]) -> str:
        token = eslesme.group(0)
        if any(terim in token for terim in HUKUK_TERIM_BEYAZ_LISTE):
            return token
        return MASKE

    return TR_ISIM_DESENI.sub(_isim_degistirici, sonuc)


def _legal_ner_ile_maskele(metin: str) -> str:
    """Mecellem / Türk Legal NER hook'u. Model yüklü değilse no-op."""
    if not (TRANSFORMERS_MEVCUT and LEGAL_NER_MODEL_ID):
        return metin
    try:
        ner = _hf_pipeline("token-classification", model=LEGAL_NER_MODEL_ID, aggregation_strategy="simple")
        entiteler = ner(metin)
        hassas_etiketler = {"PERSON", "PER", "KISI", "LOC", "LOCATION", "YER", "ADRES"}
        siralanmis = sorted(entiteler, key=lambda e: e["start"], reverse=True)
        sonuc = metin
        for e in siralanmis:
            if e.get("entity_group", "").upper() in hassas_etiketler:
                sonuc = sonuc[: e["start"]] + MASKE + sonuc[e["end"] :]
        return sonuc
    except Exception:
        return metin


def _kvkk_anonimlestir(metin: str, sikilastirma: bool = True) -> str:
    if not metin:
        return ""

    sonuc = metin
    if PRESIDIO_MEVCUT:
        analyzer = _presidio_analyzer_olustur()
        if analyzer is not None:
            anonimlestirici = AnonymizerEngine()
            varliklar = [
                "PERSON", "PHONE_NUMBER", "LOCATION", "EMAIL_ADDRESS",
                "IBAN_CODE", "CREDIT_CARD", "DATE_TIME", "URL", "IP_ADDRESS",
                "NRP", "TC_KIMLIK", "TR_VERGI_NO", "TR_TELEFON",
                "TR_IBAN", "TR_KREDI_KARTI", "TR_PLAKA", "TR_ADRES", "TR_EMAIL",
            ]
            esik = 0.3 if sikilastirma else 0.5
            tespitler = analyzer.analyze(
                text=sonuc, language="en", entities=varliklar, score_threshold=esik
            )
            anonim = anonimlestirici.anonymize(
                text=sonuc,
                analyzer_results=tespitler,
                operators={"DEFAULT": OperatorConfig("replace", {"new_value": MASKE})},
            )
            sonuc = anonim.text

    sonuc = _legal_ner_ile_maskele(sonuc)
    sonuc = _regex_ile_maskele(sonuc)
    return sonuc


# -----------------------------------------------------------------------------
# Yapılandırılmış çıktı: Slack blocks + Notion blocks hazırlayıcıları
# -----------------------------------------------------------------------------
def _ozet_uret(metin: str, sinir: int = 320) -> str:
    duz = re.sub(r"\s+", " ", metin).strip()
    if len(duz) <= sinir:
        return duz
    return duz[: sinir - 1].rsplit(" ", 1)[0] + "…"


def _slack_bloklari(karar: dict[str, Any]) -> list[dict[str, Any]]:
    baslik = f"Yargıtay {karar['daire']} • E. {karar['esas_no']} / K. {karar['karar_no']}"
    return [
        {"type": "header", "text": {"type": "plain_text", "text": baslik}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Karar Tarihi:*\n{karar.get('karar_tarihi') or '-'}"},
                {"type": "mrkdwn", "text": f"*Daire:*\n{karar.get('daire') or '-'}"},
            ],
        },
        {"type": "section", "text": {"type": "mrkdwn", "text": f"*Özet (anonim):*\n{karar['ozet']}"}},
        {
            "type": "context",
            "elements": [{"type": "mrkdwn", "text": f"<{karar['orijinal_link']}|Kaynak: Yargıtay Karar Arama>"}],
        },
    ]


def _notion_bloklari(karar: dict[str, Any]) -> list[dict[str, Any]]:
    baslik = f"Yargıtay {karar['daire']} • E. {karar['esas_no']} / K. {karar['karar_no']}"
    return [
        {
            "object": "block",
            "type": "heading_2",
            "heading_2": {"rich_text": [{"type": "text", "text": {"content": baslik}}]},
        },
        {
            "object": "block",
            "type": "paragraph",
            "paragraph": {"rich_text": [{"type": "text", "text": {"content": karar["ozet"]}}]},
        },
        {
            "object": "block",
            "type": "bookmark",
            "bookmark": {"url": karar["orijinal_link"]},
        },
    ]


# -----------------------------------------------------------------------------
# Ana tool fonksiyonu
# -----------------------------------------------------------------------------
def _daire_normalize(daire: str | None) -> str:
    """Yargıtay API'sinde 'tüm daireler' boş string ile temsil edilir.
    Kullanıcı None / '' / 'ALL' verirse boş string'e map'lenir."""
    if daire is None:
        return ""
    kirpilmis = daire.strip()
    if kirpilmis == "" or kirpilmis.upper() == "ALL":
        return ""
    if kirpilmis not in YARGI_DAIRELERI:
        raise ValueError(
            f"Geçersiz daire: {daire!r}. Geçerli değerler için YARGI_DAIRELERI listesine bak."
        )
    return kirpilmis


def emsal_getir(
    sorgu: str = "",
    *,
    daire: str | None = None,
    esas_yil: str | None = None,
    esas_ilk_sira: str | None = None,
    esas_son_sira: str | None = None,
    karar_yil: str | None = None,
    karar_ilk_sira: str | None = None,
    karar_son_sira: str | None = None,
    baslangic_tarihi: str | None = None,
    bitis_tarihi: str | None = None,
    sayfa_boyutu: int = 10,
    sayfa_no: int = 1,
    sikilastirma: bool = True,
) -> dict[str, Any]:
    """
    Yargıtay içtihat veritabanında basit veya gelişmiş arama yapar, sonuçları
    KVKK sıkı modunda anonimleştirir ve Slack/Notion-hazır structured JSON
    olarak döndürür.

    Tüm gelişmiş parametreler opsiyonel; verilmeyen alan API'ye boş geçilir.
    Tarih formatı: 'DD.MM.YYYY'. Yıl: 'YYYY'.

    Notion entegrasyonu için: Notion tablosundaki "Daire" ve "Yıl" sütunları
    doğrudan `daire` ve `karar_yil` (veya `esas_yil`) parametrelerine eşlenebilir.
    """
    zaman_damgasi = datetime.now(timezone.utc).isoformat()
    try:
        daire_normalize = _daire_normalize(daire)
    except ValueError as e:
        return {
            "tool": TOOL_MANIFEST["name"],
            "ok": False,
            "hata": str(e),
            "kayit_sayisi": 0,
            "kararlar": [],
            "meta": {
                "kaynak": "yargitay_resmi_api",
                "zaman_utc": zaman_damgasi,
            },
        }

    parametreler = {
        "arananKelime": sorgu or "",
        "birimYrgKurulDaire": daire_normalize,
        "esasYil": esas_yil or "",
        "esasIlkSiraNo": esas_ilk_sira or "",
        "esasSonSiraNo": esas_son_sira or "",
        "kararYil": karar_yil or "",
        "kararIlkSiraNo": karar_ilk_sira or "",
        "kararSonSiraNo": karar_son_sira or "",
        "baslangicTarihi": baslangic_tarihi or "",
        "bitisTarihi": bitis_tarihi or "",
        "pageSize": sayfa_boyutu,
        "pageNumber": sayfa_no,
    }

    temel_meta = {
        "kaynak": "yargitay_resmi_api",
        "sorgu": sorgu,
        "parametreler": parametreler,
        "anonimlestirme": "sıkı" if sikilastirma else "standart",
        "presidio": PRESIDIO_MEVCUT,
        "legal_ner": bool(TRANSFORMERS_MEVCUT and LEGAL_NER_MODEL_ID),
        "zaman_utc": zaman_damgasi,
    }

    if not YARGI_MCP_MEVCUT:
        return {
            "tool": TOOL_MANIFEST["name"],
            "ok": False,
            "hata": "yargi-mcp yüklü değil",
            "kayit_sayisi": 0,
            "kararlar": [],
            "meta": temel_meta,
        }

    async def _ara() -> list[dict[str, Any]]:
        istemci = YargitayOfficialApiClient()
        try:
            istek = YargitayDetailedSearchRequest(**parametreler)
            yanit = await istemci.search_detailed_decisions(istek)
            kayitlar = yanit.data.data if yanit and yanit.data else []

            cikti: list[dict[str, Any]] = []
            for entry in kayitlar:
                belge = await istemci.get_decision_document_as_markdown(entry.id)
                metin_anonim = _kvkk_anonimlestir(belge.markdown_content or "", sikilastirma=sikilastirma)
                karar = {
                    "esas_no": entry.esasNo or "",
                    "karar_no": entry.kararNo or "",
                    "daire": entry.daire or "",
                    "karar_tarihi": entry.kararTarihi or "",
                    "karar_metni_anonim": metin_anonim,
                    "ozet": _ozet_uret(metin_anonim),
                    "orijinal_link": str(entry.document_url) if entry.document_url else "",
                }
                karar["slack_blocks"] = _slack_bloklari(karar)
                karar["notion_blocks"] = _notion_bloklari(karar)
                cikti.append(karar)
            return cikti
        finally:
            await istemci.close_client_session()

    try:
        kararlar = asyncio.run(_ara())
    except Exception as e:
        return {
            "tool": TOOL_MANIFEST["name"],
            "ok": False,
            "hata": f"{type(e).__name__}: {e}",
            "kayit_sayisi": 0,
            "kararlar": [],
            "meta": temel_meta,
        }

    return {
        "tool": TOOL_MANIFEST["name"],
        "ok": True,
        "hata": None,
        "kayit_sayisi": len(kararlar),
        "kararlar": kararlar,
        "meta": temel_meta,
    }


if __name__ == "__main__":
    import logging
    logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)

    print(f"[Jussi] Presidio: {PRESIDIO_MEVCUT} | yargi-mcp: {YARGI_MCP_MEVCUT} | transformers: {TRANSFORMERS_MEVCUT}")
    print(f"[Jussi] Tool: {TOOL_MANIFEST['name']} v{TOOL_MANIFEST['version']}")
    print(f"[Jussi] {len(YARGI_DAIRELERI)} Yargıtay dairesi destekleniyor.")

    print("\n=== TEST: NOKTA ATIŞI — 9. Hukuk Dairesi, kararYil=2024 ===")
    rapor = emsal_getir(
        sorgu="kıdem tazminatı zamanaşımı",
        daire="9. Hukuk Dairesi",
        karar_yil="2024",
        sayfa_boyutu=3,
        sikilastirma=True,
    )

    print(f"OK: {rapor['ok']} | Kayıt sayısı: {rapor['kayit_sayisi']} | Hata: {rapor['hata']}")
    print(f"Parametreler: {json.dumps(rapor['meta'].get('parametreler', {}), ensure_ascii=False)}")
    for i, k in enumerate(rapor["kararlar"], 1):
        print(f"\n--- Karar #{i} ---")
        print(f"  Daire: {k['daire']}")
        print(f"  E. {k['esas_no']} / K. {k['karar_no']} ({k['karar_tarihi']})")
        print(f"  Link: {k['orijinal_link']}")
        print(f"  Özet: {k['ozet']}")
