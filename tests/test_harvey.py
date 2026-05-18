# tests/test_harvey.py — Harvey taklit özellikleri backend testleri
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import pytest


def test_hybrid_arac_import():
    """HybridMevzuatAramaAraci import edilebilmeli."""
    from crews.tools import HybridMevzuatAramaAraci
    arac = HybridMevzuatAramaAraci()
    assert arac.name == "HybridMevzuatAramaAraci"


def test_rrf_fusion_bos():
    """Boş listelerle RRF hata vermemeli, boş liste dönmeli."""
    from crews.tools import _rrf_fusion
    sonuc = _rrf_fusion([], [], k=60)
    assert sonuc == []


def test_rrf_fusion_siralama():
    """RRF tüm doc_id'leri döndürmeli."""
    from crews.tools import _rrf_fusion
    dense  = ["doc_a", "doc_b", "doc_c"]
    sparse = ["doc_b", "doc_a", "doc_c"]
    sonuc  = _rrf_fusion(dense, sparse, k=60)
    assert set(sonuc) == {"doc_a", "doc_b", "doc_c"}
    assert len(sonuc) == 3
