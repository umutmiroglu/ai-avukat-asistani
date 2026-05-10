# crews/tools.py
"""
CrewAI ajanları için ChromaDB tabanlı mevzuat arama aracı.
Veritabanı ve embedding modeli tek seferinde yüklenir (singleton).
"""
from pathlib import Path
from typing import Any, Type

from pydantic import BaseModel, Field, PrivateAttr
from crewai.tools import BaseTool

CHROMA_YOLU = str(Path(__file__).parent.parent / "chroma_db")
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


class _SanitizedMCPTool(BaseTool):
    """
    MCP aracini sarer; LLM'in gonderdigi 'null' / 'NULL' string
    degerlerini None'a donusturur boylece pydantic validation hatasi olmaz.
    """
    name: str = "sanitized_mcp"
    description: str = ""
    _ic_arac: Any = PrivateAttr(default=None)

    def _run(self, **kwargs: Any) -> str:
        temiz = {
            k: v
            for k, v in kwargs.items()
            if v is not None and str(v).lower() != "null"
        }
        return self._ic_arac._run(**temiz)


def sanitize_mcp_tools(araclar: list) -> list:
    """
    yargi-mcp araclarini _SanitizedMCPTool ile sarar.
    yargilama.py / nihai.py'de agentlere vermeden once cagir.
    """
    sarili = []
    for arac in araclar:
        wrapper = _SanitizedMCPTool(
            name=arac.name,
            description=arac.description,
        )
        wrapper._ic_arac = arac
        sarili.append(wrapper)
    return sarili
