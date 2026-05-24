# veri_yukleyici.py
"""
Tek seferlik çalıştırılır.
mevzuat/ altındaki tüm PDF dosyalarını okur, parçalar
ve yerel ChromaDB'ye kaydeder.

Kullanim:
    python veri_yukleyici.py
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # .env'i CHROMA_YOLU set edilmeden önce yükle

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MEVZUAT_DIZINI = Path(__file__).parent / "mevzuat"
# CHROMA_PATH env değişkeni ile override edilebilir — Windows'ta
# non-ASCII path (ı, ş, ü vb.) Rust backend'de HNSW index yazamaz.
CHROMA_YOLU = os.environ.get(
    "CHROMA_PATH",
    str(Path(__file__).parent / "chroma_db"),
)
EMBEDDING_MODELI = "all-MiniLM-L6-v2"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def pdf_listesi() -> list[Path]:
    """mevzuat/ altındaki tüm .pdf dosyalarını döndürür."""
    return sorted(MEVZUAT_DIZINI.rglob("*.pdf"))


def yukle():
    from langchain_community.document_loaders import PyPDFLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_chroma import Chroma

    pdf_dosyalari = pdf_listesi()
    if not pdf_dosyalari:
        raise FileNotFoundError(
            f"'{MEVZUAT_DIZINI}' altında hiç PDF bulunamadı.\n"
            "PDF dosyalarını mevzuat/<dal>/ klasörlerine koyun."
        )

    print(f"\nBulunan PDF'ler ({len(pdf_dosyalari)} adet):")
    for p in pdf_dosyalari:
        mb = p.stat().st_size / 1024 / 1024
        print(f"  {p.relative_to(Path(__file__).parent)}  ({mb:.1f} MB)")

    print(f"\n[Adım 1/{len(pdf_dosyalari)+2}] Embedding modeli yükleniyor: {EMBEDDING_MODELI}")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODELI)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )

    tum_parcalar = []
    for idx, pdf_yolu in enumerate(pdf_dosyalari, start=1):
        print(f"\n[Adım {idx+1}/{len(pdf_dosyalari)+2}] Okunuyor: {pdf_yolu.name}")
        loader = PyPDFLoader(str(pdf_yolu))
        sayfalar = loader.load()
        print(f"  {len(sayfalar)} sayfa yüklendi.")

        parcalar = splitter.split_documents(sayfalar)
        print(f"  {len(parcalar)} parçaya bölündü.")

        # Her parçaya kaynak dosya adını metadata olarak ekle
        for p in parcalar:
            p.metadata["kaynak"] = pdf_yolu.name
            p.metadata["dal"] = pdf_yolu.parent.name  # örn: "tuketici"

        tum_parcalar.extend(parcalar)

    print(f"\nToplam {len(tum_parcalar)} parça ChromaDB'ye kaydediliyor: {CHROMA_YOLU}")
    print("(Bu işlem büyük dosyalar için birkaç dakika sürebilir...)")

    # Tek Chroma instance — tüm batch'ler aynı bağlantıdan gider.
    # Her batch'te yeni instance açmak HNSW reader tutarsızlığına yol açar.
    BATCH = 500
    db = None
    for i in range(0, len(tum_parcalar), BATCH):
        batch = tum_parcalar[i:i + BATCH]
        if db is None:
            db = Chroma.from_documents(
                documents=batch,
                embedding=embeddings,
                persist_directory=CHROMA_YOLU,
            )
        else:
            db.add_documents(batch)
        print(f"  {min(i + BATCH, len(tum_parcalar))}/{len(tum_parcalar)} parça kaydedildi.")

    print("\nVeritabanı hazır. Artık 'python council.py' çalıştırabilirsiniz.")


if __name__ == "__main__":
    yukle()
