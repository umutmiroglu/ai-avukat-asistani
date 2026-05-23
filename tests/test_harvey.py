# tests/test_harvey.py — Harvey taklit özellikleri backend testleri
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import pytest


def test_hybrid_arac_import():
    """HybridMevzuatAramaAraci import edilebilmeli."""
    from crews.tools import HybridMevzuatAramaAraci
    arac = HybridMevzuatAramaAraci()
    assert arac.name == "HybridMevzuatAramaAraci"


def test_rrf_fusion_bos():
    """Boş listelerle RRF hata vermemeli, boş liste dönmeli."""
    from crews.tools import _rrf_fusion
    sonuc = _rrf_fusion([], [], k=60)
    assert sonuc == []


def test_rrf_fusion_siralama():
    """RRF tüm doc_id'leri döndürmeli."""
    from crews.tools import _rrf_fusion
    dense  = ["doc_a", "doc_b", "doc_c"]
    sparse = ["doc_b", "doc_a", "doc_c"]
    sonuc  = _rrf_fusion(dense, sparse, k=60)
    assert set(sonuc) == {"doc_a", "doc_b", "doc_c"}
    assert len(sonuc) == 3


# ─────────────────────────────────────────────────────────────────────────────
# Task 2: Cümle Bazlı Atıf
# ─────────────────────────────────────────────────────────────────────────────

def test_atif_haritasi_bos():
    """Marker olmayan metinde boş dict dönmeli."""
    from crews.dilekce import atif_haritasi_cikar
    sonuc = atif_haritasi_cikar("Herhangi bir metin, atıf yok.")
    assert sonuc == {}


def test_atif_haritasi_tek_marker():
    """Tek [Kaynak N, s.X] marker'ı doğru parse edilmeli."""
    from crews.dilekce import atif_haritasi_cikar
    metin = "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47]"
    sonuc = atif_haritasi_cikar(metin)
    assert "Kaynak 1, s.47" in sonuc
    assert "Tüketici iade hakkına sahiptir" in sonuc["Kaynak 1, s.47"]


def test_atif_haritasi_cok_marker():
    """Birden fazla marker ayrı ayrı kayıtlanmalı."""
    from crews.dilekce import atif_haritasi_cikar
    metin = (
        "Madde 11 uygulanır. [Kaynak 2, s.15] "
        "Ayıplı malda iade zorunludur. [Kaynak 1, s.47]"
    )
    sonuc = atif_haritasi_cikar(metin)
    assert len(sonuc) == 2
    assert "Madde 11 uygulanır" in sonuc["Kaynak 2, s.15"]
    assert "Ayıplı malda iade zorunludur" in sonuc["Kaynak 1, s.47"]


def test_atif_haritasi_marker_olmayan_cumle():
    """Marker'sız cümle dict'e eklenmemeli."""
    from crews.dilekce import atif_haritasi_cikar
    metin = "Bu cümleye marker yok. Şu cümle için kaynak var. [Kaynak 3, s.8]"
    sonuc = atif_haritasi_cikar(metin)
    assert "Bu cümleye marker yok" not in str(sonuc)
    assert "Kaynak 3, s.8" in sonuc


# ─────────────────────────────────────────────────────────────────────────────
# Task 3: Atıf Endpoint
# ─────────────────────────────────────────────────────────────────────────────

from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock
import json as _json


def _make_client():
    from app import app
    return TestClient(app, raise_server_exceptions=False)


def _token():
    from auth import create_token
    return create_token("test_avukat", tier="solo_pro")


def test_atif_endpoint_auth_olmadan():
    """Auth olmadan 401 dönmeli."""
    client = _make_client()
    r = client.get("/api/dava/olmayan-job/atiflar")
    assert r.status_code == 401


def test_atif_endpoint_job_yok():
    """Olmayan job için 404 dönmeli."""
    client = _make_client()
    token = _token()

    async def mock_hget(key, field):
        return None

    with patch.object(client.app.state, "redis", create=True) as mock_redis:
        mock_redis.hget = mock_hget
        r = client.get(
            "/api/dava/olmayan-job-id/atiflar",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 404


def test_atif_endpoint_bos_dossier():
    """Marker olmayan dossier için boş dict dönmeli."""
    client = _make_client()
    token = _token()
    dossier = "Herhangi bir metin. Atıf yok."

    async def mock_hget(key, field):
        if field == "kullanici":
            return "test_avukat"  # token kullanıcısıyla eşleşmeli
        return dossier

    with patch.object(client.app.state, "redis", create=True) as mock_redis:
        mock_redis.hget = mock_hget
        r = client.get(
            "/api/dava/test-job/atiflar",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 200
    assert r.json() == {}


def test_atif_endpoint_marker_var():
    """Marker olan dossier için dolu dict dönmeli."""
    client = _make_client()
    token = _token()
    dossier = "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47] Ayıp bildirimi zorunludur. [Kaynak 2, s.12]"

    async def mock_hget(key, field):
        if field == "kullanici":
            return "test_avukat"  # token kullanıcısıyla eşleşmeli
        return dossier

    with patch.object(client.app.state, "redis", create=True) as mock_redis:
        mock_redis.hget = mock_hget
        r = client.get(
            "/api/dava/test-job/atiflar",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 200
    data = r.json()
    assert "Kaynak 1, s.47" in data
    assert "Kaynak 2, s.12" in data


# ─────────────────────────────────────────────────────────────────────────────
# Task 4: Risk Tiering
# ─────────────────────────────────────────────────────────────────────────────

def test_risk_cikar_yesil():
    """GREEN tier doğru parse edilmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "Tüm unsurlar sağlandı. RİSK TİERİ: GREEN (%85 kazanma ihtimali)"
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == "GREEN"
    assert sonuc["yuzde"] == 85


def test_risk_cikar_sari():
    """YELLOW tier ve yüzde doğru parse edilmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "İspat yükü tartışmalı. RİSK TİERİ: YELLOW (%55 kazanma ihtimali)"
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == "YELLOW"
    assert sonuc["yuzde"] == 55


def test_risk_cikar_kirmizi():
    """RED tier ve yüzde doğru parse edilmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "Delil yetersiz. RİSK TİERİ: RED (%20 kazanma ihtimali)"
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == "RED"
    assert sonuc["yuzde"] == 20


def test_risk_cikar_bulunamadi():
    """Marker yoksa None tier dönmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "Herhangi bir değerlendirme metni, risk marker yok."
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] is None
    assert sonuc["yuzde"] is None


# ─────────────────────────────────────────────────────────────────────────────
# Task 6: Büro Profil
# ─────────────────────────────────────────────────────────────────────────────

def test_buro_profil_olustur(tmp_path, monkeypatch):
    """Profil oluşturma ve okuma çalışmalı."""
    monkeypatch.setattr("moduller.buro_profil.buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    from moduller.buro_profil import buro_profil as bp
    bp.init_db()
    bp.profil_kaydet(
        kullanici="avukat",
        buro_adi="Yılmaz Hukuk Bürosu",
        uzmanlik_dallari="İş Hukuku, Tüketici Hukuku",
        yargi_bolgesi="İstanbul",
        kirmizi_cizgiler="Cezai davalar kabul edilmez.",
        uslup_tercihi="Resmi, akademik üslup.",
    )
    profil = bp.profil_getir("avukat")
    assert profil["buro_adi"] == "Yılmaz Hukuk Bürosu"
    assert "İş Hukuku" in profil["uzmanlik_dallari"]


def test_buro_profil_sistem_prompt(tmp_path, monkeypatch):
    """profil_sistem_prompt() büro bilgilerini içermeli."""
    monkeypatch.setattr("moduller.buro_profil.buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    from moduller.buro_profil import buro_profil as bp
    bp.init_db()
    bp.profil_kaydet("avukat", buro_adi="Test Bürosu", yargi_bolgesi="Ankara")
    prompt = bp.profil_sistem_prompt("avukat")
    assert "Test Bürosu" in prompt
    assert "Ankara" in prompt


def test_buro_profil_yok(tmp_path, monkeypatch):
    """Profil yoksa profil_getir() None dönmeli."""
    monkeypatch.setattr("moduller.buro_profil.buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    from moduller.buro_profil import buro_profil as bp
    bp.init_db()
    assert bp.profil_getir("olmayan") is None


def test_buro_profil_guncelle(tmp_path, monkeypatch):
    """profil_kaydet tekrar çağrılınca güncellenmeli (upsert)."""
    monkeypatch.setattr("moduller.buro_profil.buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    from moduller.buro_profil import buro_profil as bp
    bp.init_db()
    bp.profil_kaydet("avukat", buro_adi="Eski Ad")
    bp.profil_kaydet("avukat", buro_adi="Yeni Ad")
    assert bp.profil_getir("avukat")["buro_adi"] == "Yeni Ad"
