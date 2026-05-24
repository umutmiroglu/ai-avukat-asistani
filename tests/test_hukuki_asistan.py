"""Jussi — Hukuki Asistan testleri"""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# ---------------------------------------------------------------------------
# rag_arama testleri
# ---------------------------------------------------------------------------

def _mock_chroma_client(koleksiyon_belgeler: dict[str, list[str]]):
    """koleksiyon_belgeler = {"hmk_koleksiyonu": ["metin1"], "mevzuat_koleksiyonu": []}"""
    def _get_collection(name):
        if name not in koleksiyon_belgeler:
            raise Exception(f"Koleksiyon yok: {name}")
        kol = MagicMock()
        kol.query.return_value = {
            "documents": [koleksiyon_belgeler[name]],
            "metadatas": [[{"kanun": name, "madde_no": 1, "baslik": "Test"}] * len(koleksiyon_belgeler[name])],
        }
        return kol
    istemci = MagicMock()
    istemci.get_collection.side_effect = _get_collection
    return istemci


def test_rag_ara_iki_koleksiyondan_sonuc_birlestir():
    from moduller.hukuki_asistan.rag_arama import rag_ara
    mock_istemci = _mock_chroma_client({
        "hmk_koleksiyonu": ["HMK metni"],
        "mevzuat_koleksiyonu": ["TBK metni"],
    })
    with patch("moduller.hukuki_asistan.rag_arama.chromadb.PersistentClient", return_value=mock_istemci):
        sonuclar = rag_ara("zamanaşımı", n_sonuc=3)
    assert len(sonuclar) == 2
    kanunlar = {s["kanun"] for s in sonuclar}
    assert "hmk_koleksiyonu" in kanunlar
    assert "mevzuat_koleksiyonu" in kanunlar


def test_rag_ara_mevzuat_koleksiyonu_yoksa_sadece_hmk():
    from moduller.hukuki_asistan.rag_arama import rag_ara
    mock_istemci = _mock_chroma_client({"hmk_koleksiyonu": ["HMK metni"]})
    with patch("moduller.hukuki_asistan.rag_arama.chromadb.PersistentClient", return_value=mock_istemci):
        sonuclar = rag_ara("zamanaşımı", n_sonuc=3)
    assert len(sonuclar) == 1
    assert sonuclar[0]["kanun"] == "hmk_koleksiyonu"


def test_rag_ara_bos_sonu_donerse_bos_liste():
    from moduller.hukuki_asistan.rag_arama import rag_ara
    mock_istemci = _mock_chroma_client({"hmk_koleksiyonu": [], "mevzuat_koleksiyonu": []})
    with patch("moduller.hukuki_asistan.rag_arama.chromadb.PersistentClient", return_value=mock_istemci):
        sonuclar = rag_ara("xyz rastgele soru", n_sonuc=3)
    assert sonuclar == []


# ---------------------------------------------------------------------------
# sohbet_motoru testleri
# ---------------------------------------------------------------------------

def test_sohbet_rag_varken_kaynaklar_donmeli():
    from moduller.hukuki_asistan.sohbet_motoru import sohbet_yanitla
    rag_sonuclari = [
        {"kanun": "hmk_koleksiyonu", "madde_no": 119, "baslik": "Dava dilekçesi", "metin": "Dava dilekçesinde şunlar bulunmalıdır..."},
    ]
    mock_yanit = MagicMock()
    mock_yanit.choices[0].message.content = "HMK md.119'a göre yanıt"
    with patch("moduller.hukuki_asistan.sohbet_motoru.litellm.completion", return_value=mock_yanit):
        sonuc = sohbet_yanitla("md.119 nedir?", mesajlar=[], rag_sonuclari=rag_sonuclari)
    assert sonuc["ok"] is True
    assert "cevap" in sonuc
    assert sonuc["rag_bulundu"] is True
    assert len(sonuc["kaynaklar"]) == 1
    assert "disclaimer" in sonuc


def test_sohbet_rag_yokken_rag_bulundu_false():
    from moduller.hukuki_asistan.sohbet_motoru import sohbet_yanitla
    mock_yanit = MagicMock()
    mock_yanit.choices[0].message.content = "Genel hukuki bilgi"
    with patch("moduller.hukuki_asistan.sohbet_motoru.litellm.completion", return_value=mock_yanit):
        sonuc = sohbet_yanitla("hukuk nedir?", mesajlar=[], rag_sonuclari=[])
    assert sonuc["ok"] is True
    assert sonuc["rag_bulundu"] is False
    assert sonuc["kaynaklar"] == []
    assert "disclaimer" in sonuc


def test_sohbet_llm_hata_verirse_ok_false():
    from moduller.hukuki_asistan.sohbet_motoru import sohbet_yanitla
    with patch("moduller.hukuki_asistan.sohbet_motoru.litellm.completion", side_effect=Exception("API hatası")):
        sonuc = sohbet_yanitla("soru", mesajlar=[], rag_sonuclari=[])
    assert sonuc["ok"] is False
    assert "hata" in sonuc


def test_sohbet_gecmis_mesajlar_iletilmeli():
    from moduller.hukuki_asistan.sohbet_motoru import sohbet_yanitla
    gecmis = [
        {"rol": "kullanici", "icerik": "Önceki soru"},
        {"rol": "asistan",   "icerik": "Önceki yanıt"},
    ]
    mock_yanit = MagicMock()
    mock_yanit.choices[0].message.content = "Yanıt"
    captured = {}
    def _capture(**kwargs):
        captured["messages"] = kwargs["messages"]
        return mock_yanit
    with patch("moduller.hukuki_asistan.sohbet_motoru.litellm.completion", side_effect=_capture):
        sohbet_yanitla("yeni soru", mesajlar=gecmis, rag_sonuclari=[])
    # sistem prompt + 2 geçmiş mesaj + yeni kullanıcı mesajı = 4
    assert len(captured["messages"]) == 4
    assert captured["messages"][1]["content"] == "Önceki soru"


# ---------------------------------------------------------------------------
# mevzuat_yukleyici testleri
# ---------------------------------------------------------------------------

import tempfile


def test_mevzuat_yukle_maddeler_dogru_boluniyor():
    from moduller.hukuki_asistan.mevzuat_yukleyici import _maddelere_bol
    metin = """
Madde 1- Genel hükümler burada yer alır. Bu madde önemlidir.
Madde 2- Özel düzenlemeler bu maddede ele alınır.
Madde 3- Son hükümler.
"""
    chunklar = _maddelere_bol(metin, kanun_adi="TEST")
    assert len(chunklar) == 3
    assert chunklar[0]["madde_no"] == 1
    assert chunklar[0]["id"] == "TEST_madde_1"
    assert chunklar[1]["madde_no"] == 2


def test_mevzuat_yukle_kisa_chunklar_atlanir():
    from moduller.hukuki_asistan.mevzuat_yukleyici import _maddelere_bol
    metin = "Madde 1- Kısa.\nMadde 2- Bu madde yeterince uzun bir içerik barındırmaktadır gerçekten."
    chunklar = _maddelere_bol(metin, kanun_adi="TEST")
    assert all(len(c["metin"]) >= 20 for c in chunklar)


def test_mevzuat_yukle_duplicate_guard_uzun_metin_korunur():
    from moduller.hukuki_asistan.mevzuat_yukleyici import _koleksiyona_yukle
    chunklar = [
        {"id": "TBK_madde_1", "kanun": "TBK", "madde_no": 1, "baslik": "Genel", "metin": "Kısa"},
        {"id": "TBK_madde_1", "kanun": "TBK", "madde_no": 1, "baslik": "Genel", "metin": "Çok daha uzun metin burada yer almaktadır"},
    ]
    mock_kol = MagicMock()
    mock_kol.get.return_value = {"ids": []}
    mock_istemci = MagicMock()
    mock_istemci.get_or_create_collection.return_value = mock_kol

    with patch("moduller.hukuki_asistan.mevzuat_yukleyici.chromadb.PersistentClient", return_value=mock_istemci):
        _koleksiyona_yukle(chunklar)

    eklenen_metinler = mock_kol.add.call_args[1]["documents"]
    assert len(eklenen_metinler) == 1
    assert eklenen_metinler[0] == "Çok daha uzun metin burada yer almaktadır"


# ---------------------------------------------------------------------------
# api_asistan testleri
# ---------------------------------------------------------------------------

from fastapi.testclient import TestClient


def _api_client():
    from moduller.hukuki_asistan.api_asistan import app
    from auth import require_auth
    app.dependency_overrides[require_auth] = lambda: "test_kullanici"
    return TestClient(app)


def test_saglik_endpoint():
    client = _api_client()
    # ChromaDB'yi mock'la — Windows'ta non-ASCII path Rust backend'de PanicException atar
    with patch("moduller.hukuki_asistan.api_asistan.chromadb.PersistentClient") as mock_chroma:
        mock_chroma.return_value.get_collection.return_value.count.return_value = 0
        r = client.get("/saglik")
    assert r.status_code == 200
    data = r.json()
    assert data["durum"] == "ok"
    assert "koleksiyonlar" in data


def test_sohbet_endpoint_basarili():
    client = _api_client()
    mock_yanit = MagicMock()
    mock_yanit.choices[0].message.content = "Test yanıtı"
    with patch("moduller.hukuki_asistan.sohbet_motoru.litellm.completion", return_value=mock_yanit), \
         patch("moduller.hukuki_asistan.rag_arama.chromadb.PersistentClient") as mock_chroma:
        mock_kol = MagicMock()
        mock_kol.query.return_value = {"documents": [[]], "metadatas": [[]]}
        mock_chroma.return_value.get_collection.return_value = mock_kol
        r = client.post("/asistan/sohbet", json={"soru": "Zamanaşımı nedir?"})
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert "cevap" in data
    assert "disclaimer" in data


def test_sohbet_endpoint_bos_soru_422():
    client = _api_client()
    r = client.post("/asistan/sohbet", json={"soru": ""})
    assert r.status_code == 422


def test_mevzuat_yukle_endpoint_pdf_yoksa_hata():
    client = _api_client()
    import io
    sahte_pdf = io.BytesIO(b"%PDF-1.4 sahte icerik")
    with patch("moduller.hukuki_asistan.api_asistan.mevzuat_yukle", return_value={"ok": False, "hata": "PDF_OKUNAMADI: test"}):
        r = client.post(
            "/asistan/mevzuat/yukle",
            files={"pdf": ("test.pdf", sahte_pdf, "application/pdf")},
            data={"kanun_adi": "TEST"},
        )
    assert r.status_code == 422
