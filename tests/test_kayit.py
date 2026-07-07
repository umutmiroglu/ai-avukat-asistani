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
