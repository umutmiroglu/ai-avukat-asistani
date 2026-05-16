"""
Jussi — Hukuki Asistan: RAG Arama

hmk_koleksiyonu ve mevzuat_koleksiyonu'nu paralel sorgular.
mevzuat_koleksiyonu yoksa sadece HMK'dan döner (graceful).

Kullanım:
    from moduller.hukuki_asistan.rag_arama import rag_ara
    sonuclar = rag_ara("kira zamanaşımı")
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb

CHROMA_DIZIN          = Path(__file__).resolve().parents[2] / ".chromadb"
HMK_KOLEKSIYON        = "hmk_koleksiyonu"
MEV_KOLEKSIYON        = "mevzuat_koleksiyonu"
METIN_MAKS_KARAKTER   = 800


def rag_ara(soru: str, n_sonuc: int = 3) -> list[dict[str, Any]]:
    """
    Her iki koleksiyondan en fazla n_sonuc kayıt döner.
    Sonuç: [{"kanun", "madde_no", "baslik", "metin"}]
    """
    istemci = chromadb.PersistentClient(path=str(CHROMA_DIZIN))
    sonuclar: list[dict[str, Any]] = []

    for koleksiyon_adi in (HMK_KOLEKSIYON, MEV_KOLEKSIYON):
        try:
            kol = istemci.get_collection(koleksiyon_adi)
        except Exception:
            continue

        sorgu = kol.query(query_texts=[soru], n_results=n_sonuc)
        belgeler = sorgu["documents"][0] if sorgu["documents"] else []
        metalar  = sorgu["metadatas"][0]  if sorgu["metadatas"] else []

        for metin, meta in zip(belgeler, metalar):
            if not metin:
                continue
            sonuclar.append({
                "kanun":    koleksiyon_adi,
                "madde_no": meta.get("madde_no", ""),
                "baslik":   meta.get("baslik", ""),
                "metin":    metin[:METIN_MAKS_KARAKTER],
            })

    return sonuclar
