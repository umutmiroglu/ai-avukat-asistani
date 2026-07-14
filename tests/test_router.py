# tests/test_router.py
from unittest.mock import MagicMock, patch
from crews.rotalama_bas import RotalamaBasOutput
from crews.rotalama_alt import RotalamaAltOutput
from crews.inceleme import IncelemeOutput


def test_event_stack_temizle_yigini_bosaltir():
    """_event_stack_temizle() crewai olay yiginini sifirlamali (StackDepth bagisikligi)."""
    from crewai.events.event_context import push_event_scope, _event_id_stack
    import router
    push_event_scope("e1", "t1")
    push_event_scope("e2", "t2")
    assert len(_event_id_stack.get()) >= 2
    router._event_stack_temizle()
    assert _event_id_stack.get() == ()


def _mock_bas(dal="tuketici"):
    m = MagicMock(spec=RotalamaBasOutput)
    m.dal = dal
    m.gerekce = "test gerekce"
    return m


def _mock_alt(alt_dal="eticaret"):
    m = MagicMock(spec=RotalamaAltOutput)
    m.alt_dal = alt_dal
    m.gerekce = "test gerekce"
    return m


def _mock_inceleme(karar="ONAYLA"):
    i = MagicMock(spec=IncelemeOutput)
    i.karar = karar
    i.gerekce = "test"
    i.yapisal_sorunlar = []
    i.analiz_eksiklikleri = []
    i.usul_ihlalleri = []
    return i


@patch("router.dilekce_calistir", return_value="## BÖLÜM 1 — ANALİZ RAPORU\ndossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir", return_value=_mock_inceleme("ONAYLA"))
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt())
@patch("router.rotalama_bas_calistir", return_value=_mock_bas())
def test_onayla_durumunda_yargilama_bir_kez_calisir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_bas.call_count == 1
    assert mock_alt.call_count == 1
    assert mock_yarg.call_count == 1
    assert mock_nihai.call_count == 1
    assert mock_dilekce.call_count == 1


@patch("router.dilekce_calistir", return_value="dossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir")
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt())
@patch("router.rotalama_bas_calistir", return_value=_mock_bas())
def test_boz_durumunda_yargilama_iki_kez_calisir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    mock_inc.side_effect = [
        _mock_inceleme("BOZ"),
        _mock_inceleme("ONAYLA"),
    ]
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_yarg.call_count == 2


@patch("router.dilekce_calistir", return_value="dossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir", return_value=_mock_inceleme("BOZ"))
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt())
@patch("router.rotalama_bas_calistir", return_value=_mock_bas())
def test_max_retry_asilirsa_nihai_yine_calisir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_yarg.call_count == 2
    assert mock_nihai.call_count == 1


@patch("router.dilekce_calistir", return_value="dossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir", return_value=_mock_inceleme("ONAYLA"))
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt("sirketler"))
@patch("router.rotalama_bas_calistir", return_value=_mock_bas("ticaret"))
def test_ticaret_dali_dogru_yonlendirilir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    from router import Router
    r = Router()
    r.kickoff("test ticaret dava", kullanici_onayi=True)
    # alt_calistir ticaret daliyla cagirilmali
    mock_alt.assert_called_once_with("test ticaret dava", dal="ticaret")
    assert mock_yarg.call_count == 1


@patch("router.dilekce_calistir", return_value="dossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir")
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt())
@patch("router.rotalama_bas_calistir", return_value=_mock_bas())
def test_boz_sonrasi_retry_inceleme_gerekce_ile_cagirilir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    boz_mock = _mock_inceleme("BOZ")
    boz_mock.yapisal_sorunlar = ["Hükum bölümü eksik"]
    boz_mock.analiz_eksiklikleri = ["m.4/1 uygulaması [DOGRULA]"]
    boz_mock.usul_ihlalleri = []

    mock_inc.side_effect = [boz_mock, _mock_inceleme("ONAYLA")]

    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)

    # İlk çağrı inceleme_gerekce="" ile
    first_call_kwargs = mock_yarg.call_args_list[0][1]
    assert first_call_kwargs.get("inceleme_gerekce", "") == ""

    # İkinci çağrı boz özetini içermeli
    second_call_kwargs = mock_yarg.call_args_list[1][1]
    assert "Hükum bölümü eksik" in second_call_kwargs.get("inceleme_gerekce", "")
    assert "m.4/1 uygulaması [DOGRULA]" in second_call_kwargs.get("inceleme_gerekce", "")


@patch("router.rotalama_alt_calistir")
@patch("router.rotalama_bas_calistir", return_value=_mock_bas("gecersiz"))
def test_gecersiz_girdi_pipeline_baslamadan_reddedilir(mock_bas, mock_alt):
    """Bas Hakim "gecersiz" derse GecersizDavaError yukselir, alt dal hic cagirilmaz."""
    import pytest
    from router import Router, GecersizDavaError
    r = Router()
    with pytest.raises(GecersizDavaError) as exc:
        r.kickoff("asdf qwerty zxcv 12345", kullanici_onayi=True)
    assert "hukuki" in str(exc.value)
    assert mock_alt.call_count == 0


def test_normalize_anahtar_gecersizi_kabul_eder():
    """gecersiz listede ise normalize onu korumali, gercek dala dusurmemeli."""
    from crews.rotalama_bas import _normalize_anahtar, GECERSIZ_DAL
    gecerli = ["tuketici", "ticaret", GECERSIZ_DAL]
    assert _normalize_anahtar("gecersiz", gecerli) == GECERSIZ_DAL
    assert _normalize_anahtar("gecersiz: anlamsiz metin", gecerli) == GECERSIZ_DAL
