"""
config.py — Uygulama genelinde sabit değerler.

Tüm magic number'lar buradan alınır; değişiklik tek yerde yapılır.
"""

# ---------------------------------------------------------------------------
# Redis TTL (saniye)
# ---------------------------------------------------------------------------

# Başarıyla tamamlanan job'lar: frontend'in sonucu çekebilmesi için 1 saat
JOB_TTL_BASARILI = 3600          # 1 saat

# Hatalı job'lar: avukat hata mesajını görebilsin diye 24 saat
JOB_TTL_HATA = 86400             # 24 saat

# Blacklist revoke anahtarı: token ömrü (7 gün) + 1 gün tampon
BLACKLIST_TTL = 86400 * 8        # 8 gün

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

TOKEN_EXPIRE_DAYS = 7

# Login rate limit
LOGIN_LIMIT = 10                 # max deneme sayısı
LOGIN_WINDOW = 60                # saniye (dakika başına 10 deneme)

# ---------------------------------------------------------------------------
# İş limitleri
# ---------------------------------------------------------------------------

NOTIFICATION_WINDOW_H = 24       # kaç saat önceden duruşma bildirimi gönderilir
MAX_DOSYA_BOYUTU = 3 * 1024 * 1024  # 3 MB — belge yükleme limiti

# ---------------------------------------------------------------------------
# ARQ worker
# ---------------------------------------------------------------------------

ARQ_MAX_JOBS = 2
ARQ_JOB_TIMEOUT = 1200           # saniye (20 dakika)
ARQ_MAX_TRIES = 1
