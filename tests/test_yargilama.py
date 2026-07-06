# tests/test_yargilama.py
"""
crews/yargilama.py — YargilamaCrew calistir() fonksiyonu birim testleri.

Test edilen:
  - Modül import edilebilirliği
  - calistir() temel argüman akışı
  - Dönüş değeri tipi (str)
  - inceleme_gerekce parametresi prompt'a dahil ediliyor mu
  - yargi_araclar parametresi aktarıldığında MCP bağlantısı kurulmuyor
  - yargi_araclar=None olduğunda kendi MCP bağlantısını kuruyor
  - _risk_tieri_cikar() yardımcı fonksiyonu doğru çalışıyor

LLM ve CrewAI çağrıları mock'lanır — gerçek API çağrısı yapılmaz.
"""

import sys
import pytest
from unittest.mock import MagicMock, patch, call


# ---------------------------------------------------------------------------
# Yardımcı — standart mock'lar
# ---------------------------------------------------------------------------

def _mock_crew_donusu(metin="Hüküm: Davanın kabulüne. RİSK TİERİ: GREEN (%75 kazanma ihtimali)"):
    """Crew.kickoff() dönüşünü simüle eden string-benzeri MagicMock."""
    mock_sonuc = MagicMock()
    mock_sonuc.__str__ = lambda self: metin
    return mock_sonuc


def _patch_yargilama():
    """
    yargilama.py'nin dışa bağımlılıklarını patch'leyen ortak context manager listesi.
    Kullanım: with patch(...), patch(...): şeklinde çağrı yerinde açılır.
    """
    return [
        patch("crews.yargilama.Agent", MagicMock()),
        patch("crews.yargilama.Task", MagicMock()),
        patch("crews.yargilama.llm_analiz", MagicMock()),
        patch("crews.yargilama.MevzuatAramaAraci", MagicMock()),
        patch("crews.yargilama.sanitize_mcp_tools", return_value=[]),
        patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])),
    ]


# ---------------------------------------------------------------------------
# Test 1: Modül import edilebilmeli
# ---------------------------------------------------------------------------

class TestModulImport:

    def test_modul_yuklenebilir(self):
        """crews/yargilama.py import edilebilmeli ve calistir fonksiyonuna sahip olmalı."""
        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            import crews.yargilama
            assert hasattr(crews.yargilama, "calistir")

    def test_risk_tieri_cikar_fonksiyonu_mevcut(self):
        """_risk_tieri_cikar() fonksiyonu modülde tanımlı olmalı."""
        import crews.yargilama
        assert hasattr(crews.yargilama, "_risk_tieri_cikar")


# ---------------------------------------------------------------------------
# Test 2: calistir() string dönmeli
# ---------------------------------------------------------------------------

class TestCalistirDonusTipi:

    def test_calistir_string_doner(self):
        """calistir() çağrısı string döndürmeli."""
        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            sonuc = calistir(
                dava_metni="Davacı 5.000 TRY iade talep ediyor.",
                ilk_derece_hakim_isim="Ankara 1. Tüketici Mahkemesi Hakimi",
                kanunlar=["6502 sayılı Tüketicinin Korunması Hakkında Kanun"],
            )
        assert isinstance(sonuc, str)

    def test_calistir_bos_olmayan_cikti(self):
        """calistir() boş string döndürmemeli."""
        beklenen_metin = "Hüküm: Davanın kabulüne karar verildi."
        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu(beklenen_metin)

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            sonuc = calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
            )
        assert len(sonuc) > 0


# ---------------------------------------------------------------------------
# Test 3: inceleme_gerekce parametresi prompt'a dahil ediliyor mu
# ---------------------------------------------------------------------------

class TestIncelemeGerekce:

    def test_inceleme_gerekce_boz_notu_olusturur(self):
        """
        inceleme_gerekce doluysa boz_notu oluşturulur ve Task description'larından
        birine dahil edilmesi beklenir. Task çağrılarını capture edip kontrol ederiz.
        """
        task_descriptions = []

        def _task_spy(**kwargs):
            desc = kwargs.get("description", "")
            task_descriptions.append(desc)
            return MagicMock()

        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", side_effect=_task_spy), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
                inceleme_gerekce="Delil yetersiz, gerekçe eksik.",
            )

        # Son task (ilk_karar) description'ında boz notunun izleri olmalı
        son_desc = task_descriptions[-1] if task_descriptions else ""
        assert "Bozulma" in son_desc or "boz" in son_desc.lower() or \
               "Onceki Karar" in son_desc or "onceki karar" in son_desc.lower() or \
               "sorunlari" in son_desc.lower(), \
            f"inceleme_gerekce son task'a yansımadı. Son task description: {son_desc[:200]}"

    def test_inceleme_gerekce_bos_boz_notu_yok(self):
        """
        inceleme_gerekce='' olduğunda boz notu oluşturulmamalı — son task
        description'ında 'Bozulma' veya 'sorunlari' geçmemeli.
        """
        task_descriptions = []

        def _task_spy(**kwargs):
            desc = kwargs.get("description", "")
            task_descriptions.append(desc)
            return MagicMock()

        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", side_effect=_task_spy), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
                inceleme_gerekce="",
            )

        son_desc = task_descriptions[-1] if task_descriptions else ""
        assert "sorunlari" not in son_desc.lower() and \
               "onceki karar bozulma" not in son_desc.lower(), \
            f"Boş inceleme_gerekce iken boz notu görünüyor: {son_desc[:200]}"


# ---------------------------------------------------------------------------
# Test 4: yargi_araclar parametresi davranışı
# ---------------------------------------------------------------------------

class TestYargiAraclar:

    def test_yargi_araclar_verilince_mcp_baglantisi_kurulmuyor(self):
        """
        yargi_araclar listesi dışarıdan verildiğinde _yargi_mcp_baglanti()
        çağrılmamalı — bağlantı zaten router.py tarafından yönetiliyor.
        """
        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()
        dis_arac = MagicMock()

        mock_mcp_baglanti = MagicMock(return_value=(None, []))

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[dis_arac]), \
             patch("crews.yargilama._yargi_mcp_baglanti", mock_mcp_baglanti):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
                yargi_araclar=[dis_arac],
            )

        mock_mcp_baglanti.assert_not_called()

    def test_yargi_araclar_none_mcp_baglantisi_kuruluyor(self):
        """
        yargi_araclar=None (varsayılan) olduğunda _yargi_mcp_baglanti()
        çağrılmalı — standalone mod.
        """
        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        mock_mcp_obj = MagicMock()
        mock_mcp_obj.stop = MagicMock()
        mock_mcp_baglanti = MagicMock(return_value=(mock_mcp_obj, []))

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", mock_mcp_baglanti):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
                yargi_araclar=None,
            )

        mock_mcp_baglanti.assert_called_once()

    def test_yargi_araclar_none_mcp_stop_cagrilir(self):
        """
        yargi_araclar=None (standalone mod) tamamlandığında MCP adapter'ın
        stop() metodu finally bloğunda çağrılmalı.
        """
        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        mock_mcp_obj = MagicMock()
        mock_mcp_obj.stop = MagicMock()
        mock_mcp_baglanti = MagicMock(return_value=(mock_mcp_obj, []))

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", mock_mcp_baglanti):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
                yargi_araclar=None,
            )

        mock_mcp_obj.stop.assert_called_once()


# ---------------------------------------------------------------------------
# Test 5: _risk_tieri_cikar() yardımcı fonksiyonu
# ---------------------------------------------------------------------------

class TestRiskTieriCikar:

    def test_green_tier_dogru_parse(self):
        """GREEN tier ve yüzde değeri doğru parse edilmeli."""
        from crews.yargilama import _risk_tieri_cikar
        metin = "... RİSK TİERİ: GREEN (%75 kazanma ihtimali) ..."
        sonuc = _risk_tieri_cikar(metin)
        assert sonuc["tier"] == "GREEN"
        assert sonuc["yuzde"] == 75

    def test_yellow_tier_dogru_parse(self):
        """YELLOW tier parse edilmeli."""
        from crews.yargilama import _risk_tieri_cikar
        metin = "RİSK TİERİ: YELLOW (%55 kazanma ihtimali)"
        sonuc = _risk_tieri_cikar(metin)
        assert sonuc["tier"] == "YELLOW"
        assert sonuc["yuzde"] == 55

    def test_red_tier_dogru_parse(self):
        """RED tier parse edilmeli."""
        from crews.yargilama import _risk_tieri_cikar
        metin = "RISK TIERI: RED (%30 kazanma ihtimali)"
        sonuc = _risk_tieri_cikar(metin)
        assert sonuc["tier"] == "RED"
        assert sonuc["yuzde"] == 30

    def test_tier_yok_none_doner(self):
        """Risk tier içermeyen metinde tier ve yuzde None dönmeli."""
        from crews.yargilama import _risk_tieri_cikar
        metin = "Bu metinde hiç risk tieri bilgisi yoktur."
        sonuc = _risk_tieri_cikar(metin)
        assert sonuc["tier"] is None
        assert sonuc["yuzde"] is None

    def test_kucuk_harf_risk_kabul(self):
        """IGNORECASE nedeniyle küçük harfli 'risk tieri' de parse edilmeli."""
        from crews.yargilama import _risk_tieri_cikar
        metin = "risk tieri: green (%80 kazanma ihtimali)"
        sonuc = _risk_tieri_cikar(metin)
        assert sonuc["tier"] == "GREEN"
        assert sonuc["yuzde"] == 80


# ---------------------------------------------------------------------------
# Test 6: Crew ve task sayısı doğrulaması
# ---------------------------------------------------------------------------

class TestCrewYapisi:

    def test_bes_task_olusturuluyor(self):
        """calistir() içinde tam olarak 5 Task oluşturulmalı (davaci rebuttal turu dahil)."""
        olusturulan_tasklar = []

        def _task_spy(**kwargs):
            m = MagicMock()
            olusturulan_tasklar.append(m)
            return m

        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", side_effect=_task_spy), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
            )

        assert len(olusturulan_tasklar) == 5, \
            f"Beklenen 5 task (rebuttal turu dahil), oluşturulan: {len(olusturulan_tasklar)}"

    def test_rebuttal_turu_var(self):
        """
        Davacı avukatın davalı beyanına kısa cevabı (rebuttal) pipeline'da olmalı.
        5 task bekleniyor: on_degerlendirme, davaci_arguman, davali_arguman,
        davaci_cevap, ilk_karar (bu sırayla oluşturulur).
        davaci_cevap task'ının context'inde davali_arguman olmalı, agent'ı ise
        davacı avukatı (tuketici_avukati) olmalı — davalı avukatı değil.
        ilk_karar'ın context'inde de davaci_cevap olmalı (çekişme zinciri tamamlanır).
        """
        agent_returns = []

        def _agent_spy(**kwargs):
            m = MagicMock()
            agent_returns.append(m)
            return m

        task_records = []  # [(kwargs, return_mock), ...] oluşturulma sırasıyla

        def _task_spy(**kwargs):
            m = MagicMock()
            task_records.append((kwargs, m))
            return m

        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", side_effect=_agent_spy), \
             patch("crews.yargilama.Task", side_effect=_task_spy), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
            )

        assert len(task_records) == 5, \
            f"Beklenen 5 task (rebuttal turu dahil), oluşturulan: {len(task_records)}"
        assert len(agent_returns) == 3, \
            f"Beklenen 3 agent (hakim + 2 avukat), oluşturulan: {len(agent_returns)}"

        # Agent oluşturulma sırası: ilk_derece_hakim(0), tuketici_avukati/davaci(1), karsi_avukat/davali(2)
        davaci_avukati_mock = agent_returns[1]

        # Task oluşturulma sırası: on_degerlendirme(0), davaci_arguman(1),
        # davali_arguman(2), davaci_cevap(3), ilk_karar(4)
        _, davali_arguman_mock = task_records[2]
        davaci_cevap_kwargs, davaci_cevap_mock = task_records[3]
        ilk_karar_kwargs, _ = task_records[4]

        assert davaci_cevap_kwargs.get("agent") is davaci_avukati_mock, \
            "davaci_cevap task'ının agent'ı davacı (tuketici) avukatı olmalı, davalı avukatı değil"

        davaci_cevap_context = davaci_cevap_kwargs.get("context", [])
        assert davali_arguman_mock in davaci_cevap_context, \
            "davaci_cevap task'ının context'i davali_arguman'ı içermeli"

        ilk_karar_context = ilk_karar_kwargs.get("context", [])
        assert davaci_cevap_mock in ilk_karar_context, \
            "ilk_karar task'ının context'i davaci_cevap'ı içermeli (çekişme zinciri tamamlanmalı)"

    def test_uc_agent_olusturuluyor(self):
        """calistir() içinde tam olarak 3 Agent oluşturulmalı (hakim + 2 avukat)."""
        olusturulan_agentlar = []

        def _agent_spy(**kwargs):
            m = MagicMock()
            olusturulan_agentlar.append(m)
            return m

        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", side_effect=_agent_spy), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
            )

        assert len(olusturulan_agentlar) == 3, \
            f"Beklenen 3 agent (hakim + 2 avukat), oluşturulan: {len(olusturulan_agentlar)}"

    def test_crew_kickoff_cagrilir(self):
        """Crew.kickoff() mutlaka çağrılmalı."""
        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", MagicMock()), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["Test Kanun"],
            )

        mock_crew.kickoff.assert_called_once()


# ---------------------------------------------------------------------------
# Test 7: Kanun listesi task description'ına yansıyor mu
# ---------------------------------------------------------------------------

class TestKanunListesi:

    def test_kanunlar_task_description_icinde(self):
        """
        kanunlar listesindeki değerler on_degerlendirme task description'ına
        dahil edilmeli.
        """
        task_descriptions = []

        def _task_spy(**kwargs):
            task_descriptions.append(kwargs.get("description", ""))
            return MagicMock()

        mock_crew = MagicMock()
        mock_crew.kickoff.return_value = _mock_crew_donusu()

        with patch("crews.yargilama.Agent", MagicMock()), \
             patch("crews.yargilama.Task", side_effect=_task_spy), \
             patch("crews.yargilama.Crew", return_value=mock_crew), \
             patch("crews.yargilama.llm_analiz", MagicMock()), \
             patch("crews.yargilama.MevzuatAramaAraci", MagicMock()), \
             patch("crews.yargilama.sanitize_mcp_tools", return_value=[]), \
             patch("crews.yargilama._yargi_mcp_baglanti", return_value=(None, [])):
            from crews.yargilama import calistir
            calistir(
                dava_metni="Test davası.",
                ilk_derece_hakim_isim="Hakim",
                kanunlar=["6502 sayılı TKHK", "818 sayılı BK"],
            )

        # İlk task (on_degerlendirme) kanun listesini içermeli
        ilk_desc = task_descriptions[0] if task_descriptions else ""
        assert "6502 sayılı TKHK" in ilk_desc, \
            f"Kanun adı task description'ında bulunamadı: {ilk_desc[:300]}"
