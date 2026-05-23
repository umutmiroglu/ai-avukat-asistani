# Jussi — P2 Denetim Bulguları (2026-05-24)

> 5 paralel ajan denetimi: Auth/Security · Module APIs · Database · Pipeline · Tests
> Tümü okuma-only inceleme, kod değiştirilmedi.

---

## Durum Özeti

| Kategori | Kritik | Orta/Yüksek | Düşük |
|----------|--------|-------------|-------|
| Auth & Security | 1 | 2 | 2 |
| Module APIs | 3 | 8 | 3 |
| Database Layer | 4 | 5 | 1 |
| Pipeline & ARQ | 0 | 3 | 2 |
| Tests & Frontend | — | 4 | 3 |
| **Toplam** | **8** | **22** | **11** |

---

## 🔴 KRİTİK — Sprint 1 (Bu Hafta)

### K-1 Blacklist Bypass — 5 Modül
**Dosyalar:** `moduller/risk_skoru/api_risk.py`, `moduller/toplanti/api_toplanti.py`, `moduller/celiski/api_celiski.py`, `moduller/uyap_zeka/api_uyap_zeka.py`, `moduller/dava_dna/api_dava_dna.py`

Bu 5 modül `require_auth` yerine eski `verify_token()` pattern'ı kullanıyor. Kullanıcı logout yapıp token blacklist'e alınsa bile bu endpoint'lere erişim mümkün.

**Semptom:**
```python
# YANLIŞ — blacklist kontrolü yok
from auth import verify_token
avukat_id = verify_token(auth_header[7:])

# DOĞRU — blacklist + Request ile
kullanici: str = Depends(require_auth)
```

**Düzeltme:** Her endpoint'e `kullanici: str = Depends(require_auth)` + fonksiyon imzasına `request: Request` ekle.

---

### K-2 SQL Injection — 4 DB Dosyası
**Dosyalar:**
- `moduller/etebligat/etebligat_db.py` ~satır 114
- `moduller/muvekkil_portal/muvekkil_db.py` ~satır 210
- `moduller/whatsapp/whatsapp_db.py` ~satır 242
- `moduller/dava_kasasi/dava_kasasi_db.py` ~satır 238

Dinamik `SET` cümleleri f-string ile inşa ediliyor:
```python
# YANLIŞ
f"UPDATE etebligatlar SET {set_clause} WHERE id = ? AND avukat_id = ?"

# DOĞRU — whitelist enum + sabit sütun eşlemesi
IZINLI_ALANLAR = {"durum": "durum", "okundu": "okundu"}
if alan not in IZINLI_ALANLAR:
    raise ValueError("Geçersiz alan")
```

Whitelist var ama string interpolasyon pattern'ı risk taşıyor. Sabit sütun eşlemesiyle parameterized query kullanılmalı.

---

### K-3 WhatsApp Webhook — HMAC Bypass + Race Condition
**Dosya:** `moduller/whatsapp/api_whatsapp.py`

İki ayrı sorun:
1. İmza doğrulaması başarısız olsa bile HTTP 200 dönüyor (saldırgan mesaj enjekte edebilir).
2. Webhook 200 döndükten sonra arka planda mesaj işleniyor → race condition.
3. Async endpoint içinde `litellm.completion()` senkron çağrısı yapılıyor.

**Düzeltme:**
```python
if not imza_gecerli:
    raise HTTPException(status_code=403, detail="Geçersiz imza")
# Sonra işle
```

---

### K-4 Müvekkil Portal — Typo + TOCTOU
**Dosya:** `moduller/muvekkil_portal/api_muvekkil_portal.py` ~satır 210

```python
# BUG: "muvekkillerr" (3 r) — None dönüyor
muvekkillerr = _db.muvekkil_listele(kullanici)
return muvekkillerr  # None dönüyor
```

Ek olarak: dava atama endpoint'inde müvekkil validasyonu auth kontrolünden önce yapılıyor (TOCTOU — başka kullanıcının müvekkilini görebilme riski).

---

## 🟡 ORTA / YÜKSEK — Sprint 2 (Önümüzdeki Hafta)

### O-1 R1 Timeout 120sn, Fallback Yok
**Dosya:** `services/model_router.py` satır ~157, `jobs.py` satır ~452

- R1 timeout = 120sn, timeout'ta fallback yok → pipeline tamamen kırılıyor.
- R1 (120s) + Sonnet (90s) + format (90s) + crew ≈ 300s+ → `job_timeout=1200` (20dk) yetersiz olabilir.

**Önerilen:**
- R1 timeout → 180sn
- `job_timeout` → 1800sn (30dk)
- R1 timeout'ta Sonnet'e fallback ekle

---

### O-2 task_type Registry Eksiklikleri
**Dosyalar:** `tasks/pipeline_tasks.py`, `services/model_router.py`

Tanımsız task_type sessizce Llama 70B'ye fallback yapıyor; hata vermiyor. Şu task_type'lar pipeline_tasks `_GOREV_ACIKLAMALARI` dict'inde eksik:
- `computable_law`
- `uyap_zeka` (birden fazla: `uyap_durusma`, `uyap_karar`)

**Düzeltme:** `model_router.py`'de `TaskType` Literal'e bu değerleri ekle; `_GOREV_ACIKLAMALARI`'nı tamamla.

---

### O-3 KVKK Eksiklikleri — 2 Modül + Genel
**Dosyalar:** `moduller/etebligat/api_etebligat.py`, `moduller/risk_skoru/api_risk.py`, `kvkk.py`

- `etebligat` ve `risk_skoru` modülleri kullanıcı metnini LLM'e göndermeden önce `kvkk.anonimize()` çağırmıyor.
- `kvkk.py` regex'leri şunları yakalamıyor: isim/soyisim, adresler, IPv4, kart numaraları.

---

### O-4 Rate Limit Bypass
**Dosya:** `rate_limit.py`

- Bearer/token header yoksa middleware `call_next()` yapıyor → anonim istekler rate limit'e girmiyor.
- `/events` suffix tüm SSE'leri muaf ediyor (gözden geçirilmeli).
- Redis hatası → fail open (tasarımsal ama izlenmeli).

---

### O-5 SSE Token URL Loglarına Düşüyor
**Dosya:** `app.py` — SSE endpoint'leri

`?token=` query param Uvicorn access log'una yazılıyor. Production'da log maskeleme gerekiyor:

```python
# Uvicorn başlatırken veya log filter ile token'ı temizle
```

---

### O-6 Database Exception/Rollback Eksiklikleri
**Dosyalar:** `computable_law_db.py`, `politika_db.py`, `toplanti_db.py`, `muvekkil_rapor_db.py`

Bu dosyalarda context manager yok veya exception durumunda rollback yapılmıyor. Threading lock kullanılanlar (`toplanti_db.py`, `muvekkil_rapor_db.py`) hata durumunda lock'u serbest bırakmıyor.

**Düzeltme:** `@contextmanager` + try/except/rollback pattern'ını standartlaştır.

---

### O-7 skills Modülü — user_id Eksik Enqueue
**Dosya:** `moduller/skills/api_skills.py` ~satır 231-238

Skill prompt pipeline'a enqueue edilirken `user_id` parametresi gönderilmiyor. Pipeline log'larında kullanıcı takibi yapılamıyor.

---

### O-8 celiski Modülü — Auth + Idempotency
**Dosya:** `moduller/celiski/api_celiski.py`

- Auth: manual `verify_token()` kullanıyor, başarısız olursa `avukat_id=""` kalıyor.
- Belge idempotency yok: aynı analiz birden çağrılırsa duplicate işlem.

---

## 🟠 Test Coverage Boşlukları

### Eksik Test Dosyası
- `tests/test_toplanti.py` — hiç yok

### Kritik Senaryo Boşlukları

| Senaryo | Durum |
|---------|-------|
| Pipeline timeout / Redis kesilmesi | Test yok |
| Expired / malformed / imzası bozuk JWT | Test yok |
| Kazanma idempotent kayıt (duplicate önleme) | Test yok |
| `_dava_gec()` geçersiz düğüm ID / sonsuz döngü | Test yok |
| Frontend: API error state (500 / 401 / timeout) | Stub hep `ok: true` |

### Frontend Coverage
46 sekme/bileşenden 28'i test ediliyor (%61 eksik). Öncelikli eklenecekler:
- `EtebligatSekmesi`, `WhatsAppSekmesi`, `ComputableLawSekmesi`

---

## Temiz / Onaylı Alanlar

- JWT blacklist implementasyonu (auth.py) — doğru, kapsamlı test edilmiş (20 test)
- Paddle HMAC doğrulaması + timestamp penceresi — standart
- ARQ job TTL config'ten alınıyor (`JOB_TTL_BASARILI=1h`, `JOB_TTL_HATA=24h`)
- crews/common.py — `bekle()` + `yargi_mcp_baglanti()` doğru refactor edilmiş
- Redis durum yazımı (`tamamlandi` / `hata` / `isleniyor`) — tutarlı
- ETebligat PTT API stub modu — development için kabul edilebilir
- kazanma_db.py, skills_db.py, radar_db.py — migration'lar idempotent, SQL güvenli
- conftest.py fixture'ları — LLM/arq/crewai skip'leri Mac ortamı için doğru çalışıyor

---

## Sprint Planı

### Sprint 1 — Bu Hafta (~4-5 saat)
```
[ ] K-1 Blacklist bypass — 5 modülde Depends(require_auth) geçişi
[ ] K-2 SQL injection — 4 DB dosyasında f-string → whitelist enum
[ ] K-3 WhatsApp HMAC — imza başarısızsa 403 fırlat
[ ] K-4 muvekkil_portal typo + TOCTOU düzeltme
```

### Sprint 2 — Önümüzdeki Hafta (~6-8 saat)
```
[ ] O-1 R1 timeout 180sn + job_timeout 1800sn + Sonnet fallback
[ ] O-2 task_type registry tamamlama (computable_law, uyap_zeka)
[ ] O-3 KVKK: etebligat + risk_skoru modülleri + kvkk.py genişletme
[ ] O-4 Rate limit: anonim istek koruması
[ ] O-5 SSE token URL log maskeleme
[ ] O-6 DB context manager standardizasyonu (4 dosya)
[ ] O-7 skills user_id enqueue düzeltme
[ ] O-8 celiski auth + idempotency
```

### Sprint 3 — Test Coverage (~3-4 saat)
```
[ ] test_toplanti.py oluştur
[ ] Pipeline timeout senaryoları
[ ] JWT edge case testleri (expired, malformed)
[ ] Kazanma idempotent kayıt testi
[ ] Frontend error state mock'ları
```

---

*Oluşturulma: 2026-05-24 — 5 paralel ajan denetimi*
*Bir sonraki güncelleme: Sprint 1 tamamlandıktan sonra*
