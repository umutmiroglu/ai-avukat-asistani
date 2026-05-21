# tests/test_rate_limit.py
import os
import pytest

from rate_limit import (
    _muaf_mi,
    _kategori_belirle,
    _limit_al,
    _redis_key,
)


class TestMuafMi:
    def test_auth_prefix(self):
        assert _muaf_mi("/api/auth/login") is True

    def test_auth_prefix_nested(self):
        assert _muaf_mi("/api/auth/refresh") is True

    def test_saglik(self):
        assert _muaf_mi("/saglik") is True

    def test_health(self):
        assert _muaf_mi("/health") is True

    def test_events_suffix(self):
        assert _muaf_mi("/api/dava/abc123/events") is True

    def test_api_dava_not_muaf(self):
        assert _muaf_mi("/api/dava") is False

    def test_koleksiyonlar_not_muaf(self):
        assert _muaf_mi("/api/koleksiyonlar") is False


class TestKategoriBelirle:
    def test_post_dava_llm(self):
        assert _kategori_belirle("POST", "/api/dava") == "llm"

    def test_post_arabuluculuk_llm(self):
        assert _kategori_belirle("POST", "/api/arabuluculuk") == "llm"

    def test_post_icra_llm(self):
        assert _kategori_belirle("POST", "/api/icra") == "llm"

    def test_post_ictihat_toplu_llm(self):
        assert _kategori_belirle("POST", "/api/ictihat/toplu") == "llm"

    def test_post_kontrol_llm(self):
        assert _kategori_belirle("POST", "/api/kontrol") == "llm"

    def test_get_dava_genel(self):
        assert _kategori_belirle("GET", "/api/dava/abc") == "genel"

    def test_get_koleksiyonlar_genel(self):
        assert _kategori_belirle("GET", "/api/koleksiyonlar") == "genel"

    def test_post_bilinmeyen_genel(self):
        assert _kategori_belirle("POST", "/api/bilinmeyen") == "genel"


class TestLimitAl:
    def test_stajyer_llm(self):
        assert _limit_al("stajyer", "llm") == 2

    def test_stajyer_genel(self):
        assert _limit_al("stajyer", "genel") == 10

    def test_solo_pro_llm(self):
        assert _limit_al("solo_pro", "llm") == 5

    def test_solo_pro_genel(self):
        assert _limit_al("solo_pro", "genel") == 30

    def test_buro_standard_llm(self):
        assert _limit_al("buro_standard", "llm") == 10

    def test_buro_standard_genel(self):
        assert _limit_al("buro_standard", "genel") == 60

    def test_buro_pro_llm(self):
        assert _limit_al("buro_pro", "llm") == 30

    def test_buro_pro_genel(self):
        assert _limit_al("buro_pro", "genel") == 200

    def test_bilinmeyen_tier_stajyer_fallback_llm(self):
        assert _limit_al("bilinmeyen", "llm") == 2

    def test_bilinmeyen_tier_stajyer_fallback_genel(self):
        assert _limit_al("bilinmeyen", "genel") == 10


class TestRedisKey:
    def test_llm_format(self):
        key = _redis_key("emre", "llm")
        assert key.startswith("rl:emre:llm:")

    def test_genel_format(self):
        key = _redis_key("testuser", "genel")
        assert key.startswith("rl:testuser:genel:")

    def test_same_minute_same_key(self):
        k1 = _redis_key("u", "llm")
        k2 = _redis_key("u", "llm")
        assert k1 == k2
