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


# ── Kayıt endpoint'leri ──────────────────────────────────────────────────────
# kayit router'ı bağımsız mini-FastAPI'ye monte edilir; Redis ve db sahtelenir.

class SahteRedis:
    """Testte kullanılan minimal async Redis taklidi."""
    def __init__(self):
        self.veri: dict = {}

    async def incr(self, key):
        self.veri[key] = int(self.veri.get(key, 0)) + 1
        return self.veri[key]

    async def expire(self, key, sn):
        return True

    async def hset(self, key, mapping):
        self.veri[key] = dict(mapping)

    async def hgetall(self, key):
        return dict(self.veri.get(key, {}))

    async def set(self, key, value, ex=None):
        self.veri[key] = value

    async def get(self, key):
        return self.veri.get(key)

    async def delete(self, key):
        self.veri.pop(key, None)


class SahteDb:
    def __init__(self):
        self.kullanicilar: dict = {}
        self.sifre_guncellemeleri: list = []

    def get_user(self, username):
        return self.kullanicilar.get(username)

    def create_deneme_kullanici(self, email, password_hash):
        if email in self.kullanicilar:
            raise ValueError("var")
        from datetime import datetime, timedelta, timezone
        bitis = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
        self.kullanicilar[email] = {
            "username": email, "tier": "deneme", "is_active": True,
            "password_hash": password_hash, "deneme_bitis": bitis,
        }
        return {"id": 1, "username": email, "tier": "deneme", "deneme_bitis": bitis}

    def update_password(self, username, yeni_sifre):
        self.sifre_guncellemeleri.append((username, yeni_sifre))

    def davet_kodu_gecerli_mi(self, kod):
        return kod in getattr(self, "gecerli_kodlar", {"BETA1234"}) and kod not in getattr(self, "kullanilan_kodlar", set())

    def davet_kodu_kullan(self, kod, kullanan):
        self.__dict__.setdefault("kullanilan_kodlar", set())
        if kod in self.kullanilan_kodlar:
            return False
        self.kullanilan_kodlar.add(kod)
        return True


@pytest.fixture()
def kayit_client(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import kayit as kayit_mod

    sahte_db = SahteDb()
    gonderilenler: list = []
    monkeypatch.setattr(kayit_mod, "_db", sahte_db)
    monkeypatch.setattr(
        kayit_mod._eposta, "gonder",
        lambda alici, konu, govde: gonderilenler.append((alici, govde)) or True,
    )

    test_app = FastAPI()
    test_app.include_router(kayit_mod.router)
    test_app.state.redis = SahteRedis()
    client = TestClient(test_app)
    client.sahte_db = sahte_db
    client.gonderilenler = gonderilenler
    client.sahte_redis = test_app.state.redis
    return client


def test_kayit_kod_gonderir(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "Ali@Ornek.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    assert r.status_code == 200
    assert len(kayit_client.gonderilenler) == 1
    alici, govde = kayit_client.gonderilenler[0]
    assert alici == "ali@ornek.com"          # normalize edildi
    assert "kayit:ali@ornek.com" in kayit_client.sahte_redis.veri


def test_kayit_gecersiz_eposta_400(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "bozuk-adres", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    assert r.status_code == 400


def test_kayit_kisa_sifre_400(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "ali@ornek.com", "sifre": "kisa", "davet_kodu": "BETA1234"})
    assert r.status_code == 400


def test_kayit_mevcut_kullanici_409(kayit_client):
    kayit_client.sahte_db.kullanicilar["ali@ornek.com"] = {"username": "ali@ornek.com"}
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "ali@ornek.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    assert r.status_code == 409


def test_dogrula_dogru_kod_hesap_acar_ve_token_doner(kayit_client):
    kayit_client.post("/api/auth/kayit",
                      json={"email": "ali@ornek.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    kod = kayit_client.sahte_redis.veri["kayit:ali@ornek.com"]["kod"]
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "ali@ornek.com", "kod": kod})
    assert r.status_code == 200
    veri = r.json()
    assert veri["tier"] == "deneme"
    assert veri["username"] == "ali@ornek.com"
    from auth import verify_token_tier
    info = verify_token_tier(veri["token"])
    assert info["tier"] == "deneme"
    assert info["deneme_bitis"] is not None
    # kayıt anahtarı temizlendi
    assert "kayit:ali@ornek.com" not in kayit_client.sahte_redis.veri


def test_dogrula_yanlis_kod_400(kayit_client):
    kayit_client.post("/api/auth/kayit",
                      json={"email": "ali@ornek.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "ali@ornek.com", "kod": "000000"})
    assert r.status_code == 400
    assert "ali@ornek.com" not in kayit_client.sahte_db.kullanicilar


def test_dogrula_kod_yoksa_400(kayit_client):
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "hic@yok.com", "kod": "123456"})
    assert r.status_code == 400


def test_kayit_ip_limiti_429(kayit_client):
    for _ in range(5):
        kayit_client.post("/api/auth/kayit",
                          json={"email": "bozuk", "sifre": "x", "davet_kodu": "BETA1234"})
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "ali@ornek.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    assert r.status_code == 429


def test_sifre_sifirla_istek_hesap_yoksa_ayni_yanit(kayit_client):
    """Hesap var/yok bilgisi sızdırılmamalı — her iki durumda aynı mesaj."""
    r1 = kayit_client.post("/api/auth/sifre-sifirla-istek", json={"email": "yok@yok.com"})
    kayit_client.sahte_db.kullanicilar["var@ornek.com"] = {
        "username": "var@ornek.com", "is_active": True,
    }
    r2 = kayit_client.post("/api/auth/sifre-sifirla-istek", json={"email": "var@ornek.com"})
    assert r1.status_code == r2.status_code == 200
    assert r1.json() == r2.json()
    assert len(kayit_client.gonderilenler) == 1  # yalnız var olan hesaba gönderildi


def test_sifre_sifirla_dogru_kod_gunceller(kayit_client):
    kayit_client.sahte_db.kullanicilar["ali@ornek.com"] = {
        "username": "ali@ornek.com", "is_active": True,
    }
    kayit_client.post("/api/auth/sifre-sifirla-istek", json={"email": "ali@ornek.com"})
    kod = kayit_client.sahte_redis.veri["sifre:ali@ornek.com"]
    r = kayit_client.post("/api/auth/sifre-sifirla",
                          json={"email": "ali@ornek.com", "kod": kod,
                                "yeni_sifre": "yeni-gizli-123"})
    assert r.status_code == 200
    assert kayit_client.sahte_db.sifre_guncellemeleri == [("ali@ornek.com", "yeni-gizli-123")]


def test_sifre_sifirla_yanlis_kod_400(kayit_client):
    r = kayit_client.post("/api/auth/sifre-sifirla",
                          json={"email": "ali@ornek.com", "kod": "000000",
                                "yeni_sifre": "yeni-gizli-123"})
    assert r.status_code == 400


def test_dogrula_ip_limiti_429(kayit_client):
    for _ in range(5):
        kayit_client.post("/api/auth/dogrula",
                          json={"email": "ali@ornek.com", "kod": "000000"})
    r = kayit_client.post("/api/auth/dogrula",
                          json={"email": "ali@ornek.com", "kod": "000000"})
    assert r.status_code == 429


def test_sifre_sifirla_ip_limiti_429(kayit_client):
    for _ in range(5):
        kayit_client.post("/api/auth/sifre-sifirla",
                          json={"email": "ali@ornek.com", "kod": "000000",
                                "yeni_sifre": "yeni-gizli-123"})
    r = kayit_client.post("/api/auth/sifre-sifirla",
                          json={"email": "ali@ornek.com", "kod": "000000",
                                "yeni_sifre": "yeni-gizli-123"})
    assert r.status_code == 429


# ── /app statik servis — SPA fallback ────────────────────────────────────────

def test_web_dosya_coz_mevcut_dosya(tmp_path, monkeypatch):
    import app as app_mod
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "main.js").write_text("js")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path))
    assert app_mod._web_dosya_coz("/assets/main.js").endswith("main.js")


def test_web_dosya_coz_spa_fallback(tmp_path, monkeypatch):
    import app as app_mod
    (tmp_path / "index.html").write_text("<html>app</html>")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path))
    assert app_mod._web_dosya_coz("/kayit").endswith("index.html")


def test_web_dosya_coz_path_traversal_engellenir(tmp_path, monkeypatch):
    import app as app_mod
    (tmp_path / "index.html").write_text("<html>app</html>")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path))
    sonuc = app_mod._web_dosya_coz("/../../etc/passwd")
    assert sonuc.endswith("index.html")  # kök dışına çıkma → fallback


def test_web_dosya_coz_dist_yoksa_none(tmp_path, monkeypatch):
    import app as app_mod
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", str(tmp_path / "yok"))
    assert app_mod._web_dosya_coz("/") is None


# ── Davet kodu doğrulama + tüketim ──────────────────────────────────────────

def test_kayit_gecersiz_davet_kodu_400(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "a@b.com", "sifre": "gizli1234", "davet_kodu": "YANLIS"})
    assert r.status_code == 400


def test_kayit_gecerli_davet_kodu_200(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "a@b.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    assert r.status_code == 200


def test_dogrula_davet_kodunu_tuketir(kayit_client):
    kayit_client.post("/api/auth/kayit",
                      json={"email": "a@b.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    kod = kayit_client.sahte_redis.veri["kayit:a@b.com"]["kod"]
    r = kayit_client.post("/api/auth/dogrula", json={"email": "a@b.com", "kod": kod})
    assert r.status_code == 200
    assert "BETA1234" in kayit_client.sahte_db.kullanilan_kodlar
