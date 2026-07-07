"""Self-servis kayıt + deneme tier'ı — birim testleri."""
from datetime import datetime, timedelta, timezone

import pytest

from auth import create_token, verify_token_tier


# ── Token: deneme_bitis + tembel düşürme ─────────────────────────────────────

def test_create_token_deneme_bitis_payload():
    """deneme_bitis verilirse token payload'unda taşınmalı."""
    bitis = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
    token = create_token("ali@ornek.com", "deneme", deneme_bitis=bitis)
    info = verify_token_tier(token)
    assert info["tier"] == "deneme"
    assert info["deneme_bitis"] == bitis


def test_create_token_deneme_bitis_yoksa_none():
    token = create_token("ali", "stajyer")
    info = verify_token_tier(token)
    assert info["deneme_bitis"] is None


def test_suresi_dolmus_deneme_stajyere_duser():
    """deneme_bitis geçmişse verify tier'ı stajyer olarak dönmeli."""
    bitis = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    token = create_token("ali@ornek.com", "deneme", deneme_bitis=bitis)
    info = verify_token_tier(token)
    assert info["tier"] == "stajyer"


def test_suresi_dolmamis_deneme_deneme_kalir():
    bitis = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    token = create_token("ali@ornek.com", "deneme", deneme_bitis=bitis)
    info = verify_token_tier(token)
    assert info["tier"] == "deneme"


def test_bozuk_deneme_bitis_tieri_dusurmez():
    """Parse edilemeyen deneme_bitis düşürme yapmamalı (fail-open)."""
    token = create_token("ali@ornek.com", "deneme", deneme_bitis="bozuk-tarih")
    info = verify_token_tier(token)
    assert info["tier"] == "deneme"


def test_deneme_bitis_olmayan_deneme_stajyere_duser():
    """deneme tier'lı ama bitiş tarihi taşımayan token'a güvenilmez."""
    token = create_token("ali@ornek.com", "deneme")
    info = verify_token_tier(token)
    assert info["tier"] == "stajyer"


# ── E-posta servisi ──────────────────────────────────────────────────────────

def test_eposta_api_key_yoksa_loglar_ve_true(monkeypatch, caplog):
    monkeypatch.delenv("EPOSTA_API_KEY", raising=False)
    from services import eposta
    import logging
    with caplog.at_level(logging.INFO):
        sonuc = eposta.gonder("ali@ornek.com", "Konu", "Govde 123456")
    assert sonuc is True
    assert "123456" in caplog.text  # kod dev ortamında loglanır


def test_eposta_api_key_varsa_brevo_cagrilir(monkeypatch):
    monkeypatch.setenv("EPOSTA_API_KEY", "test-anahtar")
    from services import eposta
    cagrilar = {}

    class SahteYanit:
        status_code = 201
        text = ""

    def sahte_post(url, headers=None, json=None, timeout=None):
        cagrilar["url"] = url
        cagrilar["json"] = json
        cagrilar["api_key"] = headers.get("api-key")
        return SahteYanit()

    monkeypatch.setattr(eposta.httpx, "post", sahte_post)
    sonuc = eposta.gonder("ali@ornek.com", "Konu", "Govde")
    assert sonuc is True
    assert cagrilar["api_key"] == "test-anahtar"
    assert cagrilar["json"]["to"] == [{"email": "ali@ornek.com"}]
    assert cagrilar["json"]["subject"] == "Konu"


def test_eposta_brevo_hatasi_false(monkeypatch):
    monkeypatch.setenv("EPOSTA_API_KEY", "test-anahtar")
    from services import eposta

    def patlayan_post(*a, **k):
        raise ConnectionError("ağ yok")

    monkeypatch.setattr(eposta.httpx, "post", patlayan_post)
    assert eposta.gonder("ali@ornek.com", "Konu", "Govde") is False
