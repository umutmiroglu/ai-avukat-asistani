"""
notifications.py — Firebase Cloud Messaging (FCM) bildirim servisi.

Kullanım:
  bildirim_gonder(fcm_token, baslik, mesaj) → bool

Ortam değişkeni:
  FIREBASE_KEY_PATH — serviceAccountKey.json yolu (zorunlu; eksikse bildirim_gonder() False döner)
"""
import os

import firebase_admin
from firebase_admin import credentials, messaging

_app = None


def _get_app():
    global _app
    if _app is None:
        key_path = os.getenv("FIREBASE_KEY_PATH")
        if not key_path:
            raise RuntimeError("FIREBASE_KEY_PATH env değişkeni tanımlı değil.")
        cred = credentials.Certificate(key_path)
        _app = firebase_admin.initialize_app(cred)
    return _app


def bildirim_gonder(fcm_token: str, baslik: str, mesaj: str) -> bool:
    """FCM bildirimi gönderir. Başarılıysa True, hata varsa False döner."""
    try:
        _get_app()
        messaging.send(
            messaging.Message(
                notification=messaging.Notification(title=baslik, body=mesaj),
                token=fcm_token,
            )
        )
        return True
    except Exception:
        return False
