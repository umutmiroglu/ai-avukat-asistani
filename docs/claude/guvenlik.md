# Jussi — Güvenlik & Pre-Launch Aksiyon Planı

> Kaynak: Jussi-Denetim-Raporu-20260519.pdf + 4 paralel derin analiz ajanı (2026-05-19)

## Özet Skor

| Alan | Skor | En Kritik Bulgu |
|------|------|-----------------|
| Backend Güvenlik | 4.5/10 | 7 kimlik doğrulamasız endpoint + IDOR |
| Frontend Kalite | 5.5/10 | Memory leak, 0 test, hardcoded renkler |
| DevOps / Altyapı | 3.5/10 | Root container, ~6 GB image, yedek yok |
| GTM / Satış | 7.0/10 | Güçlü konumlama, referans prog. eksik |
| Finansal Model | 7.2/10 | %70-75 GM, churn modeli yok |
| Pazar Konumu | 7.5/10 | SAM ~$50M, Lexpera ana rakip |

**✅ TÜM P0 BULGULAR KAPATILDI (2026-05-19) — Beta lansmanı için hazır.**

---

## ✅ P0 — TAMAMLANDI (2026-05-19)

### ✅ KRİTİK-0 — .env API Key'leri (KAPATILDI)
API key'leri rotate edildi, git geçmişi temizlendi.

### ✅ K-1 — IDOR: Job Endpoint'leri Sahiplik Doğrulaması (KAPATILDI)
`app.py`'de her job endpoint'ine sahiplik kontrolü eklendi.

### ✅ K-3 — Hardcoded Fallback Kimlik Bilgileri (KAPATILDI)
`auth.py`'deki `ImportError` bloğundaki `jussi`/`TEST_PASSWORD` fallback kaldırıldı. DB yüklenemezse `None` (reddedildi) döner.

### ✅ K-4 — 8 Kimlik Doğrulamasız Endpoint (KAPATILDI)
8 endpoint'e `current_user: str = Depends(require_auth)` eklendi:
`api_kontrol.py`, `api_asistan.py`, `api_ekonomi.py`, `yargi_arama.py` (`/ictihat/mutalaa` dahil).

### ✅ K-6 — Production Image'da Geliştirme Araçları (KAPATILDI)
`open-interpreter`, `debugpy`, `selenium`, `jupyter`, `flake8`, `ipython` `requirements.txt`'ten çıkarıldı.

### ✅ P0-DevOps — Root Container + Redis Şifresiz (KAPATILDI)
Dockerfile'a `USER appuser` eklendi, Redis'e `requirepass` eklendi.

---

## P1 — Hafta 2 (Beta Kalite Seviyesi)

### K-2 — Paddle Webhook Replay Saldırısı
`paddle.py`'de timestamp kontrolü yok — geçerli webhook sonsuz kez tekrar oynatılabilir → tier manipülasyonu.

**Düzeltme**:
```python
ts = int(headers.get("paddle-timestamp", 0))
if abs(time.time() - ts) > 300:
    raise HTTPException(400, "Geçersiz timestamp")
```

### K-5 — KVKK Anonimleştirme Tutarsızlığı
`kvkk.py`'deki `anonimize()` yalnızca 2 yerde çağrılıyor. 11+ LLM endpoint'i ham PII'yi Together AI sunucularına iletiyor — KVKK m.12 ihlali riski.

**Düzeltme**: FastAPI middleware olarak tüm `/api/` POST gövdelerine uygula.

### Frontend Memory Leak
`DilekceSekmesi.tsx`'de `EventSource` + `setInterval` cleanup yok. Sekme değişiminde bağlantılar açık kalıyor. Aynı sorun `IcraSekmesi.tsx` ve `ArabuluculukSekmesi.tsx`'de de var (SSE kullanılan tüm sekmelerde kontrol et).

**Düzeltme**:
```typescript
useEffect(() => {
    const es = new EventSource(url);
    const timer = setInterval(poll, 1000);
    return () => { es.close(); clearInterval(timer); };
}, [jobId]);
```

### Dev Mode Auth Bypass — App.tsx:10
`App.tsx` satır 10'da dev mode auth bypass aktif. Bu **production build'de de çalışabilir** — derhal kaldır.

### Diğer P1 Görevler
- `alert()` → Toast (satır 290, 385 ve diğerleri — 9 adet toplamda)
- `Y-2`: LLM hata mesajlarında raw exception expose → generic `"İşlem başarısız"` döndür
- PostgreSQL günlük yedekleme: `pg_dump` + cron + S3/harici depolama
- Silent exception catches (`except Exception: pass`) → `logger.exception(...)` ile değiştir:
  - `belge_rag.py:62, 82, 98, 105, 120`
  - `app.py:546, 1185, 1239`

### LLM Timeout Eksik
`crews/yargilama.py`, `crews/nihai.py`, `crews/dilekce.py` — `Crew.kickoff()` çağrısında timeout yok → sonsuz bekleme riski.

**Düzeltme**: ARQ `job_timeout=1200` zaten var ama crew seviyesinde de ekle:
```python
# crews/llms.py'de veya her crew'da:
crew = Crew(..., max_execution_time=900)  # 15 dakika
```

---

## P2 — Ay 1-2 (Büyüme Altyapısı)

| Görev | Açıklama |
|-------|----------|
| EV Kod İmzalama | Windows Defender false positive — $300-500/yıl, zorunlu |
| Referans programı | Tier sistemine referral kodu desteği |
| Multi-stage Dockerfile | 6 GB → <2 GB hedef |
| ChromaDB HTTP modu | Concurrent write riskini ortadan kaldır (ayrı container) |
| Frontend test suite | Vitest: login, dava oluşturma, export smoke testleri |
| Churn modeli | <5%/ay hedef, cohort analizi altyapısı |
| Y-3: Token blacklist | JWT iptal mekanizması (Redis tabanlı) |
| Y-4: Rate limiting | LLM endpoint'lerine `slowapi` ile istek sınırı |
| Test coverage | `tests/test_yargilama.py`, `test_nihai.py`, `test_jobs.py` ekle (0% coverage) |
| Magic numbers | `JOB_TTL_DAYS`, `NOTIFICATION_WINDOW_H` sabitleri `config.py`'ye taşı |
| Code duplication | 3 crew'daki `_bekle()`, `_yargi_mcp_baglanti()` → `crews/common.py` |
| f-string SQL | `finans_db.py` dinamik UPDATE'lerde enum/constant kullan, f-string kaldır |
| Redis TTL optimize | Başarılı job → hemen sil; hata job → 24h TTL (şu an her ikisi 7 gün) |

---

## Güçlü Yönler (Rapor'dan)

- 39 özellik üretimde, teknik derinlik yüksek
- Türk hukuku odaklı RAG + MCP yapısı benzersiz
- Paddle entegrasyonu olgun, abonelik sistemi hazır
- %63 fiyat avantajı Lexpera+ChatGPT'ye karşı (1.500 vs 4.050 TRY/ay)
- UYAP Chrome extension (E35) rakiplerde yok
- Tauri desktop + Flutter mobile çok kanal hazır
- "Midnight Counsel" design sistemi profesyonel ve sektöre uygun
- ARQ + Redis job queue mimarisi sağlam (max_jobs, timeout, TTL doğru)
- JWT auth katmanı oturmuş, tier sistemi hazır
- ChromaDB singleton pattern güvenli (async context'te thread-safe)
