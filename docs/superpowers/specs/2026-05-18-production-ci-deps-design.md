# Production CI & Dependency Temizliği — Design Spec

**Tarih:** 2026-05-18
**Durum:** Onaylandı

## Hedef

3 production blocker'ı çöz:
1. CI'da Redis ve PostgreSQL servisi yok — testler gerçek altyapıyı doğrulamıyor
2. `requirements.txt` Windows `pip freeze` — Linux VPS'e her deploy'da manuel cerrahi gerekiyor
3. `chromadb` pin'i CI ve Dockerfile'da post-install patch olarak var — `crewai` güncellenince kayar

---

## Mimari

### 1. requirements.in + pip-compile (pip-compile yaklaşımı)

**`requirements.in`** — yeni kaynak dosya, ~30 satır, sadece doğrudan production bağımlılıkları:
- Windows-only paketler yok (`pywin32`, `webdriver-manager`, `wget`, `yaspin`, `uv`)
- `chromadb>=1.3.5,<2.0.0` buraya girer — pip-compile çakışmaları yakalar
- `torch` buraya girmez — Dockerfile/CI'da CPU-only flag'iyle ayrıca kurulur

**`requirements-prod.txt`** — CI'da Ubuntu runner'da `pip-compile requirements.in -o requirements-prod.txt --strip-extras` ile üretilir. Commit'lenir. Dockerfile ve integration-tests bu dosyayı kullanır.

**`requirements.txt`** — dokunulmaz. Windows geliştirici ortamı için kalır.

**Neden CI'da üretilir?** `pip-compile` Windows'ta çalıştırılırsa `pywin32` lock'a girer. Ubuntu runner'da üretmek Linux-uyumlu, temiz bir lock sağlar.

### 2. GitHub Actions — İki Ayrı Job

**`unit-tests` (mevcut job, yeniden adlandırılır):**
- Redis/Postgres servisi yok
- Mock'lar çalışır, hızlı (~2 dk)
- Her push'ta çalışır

**`integration-tests` (yeni job):**
- `needs: unit-tests` — unit geçmeden başlamaz
- `services:` bloğunda gerçek Redis 7 ve Postgres 15
- Sadece DB/Redis'e dokunan testler: `test_app.py`, endpoint integration testleri
- `env`: `POSTGRES_HOST: localhost`, `POSTGRES_PASSWORD: ci-test-pass`, `REDIS_HOST: localhost`

```yaml
services:
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
  postgres:
    image: postgres:15-alpine
    env:
      POSTGRES_DB: jussi
      POSTGRES_USER: jussi
      POSTGRES_PASSWORD: ci-test-pass
    ports: ["5432:5432"]
    options: >-
      --health-cmd pg_isready
      --health-interval 5s
      --health-retries 5
```

### 3. Dockerfile Sadeleşmesi

**Önce:**
```dockerfile
RUN pip install torch --index-url .../cpu
RUN pip install "chromadb>=1.3.5,<2.0.0"
RUN pip install --no-deps -r requirements.txt
```

**Sonra:**
```dockerfile
RUN pip install torch --index-url .../cpu
RUN pip install -r requirements-prod.txt
```

- `chromadb` satırı kalkar — lock'a zaten yansır
- `--no-deps` kalkar — lock dosyası tüm transitive dep'leri içerir

---

## Dosya Haritası

| Dosya | İşlem | Açıklama |
|-------|-------|----------|
| `requirements.in` | Yeni | ~30 satır temiz prod deps, chromadb pin dahil |
| `requirements-prod.txt` | Yeni | CI'da pip-compile ile üretilir, commit'lenir |
| `.github/workflows/test.yml` | Değişir | unit-tests + integration-tests iki job |
| `Dockerfile` | Değişir | requirements-prod.txt kullan, chromadb satırı sil |
| `requirements.txt` | Dokunulmaz | Windows dev ortamı kalır |

---

## Test Stratejisi

- `unit-tests` job: mevcut 145 test, mock'larla, Redis/Postgres olmadan
- `integration-tests` job: `pytest tests/test_app.py tests/test_arabuluculuk.py tests/test_icra.py -v` — gerçek Redis ve Postgres'e karşı

---

## Kapsam Dışı

- `requirements.txt` temizleme (Windows dev ortamı korunur)
- Test dosyalarında değişiklik
- Python kodu değişikliği
- VPS docker-compose.yml değişikliği (production config ayrı yönetilir)
