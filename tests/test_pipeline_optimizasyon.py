# tests/test_pipeline_optimizasyon.py
from unittest.mock import patch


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
