# Jussi — Güvenlik & Pre-Launch Aksiyon Planı

> Kaynak: Jussi-Denetim-Raporu-20260519.pdf — 12 paralel ajan, 2 tur analiz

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

## P0 — Hafta 1 (Beta Öncesi Engeller)

### K-1 — IDOR: Job Endpoint'leri Sahiplik Doğrulaması Yapmıyor
`GET /api/dava/{job_id}`, `/pdf`, `/docx`, `/events` — token'daki username Redis hash'indeki `kullanici` alanıyla karşılaştırılmıyor. Herhangi bir geçerli kullanıcı başkasının dava dosyasını okuyabilir.

**Düzeltme** (`app.py` — her job endpoint'inde):
```python
job_data = await redis.hgetall(f"job:{job_id}")
if job_data.get("kullanici") != current_user:
    raise HTTPException(403, "Erişim yetkiniz yok")
```

### K-3 — Hardcoded Fallback Kimlik Bilgileri
`auth.py`: `TEST_PASSWORD` ayarlanmamışsa `"jussi2026"` fallback kullanılıyor — `buro_pro` tam erişimle.

**Düzeltme**: `TEST_PASSWORD` env yoksa fallback bloğunu tamamen kaldır veya startup'ta zorunlu kıl.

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

**Düzeltme**: Her endpoint'e `current_user: str = Depends(require_auth)` ekle — ~30 dakika.

### K-6 — Production Image'da Geliştirme Araçları
`requirements.txt`'te: `open-interpreter`, `debugpy`, `selenium`, `jupyter`, `flake8`, `ipython` — en tehlikelisi `open-interpreter` (code execution API, kabuk erişimi riski).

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
`DilekceSekmesi.tsx`'de `EventSource` + `setInterval` cleanup yok. Sekme değişiminde bağlantılar açık kalıyor.

**Düzeltme**:
```typescript
useEffect(() => {
    const es = new EventSource(url);
    const timer = setInterval(poll, 1000);
    return () => { es.close(); clearInterval(timer); };
}, [jobId]);
```

### Diğer P1 Görevler
- `alert()` → Toast (satır 290, 385 ve diğerleri)
- `Y-1`: `App.tsx` satır 10 — dev mode auth bypass kaldır
- `Y-2`: LLM hata mesajlarında raw exception expose → generic `"İşlem başarısız"` döndür
- PostgreSQL günlük yedekleme: `pg_dump` + cron + S3/harici depolama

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

---

## Güçlü Yönler (Rapor'dan)

- 39 özellik üretimde, teknik derinlik yüksek
- Türk hukuku odaklı RAG + MCP yapısı benzersiz
- Paddle entegrasyonu olgun, abonelik sistemi hazır
- %63 fiyat avantajı Lexpera+ChatGPT'ye karşı (1.500 vs 4.050 TRY/ay)
- UYAP Chrome extension (E35) rakiplerde yok
- Tauri desktop + Flutter mobile çok kanal hazır
- "Midnight Counsel" design sistemi profesyonel ve sektöre uygun
