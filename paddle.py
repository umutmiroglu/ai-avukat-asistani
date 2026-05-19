"""
paddle.py — Paddle Billing webhook doğrulama ve tier güncelleme.

Paddle Billing webhook imzası:
  Paddle-Signature: ts=<timestamp>;h1=<hmac-sha256>

Doğrulama:
  payload = f"{ts}:{raw_body}"
  beklenen = hmac_sha256(PADDLE_WEBHOOK_SECRET, payload)
  beklenen == h1
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from typing import Optional

logger = logging.getLogger(__name__)

# Paddle price_id → tier eşleşmesi (boş env var'ları atla)
PRICE_TO_TIER: dict[str, str] = {
    price_id: tier
    for price_id, tier in [
        (os.getenv("PADDLE_PRICE_STAJYER",        ""), "stajyer"),
        (os.getenv("PADDLE_PRICE_SOLO_PRO",       ""), "solo_pro"),
        (os.getenv("PADDLE_PRICE_BURO_STANDARD",  ""), "buro_standard"),
        (os.getenv("PADDLE_PRICE_BURO_PRO",       ""), "buro_pro"),
    ]
    if price_id  # boş key'leri haritadan dışla
}


def verify_signature(raw_body: bytes, paddle_signature: str) -> bool:
    """Paddle-Signature header'ını doğrular."""
    secret = os.getenv("PADDLE_WEBHOOK_SECRET", "")
    if not secret:
        logger.error(
            "PADDLE_WEBHOOK_SECRET ayarlanmamış! "
            "Tüm Paddle webhook'ları reddediliyor."
        )
        return False

    parts = {}
    for part in paddle_signature.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            parts[k] = v

    ts = parts.get("ts", "")
    h1 = parts.get("h1", "")
    if not ts or not h1:
        return False

    try:
        if abs(time.time() - int(ts)) > 300:
            logger.warning("Paddle webhook timestamp süresi dolmuş: ts=%s", ts)
            return False
    except (ValueError, TypeError):
        logger.warning("Paddle webhook timestamp parse hatası: ts=%r", ts)
        return False

    payload = f"{ts}:{raw_body.decode('utf-8')}".encode()
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, h1)


def _price_to_tier(price_id: str) -> Optional[str]:
    return PRICE_TO_TIER.get(price_id)


def handle_event(body: dict) -> Optional[str]:
    """
    Webhook event'ini işler.
    Döner: log mesajı veya None (ilgisiz event).
    """
    import db as _db

    event_type = body.get("event_type", "")
    data       = body.get("data", {})

    # Kullanıcı adı custom_data'dan alınır
    custom_data = data.get("custom_data") or {}
    if isinstance(custom_data, str):
        try:
            custom_data = json.loads(custom_data)
        except Exception:
            custom_data = {}
    username = custom_data.get("username", "")

    if not username:
        logger.warning("Paddle webhook %s: custom_data'da username yok, atlandı. data=%s", event_type, str(data)[:200])
        return f"Webhook {event_type}: username yok, atlandı."

    if event_type in ("subscription.activated", "subscription.updated"):
        items = data.get("items", [])
        price_id = items[0].get("price", {}).get("id", "") if items else ""
        tier = _price_to_tier(price_id)
        if tier is None:
            logger.warning("Paddle webhook: bilinmeyen price_id=%s, stajyer'e düşürülüyor.", price_id)
            tier = "stajyer"

        sub_id     = data.get("id", "")
        cust_id    = data.get("customer_id", "")
        status     = data.get("status", "active")
        period_end = data.get("current_billing_period", {}).get("ends_at")

        user = _db.get_user(username)
        if user:
            _db.update_user_tier(username, tier)
            _db.upsert_paddle_subscription(
                user_id=user["id"],
                paddle_subscription_id=sub_id,
                paddle_customer_id=cust_id,
                tier=tier,
                status=status,
                current_period_end=period_end,
            )
            return f"Webhook: {username} → {tier}"

    elif event_type == "subscription.cancelled":
        _db.update_user_tier(username, "stajyer")
        return f"Webhook: {username} iptal → stajyer"

    return f"Webhook {event_type}: işlenmedi."
