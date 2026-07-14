# tests/test_nihai.py
"""
crews/nihai.py — NihaiCrew (calistir fonksiyonu) için birim testleri.

Tüm LLM / CrewAI / MCP çağrıları mock'lanır; gerçek API isteği yapılmaz.
"""
import pytest
from unittest.mock import MagicMock, patch, call


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

def _mock_crew_factory(kickoff_return="nihai karar metni"):
    """Geçerli bir Crew mock'u döndürür."""
    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = kickoff_return
    return mock_crew


def _patch_nihai(**extra_patches):
    """
    calistir() çağırmak için gereken temel mock'ları tek seferde döndürür.
    Dönen: patch stack (context manager listesi) — doğrudan with bloğunda kullan.
    """
    patches = {
        "crews.nihai.Agent": MagicMock(),
        "crews.nihai.Task": MagicMock(),
        "crews.nihai.MevzuatAramaAraci": MagicMock(),
        "crews.nihai.sanitize_mcp_tools": MagicMock(return_value=[]),
        "crews.nihai._yargi_mcp_baglanti": MagicMock(return_value=(None, [])),
        "crews.nihai.llm_analiz": MagicMock(),
        **extra_patches,
    }
    return patches


# ---------------------------------------------------------------------------
# Test 1: Modül ve calistir() fonksiyonu yüklenebilmeli
# ---------------------------------------------------------------------------

def test_modul_yuklenebilir_ve_calistir_var():
    """crews.nihai import edilebilmeli ve calistir() fonksiyonu tanımlı olmalı."""
    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", MagicMock()), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        import crews.nihai as nihai_mod
        assert hasattr(nihai_mod, "calistir"), "calistir() fonksiyonu tanımlı olmalı"
        assert callable(nihai_mod.calistir)


# ---------------------------------------------------------------------------
# Test 2: calistir() string döndürmeli
# ---------------------------------------------------------------------------

def test_calistir_string_doner():
    """calistir() her zaman str tipinde bir değer döndürmeli."""
    mock_crew = _mock_crew_factory("Kilitlenmiş Nihai Hüküm: Dava reddedildi.")

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        sonuc = calistir(ilk_karar="Davacı talebinin kısmen kabulüne karar verildi.")
        assert isinstance(sonuc, str)
        assert len(sonuc) > 0


# ---------------------------------------------------------------------------
# Test 3: Crew 2 agent ve 3 task ile kurulmalı
# ---------------------------------------------------------------------------

def test_crew_iki_agent_uc_task_ile_kurulur():
    """
    Crew; Baş Hakim + Anti-Hakim (2 agent) ve
    taslak + itiraz + yanıt (3 task) ile başlatılmalı.
    """
    mock_crew = _mock_crew_factory()
    captured = {}

    def crew_captur(*args, **kwargs):
        captured["agents"] = kwargs.get("agents", [])
        captured["tasks"] = kwargs.get("tasks", [])
        return mock_crew

    with patch("crews.nihai.Agent", MagicMock()) as mock_agent_cls, \
         patch("crews.nihai.Task", MagicMock()) as mock_task_cls, \
         patch("crews.nihai.Crew", side_effect=crew_captur), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(ilk_karar="test karar")

    assert len(captured["agents"]) == 2, "Crew tam olarak 2 agent içermeli"
    assert len(captured["tasks"]) == 3, "Crew tam olarak 3 task içermeli"


# ---------------------------------------------------------------------------
# Test 4: inceleme_gerekce verilince nota eklenmeli
# ---------------------------------------------------------------------------

def test_inceleme_gerekce_task_description_a_eklenir():
    """
    inceleme_gerekce parametresi doluysa taslak_gorev description'ında
    'Alt Hakim Inceleme Bulgulari' notu yer almalı.
    """
    task_descriptions = []

    def task_captur(*args, **kwargs):
        desc = kwargs.get("description", "")
        task_descriptions.append(desc)
        return MagicMock()

    mock_crew = _mock_crew_factory()

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", side_effect=task_captur), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(
            ilk_karar="İlk derece kararı",
            inceleme_gerekce="Delil yetersiz, usul ihlali var.",
        )

    # İlk task (taslak_gorev) description'ı inceleme notunu içermeli
    assert len(task_descriptions) >= 1
    assert "Alt Hakim Inceleme Bulgulari" in task_descriptions[0], (
        "inceleme_gerekce verildiğinde taslak görev açıklaması bulgular notunu içermeli"
    )


# ---------------------------------------------------------------------------
# Test 5: inceleme_gerekce boşken nota EKLENMEMELİ
# ---------------------------------------------------------------------------

def test_bos_inceleme_gerekce_nota_eklemez():
    """
    inceleme_gerekce boş string olduğunda taslak_gorev description'ında
    'Alt Hakim Inceleme Bulgulari' bloğu bulunmamalı.
    """
    task_descriptions = []

    def task_captur(*args, **kwargs):
        task_descriptions.append(kwargs.get("description", ""))
        return MagicMock()

    mock_crew = _mock_crew_factory()

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", side_effect=task_captur), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(ilk_karar="İlk derece kararı", inceleme_gerekce="")

    assert len(task_descriptions) >= 1
    assert "Alt Hakim Inceleme Bulgulari" not in task_descriptions[0]


# ---------------------------------------------------------------------------
# Test 6: Dışarıdan yargi_araclar verilince MCP bağlantısı kurulmamalı
# ---------------------------------------------------------------------------

def test_dis_yargi_araclar_verilince_mcp_baglanmaz():
    """
    yargi_araclar parametresi dolu verildiğinde _yargi_mcp_baglanti()
    çağrılmamalı; varolan araçlar kullanılmalı.
    """
    mock_crew = _mock_crew_factory()
    mock_mcp_fn = MagicMock(return_value=(None, []))

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", mock_mcp_fn), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        dis_arac = MagicMock()
        calistir(ilk_karar="karar", yargi_araclar=[dis_arac])

    mock_mcp_fn.assert_not_called()


# ---------------------------------------------------------------------------
# Test 7: yargi_araclar=None olunca MCP bağlantısı kurulmalı
# ---------------------------------------------------------------------------

def test_yargi_araclar_none_ise_mcp_baglantisi_kurulur():
    """
    yargi_araclar verilmediğinde (None) _yargi_mcp_baglanti() bir kez çağrılmalı.
    """
    mock_crew = _mock_crew_factory()
    mock_mcp_fn = MagicMock(return_value=(None, []))

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", mock_mcp_fn), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(ilk_karar="karar", yargi_araclar=None)

    mock_mcp_fn.assert_called_once()


# ---------------------------------------------------------------------------
# Test 8: _risk_tieri_cikar() — geçerli çıktıyı doğru parse etmeli
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("metin,beklenen_tier,beklenen_yuzde", [
    ("RİSK TİERİ: GREEN (%75 kazanma ihtimali)", "GREEN", 75),
    ("RİSK TİERİ: YELLOW (%50 kazanma ihtimali)", "YELLOW", 50),
    ("RİSK TİERİ: RED (%20 kazanma ihtimali)", "RED", 20),
    ("RISK TIERI: GREEN (%80)", "GREEN", 80),        # ASCII varyant
    ("risk tieri: yellow (%45)", "YELLOW", 45),     # küçük harf
])
def test_risk_tieri_cikar_gecerli_cikti(metin, beklenen_tier, beklenen_yuzde):
    """_risk_tieri_cikar() GREEN/YELLOW/RED ve yüzde değerini doğru parse etmeli."""
    from crews.nihai import _risk_tieri_cikar
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == beklenen_tier
    assert sonuc["yuzde"] == beklenen_yuzde


# ---------------------------------------------------------------------------
# Test 9: _risk_tieri_cikar() — eşleşme yoksa None döndürmeli
# ---------------------------------------------------------------------------

def test_risk_tieri_cikar_eslesme_yok():
    """RİSK TİERİ kalıbı olmayan metinde tier ve yuzde None olmalı."""
    from crews.nihai import _risk_tieri_cikar
    sonuc = _risk_tieri_cikar("Herhangi bir metin, hiçbir risk bilgisi yok.")
    assert sonuc["tier"] is None
    assert sonuc["yuzde"] is None


# ---------------------------------------------------------------------------
# Test 10: allow_delegation=False zorunlu — her iki agent için
# ---------------------------------------------------------------------------

def test_agentlarda_allow_delegation_false():
    """
    Bas Hakim ve Bas Anti-Hakim agent'larının her ikisi de
    allow_delegation=False ile oluşturulmalı.
    """
    agent_kwargs_listesi = []

    def agent_captur(*args, **kwargs):
        agent_kwargs_listesi.append(kwargs)
        return MagicMock()

    mock_crew = _mock_crew_factory()

    with patch("crews.nihai.Agent", side_effect=agent_captur), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(ilk_karar="karar")

    assert len(agent_kwargs_listesi) == 2, "Tam olarak 2 agent oluşturulmalı"
    for kwargs in agent_kwargs_listesi:
        assert kwargs.get("allow_delegation") is False, (
            f"Agent '{kwargs.get('role')}' allow_delegation=False olmalı"
        )


# ---------------------------------------------------------------------------
# Test 11: Crew kickoff() çıktısı str'e dönüştürülmeli (MagicMock bile olsa)
# ---------------------------------------------------------------------------

def test_kickoff_ciktisi_str_e_donusturulur():
    """
    crew.kickoff() MagicMock nesnesi döndürse bile
    calistir() str() çağrısıyla bunu string'e çevirip döndürmeli.
    """
    magic_output = MagicMock()
    magic_output.__str__ = MagicMock(return_value="mock str çıktı")
    mock_crew = _mock_crew_factory(kickoff_return=magic_output)

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(None, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        sonuc = calistir(ilk_karar="karar metni")

    assert isinstance(sonuc, str), "calistir() her zaman str döndürmeli"


# ---------------------------------------------------------------------------
# Test 12: MCP adapter stop() — sahip olduğunda çağrılmalı, yoksa çağrılmamalı
# ---------------------------------------------------------------------------

def test_mcp_adapter_stop_sahip_degilse_cagirilmaz():
    """
    yargi_araclar dışarıdan verildiğinde (_mcp_sahip=False)
    herhangi bir adapter.stop() çağrısı yapılmamalı.
    """
    mock_crew = _mock_crew_factory()
    mock_adapter = MagicMock()

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(mock_adapter, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(ilk_karar="karar", yargi_araclar=[MagicMock()])

    mock_adapter.stop.assert_not_called()


def test_mcp_adapter_stop_sahipse_cagirilir():
    """
    yargi_araclar=None (iç bağlantı kuruldu) ve adapter döndüyse
    finally bloğunda adapter.stop() çağrılmalı.
    """
    mock_crew = _mock_crew_factory()
    mock_adapter = MagicMock()

    with patch("crews.nihai.Agent", MagicMock()), \
         patch("crews.nihai.Task", MagicMock()), \
         patch("crews.nihai.Crew", return_value=mock_crew), \
         patch("crews.nihai.MevzuatAramaAraci", MagicMock()), \
         patch("crews.nihai.sanitize_mcp_tools", MagicMock(return_value=[])), \
         patch("crews.nihai._yargi_mcp_baglanti", MagicMock(return_value=(mock_adapter, []))), \
         patch("crews.nihai.llm_analiz", MagicMock()):
        from crews.nihai import calistir
        calistir(ilk_karar="karar", yargi_araclar=None)

    mock_adapter.stop.assert_called_once()


# ---------------------------------------------------------------------------
# Test 13: Anti-Hakim heterojen jüri — farklı model ailesi kullanmalı
# ---------------------------------------------------------------------------

def test_anti_hakim_farkli_model_kullanir():
    """Anti-Hakim (llm_yazim), Baş Hakim'den (llm_analiz) FARKLI model ailesinde olmalı."""
    from crews.llms import llm_analiz, llm_yazim
    assert llm_yazim.model != llm_analiz.model
