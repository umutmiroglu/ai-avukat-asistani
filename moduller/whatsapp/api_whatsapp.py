"""
moduller/whatsapp/api_whatsapp.py — A5: WhatsApp AI Asistanı

Endpoints:
    GET  /api/whatsapp/webhook                          → Meta webhook doğrulama
    POST /api/whatsapp/webhook                          → Meta'dan gelen mesajlar
    GET  /api/whatsapp/konusmalar                       → Konuşma listesi
    GET  /api/whatsapp/konusmalar/{konusma_id}/mesajlar → Mesaj listesi
    POST /api/whatsapp/mesaj/gonder                     → Avukat onaylı gönderim
    POST /api/whatsapp/mesaj/iptal                      → Öneri iptali
    GET  /api/whatsapp/durum                            → Bağlantı + bekleyen özeti
    GET  /api/whatsapp/ayarlar                          → Kullanıcı ayarları
    PATCH /api/whatsapp/ayarlar                         → Ayar güncelleme

Env değişkenleri:
    WHATSAPP_TOKEN        — Meta Cloud API Bearer token
    WHATSAPP_PHONE_ID     — Telefon numarası ID'si
    WHATSAPP_VERIFY_TOKEN — Webhook doğrulama tokeni
    WHATSAPP_APP_SECRET   — HMAC-SHA256 imza doğrulaması için
"""

import asyncio
import hashlib
import hmac
import logging
import os
from typing import Optional

import httpx
import litellm
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

import kvkk as _kvkk
from auth import require_auth
from moduller.whatsapp import whatsapp_db as _db

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Env değişkenleri
# ---------------------------------------------------------------------------

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_ID", "")
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
WHATSAPP_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")

_MODEL = "together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo"

# ---------------------------------------------------------------------------
# DB init
# ---------------------------------------------------------------------------

_db.init_db()


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

async def send_whatsapp_message(to: str, message: str) -> None:
    """Meta Cloud API üzerinden WhatsApp mesajı gönderir."""
    url = f"https://graph.facebook.com/v18.0/{WHATSAPP_PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}
    body = {
        "messaging_product": "whatsapp",
        "to": to,
        "text": {"body": message},
    }
    async with httpx.AsyncClient() as client:
        await client.post(url, json=body, headers=headers)


def _imza_dogrula(body_bytes: bytes, imza_header: str) -> bool:
    """x-hub-signature-256 HMAC-SHA256 imzasını doğrular."""
    if not WHATSAPP_APP_SECRET:
        logger.warning("WHATSAPP_APP_SECRET tanımlı değil — imza doğrulaması atlandı.")
        return True
    beklenen = "sha256=" + hmac.new(
        WHATSAPP_APP_SECRET.encode(),
        body_bytes,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(beklenen, imza_header)


def _ai_onerisi_uret(kullanici: str, icerik: str, sistem_prompt: str) -> str:
    """Gelen mesaj için AI yanıt önerisi üretir (litellm sync)."""
    varsayilan_sistem = (
        f"Sen {kullanici} hukuk bürosunun asistanısın. "
        "Müvekkillere nazik ve profesyonel Türkçe yanıt ver. "
        "KESİNLİKLE hukuki tavsiye verme. "
        "Sadece randevu, bilgi talebi ve genel sorulara yanıt ver. "
        "Hukuki sorularda: 'Bu konuyu avukatınızla görüşmenizi öneririm.' de."
    )
    sistem = sistem_prompt.strip() if sistem_prompt.strip() else varsayilan_sistem

    try:
        yanit = litellm.completion(
            model=_MODEL,
            messages=[
                {"role": "system", "content": sistem},
                {"role": "user", "content": icerik},
            ],
            temperature=0.3,
            max_tokens=512,
        )
        return yanit.choices[0].message.content.strip()
    except Exception:
        logger.exception("WhatsApp AI öneri üretilemedi")
        return ""


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class MesajGonderGirdi(BaseModel):
    mesaj_id: str
    icerik: str


class MesajIptalGirdi(BaseModel):
    mesaj_id: str


class AyarGuncelleGirdi(BaseModel):
    otomatik_mod: Optional[bool] = None
    sistem_prompt: Optional[str] = None


# ---------------------------------------------------------------------------
# Endpoint 1 — Meta webhook doğrulama (auth YOK)
# ---------------------------------------------------------------------------

@router.get("/api/whatsapp/webhook")
async def whatsapp_webhook_dogrula(
    hub_mode: str = None,
    hub_verify_token: str = None,
    hub_challenge: str = None,
):
    """Meta'nın webhook URL doğrulama isteğini yanıtlar."""
    if hub_mode == "subscribe" and hub_verify_token == WHATSAPP_VERIFY_TOKEN:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Geçersiz doğrulama tokeni.")


# ---------------------------------------------------------------------------
# Endpoint 2 — Gelen mesajlar (auth YOK — Meta'dan gelir)
# ---------------------------------------------------------------------------

@router.post("/api/whatsapp/webhook")
async def whatsapp_webhook_al(request: Request):
    """
    Meta'dan gelen WhatsApp mesajlarını işler.
    HMAC-SHA256 imza doğrulaması yapılır.
    Her zaman 200 döner (Meta 200 bekler).
    """
    body_bytes = await request.body()

    # HMAC imza doğrulama — başarısız imza 403 döner (mesaj enjeksiyonunu engeller)
    imza = request.headers.get("x-hub-signature-256", "")
    if not imza or not _imza_dogrula(body_bytes, imza):
        logger.warning("WhatsApp webhook HMAC doğrulaması başarısız.")
        raise HTTPException(status_code=403, detail="Geçersiz imza.")

    try:
        veri = await request.json()
    except Exception:
        logger.warning("WhatsApp webhook — JSON parse hatası.")
        return Response(content="OK", media_type="text/plain")

    if veri.get("object") != "whatsapp_business_account":
        return Response(content="OK", media_type="text/plain")

    try:
        for giris in veri.get("entry", []):
            for degisiklik in giris.get("changes", []):
                deger = degisiklik.get("value", {})
                # Metadata'dan phone_number_id al — hangi hesaba geldiğini bilmek için
                metadata = deger.get("metadata", {})
                # Mesajları işle
                for mesaj in deger.get("messages", []):
                    if mesaj.get("type") != "text":
                        continue

                    whatsapp_id = mesaj.get("from", "")
                    icerik_ham = mesaj.get("text", {}).get("body", "").strip()
                    if not icerik_ham:
                        continue

                    # Profil adı (isteğe bağlı)
                    profil_adi = ""
                    for kontakt in deger.get("contacts", []):
                        if kontakt.get("wa_id") == whatsapp_id:
                            profil_adi = kontakt.get("profile", {}).get("name", "")
                            break

                    # phone_number_id → büronun hangi kullanıcısına ait?
                    # Basit yaklaşım: phone_number_id'yi kullanici olarak sakla.
                    # Gerçek çoklu kullanıcı senaryosunda bir eşleme tablosu gerekir.
                    kullanici = metadata.get("phone_number_id", WHATSAPP_PHONE_ID)

                    # Konuşma bul / oluştur
                    konusma = _db.konusma_bul_veya_olustur(
                        kullanici=kullanici,
                        whatsapp_id=whatsapp_id,
                        ad=profil_adi,
                        telefon=whatsapp_id,
                    )
                    konusma_id = konusma["id"]

                    # KVKK anonimleştirme
                    icerik_temiz = _kvkk.anonimize(icerik_ham)

                    # Gelen mesajı kaydet
                    _db.mesaj_kaydet(
                        kullanici=kullanici,
                        konusma_id=konusma_id,
                        yon="gelen",
                        icerik=icerik_temiz,
                        durum="gonderildi",
                    )

                    # AI yanıt önerisi üret (blocking sync → thread pool)
                    ayarlar = _db.ayar_getir(kullanici)
                    oneri = await asyncio.to_thread(
                        _ai_onerisi_uret,
                        kullanici,
                        icerik_temiz,
                        ayarlar.get("sistem_prompt", ""),
                    )

                    # Otomatik mod kontrolü
                    otomatik = bool(ayarlar.get("otomatik_mod", 0))

                    if otomatik and oneri:
                        # Otomatik gönder
                        mesaj_id = _db.mesaj_kaydet(
                            kullanici=kullanici,
                            konusma_id=konusma_id,
                            yon="giden",
                            icerik=oneri,
                            ai_onerisi=oneri,
                            durum="otomatik",
                        )
                        try:
                            await send_whatsapp_message(whatsapp_id, oneri)
                        except Exception:
                            logger.exception(
                                "Otomatik WhatsApp mesajı gönderilemedi — konusma_id=%s",
                                konusma_id,
                            )
                    else:
                        # Avukat onayını bekle
                        mesaj_id = _db.mesaj_kaydet(
                            kullanici=kullanici,
                            konusma_id=konusma_id,
                            yon="giden",
                            icerik=oneri,
                            ai_onerisi=oneri,
                            durum="bekliyor",
                        )
                        _db.bekleyen_sayisi_guncelle(konusma_id, +1)

    except Exception:
        logger.exception("WhatsApp webhook işleme hatası.")

    return Response(content="OK", media_type="text/plain")


# ---------------------------------------------------------------------------
# Endpoint 3 — Konuşma listesi
# ---------------------------------------------------------------------------

@router.get("/api/whatsapp/konusmalar")
async def konusmalari_getir(kullanici: str = Depends(require_auth)):
    return _db.konusmalari_listele(kullanici)


# ---------------------------------------------------------------------------
# Endpoint 4 — Mesaj listesi
# ---------------------------------------------------------------------------

@router.get("/api/whatsapp/konusmalar/{konusma_id}/mesajlar")
async def mesajlari_getir(
    konusma_id: str,
    kullanici: str = Depends(require_auth),
):
    return _db.mesajlari_listele(kullanici, konusma_id)


# ---------------------------------------------------------------------------
# Endpoint 5 — Avukat onaylı gönderim
# ---------------------------------------------------------------------------

@router.post("/api/whatsapp/mesaj/gonder")
async def mesaj_gonder(
    girdi: MesajGonderGirdi,
    kullanici: str = Depends(require_auth),
):
    """Avukatın onayladığı (veya düzenlediği) AI önerisini gönderir."""
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
        raise HTTPException(status_code=503, detail="WhatsApp yapılandırması eksik.")

    # Mesajın sahibini doğrula
    from moduller.whatsapp.whatsapp_db import _conn
    with _conn() as c:
        row = c.execute(
            """
            SELECT m.id, k.telefon, k.id AS konusma_id
            FROM wa_mesajlar m
            JOIN wa_konusmalar k ON k.id = m.konusma_id
            WHERE m.id = ? AND m.kullanici = ?
            """,
            (girdi.mesaj_id, kullanici),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Mesaj bulunamadı.")

    try:
        await send_whatsapp_message(row["telefon"], girdi.icerik)
    except Exception:
        logger.exception("WhatsApp mesaj gönderimi başarısız — mesaj_id=%s", girdi.mesaj_id)
        raise HTTPException(status_code=502, detail="Mesaj gönderilemedi.")

    _db.mesaj_guncelle(girdi.mesaj_id, "gonderildi")
    _db.bekleyen_sayisi_guncelle(row["konusma_id"], -1)

    return {"ok": True}


# ---------------------------------------------------------------------------
# Endpoint 6 — Öneri iptali
# ---------------------------------------------------------------------------

@router.post("/api/whatsapp/mesaj/iptal")
async def mesaj_iptal(
    girdi: MesajIptalGirdi,
    kullanici: str = Depends(require_auth),
):
    """Bekleyen AI önerisini iptal eder."""
    from moduller.whatsapp.whatsapp_db import _conn
    with _conn() as c:
        row = c.execute(
            """
            SELECT m.id, k.id AS konusma_id
            FROM wa_mesajlar m
            JOIN wa_konusmalar k ON k.id = m.konusma_id
            WHERE m.id = ? AND m.kullanici = ?
            """,
            (girdi.mesaj_id, kullanici),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Mesaj bulunamadı.")

    _db.mesaj_guncelle(girdi.mesaj_id, "iptal")
    _db.bekleyen_sayisi_guncelle(row["konusma_id"], -1)

    return {"ok": True}


# ---------------------------------------------------------------------------
# Endpoint 7 — Bağlantı durumu
# ---------------------------------------------------------------------------

@router.get("/api/whatsapp/durum")
async def whatsapp_durum(kullanici: str = Depends(require_auth)):
    """WhatsApp bağlantı durumu + bekleyen mesaj özeti."""
    bagli = bool(WHATSAPP_TOKEN and WHATSAPP_PHONE_ID)

    from moduller.whatsapp.whatsapp_db import _conn
    with _conn() as c:
        row = c.execute(
            """
            SELECT COALESCE(SUM(bekleyen_sayisi), 0) AS toplam
            FROM wa_konusmalar
            WHERE kullanici = ?
            """,
            (kullanici,),
        ).fetchone()
    bekleyen = int(row["toplam"]) if row else 0

    ayarlar = _db.ayar_getir(kullanici)

    return {
        "bagli": bagli,
        "bekleyen": bekleyen,
        "otomatik_mod": bool(ayarlar.get("otomatik_mod", 0)),
    }


# ---------------------------------------------------------------------------
# Endpoint 8 — Ayarları getir
# ---------------------------------------------------------------------------

@router.get("/api/whatsapp/ayarlar")
async def ayarlari_getir(kullanici: str = Depends(require_auth)):
    return _db.ayar_getir(kullanici)


# ---------------------------------------------------------------------------
# Endpoint 9 — Ayarları güncelle
# ---------------------------------------------------------------------------

@router.patch("/api/whatsapp/ayarlar")
async def ayarlari_guncelle(
    girdi: AyarGuncelleGirdi,
    kullanici: str = Depends(require_auth),
):
    """otomatik_mod ve/veya sistem_prompt günceller."""
    kwargs = {}
    if girdi.otomatik_mod is not None:
        kwargs["otomatik_mod"] = int(girdi.otomatik_mod)
    if girdi.sistem_prompt is not None:
        kwargs["sistem_prompt"] = girdi.sistem_prompt

    if not kwargs:
        raise HTTPException(status_code=400, detail="Güncellenecek alan belirtilmedi.")

    _db.ayar_guncelle(kullanici, **kwargs)
    return _db.ayar_getir(kullanici)
