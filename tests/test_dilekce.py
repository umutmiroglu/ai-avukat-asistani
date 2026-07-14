# tests/test_dilekce.py
from unittest.mock import MagicMock, patch


@patch("crews.dilekce._yargi_mcp_baglanti", return_value=(None, []))
@patch("crews.dilekce.Task")
@patch("crews.dilekce.Crew")
def test_calistir_donusu_string_olmali(mock_crew_cls, mock_task_cls, mock_mcp):
    from crews.dilekce import calistir

    # Task instance'larının output'u None olsun — join() MagicMock almaya çalışmasın
    mock_task = MagicMock()
    mock_task.output = None
    mock_task_cls.return_value = mock_task

    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = "## BÖLÜM 1 — ANALİZ RAPORU\ntest"
    mock_crew_cls.return_value = mock_crew

    sonuc = calistir("dava metni", "nihai karar")
    assert isinstance(sonuc, str)


@patch("crews.dilekce._yargi_mcp_baglanti", return_value=(None, []))
@patch("crews.dilekce.Task")
@patch("crews.dilekce.Crew")
def test_calistir_dava_metni_ve_nihai_karar_alir(mock_crew_cls, mock_task_cls, mock_mcp):
    from crews.dilekce import calistir

    mock_task = MagicMock()
    mock_task.output = None
    mock_task_cls.return_value = mock_task

    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = "dossier"
    mock_crew_cls.return_value = mock_crew

    # Hata vermeden çalışmalı
    sonuc = calistir("dava metni örneği", "kilitlenmiş hüküm örneği")
    assert mock_crew.kickoff.called


def test_dossier_to_docx_gecerli_bytes_doner():
    """dossier_to_docx() geçerli .docx bytes döndürmeli (4 bölüm + disclaimer)."""
    from crews.dilekce import dossier_to_docx
    from docx import Document
    import io

    dossier = (
        "## BÖLÜM 1 — ANALİZ RAPORU\n"
        "Güçlü taraf: TKHK md. 11 uyarınca iade hakkı mevcuttur.\n\n"
        "## BÖLÜM 2 — DİLEKÇE TASLAĞI\n"
        "Ankara Mahkemesi Sayın Başkanlığına...\n\n"
        "## BÖLÜM 3 — DAVA STRATEJİSİ\n"
        "Argüman 1: Teslimat yapılmamıştır.\n\n"
        "## BÖLÜM 4 — EMSAL KARARLAR\n"
        "Yargıtay 13. HD 2023/1234\n"
    )

    sonuc = dossier_to_docx(dossier)

    # Geçerli bytes mı?
    assert isinstance(sonuc, bytes)
    assert len(sonuc) > 500  # boş docx ~4KB

    # python-docx ile açılabiliyor mu?
    doc = Document(io.BytesIO(sonuc))
    paragraflar = [p.text for p in doc.paragraphs if p.text.strip()]

    # Ana başlık var mı?
    assert any("JUSSİ" in p for p in paragraflar)

    # 4 bölüm başlığı var mı?
    for n in range(1, 5):
        assert any(f"BÖLÜM {n}" in p for p in paragraflar), f"BÖLÜM {n} bulunamadı"

    # Disclaimer var mı?
    assert any("yapay zeka" in p.lower() for p in paragraflar)


# ---------------------------------------------------------------------------
# BOLUM 0 — Inceleyen Avukat Notu (claude-for-legal reviewer-note kalibi)
# ---------------------------------------------------------------------------

def test_avukat_notu_kaynak_ve_isaret_sayilari():
    from crews.dilekce import _avukat_notu_olustur
    govde = (
        "TBK md. 112 uyarinca sorumluluk dogar. [Mevzuat DB]\n"
        "Zamanasimi 10 yildir. [model bilgisi - DOGRULA]\n"
        "Bu cikarim kesin degildir. [DOGRULA]"
    )
    notu = _avukat_notu_olustur(govde, mevzuat_alinti_sayisi=2, emsal_karar_sayisi=3)
    assert notu.startswith("## BÖLÜM 0 — İNCELEYEN AVUKAT NOTU")
    assert "Mevzuat DB ✓ (2" in notu
    assert "Bedesten ✓ (3" in notu
    assert "[Mevzuat DB]" in notu
    assert "1 adet [DOGRULA]" in notu


def test_avukat_notu_kaynak_yokken_uyari():
    from crews.dilekce import _avukat_notu_olustur
    notu = _avukat_notu_olustur("duz metin", 0, 0)
    assert "Mevzuat DB ✗" in notu
    assert "Bedesten ✗" in notu
    assert "avukat" in notu.lower()


def test_bolumler_ayir_avukat_notunu_tanir():
    from app import _bolumler_ayir
    dossier = (
        "## BÖLÜM 0 — İNCELEYEN AVUKAT NOTU\n- Kaynaklar: test\n\n"
        "## BÖLÜM 1 — ANALİZ RAPORU\nanaliz metni\n\n"
        "## BÖLÜM 2 — DİLEKÇE TASLAĞI\ndilekce metni\n\n"
        "## BÖLÜM 3 — DAVA STRATEJİSİ\nstrateji metni\n\n"
        "## BÖLÜM 4 — EMSAL KARARLAR\nemsal metni"
    )
    b = _bolumler_ayir(dossier)
    assert "Kaynaklar: test" in b["avukat_notu"]
    assert "analiz metni" in b["analiz"]
    assert "emsal metni" in b["emsal"]


# ---------------------------------------------------------------------------
# BOLUM 5 — Sonraki Adimlar (karar agaci) + arac guvenlik kurali
# ---------------------------------------------------------------------------

def test_sonraki_adimlar_dava_sarti_ve_risk():
    from crews.dilekce import _sonraki_adimlar_olustur
    nihai = "KILITLENMIS NIHAI HUKUM: ...\nRİSK TİERİ: GREEN (%75 kazanma ihtimali)"
    s = _sonraki_adimlar_olustur("is_hukuku", nihai)
    assert s.startswith("## BÖLÜM 5 — SONRAKİ ADIMLAR")
    assert "DAVA ŞARTIDIR" in s          # is_hukuku'nda arabuluculuk zorunlu
    assert "GREEN" in s and "%75" in s   # risk tieri nihai karardan cekildi
    assert "avukat" in s.lower()


def test_sonraki_adimlar_sart_olmayan_dal_ve_tier_yok():
    from crews.dilekce import _sonraki_adimlar_olustur
    s = _sonraki_adimlar_olustur("aile_hukuku", "risk tieri icermeyen karar")
    assert "DAVA ŞARTIDIR" not in s
    assert "tespit edilemedi" in s


def test_arac_guvenlik_kurali_tum_crewlarda():
    """Injection savunmasi 3 crew'un da ajan tanimlarinda gecmeli."""
    from pathlib import Path
    from crews.common import ARAC_GUVENLIK_KURALI
    assert "VERIDIR" in ARAC_GUVENLIK_KURALI
    kok = Path(__file__).parent.parent / "crews"
    for dosya in ("yargilama.py", "nihai.py", "dilekce.py"):
        icerik = (kok / dosya).read_text(encoding="utf-8")
        assert "ARAC_GUVENLIK_KURALI" in icerik, f"{dosya} guvenlik kuralini kullanmiyor"
