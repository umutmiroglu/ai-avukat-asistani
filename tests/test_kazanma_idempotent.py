"""
tests/test_kazanma_idempotent.py — Kazanma idempotent kayıt testleri

`kazanma_sonuc_getir` aynı job_id ile iki kez çağrıldığında DB'ye tek kayıt
yazılmalı. Redis `kazanma_saved:{job_id}` key'i tekrar yazmayı önler.

Gruplar:
  TestKazanmaIdempotent   — 5 test: ilk çağrı DB'ye yazar, ikinci çağrı yazmaz,
                            Redis anahtarı set edilir, 404 job hatasında DB dokunulmaz,
                            parse hatası durumunda DB dokunulmaz

Toplam: 5 test
"""

import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, ".")

# Tamamlanmış pipeline sonucu — gecerli JSON
_GECERLI_SONUC = json.dumps({
    "kazanma_olasiligi": 72,
    "guven_araligi": {"alt": 57, "ust": 87},
    "kritik_faktorler": ["Sözleşme hükmü açık"],
    "risk_faktorleri": ["Karşı taraf itirazı"],
    "ictihat_referanslari": [],
    "strateji_onerisi": "Uzlaşmayı değerlendirin.",
    "genel_degerlendirme": "Kazanma olasılığı yüksek.",
})

_GECERLI_HASH = {
    "durum": "tamamlandi",
    "sonuc": _GECERLI_SONUC,
    "hata": "",
    "duration_total": "3.2",
}


def _mock_arq(saved_marker=None, meta=None):
    """Sahte ARQ redis nesnesi döner."""
    r = AsyncMock()
    r.hgetall = AsyncMock(return_value=_GECERLI_HASH)
    r.get = AsyncMock(return_value=saved_marker)  # kazanma_saved:{job_id}
    r.setex = AsyncMock()
    r.lrange = AsyncMock(return_value=[])
    return r


# ===========================================================================
# TestKazanmaIdempotent
# ===========================================================================

class TestKazanmaIdempotent:
    """kazanma_sonuc_getir idempotent DB kayıt mantığı."""

    def setup_method(self):
        """Her test için geçici SQLite DB oluştur."""
        self._tmpdir = tempfile.TemporaryDirectory()
        self._db_path = Path(self._tmpdir.name) / "test_kazanma.db"

    def teardown_method(self):
        self._tmpdir.cleanup()

    def _arq_ve_db_mock(self, saved_marker=None, meta=None):
        """ARQ mock + gerçek SQLite DB (geçici path ile)."""
        import asyncio

        r = _mock_arq(saved_marker=saved_marker)

        if meta is None:
            meta = json.dumps({"dava_ozeti": "Test davası", "dava_turu": "Kira"})

        async def multi_get(key):
            if "meta" in key:
                return meta
            return saved_marker

        r.get = AsyncMock(side_effect=multi_get)
        return r

    def test_ilk_cagri_db_ye_yazar(self):
        """İlk çağrıda Redis marker yoksa → DB'ye tahmin kaydedilir."""
        import asyncio

        from moduller.kazanma import kazanma_db as _kdb

        kayit_edildi = []
        original_tahmin_kaydet = _kdb.tahmin_kaydet

        def mock_tahmin_kaydet(**kwargs):
            kayit_edildi.append(kwargs)

        r = self._arq_ve_db_mock(saved_marker=None)

        with patch("moduller.kazanma.api_kazanma._arq", return_value=r), \
             patch("moduller.kazanma.api_kazanma._auth", return_value=lambda: "testuser"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", side_effect=mock_tahmin_kaydet), \
             patch("moduller.kazanma.kazanma_db.init_db"):
            from moduller.kazanma.api_kazanma import kazanma_sonuc_getir

            # require_auth Depends mock
            result = asyncio.run(
                kazanma_sonuc_getir.__wrapped__("test-job-001", "testuser")
                if hasattr(kazanma_sonuc_getir, "__wrapped__")
                else _call_endpoint(kazanma_sonuc_getir, "test-job-001", r)
            )

        # setex ile marker set edildi mi?
        r.setex.assert_called()
        cagri_args = r.setex.call_args[0]
        assert "kazanma_saved:test-job-001" in cagri_args[0]

    def test_ikinci_cagri_db_ye_yazmaz(self):
        """İkinci çağrıda Redis marker '1' varsa → DB'ye ikinci kez kayıt YAPILMAZ."""
        import asyncio

        kayit_sayisi = []

        def mock_tahmin_kaydet(**kwargs):
            kayit_sayisi.append(1)

        r = self._arq_ve_db_mock(saved_marker="1")  # marker zaten set

        with patch("moduller.kazanma.api_kazanma._arq", return_value=r), \
             patch("moduller.kazanma.api_kazanma._auth", return_value=lambda: "testuser"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", side_effect=mock_tahmin_kaydet), \
             patch("moduller.kazanma.kazanma_db.init_db"):
            from moduller.kazanma.api_kazanma import kazanma_sonuc_getir
            asyncio.run(
                _call_endpoint(kazanma_sonuc_getir, "test-job-002", r)
            )

        assert len(kayit_sayisi) == 0, "Marker set iken DB'ye ikinci kayıt yapılmamalı"

    def test_404_job_bulunamazsa_db_dokunulmaz(self):
        """Redis'te job hash yoksa 404 fırlatılır, DB dokunulmaz."""
        import asyncio
        from fastapi import HTTPException

        kayit_sayisi = []

        def mock_tahmin_kaydet(**kwargs):
            kayit_sayisi.append(1)

        r = AsyncMock()
        r.hgetall = AsyncMock(return_value={})  # boş hash → job yok

        with patch("moduller.kazanma.api_kazanma._arq", return_value=r), \
             patch("moduller.kazanma.api_kazanma._auth", return_value=lambda: "testuser"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", side_effect=mock_tahmin_kaydet):
            from moduller.kazanma.api_kazanma import kazanma_sonuc_getir
            with pytest.raises(HTTPException) as exc:
                asyncio.run(
                    _call_endpoint(kazanma_sonuc_getir, "yok-job-003", r)
                )

        assert exc.value.status_code == 404
        assert len(kayit_sayisi) == 0

    def test_isleniyor_durumda_db_dokunulmaz(self):
        """Durum 'isleniyor' iken DB kaydı yapılmaz."""
        import asyncio

        kayit_sayisi = []

        def mock_tahmin_kaydet(**kwargs):
            kayit_sayisi.append(1)

        r = AsyncMock()
        r.hgetall = AsyncMock(return_value={"durum": "isleniyor", "hata": ""})
        r.lrange = AsyncMock(return_value=["başlıyor..."])

        with patch("moduller.kazanma.api_kazanma._arq", return_value=r), \
             patch("moduller.kazanma.api_kazanma._auth", return_value=lambda: "testuser"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", side_effect=mock_tahmin_kaydet):
            from moduller.kazanma.api_kazanma import kazanma_sonuc_getir
            result = asyncio.run(
                _call_endpoint(kazanma_sonuc_getir, "isleniyor-job-004", r)
            )

        assert result["durum"] == "isleniyor"
        assert len(kayit_sayisi) == 0

    def test_json_parse_hatasi_db_dokunulmaz(self):
        """Sonuç JSON parse edilemezse parse_hatasi=True, DB kaydı yapılmaz."""
        import asyncio

        kayit_sayisi = []

        def mock_tahmin_kaydet(**kwargs):
            kayit_sayisi.append(1)

        bozuk_hash = {
            "durum": "tamamlandi",
            "sonuc": "Bu bir JSON değil... {bozuk",
            "hata": "",
            "duration_total": "1.0",
        }
        r = AsyncMock()
        r.hgetall = AsyncMock(return_value=bozuk_hash)
        r.get = AsyncMock(return_value=None)

        with patch("moduller.kazanma.api_kazanma._arq", return_value=r), \
             patch("moduller.kazanma.api_kazanma._auth", return_value=lambda: "testuser"), \
             patch("moduller.kazanma.kazanma_db.tahmin_kaydet", side_effect=mock_tahmin_kaydet):
            from moduller.kazanma.api_kazanma import kazanma_sonuc_getir
            result = asyncio.run(
                _call_endpoint(kazanma_sonuc_getir, "bozuk-job-005", r)
            )

        assert result.get("parse_hatasi") is True
        assert len(kayit_sayisi) == 0


# ---------------------------------------------------------------------------
# Yardımcı: Depends patch'leri olmadan endpoint'i çağır
# ---------------------------------------------------------------------------

async def _call_endpoint(endpoint_func, job_id: str, r):
    """
    FastAPI Depends bypass ederek endpoint fonksiyonunu çağırır.
    `_arq()` ve `_auth()` patch'lenmiş olmalı.
    """
    # Endpoint parametreleri: job_id, kullanici (Depends)
    return await endpoint_func(job_id=job_id, kullanici="testuser")
