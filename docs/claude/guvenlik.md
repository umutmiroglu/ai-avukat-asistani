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

**Sonuç: Beta lansmanı P0 bulgular kapatılmadan yapılmamalı.**

---

## KRİTİK-0 — .env Gerçek API Key'leri Git'te Açıkta

`.env` dosyası git geçmişine commit edilmiş durumda. Açıkta olan anahtarlar:
- `GROQ_API_KEY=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`
- `GEMINI_API_KEY=AIzaSyCeQwbLuZQgukFMLTiwB6ZF4Ji_Su8aRLg`
- `TOGETHERAI_API_KEY=tgp_v1_5S8XBRF8v_2thuFmC0NrcahOf3Fa2EzuVtDqPSnztRE`

**Derhal yapılacaklar:**
1. Tüm bu anahtarları servis panellerinde (Groq, Google AI Studio, Together AI) iptal et ve yenisini oluştur
2. Repo'dan geçmişi temizle: `git filter-branch` veya `git-secrets` / `BFG Repo-Cleaner`
3. `.gitignore`'a `.env` satırının var olduğunu doğrula (zaten var — ama bu commit öncesine eklendi)

---

## P0 — Hafta 1 (Beta Öncesi Engeller)

### K-1 — IDOR: Job Endpoint'leri Sahiplik Doğrulaması Yapmıyor
`GET /api/dava/{job_id}`, `/pdf`, `/docx`, `/events` — token'daki username Redis hash'indeki `kullanici` alanıyla karşılaştırılmıyor. Herhangi bir geçerli kullanıcı başkasının dava dosyasını okuyabilir.

**Düzeltme** (`app.py` — her job endpoint'inde):
```python
job_data = await redis.hgetall(f"job:{job_id}")
if job_data.get("kullanici") != current_user:
    raise HTTPException(403, "Erişim yetkiniz yok")
```

### ✅ K-3 — Hardcoded Fallback Kimlik Bilgileri (KAPATILDI)
`auth.py`'deki `ImportError` bloğundaki `jussi`/`TEST_PASSWORD` fallback kaldırıldı. DB yüklenemezse `None` (reddedildi) döner.

### K-4 — 7 Kimlik Doğrulamasız Endpoint
`Depends(require_auth)` eksik olan endpoint'ler:

| Endpoint | Dosya | Risk |
|----------|-------|------|
| `POST /kontrol` | `api_kontrol.py` | Ücretsiz AI kullanımı |
| `GET /kontrol/rapor/pdf` | `api_kontrol.py` | IDOR + veri sızıntısı |
| `GET /kontrol/rapor/word` | `api_kontrol.py` | IDOR + veri sızıntısı |
| `POST /asistan/sohbet` | `api_asistan.py` | Ücretsiz RAG erişimi |
| `POST /asistan/mevzuat/yukle` | `api_asistan.py` | Doğrulamasız dosya yükleme |
| `POST /ekonomi/rapor` | `api_ekonomi.py` | Ücretsiz AI kullanımı |
| `POST /ictihat/ara` | `yargi_arama.py` | Ücretsiz içtihat arama |
| `POST /ictihat/mutalaa` | `yargi_arama.py` | Ücretsiz AI kullanımı (ajan ek bulgu) |

**Düzeltme**: Her endpoint'e `current_user: str = Depends(require_auth)` ekle — ~30 dakika.

### K-6 — Production Image'da Geliştirme Araçları
`requirements.txt`'te: `open-interpreter`, `debugpy`, `selenium`, `jupyter`, `flake8`, `ipython` — en tehlikelisi `open-interpreter` (code execution API, kabul erişimi riski).

**Düzeltme**: Bu paketleri `requirements.txt`'ten kaldır, docker rebuild.

### P0-DevOps — Root Container + Redis Şifresiz
- Dockerfile'da `USER` direktifi yok → container escape = VPS root
- Redis `requirepass` yok → aynı ağdaki her süreç job verilerine erişebilir

**Düzeltme**:
```dockerfile
RUN useradd -r appuser && USER appuser
```
```yaml
# docker-compose.yml redis servisine:
command: redis-server --requirepass ${REDIS_PASSWORD}
```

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
