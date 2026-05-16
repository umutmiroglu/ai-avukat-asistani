"""
Jussi — Hukuki Asistan: Mevzuat Yükleyici

PDF kanun dosyasını madde madde böler, ChromaDB'deki
`mevzuat_koleksiyonu`na yükler.

Kullanım (CLI):
    python -m moduller.hukuki_asistan.mevzuat_yukleyici --pdf tbk.pdf --kanun "TBK"

Kullanım (import):
    from moduller.hukuki_asistan.mevzuat_yukleyici import mevzuat_yukle
    sonuc = mevzuat_yukle(Path("tbk.pdf"), "TBK")
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import chromadb
from pypdf import PdfReader

KOLEKSIYON_ADI = "mevzuat_koleksiyonu"
CHROMA_DIZIN   = Path(__file__).resolve().parents[2] / ".chromadb"
MIN_CHUNK_UZUNLUGU = 20  # HMK yükleyicide 30; genel mevzuat PDF'lerinde tire/başlık satırları daha kısa olabilir

# Tire opsiyonel — bazı kanun PDF'lerinde madde numarasından sonra tire yok
MADDE_PATTERN = re.compile(
    r"(?:^|\n)\s*(MADDE|Madde)\s+(\d+)\s*[-–—]?\s*([^\n]*)",
)


def _pdf_metni_cikart(pdf_yolu: Path) -> str:
    reader = PdfReader(str(pdf_yolu))
    return "\n".join(sayfa.extract_text() or "" for sayfa in reader.pages)


def _maddelere_bol(metin: str, kanun_adi: str) -> list[dict[str, Any]]:
    eslesmeler = list(MADDE_PATTERN.finditer(metin))
    if not eslesmeler:
        return []

    chunklar: list[dict[str, Any]] = []
    for i, esleme in enumerate(eslesmeler):
        madde_no = int(esleme.group(2))
        baslik   = esleme.group(3).strip()
        baslangic = esleme.start()
        bitis     = eslesmeler[i + 1].start() if i + 1 < len(eslesmeler) else len(metin)
        chunk_metin = metin[baslangic:bitis].strip()

        if len(chunk_metin) < MIN_CHUNK_UZUNLUGU:
            continue

        chunklar.append({
            "id":       f"{kanun_adi}_madde_{madde_no}",
            "kanun":    kanun_adi,
            "madde_no": madde_no,
            "baslik":   baslik or f"Madde {madde_no}",
            "metin":    chunk_metin,
        })
    return chunklar


def _koleksiyona_yukle(chunklar: list[dict[str, Any]]) -> int:
    istemci = chromadb.PersistentClient(path=str(CHROMA_DIZIN))
    kol = istemci.get_or_create_collection(
        name=KOLEKSIYON_ADI,
        metadata={"hnsw:space": "cosine"},
    )

    mevcut = set(kol.get()["ids"])
    yeni = [c for c in chunklar if c["id"] not in mevcut]

    # Duplicate guard: aynı id için en uzun metin kazanır
    tekil: dict[str, dict[str, Any]] = {}
    for c in yeni:
        if c["id"] not in tekil or len(c["metin"]) > len(tekil[c["id"]]["metin"]):
            tekil[c["id"]] = c
    yeni = list(tekil.values())

    if not yeni:
        return 0

    kol.add(
        ids=[c["id"] for c in yeni],
        documents=[c["metin"] for c in yeni],
        metadatas=[
            {"kanun": c["kanun"], "madde_no": c["madde_no"], "baslik": c["baslik"]}
            for c in yeni
        ],
    )
    return len(yeni)


def mevzuat_yukle(pdf_yolu: Path, kanun_adi: str) -> dict[str, Any]:
    """Ana fonksiyon — API endpoint tarafından da çağrılır."""
    if not pdf_yolu.exists():
        return {"ok": False, "hata": f"PDF bulunamadı: {pdf_yolu}"}
    try:
        metin    = _pdf_metni_cikart(pdf_yolu)
        chunklar = _maddelere_bol(metin, kanun_adi)
        if not chunklar:
            return {"ok": False, "hata": "Hiç madde bulunamadı — PDF yapısını kontrol edin."}
        CHROMA_DIZIN.mkdir(parents=True, exist_ok=True)
        yuklenen = _koleksiyona_yukle(chunklar)
        return {"ok": True, "eklenen_madde_sayisi": yuklenen, "koleksiyon": KOLEKSIYON_ADI}
    except Exception as exc:
        return {"ok": False, "hata": f"PDF_OKUNAMADI: {exc}"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mevzuat_yukleyici")
    p.add_argument("--pdf",   required=True, help="Kanun PDF dosya yolu")
    p.add_argument("--kanun", required=True, help="Kanun adı (örn. TBK, TMK, TCK)")
    args = p.parse_args(argv)

    print(f"[Mevzuat] PDF okunuyor: {args.pdf}  |  Kanun: {args.kanun}")
    sonuc = mevzuat_yukle(Path(args.pdf), args.kanun)
    if sonuc["ok"]:
        print(f"[Mevzuat] OK — {sonuc['eklenen_madde_sayisi']} madde '{sonuc['koleksiyon']}'a yüklendi.")
        return 0
    print(f"[Mevzuat] HATA: {sonuc['hata']}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
