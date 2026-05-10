# tests/test_router.py
from unittest.mock import MagicMock, patch
from crews.rotalama_bas import RotalamaBasOutput
from crews.rotalama_alt import RotalamaAltOutput
from crews.inceleme import IncelemeOutput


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
