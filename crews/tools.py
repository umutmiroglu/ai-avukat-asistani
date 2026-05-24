# crews/tools.py
"""
CrewAI ajanları için ChromaDB tabanlı mevzuat arama aracı.
Veritabanı ve embedding modeli tek seferinde yüklenir (singleton).
"""
import os
from pathlib import Path
from typing import Type

from pydantic import BaseModel, Field
from crewai.tools import BaseTool

# CHROMA_PATH env değişkeni ile override edilebilir — Windows'ta
# non-ASCII path (ı, ş, ü vb.) Rust backend'de HNSW index yazamaz.
CHROMA_YOLU = os.environ.get(
    "CHROMA_PATH",
    str(Path(__file__).parent.parent / "chroma_db"),
)
EMBEDDING_MODELI = "all-MiniLM-L6-v2"
SONUC_SAYISI = 3

# Singleton — model ve DB yalnizca bir kez yuklenir
_embeddings = None
_db = None


def _get_db():
    global _embeddings, _db
    if _db is None:
        from langchain_huggingface import HuggingFaceEmbeddings
        from langchain_chroma import Chroma

        _embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODELI)
        _db = Chroma(
            persist_directory=CHROMA_YOLU,
            embedding_function=_embeddings,
        )
    return _db


class AramaGirdi(BaseModel):
    sorgu: str = Field(..., description="Aranacak hukuki konu, madde veya soru")


class MevzuatAramaAraci(BaseTool):
    name: str = "MevzuatAramaAraci"
    description: str = (
        "Turk hukuku veritabaninda anlamsal arama yapar. "
        "Hukuki bir konu, kanun maddesi veya soru girerek "
        "ilgili en alakali kanun metinlerini ve paragraflarini dondurur. "
        "Arguman veya karar uretmeden once bu aracla arama yap."
    )
    args_schema: Type[BaseModel] = AramaGirdi

    def _run(self, sorgu: str) -> str:
        try:
            db = _get_db()
            docs = db.similarity_search(sorgu, k=SONUC_SAYISI)
        except Exception as hata:
            # ChromaDB index bozuksa agent'i cokertme; devam etsin
            print(f"[MevzuatAramaAraci HATA] {hata}")
            return (
                "Mevzuat veritabani su an kullanilamiyor. "
                "Bildigin kanun maddelerini kullanarak devam et; "
                "madde numaralarini dogru yazdigina emin ol."
            )

        if not docs:
            return "Veritabaninda ilgili icerik bulunamadi."

        parcalar = []
        for i, doc in enumerate(docs, 1):
            sayfa = doc.metadata.get("page", "?")
            parcalar.append(f"[Kaynak {i} — Sayfa {sayfa}]\n{doc.page_content}")

        return "\n\n---\n\n".join(parcalar)


def sanitize_mcp_tools(araclar: list) -> list:
    """
    MCP araclarini guvenli hale getirir:
    - LLM'in gonderdigi 'null'/'NULL' string degerlerini temizler
    - Tum istisnalari yakalar — CrewAI event stack tasmasini engeller
    - args_schema'yi degistirmez; LLM dogru arguman adlarini gormeye devam eder

    Orijinal arac ornegi uzerinde run()'u patch eder (sarmalama yerine).
    yargilama.py / nihai.py'de agentlere vermeden once cagir.
    """

    def _guvenli_run_factory(orijinal_run, arac_adi: str):
        """Bound method'u sarar; null temizleme + istisna yakalama ekler."""
        def _guvenli_run(**kwargs):
            temiz = {
                k: v
                for k, v in kwargs.items()
                if v is not None and str(v).strip().lower() not in ("null", "none", "")
            }
            try:
                return orijinal_run(**temiz)
            except Exception as hata:
                print(f"[MCP Arac HATA — {arac_adi}] {hata}")
                return (
                    f"'{arac_adi}' araci su an kullanilamiyor ({type(hata).__name__}). "
                    "MevzuatAramaAraci ile devam et."
                )
        return _guvenli_run

    sarili = []
    for arac in araclar:
        # orijinal bound method'u yakala, sonra instance attribute olarak yaz
        orijinal = arac._run
        # object.__setattr__ Pydantic'in __setattr__ validasyonunu atlar
        object.__setattr__(arac, "_run", _guvenli_run_factory(orijinal, arac.name))
        sarili.append(arac)
    return sarili


# ─────────────────────────────────────────────────────────────────────────────
# Hybrid RAG — Dense (ChromaDB) + Sparse (BM25) + RRF Fusion
# Harvey AI'ın "hybrid retrieval: dense + sparse" özelliğinin Jussi portu.
# ─────────────────────────────────────────────────────────────────────────────

_bm25_indeks = None
_bm25_belgeler = None


def _get_bm25():
    """ChromaDB'deki tüm chunk'ları çekerek BM25 indeksini kurar (lazy, singleton)."""
    global _bm25_indeks, _bm25_belgeler
    if _bm25_indeks is None:
        try:
            from rank_bm25 import BM25Okapi
            db = _get_db()
            koleksiyon = db._collection
            sonuclar = koleksiyon.get(include=["documents", "metadatas"])
            icerikler = sonuclar.get("documents") or []
            metalar = sonuclar.get("metadatas") or [{}] * len(icerikler)
            _bm25_belgeler = list(zip(icerikler, metalar))
            tokenize_edilmis = [ic.lower().split() for ic in icerikler]
            _bm25_indeks = BM25Okapi(tokenize_edilmis)
            print(f"[BM25] {len(icerikler)} chunk indekslendi.")
        except Exception as hata:
            print(f"[BM25 HATA] BM25 indeksi kurulamadı: {hata}")
            _bm25_indeks = None
            _bm25_belgeler = []
    return _bm25_indeks, _bm25_belgeler


def _rrf_fusion(dense_ids: list, sparse_ids: list, k: int = 60) -> list:
    """
    Reciprocal Rank Fusion: iki sıralı listeyi birleştirir.
    Döndürür: birleşik id listesi, skordan yüksek→düşük sıralı.
    """
    skorlar: dict[str, float] = {}
    for sira, doc_id in enumerate(dense_ids):
        skorlar[doc_id] = skorlar.get(doc_id, 0.0) + 1.0 / (k + sira + 1)
    for sira, doc_id in enumerate(sparse_ids):
        skorlar[doc_id] = skorlar.get(doc_id, 0.0) + 1.0 / (k + sira + 1)
    return sorted(skorlar, key=lambda x: skorlar[x], reverse=True)


class HybridAramaGirdi(BaseModel):
    sorgu: str = Field(..., description="Aranacak hukuki konu, madde veya soru")


class HybridMevzuatAramaAraci(BaseTool):
    """
    Dense (ChromaDB semantic) + Sparse (BM25 keyword) hybrid arama.
    Harvey AI'ın hybrid retrieval mimarisinin Jussi portu.
    """
    name: str = "HybridMevzuatAramaAraci"
    description: str = (
        "Türk hukuku veritabanında hibrit arama yapar (anlam + anahtar kelime). "
        "Kanun maddesi numarası veya hukuki kavram ile arama yaparken "
        "daha isabetli sonuç verir. Argüman veya karar üretmeden önce kullan."
    )
    args_schema: Type[BaseModel] = HybridAramaGirdi

    def _run(self, sorgu: str) -> str:
        try:
            db = _get_db()
            dense_docs = db.similarity_search(sorgu, k=SONUC_SAYISI * 2)
            dense_ids = [str(i) for i in range(len(dense_docs))]
            dense_map = {str(i): doc for i, doc in enumerate(dense_docs)}

            bm25, belgeler = _get_bm25()
            tokenize_sorgu = sorgu.lower().split()
            bm25_skorlar = bm25.get_scores(tokenize_sorgu)
            sparse_sirali = sorted(
                range(len(bm25_skorlar)),
                key=lambda i: bm25_skorlar[i],
                reverse=True,
            )[: SONUC_SAYISI * 2]
            sparse_ids = [f"bm25_{i}" for i in sparse_sirali]
            sparse_map = {f"bm25_{i}": belgeler[i] for i in sparse_sirali}

            birlesik = _rrf_fusion(dense_ids, sparse_ids, k=60)

            parcalar = []
            eklendi = set()
            for doc_id in birlesik:
                if len(parcalar) >= SONUC_SAYISI:
                    break
                if doc_id in dense_map:
                    doc = dense_map[doc_id]
                    anahtar = doc.page_content[:80]
                    if anahtar not in eklendi:
                        sayfa = doc.metadata.get("page", "?")
                        parcalar.append(
                            f"[Kaynak {len(parcalar)+1} — Sayfa {sayfa}]\n"
                            f"{doc.page_content}"
                        )
                        eklendi.add(anahtar)
                elif doc_id in sparse_map:
                    icerik, meta = sparse_map[doc_id]
                    anahtar = icerik[:80]
                    if anahtar not in eklendi:
                        sayfa = meta.get("page", "?")
                        parcalar.append(
                            f"[Kaynak {len(parcalar)+1} — Sayfa {sayfa}]\n"
                            f"{icerik}"
                        )
                        eklendi.add(anahtar)

            if not parcalar:
                return "Veritabanında ilgili içerik bulunamadı."

            return "\n\n---\n\n".join(parcalar)

        except Exception as hata:
            print(f"[HybridMevzuatAramaAraci HATA] {hata}")
            return (
                "Hibrit mevzuat araması şu an kullanılamıyor. "
                "Bildiğin kanun maddelerini kullanarak devam et."
            )
