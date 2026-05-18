# tests/test_pipeline_optimizasyon.py
from unittest.mock import MagicMock, patch


def test_yaml_bir_kez_yuklenir():
    """YAML dosyası birden fazla fonksiyon çağrısında yalnızca bir kez okunmalı."""
    import crews.rotalama_bas as rb

    # lru_cache'i temizle
    if hasattr(rb, "_yaml_yukle") and hasattr(rb._yaml_yukle, "cache_clear"):
        rb._yaml_yukle.cache_clear()

    with patch("builtins.open", wraps=open) as mock_open:
        rb._dal_listesi()
        rb._dal_listesi()
        rb._gecerli_dallar()
        yaml_acimlari = [c for c in mock_open.call_args_list
                         if "hierarchy.yaml" in str(c)]
        assert len(yaml_acimlari) <= 1, (
            f"YAML {len(yaml_acimlari)} kez açıldı, beklenen: 1"
        )


def test_alt_yaml_bir_kez_yuklenir():
    """rotalama_alt.py de YAML'ı bir kez okumalı."""
    import crews.rotalama_alt as ra

    if hasattr(ra, "_yaml_yukle") and hasattr(ra._yaml_yukle, "cache_clear"):
        ra._yaml_yukle.cache_clear()

    with patch("builtins.open", wraps=open) as mock_open:
        ra._alt_dal_listesi("tuketici")
        ra._alt_dal_listesi("tuketici")
        ra._gecerli_alt_dallar("tuketici")
        yaml_acimlari = [c for c in mock_open.call_args_list
                         if "hierarchy.yaml" in str(c)]
        assert len(yaml_acimlari) <= 1, (
            f"YAML {len(yaml_acimlari)} kez açıldı, beklenen: 1"
        )


def test_yargilama_calistir_dis_yargi_araclar_kabul_eder():
    """yargilama.calistir() yargi_araclar parametresini kabul etmeli."""
    import inspect
    import crews.yargilama as yarg
    sig = inspect.signature(yarg.calistir)
    assert "yargi_araclar" in sig.parameters, "yargi_araclar parametresi eksik"


def test_nihai_calistir_dis_yargi_araclar_kabul_eder():
    """nihai.calistir() yargi_araclar parametresini kabul etmeli."""
    import inspect
    import crews.nihai as nihai
    sig = inspect.signature(nihai.calistir)
    assert "yargi_araclar" in sig.parameters, "yargi_araclar parametresi eksik"


def test_dilekce_calistir_dis_yargi_araclar_kabul_eder():
    """dilekce.calistir() yargi_araclar parametresini kabul etmeli."""
    import inspect
    import crews.dilekce as dilekce
    sig = inspect.signature(dilekce.calistir)
    assert "yargi_araclar" in sig.parameters, "yargi_araclar parametresi eksik"
