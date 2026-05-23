"""
belge_rag.py — B11: Belge başına ChromaDB indeksleme + RAG sorgusu.

Akış:
  belge_indeksle(belge_id, pdf_yolu)  →  PDF parse → chunk → embed → ChromaDB
  belge_sorgula(belge_id, soru)       →  sorgu embed → ChromaDB top-k
  belge_indeksli_mi(belge_id)         →  koleksiyon var mı?
  belge_indeks_sil(belge_id)          →  koleksiyonu temizle
"""
import logging

import chromadb
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

_embed_model = None
_chroma_client = None


def _get_embed() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embed_model


def _get_client() -> chromadb.ClientAPI:
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path="./chroma_db")
    return _chroma_client


def _koleksiyon_adi(belge_id: str) -> str:
    return "belge_" + belge_id.replace("-", "_")


def _metni_parcala(metin: str, boyut: int = 600, overlap: int = 80) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(metin):
        chunk = metin[start : start + boyut].strip()
        if chunk:
            chunks.append(chunk)
        start += boyut - overlap
    return chunks


def belge_indeksle(belge_id: str, pdf_yolu: str) -> int:
    """PDF'i parse edip ChromaDB'ye yükler; chunk sayısını döner."""
    from pypdf import PdfReader

    reader = PdfReader(pdf_yolu)
    metin = "\n".join(p.extract_text() or "" for p in reader.pages)
    chunks = _metni_parcala(metin)
    if not chunks:
        return 0

    client = _get_client()
    embed = _get_embed()
    col_adi = _koleksiyon_adi(belge_id)

    try:
        client.delete_collection(col_adi)
    except Exception:
        logger.debug("Koleksiyon silinemedi (mevcut değil olabilir): %s", col_adi)

    col = client.create_collection(col_adi)
    embeddings = embed.encode(chunks, show_progress_bar=False).tolist()
    col.add(
        documents=chunks,
        embeddings=embeddings,
        ids=[f"c{i}" for i in range(len(chunks))],
    )
    return len(chunks)


def belge_sorgula(belge_id: str, soru: str, top_k: int = 5) -> list[str]:
    """Soruyla ilgili chunk'ları ChromaDB'den çeker."""
    client = _get_client()
    embed = _get_embed()
    col_adi = _koleksiyon_adi(belge_id)
    try:
        col = client.get_collection(col_adi)
    except Exception:
        logger.warning("ChromaDB koleksiyon bulunamadı: %s", col_adi)
        return []
    n = min(top_k, col.count())
    if n == 0:
        return []
    sonuc = col.query(
        query_embeddings=embed.encode([soru], show_progress_bar=False).tolist(),
        n_results=n,
    )
    return sonuc["documents"][0] if sonuc["documents"] else []


def belge_indeksli_mi(belge_id: str) -> bool:
    try:
        col = _get_client().get_collection(_koleksiyon_adi(belge_id))
        return col.count() > 0
    except Exception:
        logger.debug("belge_indeksli_mi: koleksiyon yok veya hata: %s", belge_id)
        return False


def belge_indeks_sil(belge_id: str) -> None:
    try:
        _get_client().delete_collection(_koleksiyon_adi(belge_id))
    except Exception:
        logger.warning("belge_indeks_sil: koleksiyon silinemedi: %s", belge_id)


def get_belge_chunks(belge_id: str, max_chunks: int = 15) -> list[str]:
    """ChromaDB'den temsili chunk'lar döner (B12 analiz için)."""
    col_adi = _koleksiyon_adi(belge_id)
    try:
        col = _get_client().get_collection(col_adi)
        result = col.get(include=["documents"])
        docs: list[str] = result["documents"] or []
        if len(docs) <= max_chunks:
            return docs
        step = len(docs) / max_chunks
        return [docs[int(i * step)] for i in range(max_chunks)]
    except Exception:
        logger.warning("get_belge_chunks: chunk alınamadı: %s", belge_id)
        return []
