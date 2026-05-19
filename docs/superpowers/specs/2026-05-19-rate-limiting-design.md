# Rate Limiting — Tasarım Dokümanı

**Tarih:** 2026-05-19  
**Kapsam:** P2-A — LLM maliyet koruması + abuse önleme  
**Durum:** Onaylandı

---

## Amaç

Tier bazlı iki katmanlı rate limiting: LLM-heavy endpoint'ler için sıkı, genel authenticated endpoint'ler için geniş limitler. Abuse ve maliyet kontrolü sağlanır; kullanıcıya tier yükseltme notu gösterilir.

---

## Limit Tablosu

| Tier | LLM endpoint'leri (istek/dk) | Genel authenticated (istek/dk) |
|------|------------------------------|--------------------------------|
| stajyer | 2 | 10 |
| solo_pro | 5 | 30 |
| buro_standard | 10 | 60 |
| buro_pro | 30 | 200 |

**LLM endpoint'leri (kategori: `llm`):**
- `POST /api/dava`
- `POST /api/arabuluculuk`
- `POST /api/icra`
- `POST /api/ictihat/toplu`
- `POST /api/kontrol`

**Genel authenticated (kategori: `genel`):** Yukarıdakiler dışındaki tüm `Bearer` token gerektiren endpoint'ler.

**Muaf endpoint'ler (rate limit uygulanmaz):**
- `/api/auth/*` — kendi login rate limiti var
- `/saglik`, `/health` — sağlık kontrolü
- `*/events` — SSE açık bağlantı, tick başına istek sayılmaz

---

## Teknik Mimari

### Dosya

`rate_limit.py` — bağımsız modül. `app.py`'e şu şekilde eklenir:

```python
from rate_limit import RateLimitMiddleware
app.add_middleware(RateLimitMiddleware)
```

### Middleware Akışı

```
Request
  │
  ├─ Muaf path? → geç
  │
  ├─ Authorization header parse → verify_token_tier()
  │     ├─ Token yok/geçersiz → geç (require_auth zaten korur)
  │     └─ {username, tier}
  │
  ├─ Path → kategori: "llm" veya "genel"
  │
  ├─ Redis key: rl:{username}:{kategori}:{YYYY-MM-DDHH:MM}
  │     INCR + EXPIRE 60s (atomik, fixed window)
  │
  ├─ Sayaç > limit → 429
  └─ Sayaç ≤ limit → devam
```

### Redis Key Yapısı

```
rl:{username}:{kategori}:{YYYY-MM-DDHH:MM}
```

Örnek: `rl:emre:llm:2026-05-1914:32`

- Fixed window (dakika bazlı) — `INCR`; `EXPIRE 60s` yalnızca ilk INCR'da (count==1) set edilir, her istekte sıfırlanmaz
- Atomik — race condition riski yok

### 429 Response

```json
{
  "hata": "Çok fazla istek. 23 saniye sonra tekrar deneyin.",
  "upgrade_notu": "Solo Pro planına geçerek limitinizi artırabilirsiniz."
}
```

- `Retry-After` header eklenir (kalan saniye)
- `upgrade_notu` yalnızca `stajyer` ve `solo_pro` için — `buro_*` tier'larında gösterilmez

### Config (rate_limit.py içinde)

```python
LIMITLER = {
    "stajyer":       {"llm": 2,  "genel": 10},
    "solo_pro":      {"llm": 5,  "genel": 30},
    "buro_standard": {"llm": 10, "genel": 60},
    "buro_pro":      {"llm": 30, "genel": 200},
}

LLM_ENDPOINTLER = frozenset({
    "POST /api/dava",
    "POST /api/arabuluculuk",
    "POST /api/icra",
    "POST /api/ictihat/toplu",
    "POST /api/kontrol",
})
```

---

## Hata Yönetimi

| Durum | Davranış |
|-------|----------|
| Redis erişilemez | `fail open` — istek geçer, log atılır, servis durdurulamaz |
| Tier bilinmiyor / parse hatası | `stajyer` limitleri uygulanır (güvenli default) |
| Token geçersiz | Middleware geçer, `require_auth` depedency zaten bloklar |

---

## Test Planı

`tests/test_rate_limit.py` — Redis mock ile:

| Test | Beklenti |
|------|----------|
| Limit altında istek | 200 |
| Limit+1. istek | 429 + Retry-After header |
| stajyer LLM → 3. istek | 429 |
| buro_pro LLM → 31. istek | 429 |
| Muaf endpoint (`/saglik`) | Rate limit uygulanmaz |
| Redis down | İstek geçer (fail open) |
| Bilinmeyen tier | stajyer limiti uygulanır |
| `upgrade_notu` stajyer'da | Mevcut |
| `upgrade_notu` buro_pro'da | Yok |

---

## app.py Değişiklikleri

1. `from rate_limit import RateLimitMiddleware` import ekle
2. `app.add_middleware(RateLimitMiddleware)` — mevcut `CORSMiddleware`'den sonra
3. Middleware, Redis'e `request.app.state.redis` üzerinden erişir (lifespan başlatıldıktan sonra geçerli)

---

## Kapsam Dışı

- IP bazlı rate limiting (kullanıcı bazlı yeterli)
- Sliding window algoritması (fixed window performans/basitlik dengesi için yeterli)
- Frontend'de countdown göstergesi (P2 sonrası değerlendirilebilir)
