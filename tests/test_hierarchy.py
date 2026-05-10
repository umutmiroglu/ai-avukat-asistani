# tests/test_hierarchy.py
import yaml
from pathlib import Path

YAML_PATH = Path(__file__).parent.parent / "config" / "hierarchy.yaml"


def load():
    with open(YAML_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_yaml_yuklenir():
    data = load()
    assert "dallar" in data


def test_en_az_iki_dal_var():
    data = load()
    assert len(data["dallar"]) >= 2


def test_her_dalin_alt_hakim_ve_alt_dallari_var():
    data = load()
    for dal_key, dal in data["dallar"].items():
        assert "alt_hakim" in dal, f"{dal_key}: alt_hakim eksik"
        assert "alt_dallar" in dal, f"{dal_key}: alt_dallar eksik"
        assert len(dal["alt_dallar"]) >= 1


def test_her_alt_dalin_zorunlu_alanlari_var():
    data = load()
    for dal_key, dal in data["dallar"].items():
        for alt_key, alt in dal["alt_dallar"].items():
            assert "ilk_derece_hakim" in alt, f"{dal_key}.{alt_key}: ilk_derece_hakim eksik"
            assert "ilgili_kanunlar" in alt, f"{dal_key}.{alt_key}: ilgili_kanunlar eksik"
            assert isinstance(alt["ilgili_kanunlar"], list)
