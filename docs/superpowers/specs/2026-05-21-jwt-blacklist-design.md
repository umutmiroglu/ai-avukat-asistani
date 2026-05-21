# JWT Token Blacklist — Tasarım Dokümanı

**Tarih:** 2026-05-21  
**Kapsam:** P2-B — Y-3: Token iptal mekanizması  
**Durum:** Onaylandı

---

## Amaç

JWT token'lar 7 gün geçerli. Kullanıcı logout yaptığında veya hesap ihlali durumunda aktif token'lar geçersiz kılınamıyor. Bu tasarım Redis tabanlı kullanıcı bazlı blacklist ile iki senaryoyu kapatır:
1. Kullanıcı logout → kendi token'ı anında geçersiz
2. Admin zorla iptal → hedef kullanıcının tüm oturumları anında sonlandırılır

---

## Mekanizma — Kullanıcı Bazlı Zaman Damgası

Token formatı değişmez. Logout/iptal olayında Redis'e bir zaman damgası yazılır. Her authenticated request'te token'ın `iat` (issued-at) alanı bu zaman damgasıyla karşılaştırılır.

### Redis Key Yapısı

```
bl:user:{username}  →  unix timestamp (float, UTC)
TTL: 604800 saniye (7 gün = TOKEN_EXPIRE_DAYS)
```

Örnek: `bl:user:emre → 1747821600.0`

### Doğrulama Mantığı

```
token.iat < bl:user:{username}  →  401 "Oturum sonlandırıldı."
token.iat >= bl:user:{username} →  geçerli
bl:user:{username} yok          →  geçerli (blacklist kaydı yok)
```

**Yeni login sonrası:** Yeni token'ın `iat` değeri her zaman revoke zamanından büyük olacağı için kullanıcı yeniden giriş yapabilir — Redis kaydı silinmesine gerek yok.

---

## Değişen / Eklenen Dosyalar

| Dosya | Değişiklik |
|-------|------------|
| `auth.py` | `verify_token_tier` → `iat` eklenir; `check_blacklist(username, iat, redis)` helper; `require_auth` + `require_auth_info` blacklist kontrolü yapar |
| `app.py` | `POST /api/auth/logout` endpoint; `POST /api/admin/kullanici/{username}/revoke` endpoint; SSE endpoint'lerinde blacklist kontrolü; `cikisYap()` JS fonksiyonu güncellenir |
| `tests/test_blacklist.py` | Yeni test dosyası |

---

## API Endpoint'leri

### `POST /api/auth/logout`

```
Auth:     Bearer token (require_auth)
Body:     yok
Response: 200 {"mesaj": "Çıkış yapıldı."}
```

Token'dan `username` alınır → `bl:user:{username} = now()` Redis'e yazılır, TTL 7 gün.

### `POST /api/admin/kullanici/{username}/revoke`

```
Auth:     Bearer token (require_admin)
Path:     username — hedef kullanıcı
Body:     yok
Response: 200 {"mesaj": "{username} oturumları sonlandırıldı."}
         404 {"hata": "Kullanıcı bulunamadı."} (opsiyonel doğrulama)
```

Aynı mekanizma — hedef kullanıcı için `bl:user:{username} = now()`.

---

## auth.py Değişiklikleri

### `verify_token_tier` — `iat` alanı eklenir

```python
def verify_token_tier(token: str) -> dict:
    """Token doğrular, {'sub': username, 'tier': tier, 'iat': iat} döner."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if not sub:
            raise HTTPException(status_code=401, detail="Geçersiz token.",
                                headers={"WWW-Authenticate": "Bearer"})
        return {
            "sub": sub,
            "tier": payload.get("tier", "stajyer"),
            "iat": payload.get("iat", 0),
        }
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token süresi dolmuş.",
                            headers={"WWW-Authenticate": "Bearer"})
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Geçersiz token.",
                            headers={"WWW-Authenticate": "Bearer"})
```

### `check_blacklist` — yeni async helper

```python
async def check_blacklist(username: str, iat: int, redis) -> None:
    """Token iat değeri revoke zamanından önceyse 401 fırlatır."""
    revoke_time = await redis.get(f"bl:user:{username}")
    if revoke_time and iat < float(revoke_time):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Oturum sonlandırıldı. Lütfen tekrar giriş yapın.",
            headers={"WWW-Authenticate": "Bearer"},
        )
```

### `require_auth` — Request inject + blacklist kontrolü

```python
async def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    request: Request = None,
) -> str:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Yetkilendirme gerekli.",
                            headers={"WWW-Authenticate": "Bearer"})
    info = verify_token_tier(credentials.credentials)
    r = getattr(getattr(request, "app", None), "state", None)
    if r:
        redis = getattr(r, "redis", None)
        if redis:
            await check_blacklist(info["sub"], info["iat"], redis)
    return info["sub"]
```

`require_auth_info` — aynı şekilde `Request` inject + `check_blacklist` çağrısı.

---

## app.py Değişiklikleri

### Logout endpoint

```python
@app.post("/api/auth/logout")
async def logout(request: Request, kullanici: str = Depends(require_auth)):
    r = request.app.state.redis
    now = datetime.now(timezone.utc).timestamp()
    await r.set(f"bl:user:{kullanici}", str(now), ex=TOKEN_EXPIRE_DAYS * 86400)
    return {"mesaj": "Çıkış yapıldı."}
```

### Admin revoke endpoint

Mevcut admin endpoint'leriyle aynı pattern: `require_auth` + `_admin_gerektir(mevcut)`.

```python
@app.post("/api/admin/kullanici/{username}/revoke")
async def admin_revoke_session(
    username: str,
    request: Request,
    mevcut: str = Depends(require_auth),
):
    _admin_gerektir(mevcut)
    r = request.app.state.redis
    now = datetime.now(timezone.utc).timestamp()
    await r.set(f"bl:user:{username}", str(now), ex=TOKEN_EXPIRE_DAYS * 86400)
    return {"mesaj": f"{username} oturumları sonlandırıldı."}
```

### SSE endpoint'lerinde blacklist kontrolü

SSE endpoint'leri `Depends(require_auth)` kullanamaz (EventSource header kısıtı). Manuel token parse sonrası `check_blacklist` çağrılır:

```python
# verify_token sonrası:
raw_payload = jwt.decode(raw_token, JWT_SECRET, algorithms=[ALGORITHM])
iat = raw_payload.get("iat", 0)
await check_blacklist(mevcut_kullanici, iat, r)
```

### Web UI `cikisYap()` güncellenmesi

```javascript
async function cikisYap() {
    const token = getToken();
    if (token) {
        await fetch('/api/auth/logout', {
            method: 'POST',
            headers: { 'Authorization': 'Bearer ' + token }
        }).catch(() => {});
    }
    localStorage.removeItem('jussi_token');
    localStorage.removeItem('jussi_user');
    gosterLoginForm();
}
```

---

## Hata Yönetimi

| Durum | Davranış |
|-------|----------|
| Redis erişilemez | `fail open` — `check_blacklist` exception'ı yakalar, istek geçer |
| `iat` eksik token | `iat=0` varsayılır → revoke_time varsa engellenir (güvenli default) |
| Blacklist kaydı yok | İstek geçer |
| Yeni login sonrası revoke kaydı | Yeni `iat > revoke_time` → geçerli, sorun yok |
| Admin geçersiz username | Redis'e yazar (zararı yok), isteğe bağlı DB doğrulaması |

`check_blacklist` içinde Redis exception'ı yakala:

```python
async def check_blacklist(username: str, iat: int, redis) -> None:
    try:
        revoke_time = await redis.get(f"bl:user:{username}")
        if revoke_time and iat < float(revoke_time):
            raise HTTPException(status_code=401,
                                detail="Oturum sonlandırıldı. Lütfen tekrar giriş yapın.",
                                headers={"WWW-Authenticate": "Bearer"})
    except HTTPException:
        raise
    except Exception:
        logger.warning("Blacklist Redis erişim hatası — fail open: user=%s", username)
```

---

## Test Planı

`tests/test_blacklist.py` — mock Redis ile:

| Test | Beklenti |
|------|----------|
| Logout → sonraki istek | 401 "Oturum sonlandırıldı" |
| Admin revoke → hedef kullanıcı | 401 |
| Revoke sonrası yeni login tokeni | 200 (iat > revoke_time) |
| Blacklist kaydı yok | 200 |
| Redis down → fail open | 200 |
| `iat=0` + revoke_time var | 401 (güvenli default) |
| `check_blacklist` direkt unit test | Doğru timestamp karşılaştırması |

---

## Muaf Endpoint'ler

Rate limiting ile aynı muafiyetler:
- `/api/auth/login` — login zaten blacklist öncesi
- `/api/auth/logout` — `require_auth` çağırır ama token artık blacklist'te olmadığı için çalışır; çift logout zararsız
- `/saglik`, `/health`

---

## Kapsam Dışı

- Per-device (jti bazlı) granüler token iptal
- Tauri `AuthContext.tsx` logout güncellemesi (ayrı frontend görevi)
- Token yenileme (refresh token) mekanizması
