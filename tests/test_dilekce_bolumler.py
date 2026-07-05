# tests/test_dilekce_bolumler.py
"""dilekce.calistir() her bölümü bağımsız crew'da koşturmalı —
tek bölümün çökmesi diğerlerini düşürmemeli."""
from unittest.mock import patch, MagicMock


def _sahte_kickoff_uret(patlayan_indeks):
    """n. çağrıda exception atan kickoff fabrikası."""
    sayac = {"n": 0}
    def kickoff(self, inputs=None):
        sayac["n"] += 1
        if sayac["n"] == patlayan_indeks:
            raise RuntimeError("Event stack depth limit (100) exceeded")
        m = MagicMock()
        m.raw = f"## BÖLÜM {sayac['n']} — TEST\nicerik {sayac['n']}"
        return m
    return kickoff, sayac


def test_uc_bolum_uc_ayri_kickoff():
    """calistir() üç ayrı Crew.kickoff çağrısı yapmalı (tek crew değil)."""
    from crewai import Crew
    kickoff, sayac = _sahte_kickoff_uret(patlayan_indeks=99)  # hiç patlamaz
    with patch.object(Crew, "kickoff", kickoff):
        from crews import dilekce
        sonuc = dilekce.calistir("dava", "karar", yargi_araclar=[])
    assert sayac["n"] == 3, f"3 bağımsız kickoff bekleniyordu, {sayac['n']} oldu"
    assert "BÖLÜM 4 — EMSAL" in sonuc  # Python bölümü her zaman eklenir


def test_ikinci_bolum_cokse_digerleri_kalir():
    """2. bölüm crash olsa bile 1. ve 3. bölümler + BÖLÜM 4 dossier'de olmalı."""
    from crewai import Crew
    kickoff, _ = _sahte_kickoff_uret(patlayan_indeks=2)
    with patch.object(Crew, "kickoff", kickoff):
        from crews import dilekce
        sonuc = dilekce.calistir("dava", "karar", yargi_araclar=[])
    assert "icerik 1" in sonuc
    assert "icerik 3" in sonuc
    assert "BÖLÜM 4 — EMSAL" in sonuc
