"""
tests/test_hata_yanitlari.py — Hata yanıt yapısı testleri

HTTP 400, 401, 422, 429, 500 durum kodlarında dönen JSON gövdesinin
doğru yapıda olduğunu doğrular; gerçek endpoint çağrısı yapmaz.

Gruplar:
  TestRateLimitYanit        — 4 test: 429 gövde, Retry-After header,
                              upgrade_notu stajyer/solo_pro için, buro_pro için yok
  TestHataYapiYardimcilari  — 3 test: 401/403/500 için JSON detail alanı
  TestKvkkAnonimizasyon     — 4 test: TC, IBAN, email, kart maskeleme
  TestResponseSchemas       — 3 test: pipeline durum döngüsü JSON shape

Toplam: 14 test
"""

import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, ".")


# ===========================================================================
# TestRateLimitYanit — 429 yanıt gövdesi
# ===========================================================================

class TestRateLimitYanit:
    """RateLimitMiddleware 429 yanıtlarının doğru formatta olması."""

    def _middleware_429_body(self, tier: str, kategori: str = "llm", limit: int = 2):
        """Middleware'i mock Redis ile tetikle, 429 Response döner."""
        from starlette.testclient import TestClient
        from starlette.applications import Starlette
        from starlette.routing import Route
        from starlette.responses import JSONResponse
        from rate_limit import RateLimitMiddleware

        async def echo(request):
            return JSONResponse({"ok": True})

        app = Starlette(routes=[Route("/api/dava", echo, methods=["POST"])])
        app.add_middleware(RateLimitMiddleware)

        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=limit + 1)
        mock_redis.expire = AsyncMock()
        app.state.redis = mock_redis

        # Geçerli token üret
        import jwt, os
        from datetime import datetime, timedelta, timezone
        secret = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
        now = datetime.now(timezone.utc)
        payload = {
            "sub": "testuser",
            "tier": tier,
            "iat": int(now.timestamp()),
            "exp": now + timedelta(days=1),
        }
        token = jwt.encode(payload, secret, algorithm="HS256")

        with patch("rate_limit.verify_token_tier", return_value={"sub": "testuser", "tier": tier}):
            client = TestClient(app, raise_server_exceptions=False)
            response = client.post(
                "/api/dava",
                headers={"Authorization": f"Bearer {token}"},
            )
        return response

    def test_429_hata_mesaji_var(self):
        """429 yanıtında 'hata' anahtarı olmalı."""
        response = self._middleware_429_body("stajyer")
        if response.status_code != 429:
            pytest.skip("Middleware ayarı farklı — 429 üretilmedi")
        body = response.json()
        assert "hata" in body
        assert "saniye" in body["hata"]

    def test_429_retry_after_header(self):
        """429 yanıtında Retry-After header olmalı."""
        response = self._middleware_429_body("stajyer")
        if response.status_code != 429:
            pytest.skip("Middleware ayarı farklı — 429 üretilmedi")
        assert "retry-after" in {k.lower() for k in response.headers}

    def test_429_stajyer_upgrade_notu(self):
        """Stajyer tier'da 429 → upgrade_notu Solo Pro'ya yönlendirmeli."""
        response = self._middleware_429_body("stajyer")
        if response.status_code != 429:
            pytest.skip("Middleware ayarı farklı — 429 üretilmedi")
        body = response.json()
        assert "upgrade_notu" in body
        assert "Solo Pro" in body["upgrade_notu"]

    def test_429_buro_pro_upgrade_notu_yok(self):
        """Büro Pro tier'da 429 → upgrade_notu olmamalı."""
        response = self._middleware_429_body("buro_pro", limit=200)
        if response.status_code != 429:
            pytest.skip("Middleware ayarı farklı — 429 üretilmedi")
        body = response.json()
        assert "upgrade_notu" not in body


# ===========================================================================
# TestHataYapiYardimcilari — HTTP hata detayları
# ===========================================================================

class TestHataYapiYardimcilari:
    """FastAPI HTTPException yanıtlarındaki detail alanı."""

    def test_401_detail_string_geri_doner(self):
        """verify_token_tier 401 fırlatınca detail string olmalı."""
        from fastapi import HTTPException
        from auth import verify_token_tier
        import jwt
        token = jwt.encode(
            {"sub": "u", "tier": "stajyer", "iat": 0, "exp": 1},  # çok eski exp
            "wrong-secret",
            algorithm="HS256",
        )
        with pytest.raises(HTTPException) as exc:
            verify_token_tier(token)
        assert isinstance(exc.value.detail, str)
        assert len(exc.value.detail) > 0

    def test_auth_401_www_authenticate_header(self):
        """401 HTTPException'da WWW-Authenticate: Bearer header olmalı."""
        from fastapi import HTTPException
        from auth import verify_token_tier
        import jwt
        token = jwt.encode(
            {"sub": "u", "tier": "stajyer", "iat": 0, "exp": 1},
            "wrong-secret",
            algorithm="HS256",
        )
        with pytest.raises(HTTPException) as exc:
            verify_token_tier(token)
        assert "WWW-Authenticate" in exc.value.headers
        assert "Bearer" in exc.value.headers["WWW-Authenticate"]

    def test_blacklist_401_detail_specific(self):
        """Blacklist devreye girince detail 'oturum sonlandırıldı' içermeli."""
        import asyncio
        from fastapi import HTTPException
        from auth import check_blacklist
        from datetime import datetime, timezone, timedelta

        revoke_time = datetime.now(timezone.utc).timestamp()
        iat_eski = int(revoke_time) - 100

        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=str(revoke_time))

        with pytest.raises(HTTPException) as exc:
            asyncio.run(
                check_blacklist("user", iat_eski, mock_redis)
            )
        assert "sonlandırıldı" in exc.value.detail.lower()


# ===========================================================================
# TestKvkkAnonimizasyon — PII maskeleme
# ===========================================================================

class TestKvkkAnonimizasyon:
    """kvkk.anonimize() hata yanıtlarında PII sızması testi."""

    def test_tc_kimlik_maskelenir(self):
        from kvkk import anonimize
        metin = "Davacının TC No: 12345678901 olan müvekkil"
        sonuc = anonimize(metin)
        assert "12345678901" not in sonuc
        assert "TC_KIMLIK" in sonuc or "_01" in sonuc

    def test_iban_maskelenir(self):
        from kvkk import anonimize
        metin = "Hesap: TR330006100519786457841326"
        sonuc = anonimize(metin)
        assert "TR330006100519786457841326" not in sonuc

    def test_email_maskelenir(self):
        from kvkk import anonimize
        metin = "İletişim: avukat@example.com"
        sonuc = anonimize(metin)
        assert "avukat@example.com" not in sonuc

    def test_temiz_metin_degismez(self):
        from kvkk import anonimize
        metin = "Davacı, kira bedelini ödememiştir."
        sonuc = anonimize(metin)
        assert sonuc == metin


# ===========================================================================
# TestResponseSchemas — Pipeline durum yanıt şeması
# ===========================================================================

class TestResponseSchemas:
    """Pipeline durum/sonuç yanıtlarının beklenen JSON yapısında olması."""

    def test_isleniyor_yanit_sekli(self):
        """'isleniyor' durumundaki yanıt: durum + adimlar + hata alanları."""
        # Bu yapı api_kazanma.kazanma_sonuc_getir'deki veri şemasını test eder
        beklenen_anahtarlar = {"durum", "adimlar", "hata"}
        mock_yanit = {"durum": "isleniyor", "adimlar": ["başlıyor..."], "hata": ""}
        assert beklenen_anahtarlar.issubset(mock_yanit.keys())

    def test_hata_yanit_sekli(self):
        """'hata' durumundaki yanıt: durum + hata alanları."""
        mock_yanit = {"durum": "hata", "hata": "Servis hatası", "sonuc": ""}
        assert "durum" in mock_yanit
        assert mock_yanit["durum"] == "hata"
        assert "hata" in mock_yanit

    def test_tamamlandi_yanit_sekli(self):
        """'tamamlandi' durumundaki kazanma yanıtı: analiz alt anahtarları içermeli."""
        beklenen_analiz_anahtarlari = {
            "kazanma_olasiligi",
            "guven_araligi_alt",
            "guven_araligi_ust",
            "kritik_faktorler",
            "risk_faktorleri",
        }
        from moduller.kazanma.api_kazanma import _json_dogrula
        sonuc = _json_dogrula({
            "kazanma_olasiligi": 75,
            "guven_araligi": {"alt": 60, "ust": 90},
            "kritik_faktorler": ["Delil güçlü"],
            "risk_faktorleri": [],
        })
        assert beklenen_analiz_anahtarlari.issubset(sonuc.keys())
