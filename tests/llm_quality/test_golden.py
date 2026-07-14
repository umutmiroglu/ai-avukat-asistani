# tests/llm_quality/test_golden.py
"""
Golden-case kalite kapisi — Gorev 3 (konsey iyilestirme plani).

BU TESTLER GERCEK LLM CAGRISI YAPAR (Together AI, gercek maliyet).
Varsayilan `pytest tests/` kosumunda ATLANIR (pytest.ini: addopts = -m "not llm_quality").

Manuel calistirma:
    python -X utf8 -m pytest tests/llm_quality/ -m llm_quality -v
    python -X utf8 -m pytest tests/llm_quality/ -m llm_quality -k ise_iade -q
"""
from pathlib import Path

import pytest
import yaml

from router import Router
from crews.nihai import _risk_tieri_cikar
from app import _bolumler_ayir

_YAML_PATH = Path(__file__).parent / "golden_cases.yaml"


def _vakalari_yukle() -> list[dict]:
    with open(_YAML_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


_VAKALAR = _vakalari_yukle()
_IDS = [v["id"] for v in _VAKALAR]


pytestmark = pytest.mark.llm_quality


@pytest.mark.timeout(1800)
@pytest.mark.parametrize("vaka", _VAKALAR, ids=_IDS)
def test_golden_case(vaka):
    dava_metni = vaka["dava"]
    beklenen = vaka["beklenen"]

    mesajlar: list[str] = []
    router = Router()
    dossier = router.kickoff(
        dava_metni,
        kullanici_onayi=True,
        adim_callback=mesajlar.append,
    )

    assert isinstance(dossier, str) and dossier.strip(), (
        f"[{vaka['id']}] dossier bos donmemeli"
    )

    # (a) 4 bolum var
    bolumler = _bolumler_ayir(dossier)
    assert {"analiz", "dilekce", "strateji", "emsal"} <= set(bolumler.keys())
    dolu_bolum_sayisi = sum(1 for metin in bolumler.values() if metin.strip())
    assert dolu_bolum_sayisi >= 3, (
        f"[{vaka['id']}] en az 3 bolum dolu olmali, dolu olanlar: "
        f"{[k for k, v in bolumler.items() if v.strip()]}"
    )

    # (e) _risk_tieri_cikar None donmuyor — callback mesajlarindan cikar
    #     (router.kickoff icinde risk tieri sadece adim_callback'e "Risk Seviyesi: X (%Y)"
    #     seklinde yazilir, dossier stringine degil — bkz. app.py process_job)
    tum_mesajlar = "\n".join(mesajlar)
    risk = _risk_tieri_cikar(tum_mesajlar)
    assert risk["tier"] is not None, (
        f"[{vaka['id']}] risk tieri callback mesajlarindan cikarilamadi: {mesajlar!r}"
    )

    # (b) risk tier beklenen kumede
    assert risk["tier"] in beklenen["risk_tier"], (
        f"[{vaka['id']}] risk tier {risk['tier']!r} beklenen kumede degil: "
        f"{beklenen['risk_tier']!r}"
    )

    # (c) kavramlarin en az 3'u geciyor (case-insensitive)
    dossier_lower = dossier.lower()
    gecen_kavramlar = [
        kavram for kavram in beklenen["gecmesi_gereken_kavramlar"]
        if kavram.lower() in dossier_lower
    ]
    assert len(gecen_kavramlar) >= 3, (
        f"[{vaka['id']}] en az 3 kavram beklenirdi, gecen: {gecen_kavramlar!r} "
        f"(beklenen tam liste: {beklenen['gecmesi_gereken_kavramlar']!r})"
    )

    # (d) yasaklı kavramlar hicbiri gecmiyor
    sizan_kavramlar = [
        kavram for kavram in beklenen["gecmemesi_gerekenler"]
        if kavram.lower() in dossier_lower
    ]
    assert not sizan_kavramlar, (
        f"[{vaka['id']}] alakasiz kavram(lar) sizdi: {sizan_kavramlar!r}"
    )
