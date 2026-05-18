# Jussi Geliştirme Planları

Bu klasör, 2026-05-18 tarihinde yapılan kapsamlı 4 ajanlı kod/piyasa/verim analizinin ardından
oluşturulan uygulama planlarını içerir.

## Planlar

| Plan | Öncelik | Tahmini Süre | Durum |
|------|---------|-------------|-------|
| [Pipeline Optimizasyon](2026-05-18-pipeline-optimizasyon.md) | Yüksek | 1-2 gün | Bekliyor |
| [LLM Model Upgrade](2026-05-18-llm-model-upgrade.md) | Yüksek | 1 gün | Bekliyor |
| [Arabuluculuk Asistanı](2026-05-18-arabuluculuk-asistani.md) | Yüksek | 3-4 gün | Bekliyor |
| [İcra Takip Üreteci](2026-05-18-icra-takip-ureteci.md) | Yüksek | 2-3 gün | Bekliyor |
| [Mevzuat Değişiklik Radar](2026-05-18-mevzuat-degisiklik-radar.md) | Orta | 3-4 gün | Bekliyor |

## Analiz Kaynağı

Planlar şu 4 ajan analizinden üretilmiştir:

1. **Pipeline Hız Analizi** (Karpathy) — 13 sequential LLM çağrısı, yargi-mcp 3x spawn, YAML tekrar okuma
2. **LLM Model Upgrade** (Sutskever) — Llama 4 Maverick: %69 ucuz input, GPT-4 class güç
3. **Yeni Modül Fırsatları** (Munger) — Arabuluculuk/İcra/Radar: sıfır rakip, yüksek frekans
4. **Test Altyapısı** (Torvalds) — 31 ERROR kök nedeni bulundu, conftest.py yeniden yazıldı

## Bu Oturumda Düzeltilenler

Aşağıdaki kritik sorunlar bu oturumda düzeltildi (plana gerek kalmadı):

- JWT_SECRET zayıf default → logger.warning (`auth.py`)
- POSTGRES_PASSWORD zayıf default → logger.warning (`db.py`)
- Tier limit `except: pass` → logger.warning (`app.py`)
- Paddle webhook sessiz fail → logger.error (`paddle.py`)
- Paddle boş key sorunu → empty key'ler dışlandı (`paddle.py`)
- Login brute-force → IP bazlı rate limit 60s/10 deneme (`app.py`)
- bcrypt çift versiyon → requirements.txt düzeltildi
- CSP null → api.jussi.tr'ye kısıtlı (`tauri.conf.json`)
- conftest.py 31 ERROR → session-scoped stub'larla yeniden yazıldı
- jobs.py sıfır logging → Python logging entegre edildi
- GitHub Actions CI pipeline oluşturuldu (`.github/workflows/test.yml`)

## Öneri Sırası

```
1. LLM Upgrade (1 gün, tek dosya değişikliği, büyük kalite artışı)
2. Pipeline Optimizasyon (2 gün, 3-5 dakika hız kazancı)
3. Arabuluculuk Asistanı (4 gün, sıfır rakip, yüksek frekans)
4. İcra Takip Üreteci (3 gün, en yüksek daily retention)
5. Mevzuat Değişiklik Radar (4 gün, FCM altyapısı hazır)
```
