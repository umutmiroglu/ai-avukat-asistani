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


# ─────────────────────────────────────────────────────────────────────────────
# Task 2: Cümle Bazlı Atıf
# ─────────────────────────────────────────────────────────────────────────────

def test_atif_haritasi_bos():
    """Marker olmayan metinde boş dict dönmeli."""
    from crews.dilekce import atif_haritasi_cikar
    sonuc = atif_haritasi_cikar("Herhangi bir metin, atıf yok.")
    assert sonuc == {}


def test_atif_haritasi_tek_marker():
    """Tek [Kaynak N, s.X] marker'ı doğru parse edilmeli."""
    from crews.dilekce import atif_haritasi_cikar
    metin = "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47]"
    sonuc = atif_haritasi_cikar(metin)
    assert "Kaynak 1, s.47" in sonuc
    assert "Tüketici iade hakkına sahiptir" in sonuc["Kaynak 1, s.47"]


def test_atif_haritasi_cok_marker():
    """Birden fazla marker ayrı ayrı kayıtlanmalı."""
    from crews.dilekce import atif_haritasi_cikar
    metin = (
        "Madde 11 uygulanır. [Kaynak 2, s.15] "
        "Ayıplı malda iade zorunludur. [Kaynak 1, s.47]"
    )
    sonuc = atif_haritasi_cikar(metin)
    assert len(sonuc) == 2
    assert "Madde 11 uygulanır" in sonuc["Kaynak 2, s.15"]
    assert "Ayıplı malda iade zorunludur" in sonuc["Kaynak 1, s.47"]


def test_atif_haritasi_marker_olmayan_cumle():
    """Marker'sız cümle dict'e eklenmemeli."""
    from crews.dilekce import atif_haritasi_cikar
    metin = "Bu cümleye marker yok. Şu cümle için kaynak var. [Kaynak 3, s.8]"
    sonuc = atif_haritasi_cikar(metin)
    assert "Bu cümleye marker yok" not in str(sonuc)
    assert "Kaynak 3, s.8" in sonuc
