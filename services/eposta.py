"""
services/eposta.py — E-posta gönderimi (Brevo API).

Ortam değişkenleri:
  EPOSTA_API_KEY   — Brevo API anahtarı; tanımlı değilse gönderim yapılmaz,
                     içerik logger.info ile loglanır (yerel geliştirme modu).
  EPOSTA_GONDEREN  — gönderen adres (varsayılan: no-reply@jussi.tr)
"""
import logging
import os

import httpx

logger = logging.getLogger(__name__)

_BREVO_URL = "https://api.brevo.com/v3/smtp/email"


def gonder(alici: str, konu: str, govde: str) -> bool:
    """Düz metin e-posta gönderir. Başarıda True, hatada False döner (fırlatmaz)."""
    api_key = os.getenv("EPOSTA_API_KEY")
    if not api_key:
        logger.info(
            "EPOSTA_API_KEY tanımlı değil — e-posta gönderilmedi, loglandı: "
            "alici=%s konu=%s govde=%r", alici, konu, govde,
        )
        return True
    gonderen = os.getenv("EPOSTA_GONDEREN", "no-reply@jussi.tr")
    try:
        yanit = httpx.post(
            _BREVO_URL,
            headers={"api-key": api_key, "Content-Type": "application/json"},
            json={
                "sender": {"email": gonderen, "name": "Jussi"},
                "to": [{"email": alici}],
                "subject": konu,
                "textContent": govde,
            },
            timeout=10,
        )
        if yanit.status_code >= 400:
            logger.error("E-posta gönderilemedi: %s %s", yanit.status_code, yanit.text[:200])
            return False
        return True
    except Exception:
        logger.exception("E-posta gönderim hatası: alici=%s", alici)
        return False
