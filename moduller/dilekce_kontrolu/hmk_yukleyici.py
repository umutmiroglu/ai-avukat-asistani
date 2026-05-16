"""
Jussi — Dilekçe Kontrolü: HMK Yükleyici

6100 sayılı HMK PDF'ini okur, her maddeyi ayrı chunk'a böler ve
ChromaDB'deki `hmk_koleksiyonu`na yükler.

Kullanım:
    python -m moduller.dilekce_kontrolu.hmk_yukleyici --pdf yolu/1_5_6100.pdf
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import chromadb
from pypdf import PdfReader

# ---------------------------------------------------------------------------
# Sabitler
# ---------------------------------------------------------------------------

KOLEKSIYON_ADI = "hmk_koleksiyonu"
KAYNAK = "HMK_6100"
CHROMA_DIZIN = Path(__file__).resolve().parents[2] / ".chromadb"

# "MADDE 1-", "MADDE 12 –", "Madde 1-" varyasyonlarını yakalar
MADDE_PATTERN = re.compile(
    r"(?:^|\n)\s*(MADDE|Madde)\s+(\d+)\s*[-–—]\s*([^\n]*)",
)

# ---------------------------------------------------------------------------
# PDF okuma
# ---------------------------------------------------------------------------

def _pdf_metni_cikart(pdf_yolu: Path) -> str:
    reader = PdfReader(str(pdf_yolu))
    parcalar: list[str] = []
    for sayfa in reader.pages:
        metin = sayfa.extract_text() or ""
        parcalar.append(metin)
    return "\n".join(parcalar)


# ---------------------------------------------------------------------------
# Madde chunk'lama
# ---------------------------------------------------------------------------

def _maddelere_bol(metin: str) -> list[dict[str, Any]]:
    eslesme_listesi = list(MADDE_PATTERN.finditer(metin))
    if not eslesme_listesi:
        return []

    chunklar: list[dict[str, Any]] = []
    for i, esleme in enumerate(eslesme_listesi):
        madde_no = int(esleme.group(2))
        baslik = esleme.group(3).strip()

        # Chunk metni: bu madde başlığından sonraki madde başlığına kadar
        baslangic = esleme.start()
        bitis = eslesme_listesi[i + 1].start() if i + 1 < len(eslesme_listesi) else len(metin)
        chunk_metin = metin[baslangic:bitis].strip()

        # Çok kısa chunk'lar (sayfa başlığı artığı vb.) atla
        if len(chunk_metin) < 30:
            continue

        chunklar.append({
            "id": f"hmk_madde_{madde_no}",
            "metin": chunk_metin,
            "madde_no": madde_no,
            "baslik": baslik or f"Madde {madde_no}",
        })

    return chunklar


# ---------------------------------------------------------------------------
# ChromaDB yükleme
# ---------------------------------------------------------------------------

def _koleksiyona_yukle(chunklar: list[dict[str, Any]]) -> int:
    istemci = chromadb.PersistentClient(path=str(CHROMA_DIZIN))
    koleksiyon = istemci.get_or_create_collection(
        name=KOLEKSIYON_ADI,
        metadata={"hnsw:space": "cosine"},
    )

    # Mevcut ID'leri kontrol et — tekrar ekleme yapma
    mevcut = set(koleksiyon.get()["ids"])
    yeni_chunklar = [c for c in chunklar if c["id"] not in mevcut]

    # Batch içi duplicate ID'leri temizle — aynı madde numarası birden fazla
    # geçiyorsa en uzun metni tutan chunk kazanır.
    tekil: dict[str, dict[str, Any]] = {}
    for c in yeni_chunklar:
        if c["id"] not in tekil or len(c["metin"]) > len(tekil[c["id"]]["metin"]):
            tekil[c["id"]] = c
    yeni_chunklar = list(tekil.values())

    if not yeni_chunklar:
        print(f"[HMK] Tüm maddeler zaten yüklü ({len(chunklar)} madde).")
        return 0

    koleksiyon.add(
        ids=[c["id"] for c in yeni_chunklar],
        documents=[c["metin"] for c in yeni_chunklar],
        metadatas=[
            {
                "madde_no": c["madde_no"],
                "baslik": c["baslik"],
                "kaynak": KAYNAK,
            }
            for c in yeni_chunklar
        ],
    )
    return len(yeni_chunklar)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="hmk_yukleyici")
    p.add_argument("--pdf", required=True, help="HMK PDF dosya yolu (1_5_6100.pdf)")
    args = p.parse_args(argv)

    pdf_yolu = Path(args.pdf)
    if not pdf_yolu.exists():
        print(f"[HMK] HATA: PDF bulunamadı → {pdf_yolu}")
        return 1

    print(f"[HMK] PDF okunuyor: {pdf_yolu.name}")
    metin = _pdf_metni_cikart(pdf_yolu)
    print(f"[HMK] Toplam karakter: {len(metin):,}")

    chunklar = _maddelere_bol(metin)
    if not chunklar:
        print("[HMK] HATA: Hiç madde bulunamadı — PDF yapısını kontrol edin.")
        return 2

    print(f"[HMK] {len(chunklar)} madde tespit edildi.")

    CHROMA_DIZIN.mkdir(parents=True, exist_ok=True)
    yuklenen = _koleksiyona_yukle(chunklar)

    if yuklenen:
        print(f"[HMK] OK — {yuklenen} madde '{KOLEKSIYON_ADI}' koleksiyonuna yüklendi.")
        print(f"[HMK] ChromaDB dizini: {CHROMA_DIZIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
