"""
services/etebligat_service.py — A6: E-Tebligat yardımcı servisleri.

İki katman:
  1. SüreMotoru       — tebligat türüne göre HMK/İİK süre hesabı
  2. PttKatmani       — PTT API soyutlaması (gerçek API için uygulanacak)
  3. AiSiniflandirici — 70B ile kategori + öncelik + dava eşleştirme
"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Süre Motoru
# ---------------------------------------------------------------------------

# Tebligat türü → gün (iş günü değil, takvim günü)
_SURE_TABLOSU: dict[str, int] = {
    "itiraz":         7,   # HMK md.339
    "temyiz":        30,   # HMK md.361
    "istinaf":       15,   # HMK md.341/2
    "bilirkisi":     14,   # HMK md.274 — bilirkişi itirazı
    "karar":         30,   # temyiz genel
    "icra_itiraz":    7,   # İİK md.62
    "haciz":         14,   # İİK md.142
    "idare":         30,   # İYUK md.7
    "diger":         30,   # genel güvenlik payı
}

_UYARI_RENK = {
    "gecikti": "red",
    "2gün": "red",
    "7gün": "orange",
    "normal": "green",
}


def sure_hesapla(kategori: str, tebligat_tarihi: str) -> dict:
    """
    Verilen kategori ve tebligat tarihine göre son günü ve uyarı durumunu hesaplar.

    Dönüş:
        {son_gun: ISO str, kalan_gun: int, uyari: str, renk: str}
    """
    gun = _SURE_TABLOSU.get(kategori, 30)
    try:
        tarih = datetime.fromisoformat(tebligat_tarihi)
        if tarih.tzinfo is None:
            tarih = tarih.replace(tzinfo=timezone.utc)
    except ValueError:
        tarih = datetime.now(timezone.utc)

    son_gun = tarih + timedelta(days=gun)
    bugun = datetime.now(timezone.utc)
    kalan = (son_gun - bugun).days

    if kalan < 0:
        uyari = "gecikti"
    elif kalan <= 2:
        uyari = "2gün"
    elif kalan <= 7:
        uyari = "7gün"
    else:
        uyari = "normal"

    return {
        "son_gun": son_gun.isoformat(),
        "kalan_gun": kalan,
        "uyari": uyari,
        "renk": _UYARI_RENK[uyari],
        "sure_gun": gun,
    }


# ---------------------------------------------------------------------------
# 2. PTT API Katmanı (stub — gerçek API için uygulanacak)
# ---------------------------------------------------------------------------

class PttKatmani:
    """
    PTT E-tebligat API soyutlaması.

    PTT_API_KEY ortam değişkeni varsa gerçek PTT API'ya bağlanır.
    Yoksa stub modunda çalışır (lokal geliştirme için yeterli).
    """

    def __init__(self) -> None:
        self.api_key = os.getenv("PTT_API_KEY", "")
        self.api_url = os.getenv("PTT_API_URL", "https://api.etebligat.ptt.gov.tr/v1")
        self.aktif = bool(self.api_key)
        if not self.aktif:
            logger.info("PTT_API_KEY yok — E-tebligat stub modunda çalışıyor.")

    async def gelen_tebligatlari_al(self, kullanici: str) -> list[dict]:
        """PTT'den yeni gelen tebligatları çeker."""
        if not self.aktif:
            return []
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.get(
                    f"{self.api_url}/gelen",
                    headers={"X-Api-Key": self.api_key, "X-Kullanici": kullanici},
                )
                r.raise_for_status()
                return r.json().get("tebligatlar", [])
        except Exception as e:
            logger.warning("PTT gelen tebligat çekme hatası: %s", e)
            return []

    async def tebligat_gonder(
        self,
        alici: str,
        konu: str,
        icerik: str,
        dosya_yolu: Optional[str] = None,
    ) -> dict:
        """PTT üzerinden e-tebligat gönderir."""
        if not self.aktif:
            return {"basarili": True, "ptt_id": f"STUB-{alici[:6]}", "mesaj": "Deneme modu — PTT'ye gönderilmedi."}
        try:
            import httpx
            payload = {"alici": alici, "konu": konu, "icerik": icerik}
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(
                    f"{self.api_url}/gonder",
                    json=payload,
                    headers={"X-Api-Key": self.api_key},
                )
                r.raise_for_status()
                return {"basarili": True, **r.json()}
        except Exception as e:
            logger.warning("PTT gönderim hatası: %s", e)
            return {"basarili": False, "hata": str(e)}


# Singleton
ptt = PttKatmani()


# ---------------------------------------------------------------------------
# 3. AI Sınıflandırıcı
# ---------------------------------------------------------------------------

_KATEGORI_ACIKLAMA = {
    "itiraz":      "itiraz, itirazın iptali",
    "temyiz":      "temyiz, bozma",
    "istinaf":     "istinaf",
    "bilirkisi":   "bilirkişi raporu, bilirkişi itirazı",
    "karar":       "mahkeme kararı, hüküm",
    "icra_itiraz": "icra itirazı, itirazın kaldırılması",
    "haciz":       "haciz ihbarnamesi, haciz talepnamesi",
    "idare":       "idare mahkemesi, vergi mahkemesi",
    "diger":       "diğer",
}


async def ai_siniflandir(konu: str, icerik: str = "") -> dict:
    """
    70B ile tebligat kategorisi, önceliği ve özetini çıkarır.

    Dönüş:
        {kategori, oncelik, ozet}
    """
    try:
        import litellm
        metin = f"Konu: {konu}\n\nİçerik (ilk 500 karakter): {icerik[:500]}"
        kategori_listesi = "\n".join(f"- {k}: {v}" for k, v in _KATEGORI_ACIKLAMA.items())

        prompt = (
            f"Aşağıdaki Türk hukuku e-tebligatını analiz et:\n\n{metin}\n\n"
            f"Kategoriler:\n{kategori_listesi}\n\n"
            "JSON formatında yanıt ver:\n"
            '{"kategori": "<kategori>", "oncelik": "kritik|onemli|bilgi", '
            '"ozet": "<2 cümle Türkçe özet>"}'
        )

        resp = await litellm.acompletion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
            temperature=0.1,
        )
        raw = resp.choices[0].message.content.strip()

        # JSON çıkar
        import json, re
        m = re.search(r"\{.*?\}", raw, re.DOTALL)
        if m:
            parsed = json.loads(m.group())
            return {
                "kategori": parsed.get("kategori", "diger"),
                "oncelik": parsed.get("oncelik", "bilgi"),
                "ozet": parsed.get("ozet", ""),
            }
    except Exception as e:
        logger.warning("AI sınıflandırma hatası: %s", e)

    return {"kategori": "diger", "oncelik": "bilgi", "ozet": ""}
