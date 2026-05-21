# JUSSİ — 18 ÖZELLİK ENTEGRASYON PLANI

**ai-avukat-asistani · Mayıs 2026 · Umut Can & Kız Arkadaşı**

-----

## İÇİNDEKİLER

1. [Proje Özeti](#1-proje-özeti)
1. [Model Mimarisi](#2-model-mimarisi)
1. [Sistem Mimarisi](#3-sistem-mimarisi)
1. [18 Özellik Haritası](#4-18-özellik-haritası)
1. [Yol Haritası](#5-yol-haritası)
- [Aşama 0 — Altyapı Hazırlığı](#aşama-0--altyapı-hazırlığı-2-hafta)
- [Aşama 1 — Hızlı Kazanımlar](#aşama-1--hızlı-kazanımlar-6-hafta)
- [Aşama 2 — Orta Zorluk Grup 1](#aşama-2--orta-zorluk-grup-1-8-hafta)
- [Aşama 3 — Orta Zorluk Grup 2](#aşama-3--orta-zorluk-grup-2-9-hafta)
- [Aşama 4 — Yüksek Zorluk Grup 1](#aşama-4--yüksek-zorluk-grup-1-12-hafta)
- [Aşama 5 — Yüksek Zorluk Grup 2](#aşama-5--yüksek-zorluk-grup-2-13-hafta)
1. [Risk Analizi](#6-risk-analizi)
1. [Bağımlılık Haritası](#7-bağımlılık-haritası)
1. [Başarı Kriterleri](#8-başarı-kriterleri)
1. [Hızlı Başlangıç](#9-hızlı-başlangıç)

-----

## 1. PROJE ÖZETİ

```
Proje Adı       : Jussi — AI Hukuk Asistanı Feature Expansion
Problem         : Türk hukuk pratiğinde avukatların 18 kritik iş akışı
                  hâlâ manuel, yavaş veya hiç dijitalleşmemiş
Çözüm           : Mevcut Tauri desktop app'e 8 boşluk + 10 uçuş özelliği
                  entegre edilerek Türkiye'nin en kapsamlı AI hukuk asistanı
Hedef Kullanıcı : Türk avukatlar (bireysel büro + küçük ortaklıklar)
MVP Tanımı      : Aşama 0 + Aşama 1 tamamlandığında avukat test oturumuna
                  götürülebilir 5 çalışan modül
Tahmini Süre    : ~50 hafta
Ekip            : 2 kişi · 16 saat/hafta · ~800 saat toplam
Stack           : Tauri + FastAPI + Claude Sonnet + DeepSeek R1 +
                  Llama 3.3 70B + CrewAI + ChromaDB + PostgreSQL + ARQ + Redis
Repo            : github.com/umutmiroglu/ai-avukat-asistani
```

-----

## 2. MODEL MİMARİSİ

### 2.1 — Üç Katmanlı Model Stratejisi

```
┌─────────────────────────────────────────────────────────────┐
│                    MODEL YÖNLENDİRİCİ                        │
│            model_router.py — her istek buradan geçer         │
└──────────┬──────────────────┬──────────────────┬────────────┘
           │                  │                  │
           ▼                  ▼                  ▼
┌──────────────────┐ ┌────────────────┐ ┌───────────────────┐
│  CLAUDE SONNET   │ │ LLAMA 3.3 70B  │ │   PIPELINE MODU   │
│                  │ │                │ │                   │
│ • Dilekçe yazımı │ │ • Sohbet       │ │ DeepSeek R1       │
│ • Tüm nihai      │ │ • Hızlı yanıt  │ │      ↓            │
│   Türkçe çıktı   │ │ • Çeviri       │ │ Claude Sonnet     │
│ • Pipeline son   │ │ • Özetleme     │ │                   │
│   katmanı        │ │ • Ara işlemler │ │ R1 akıl yürütür   │
│                  │ │                │ │ Sonnet Türkçeleşt.│
│ Neden: Piyasada  │ │ Neden: Hızlı,  │ │                   │
│ en iyi Türkçe    │ │ ucuz, mevcut   │ │ Kullanan özellikl:│
│ kalitesi         │ │ entegrasyon    │ │ • Kazanma analizi │
│                  │ │                │ │ • Adversarial sim.│
│                  │ │                │ │ • Computable Law  │
│                  │ │                │ │ • Risk skoru      │
│                  │ │                │ │ • Dava DNA        │
│                  │ │                │ │ • Arabuluculuk Koç│
│                  │ │                │ │ • Büro Zeka Paneli│
└──────────────────┘ └────────────────┘ └───────────────────┘
```

### 2.2 — Model Karar Tablosu

|Görev Türü                 |Model               |Gerekçe                  |
|---------------------------|--------------------|-------------------------|
|Dilekçe yazımı             |Claude Sonnet       |En iyi Türkçe kalite     |
|Nihai hukuki rapor         |Claude Sonnet       |Kullanıcıya giden çıktı  |
|Sohbet / hızlı yanıt       |Llama 3.3 70B       |Hızlı, mevcut entegrasyon|
|Çeviri (12 dil)            |Llama 3.3 70B       |Çok dilli, hızlı         |
|Özetleme / ara işlem       |Llama 3.3 70B       |Maliyet optimizasyonu    |
|Akıl yürütme               |DeepSeek R1         |Reasoning SOTA           |
|Akıl yürütme + Türkçe çıktı|R1 → Sonnet Pipeline|İkisinin güçlü yönleri   |

### 2.3 — Pipeline Detayı

```python
# pipeline_service.py — R1 → Sonnet akışı

async def reasoning_pipeline(prompt: str, context: str) -> str:
    
    # ADIM 1: R1 akıl yürütür
    r1_system = """
    Sen bir hukuk analiz motorusun.
    Türkçe hukuki bağlamı analiz et.
    Mantık zincirini adım adım kur.
    Çıktını yapılandırılmış JSON olarak ver.
    Türkçe yazma — ham analiz yap.
    """
    r1_output = await call_together_ai(
        model="deepseek-ai/DeepSeek-R1",
        system=r1_system,
        prompt=f"{context}\n\n{prompt}"
    )
    
    # ADIM 2: Sonnet Türkçeleştirir ve formatlar
    sonnet_system = """
    Sen Jussi hukuk asistanısın.
    Sana verilen ham analizi Türk avukata uygun,
    net ve profesyonel Türkçeye dönüştür.
    Hukuki terminoloji doğru kullan.
    """
    final_output = await call_anthropic(
        model="claude-sonnet-4-20250514",
        system=sonnet_system,
        prompt=f"Ham analiz:\n{r1_output}\n\nBunu Türkçe formatla."
    )
    
    return final_output
```

-----

## 3. SİSTEM MİMARİSİ

### 3.1 — Genel Mimari

```
┌─────────────────────────────────────────────────────────────┐
│                      TAURI DESKTOP APP                       │
│                                                             │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌─────────┐  │
│  │  Mevcut    │ │  Boşluk    │ │   Uçuş    │ │ Ortak   │  │
│  │  Modüller  │ │  Modülleri │ │  Modülleri │ │ UI Kit  │  │
│  │  (hazır)   │ │  A1-A8     │ │  B1-B10    │ │         │  │
│  └─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────────┘  │
└────────┼──────────────┼──────────────┼────────────────────--┘
         │              │              │  Tauri Commands (invoke)
         ▼              ▼              ▼
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI BACKEND                         │
│                                                             │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌─────────┐  │
│  │   Router   │ │  Service   │ │    ARQ     │ │  Auth   │  │
│  │   Layer    │ │   Layer    │ │   Tasks    │ │  Layer  │  │
│  │            │ │            │ │  (Redis)   │ │  KVKK   │  │
│  └─────┬──────┘ └─────┬──────┘ └─────┬──────┘ └─────────┘  │
└────────┼──────────────┼──────────────┼────────────────────--┘
         │              │              │
         ▼              ▼              ▼
┌──────────────┐ ┌─────────────┐ ┌────────────────────────────┐
│ MODEL KATMANI│ │ VERİ KATMANI│ │    DIŞ SERVİS KATMANI      │
│              │ │             │ │                            │
│ Anthropic    │ │ PostgreSQL  │ │ Meta WhatsApp Business API │
│ Claude Sonnet│ │ ChromaDB    │ │ PTT E-tebligat API         │
│              │ │ Redis       │ │ UYAP (Chrome Extension)    │
│ Together.ai  │ │             │ │ Jitsi Meet (VPS)           │
│ Llama 3.3 70B│ │             │ │ React Flow / D3.js         │
│ DeepSeek R1  │ │             │ │ Twilio (yedek WhatsApp)    │
└──────────────┘ └─────────────┘ └────────────────────────────┘
```

### 3.2 — Dosya Yapısı (Yeni Eklenenler)

```
ai-avukat-asistani/
├── backend/
│   ├── routers/
│   │   ├── [mevcut routers]
│   │   ├── ceviri.py          ← A7
│   │   ├── toplanti.py        ← A8
│   │   ├── risk_skoru.py      ← B5
│   │   ├── müvekkil_portal.py ← B7, A4
│   │   ├── whatsapp.py        ← A5
│   │   ├── etebligat.py       ← A6
│   │   ├── celiski.py         ← A2
│   │   ├── skills.py          ← A3
│   │   ├── kazanma.py         ← A1
│   │   ├── computable_law.py  ← B1
│   │   ├── adversarial.py     ← B2
│   │   ├── uyap_zeka.py       ← B3
│   │   ├── dava_dna.py        ← B4
│   │   ├── arabuluculuk.py    ← B6
│   │   ├── mevzuat_zeka.py    ← B8
│   │   ├── yazim_dna.py       ← B9
│   │   └── buro_zeka.py       ← B10
│   ├── services/
│   │   ├── model_router.py    ← YENİ — Aşama 0
│   │   ├── pipeline_service.py← YENİ — Aşama 0
│   │   └── [mevcut services]
│   └── tasks/
│       ├── [mevcut tasks]
│       └── pipeline_tasks.py  ← YENİ — ARQ async tasks
├── src/ (Tauri frontend)
│   ├── components/
│   │   ├── [mevcut components]
│   │   └── modules/
│   │       ├── Ceviri.tsx
│   │       ├── VideoKonferans.tsx
│   │       ├── RiskSkoru.tsx
│   │       ├── MüvekkilRaporu.tsx
│   │       ├── WhatsApp.tsx
│   │       ├── Etebligat.tsx
│   │       ├── CeliskiTespiti.tsx
│   │       ├── Skills.tsx
│   │       ├── KazanmaAnalizi.tsx
│   │       ├── ComputableLaw.tsx
│   │       ├── AdversarialSim.tsx
│   │       ├── UyapZeka.tsx
│   │       ├── DavaDna.tsx
│   │       ├── Arabuluculuk.tsx
│   │       ├── MevzuatZeka.tsx
│   │       ├── YazimDna.tsx
│   │       └── BuroZeka.tsx
└── chrome-extension/ (mevcut — B3 için genişletilecek)
```

-----

## 4. 18 ÖZELLİK HARİTASI

### Öncelik Matrisi

```
         │   ETKİ: YÜKSEK        ETKİ: ORTA
─────────┼──────────────────────────────────
ZORLUK   │
DÜŞÜK    │  → AŞAMA 1 (ilk yap) │ → AŞAMA 1
         │  A7, A8, A5, B5, B7  │
─────────┼──────────────────────────────────
ZORLUK   │
ORTA     │  → AŞAMA 2-3         │ → AŞAMA 2-3
         │  A2, B2, B8, B9, A3  │ B4, B6, A1
─────────┼──────────────────────────────────
ZORLUK   │
YÜKSEK   │  → AŞAMA 4-5         │ → AŞAMA 5
         │  A1, B1, B3, B10     │ A4, A6
```

### Tüm 18 Özellik — Özet Tablosu

|Kod|Özellik                    |Grup  |Zorluk|Süre  |Model   |Aşama|
|---|---------------------------|------|------|------|--------|-----|
|A1 |Kazanma Olasılığı Analizi  |Boşluk|Yüksek|3-4 hf|Pipeline|4    |
|A2 |Çelişki Tespiti            |Boşluk|Orta  |2-3 hf|Pipeline|2    |
|A3 |Skills / Beceri Sistemi    |Boşluk|Orta  |3 hf  |70B     |3    |
|A4 |Müvekkil Portalı           |Boşluk|Yüksek|4-5 hf|Sonnet  |5    |
|A5 |WhatsApp AI Asistanı       |Boşluk|Düşük |1-2 hf|70B     |1    |
|A6 |E-tebligat Yönetimi        |Boşluk|Yüksek|4-6 hf|70B     |5    |
|A7 |Hukuki Çeviri (12 Dil)     |Boşluk|Düşük |1 hf  |70B     |1    |
|A8 |Video Konferans            |Boşluk|Düşük |1 hf  |—       |1    |
|B1 |Computable Law Stüdyosu    |Uçuş  |Yüksek|4-6 hf|Pipeline|4    |
|B2 |Adversarial Dava Simülatörü|Uçuş  |Orta  |2-3 hf|Pipeline|2    |
|B3 |UYAP Zeka Katmanı          |Uçuş  |Orta  |2-3 hf|Pipeline|3    |
|B4 |Dava DNA Haritası          |Uçuş  |Orta  |3 hf  |Pipeline|3    |
|B5 |Hukuki Risk Skoru          |Uçuş  |Düşük |1-2 hf|Pipeline|1    |
|B6 |Arabuluculuk Koç Modu      |Uçuş  |Orta  |3 hf  |Pipeline|2    |
|B7 |Dava Ekonomisi → Müvekkile |Uçuş  |Düşük |1-2 hf|Sonnet  |1    |
|B8 |Mevzuat Değişiklik Zekası  |Uçuş  |Orta  |2 hf  |70B     |2    |
|B9 |Yazım DNA’sı               |Uçuş  |Orta  |2-3 hf|Sonnet  |3    |
|B10|Büro Zeka Paneli           |Uçuş  |Yüksek|5-6 hf|Pipeline|4    |

-----

## 5. YOL HARİTASI

-----

### AŞAMA 0 — ALTYAPI HAZIRLIĞI (2 Hafta)

```
Süre    : 2 hafta (~32 saat)
Amaç    : 18 özelliğin tamamının üzerine inşa edileceği
          model router, pipeline ve modül şablonunu kur
Girdi   : Mevcut FastAPI backend, Together.ai + Anthropic hesapları
Çıktı   : Çalışan model router, test edilmiş R1→Sonnet pipeline,
          standart modül şablonu, her iki makinede ortam hazır
```

#### Görevler:

```
[ ] A0.1 — model_router.py yazımı (~4 saat)
    ─────────────────────────────────────────
    Dosya: backend/services/model_router.py
    
    Routing mantığı:
      "dilekce"    → Claude Sonnet (direkt)
      "sohbet"     → Llama 3.3 70B (direkt)
      "ceviri"     → Llama 3.3 70B (direkt)
      "ozet"       → Llama 3.3 70B (direkt)
      "analiz"     → R1 → Sonnet Pipeline
      "risk"       → R1 → Sonnet Pipeline
      "simulasyon" → R1 → Sonnet Pipeline
    
    Config: .env üzerinden model adları yönetilebilir
    
    Örnek kullanım:
      result = await model_router.route(
          task_type="analiz",
          prompt=user_prompt,
          context=case_context
      )

[ ] A0.2 — Anthropic Sonnet entegrasyonu (~3 saat)
    ─────────────────────────────────────────────────
    Dosya: backend/services/llm_service.py (güncelle)
    
    Mevcut Together.ai client'ın yanına Anthropic client ekle:
      - ANTHROPIC_API_KEY → .env
      - call_anthropic() async fonksiyonu
      - Retry logic (3 deneme, exponential backoff)
      - Token sayacı (maliyet takibi için log)
    
    Dikkat: Mevcut Together.ai bağlantısını bozmama

[ ] A0.3 — DeepSeek R1 entegrasyonu (~2 saat)
    ─────────────────────────────────────────────
    Dosya: backend/services/llm_service.py (güncelle)
    
    Together.ai üzerinden R1:
      model_id: "deepseek-ai/DeepSeek-R1"
    
    R1 yavaş olabilir (30-90 sn) → ARQ task olarak çalışmalı
    Timeout: 120 sn
    Max tokens: 4096 (R1 uzun düşünür)

[ ] A0.4 — pipeline_service.py yazımı (~4 saat)
    ─────────────────────────────────────────────
    Dosya: backend/services/pipeline_service.py
    
    async def reasoning_pipeline(
        prompt: str,
        context: str,
        task_type: str,
        output_format: str = "prose"
    ) -> dict:
    
    Adım 1 → R1'e gönder (yapılandırılmış JSON çıktı iste)
    Adım 2 → R1 çıktısını Sonnet'e gönder (Türkçe formatla)
    
    Dönüş: {
        "output": "...",       # Sonnet'in Türkçe çıktısı
        "reasoning": "...",    # R1'in ham analizi (debug için)
        "duration_r1": 0.0,    # Süre metrikleri
        "duration_sonnet": 0.0
    }

[ ] A0.5 — ARQ pipeline task şablonu (~3 saat)
    ─────────────────────────────────────────────
    Dosya: backend/tasks/pipeline_tasks.py
    
    @job
    async def run_pipeline_task(
        job_id: str,
        task_type: str,
        prompt: str,
        context: str,
        user_id: str
    ):
        # R1 uzun sürüyor → async task zorunlu
        result = await pipeline_service.reasoning_pipeline(...)
        # PostgreSQL'e kaydet
        # SSE ile frontend'e bildir: "Analiz tamamlandı"
    
    Frontend flow:
      1. Kullanıcı analiz başlatır
      2. Backend ARQ'ya task enqueue eder, job_id döner
      3. Frontend job_id ile SSE'yi dinler
      4. Task bitince sonuç görünür

[ ] A0.6 — Modül şablonu oluştur (~3 saat)
    ─────────────────────────────────────────
    
    Backend şablonu (backend/routers/_template.py):
      - FastAPI router skeleton
      - Endpoint: POST /api/{modul}
      - Input validation (Pydantic model)
      - model_router.route() çağrısı
      - ARQ task için async varyant
      - Hata yönetimi standart format
    
    Frontend şablonu (src/components/modules/_Template.tsx):
      - Tauri invoke() çağrısı
      - Loading state (pipeline için progress bar)
      - Hata state
      - Sonuç gösterimi
      - SSE hook (async task'lar için)
    
    Bu şablondan kopyala-yapıştır ile her yeni modül açılır

[ ] A0.7 — Test & doğrulama (~5 saat)
    ─────────────────────────────────────
    
    Test 1: Sonnet Türkçe dilekçe kalitesi
      → 3 farklı dilekçe prompt'u ile test
      → Mevcut Llama 70B çıktısıyla karşılaştır
    
    Test 2: R1 → Sonnet pipeline
      → "Bu kira sözleşmesinin riskleri nelerdir?" prompt'u
      → R1 analiz süresi ölç (hedef: <90 sn)
      → Sonnet Türkçe çıktı kalitesi değerlendir
    
    Test 3: ARQ async task
      → Task enqueue → job_id al → SSE ile takip et
      → Başarı/hata senaryoları
    
    Test 4: Model router
      → Her task_type için doğru modele gidiyor mu?

[ ] A0.8 — Geliştirme ortamı senkronizasyonu (~4 saat)
    ────────────────────────────────────────────────────
    
    M5 MacBook için:
      - Repo klonlama
      - .env.example → .env doldurma
      - Backend `uvicorn` ayakta
      - Tauri build (dev mode)
    
    Görev bölümü kararlaştır:
      - Kim hangi aşamanın hangi modüllerini yazacak?
      - Code review süreci nasıl? (PR mi, direkt push mi?)
      - Hangi branch stratejisi? (feature/A7, feature/B5 vb.)
```

```
Bu aşama tamamlandığında elimde ne var?
→ Her yeni modül için tekrar altyapı kurmak zorunda
  kalmadan sadece iş mantığını yazabileceğin hazır zemin.
  R1 → Sonnet pipeline test edilmiş çalışıyor.
  İki makinede geliştirme ortamı senkron.

Bir sonraki aşamaya geçiş kriteri:
→ Pipeline'dan Türkçe hukuki çıktı alınıyor
→ ARQ task başarıyla queue'ya giriyor ve tamamlanıyor
→ İki makinede backend + Tauri dev mode çalışıyor
→ Görev bölümü netleşti
```

-----

### AŞAMA 1 — HIZLI KAZANIMLAR (6 Hafta)

```
Süre    : 6 hafta (~96 saat)
Amaç    : Düşük zorluk, yüksek etki — 5 özelliği hızla
          bitirerek avukat test oturumuna götürülebilir ürün
Girdi   : Aşama 0 çıktıları (router, pipeline, şablonlar)
Çıktı   : 5 çalışan modül Tauri'de entegre ve test edilmiş
```

-----

#### ÖZELLİK A7 — HUKUKİ ÇEVİRİ (12 DİL)

```
Süre   : 1 hafta (~16 saat)
Model  : Llama 3.3 70B (direkt)
Rakip  : OveK
```

```
[ ] A7.1 — Backend endpoint (~3 saat)
    ─────────────────────────────────
    Dosya: backend/routers/ceviri.py
    
    POST /api/ceviri
    
    class CeviriRequest(BaseModel):
        metin: str
        kaynak_dil: str  # "TR", "EN" vb.
        hedef_dil: str
    
    12 dil: TR, EN, DE, FR, AR, RU, AZ, ZH, ES, IT, NL, JA
    
    System prompt (kritik):
      "Sen hukuki çeviri uzmanısın.
       Teknik hukuki terimleri (ihtiyati tedbir, temyiz,
       istinaf, icra, haciz, konkordato) çevirmeden bırak,
       orijinal haliyle kullan veya parantez içinde ver.
       Madde numaralarını koru. Belge yapısını koru."

[ ] A7.2 — Tauri command (~2 saat)
    ─────────────────────────────────
    src-tauri/src/commands/ceviri.rs (veya mevcut pattern)
    invoke("ceviri", { metin, kaynakDil, hedefDil })
    
    Timeout: 30 sn (uzun metinler için)

[ ] A7.3 — UI component (~6 saat)
    ─────────────────────────────────
    Dosya: src/components/modules/Ceviri.tsx
    
    Layout:
      ┌─────────────────┬─────────────────┐
      │ [Kaynak Dil ▾]  │  [Hedef Dil ▾]  │
      ├─────────────────┼─────────────────┤
      │                 │                 │
      │  Orijinal metin │  Çeviri çıktısı │
      │  (textarea)     │  (readonly)     │
      │                 │                 │
      └─────────────────┴─────────────────┘
      [📋 Kopyala] [📄 Word İndir] [🔄 Çevir]
    
    Özellikler:
      - Karakter sayacı (uzun metin uyarısı > 5000 karakter)
      - Çeviri geçmişi (son 10 çeviri PostgreSQL'de)
      - Dil çifti favorilere kaydet

[ ] A7.4 — Word export (~2 saat)
    ─────────────────────────────────
    python-docx ile çeviri çıktısını .docx yap
    Jussi marka başlığı ekle
    Dosya adı: "Çeviri_{hedef_dil}_{tarih}.docx"

[ ] A7.5 — Test (~2 saat)
    ─────────────────────────────────
    12 dilin tamamında kısa hukuki metin testi
    "ihtiyati tedbir" terimi 12 dilde korunuyor mu?
    Word export formatı kontrol
    Uzun metin (5000+ karakter) performans testi

[ ] A7.6 — Menüye ekle (~1 saat)
    Tauri yan menüde "🌐 Çeviri" olarak görünsün
```

```
Bu özellik tamamlandığında elimde ne var?
→ Avukat herhangi bir hukuki metni 12 dile çevirebiliyor,
  hukuki terminoloji korunuyor, Word olarak indirebiliyor.
```

-----

#### ÖZELLİK A8 — VİDEO KONFERANS (MÜVEKKİL)

```
Süre   : 1 hafta (~16 saat)
Tech   : Jitsi Meet — VPS'e kurulacak
Rakip  : OveK (Jitsi kullanıyor)
```

```
[ ] A8.1 — Jitsi VPS kurulumu (~5 saat)
    ─────────────────────────────────────
    VPS düzelince:
    
    # Docker ile Jitsi kurulumu
    git clone https://github.com/jitsi/docker-jitsi-meet
    cd docker-jitsi-meet
    cp env.example .env
    # .env düzenle: PUBLIC_URL=https://meet.jussi.tr
    docker-compose up -d
    
    Nginx konfig:
      server_name meet.jussi.tr;
      proxy_pass http://localhost:8000;
    
    SSL: Certbot ile otomatik
    
    Test: meet.jussi.tr'ye tarayıcıdan bağlan

[ ] A8.2 — Backend toplantı servisi (~3 saat)
    ─────────────────────────────────────────
    Dosya: backend/routers/toplanti.py
    
    POST /api/toplanti/olustur
      → UUID bazlı oda adı üret
      → Link: https://meet.jussi.tr/{oda_adi}
      → PostgreSQL'e kaydet:
         (oda_id, avukat_id, müvekkil_adi, tarih, link)
      → Dönüş: {link, oda_id, süre_siniri: "60 dakika"}
    
    GET /api/toplanti/gecmis
      → Avukatın geçmiş toplantıları

[ ] A8.3 — Tauri UI (~6 saat)
    ─────────────────────────────────────────
    Dosya: src/components/modules/VideoKonferans.tsx
    
    Ana ekran:
      [📹 Yeni Toplantı Başlat] butonu
      
    Toplantı başladığında:
      ┌────────────────────────────────────┐
      │  Toplantı Linki:                   │
      │  meet.jussi.tr/abc123              │
      │  [📋 Kopyala] [💬 WhatsApp Gönder] │
      └────────────────────────────────────┘
      [Tauri WebView'da Jitsi aç] butonu
    
    Geçmiş toplantılar listesi:
      Müvekkil adı | Tarih | Süre | [Tekrar Başlat]

[ ] A8.4 — WhatsApp ile entegrasyon (~1 saat)
    "WhatsApp'a Gönder" butonu → A5 modülüne link gönder
    (A5 henüz bitmemişse kopyala yeterli)

[ ] A8.5 — Test (~1 saat)
    İki cihaz arası bağlantı (MacBook + Windows)
    Link paylaşımı ve bağlanma testi
    60 dakika timeout testi

[ ] A8.6 — Menüye ekle (~0.5 saat)
    "📹 Video Görüşme" olarak yan menüde
```

```
Bu özellik tamamlandığında elimde ne var?
→ Avukat tek tıkla toplantı başlatıyor,
  müvekkiline link gönderiyor, Tauri içinden katılabiliyor.
```

-----

#### ÖZELLİK B5 — HUKUKİ RİSK SKORU (SÖZLEŞME)

```
Süre   : 2 hafta (~32 saat)
Model  : R1 → Sonnet Pipeline
Kaynak : LegalContractAnalyzer → Jussi'ye entegre
Rakip  : OveK (kısmen)
```

```
[ ] B5.1 — TBK/TTK/TKHK veri tabanı hazırlığı (~4 saat)
    ──────────────────────────────────────────────────────
    ChromaDB'ye yüklenecek koleksiyon: "kanun_maddeleri"
    
    İçerik:
      - TBK'nın sözleşmeye ilişkin maddeleri (1-241)
      - TTK'nın ticari sözleşme maddeleri
      - TKHK'nın tüketici sözleşmesi maddeleri
      - Yargıtay emsal kararları (özet + karar no)
    
    Format (her belge):
      {
        "kanun": "TBK",
        "madde": 27,
        "baslik": "Kesin hükümsüzlük",
        "icerik": "...",
        "anahtar_kelimeler": ["geçersiz", "butlan", ...]
      }
    
    Kaynak: mevzuat.gov.tr (manuel veya scraper)

[ ] B5.2 — R1 analiz prompt mühendisliği (~4 saat)
    ──────────────────────────────────────────────────
    R1 system prompt:
    
    "Sen Türk hukuku uzmanı bir sözleşme analistisin.
     Verilen sözleşmeyi şu kriterlere göre analiz et:
     
     1. Her maddeyi TBK/TTK/TKHK'ya göre değerlendir
     2. Risk seviyesi ver (1-10)
     3. İlgili kanun maddesini belirt
     4. Yargıtay içtihadı varsa referans ver
     5. Eksik olması gereken maddeleri tespit et
     6. Haksız şart (TKHK md.5) var mı kontrol et
     
     Çıktını SADECE şu JSON formatında ver:
     {
       'genel_skor': 0-100,
       'maddeler': [
         {
           'madde_no': 1,
           'icerik_ozet': '...',
           'risk_seviyesi': 1-10,
           'risk_aciklama': '...',
           'ilgili_kanun': 'TBK md.XX',
           'yargitay_ref': '...' veya null
         }
       ],
       'eksik_maddeler': ['...'],
       'haksiz_sartlar': ['...'],
       'genel_degerlendirme': '...'
     }"
    
    Sonnet formatla prompt:
    "Sana verilen JSON hukuki analizini,
     avukatlara yönelik profesyonel Türkçe rapor olarak
     yeniden yaz. Teknik detayları koru ama okunabilir yap."

[ ] B5.3 — Backend endpoint (~3 saat)
    ──────────────────────────────────
    Dosya: backend/routers/risk_skoru.py
    
    POST /api/risk-skoru
      Input: dosya (PDF/DOCX) veya metin
      
      Akış:
        1. Dosyayı metne çevir (pdfplumber / python-docx)
        2. Metni KVKK için Presidio ile anonim yap
        3. ARQ task olarak pipeline'a gönder
        4. job_id döndür
        5. SSE: "/api/risk-skoru/status/{job_id}"
    
    GET /api/risk-skoru/gecmis
      → Avukatın son 20 risk analizi

[ ] B5.4 — Risk skoru hesaplama motoru (~3 saat)
    ──────────────────────────────────────────────
    R1'in JSON çıktısından skoru hesapla:
    
    Ağırlıklar:
      Risk 8-10 → 3x ağırlık (yüksek risk)
      Risk 5-7  → 1.5x ağırlık (orta risk)
      Risk 1-4  → 1x ağırlık (düşük risk)
      Eksik madde → her biri -5 puan
      Haksız şart → her biri -10 puan
    
    Kategoriler:
      0-40  : 🟢 Güvenli
      41-70 : 🟡 Dikkat Gerektiriyor
      71-100: 🔴 Yüksek Riskli

[ ] B5.5 — Tauri UI (~10 saat)
    ──────────────────────────────
    Dosya: src/components/modules/RiskSkoru.tsx
    
    Ekran 1 — Upload:
      ┌────────────────────────────────────────┐
      │   📄 Sözleşme yükle                    │
      │   PDF veya DOCX sürükle bırak          │
      │   [Dosya Seç] veya [Metin Yapıştır]    │
      └────────────────────────────────────────┘
      [🔍 Analiz Başlat]
    
    Ekran 2 — Analiz esnası:
      ⏳ Analiz yapılıyor...
      [████████░░] %80
      "DeepSeek R1 sözleşmeyi inceliyor..."
      Tahmini süre: ~45 sn
    
    Ekran 3 — Sonuç:
      ┌────────────────────────────────────────┐
      │         RİSK SKORU: 73/100             │
      │         🔴 Yüksek Riskli               │
      │  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━    │
      ├────────────────────────────────────────┤
      │ ⚠️ TEHLİKELİ MADDELER (kırmızı)       │
      │  • Madde 5: Cezai şart orantısız      │
      │    → TBK md.182/2 ihlali              │
      │    → Yargıtay HGK 2021/847            │
      │                                        │
      │ 🟡 DİKKAT GEREKTİREN MADDELER         │
      │  • Madde 3: Süre belirsiz             │
      │                                        │
      │ ❌ EKSİK MADDELER                      │
      │  • Uyuşmazlık çözüm maddesi yok       │
      │  • Mücbir sebep maddesi yok           │
      └────────────────────────────────────────┘
      [📄 PDF Rapor İndir] [✏️ Düzeltilmiş Taslak Al]

[ ] B5.6 — "Düzeltilmiş Taslak Al" özelliği (~3 saat)
    ──────────────────────────────────────────────────
    Riskli maddeleri tespit ettikten sonra
    Sonnet ile düzeltilmiş versiyonları üret
    
    Prompt: "Bu sözleşme maddesini TBK'ya uygun,
             avukata haksız olmayan şekilde yeniden yaz:
             [riskli madde]"

[ ] B5.7 — Test (~3 saat)
    3 sözleşme tipiyle test:
      - Kira sözleşmesi
      - İş sözleşmesi  
      - Satış sözleşmesi
    
    Kontroller:
      Risk skorları mantıklı mı?
      Yargıtay referansları doğru mu?
      Pipeline süresi <90 sn mi?

[ ] B5.8 — Menüye ekle (~1 saat)
    "📊 Risk Analizi" yan menüde
```

```
Bu özellik tamamlandığında elimde ne var?
→ Avukat sözleşme yükliyor, ~45 sn içinde
  TBK/TTK/TKHK bazlı detaylı risk raporu alıyor.
  Riskli maddelerin düzeltilmiş halini de alabiliyor.
```

-----

#### ÖZELLİK B7 — DAVA EKONOMİSİ → MÜVEKKİLE AÇIK

```
Süre   : 1 hafta (~16 saat)
Model  : Claude Sonnet (rapor yazımı)
Kaynak : Mevcut Dava Ekonomisi modülü genişletiliyor
Rakip  : Benzersiz — hiçbir rakipte yok
```

```
[ ] B7.1 — Paylaşılabilir rapor altyapısı (~4 saat)
    ──────────────────────────────────────────────────
    Dosya: backend/routers/müvekkil_portal.py
    
    POST /api/dava-ekonomisi/paylas
      Input: analiz_id (mevcut dava ekonomisi analizi)
      
      İşlem:
        → UUID link üret
        → PostgreSQL'e kaydet:
           (link_id, analiz_id, avukat_id, 
            olusturma_tarihi, gecerlilik: 30 gün,
            sifre: optional, goruntulenme: 0)
        → Dönüş: {link: "portal.jussi.tr/rapor/{uuid}"}
    
    GET /api/dava-ekonomisi/link-durumu/{link_id}
      → Müvekkil görüntüledi mi? Kaç kez?

[ ] B7.2 — Müvekkil web portalı (~6 saat)
    ──────────────────────────────────────────
    Ayrı Next.js sayfası veya FastAPI Jinja template
    URL: portal.jussi.tr/rapor/{uuid}
    
    Şifre koruması varsa:
      → Basit form: "Erişim kodu girin"
    
    Rapor görünümü (mobil uyumlu):
      ┌─────────────────────────────┐
      │  ⚖️ JUSSI                   │
      │  [Avukat Adı] tarafından    │
      │  hazırlandı                 │
      ├─────────────────────────────┤
      │  Davanızın Ekonomik Analizi  │
      │                             │
      │  📊 Talep Ettiğiniz Tutar   │
      │     ₺ 100.000               │
      │                             │
      │  📉 Enflasyon Kaybı         │
      │     ₺ 23.400 (%23.4)        │
      │                             │
      │  💰 Net Beklenen Kazanç     │
      │     ₺ 76.600                │
      │                             │
      │  ⏱️ Tahmini Süre           │
      │     18-24 ay               │
      │  ─────────────────────────  │
      │  [📞 Avukatı Ara]          │
      └─────────────────────────────┘
    
    NOT: Sayfa sonunda Jussi brand + "Bu platform Jussi..."

[ ] B7.3 — Tauri UI güncellemesi (~3 saat)
    ──────────────────────────────────────────
    Mevcut Dava Ekonomisi ekranına ekle:
    
    [📤 Müvekkile Gönder] butonu
      → Tıklayınca: Şifre ister mi? (toggle)
      → Link oluşturur → clipboard'a kopyalar
      → Bildirim: "Link kopyalandı! 30 gün geçerli."
    
    Paylaşılan raporlar listesi:
      Müvekkil adı | Tarih | Görüntülenme | Durum
      Mehmet Y.    | 14.05 | 3 kez        | Aktif
      [Link Yenile] [Devre Dışı Bırak]

[ ] B7.4 — Görüntüleme bildirimi (~1 saat)
    ──────────────────────────────────────────
    Müvekkil raporu açtığında:
      → PostgreSQL'de goruntulenme++ yap
      → Avukata push notification:
        "Mehmet Y. dava ekonomisi raporunuzu görüntüledi"

[ ] B7.5 — Test (~2 saat)
    Link oluştur → tarayıcıda aç → rapor görünüyor mu?
    Şifre koruması test
    Mobil görünüm test
    30 gün sonrası link geçersiz mi?
    Görüntüleme bildirimi geliyor mu?

[ ] B7.6 — Menüye ekle (~0.5 saat)
    Dava Ekonomisi modülü içinde "Müvekkile Gönder" sekme
```

```
Bu özellik tamamlandığında elimde ne var?
→ Avukat müvekkiline davasının finansal durumunu
  güzel bir web sayfasında gösteriyor.
  Müvekkilin okuduğunu anlıyor.
  Rakiplerde yok.
```

-----

#### ÖZELLİK A5 — WHATSAPP AI ASİSTANI

```
Süre   : 1 hafta (~16 saat)
Model  : Llama 3.3 70B
Tech   : Meta WhatsApp Business API
Rakip  : OveK

⚠️ KRİTİK: Meta onay süreci 2-7 gün.
   Bu modüle başlarken HEMEN başvuru yap!
```

```
[ ] A5.0 — Meta başvurusu (PARALEL YAP — 0 saat kodlama) 
    ────────────────────────────────────────────────────────
    → business.facebook.com → WhatsApp API başvurusu
    → Sandbox erişimi anında gelir (geliştirme için yeterli)
    → Production onayı 2-7 gün sürer
    → Sandbox'ta geliştir, onay gelince production'a geç

[ ] A5.1 — Webhook kurulumu (~3 saat)
    ──────────────────────────────────
    Dosya: backend/routers/whatsapp.py
    
    GET /api/whatsapp/webhook
      Meta'nın doğrulama isteği (verification token)
      WEBHOOK_VERIFY_TOKEN → .env
    
    POST /api/whatsapp/webhook
      Gelen mesaj işleme:
        {
          "type": "text" → AI'ya gönder
          "type": "document" → belge analizine gönder
          "type": "audio" → (sonraki aşamada)
        }
      
      Her gelen mesajı PostgreSQL'e logla:
        (whatsapp_id, gonderici, mesaj, tarih, durum)

[ ] A5.2 — AI yanıt servisi (~4 saat)
    ──────────────────────────────────
    
    System prompt:
    "Sen [Avukat Adı]'nın hukuk bürosunun asistanısın.
     Müvekkillere nazik ve profesyonel yanıt ver.
     KESİNLİKLE hukuki tavsiye verme.
     Sadece randevu, bilgi talebi ve genel sorulara yanıt ver.
     Hukuki sorularda: 'Bu konuyu avukatınızla görüşmenizi
     öneririm, randevu almak için...' de."
    
    Avukata onay akışı:
      1. Müvekkil mesaj gönderir
      2. AI yanıt önerisi hazırlar
      3. Avukata Tauri'de bildirim gelir
      4. Avukat yanıtı görür: [✅ Gönder] [✏️ Düzenle] [❌ İptal]
      5. Avukat onaylarsa Meta API üzerinden gönderilir
    
    Opsiyonel: "Otomatik yanıt modu" (avukat aktif değilse)
      → Avukat belirli saatleri "dışarıdayım" yapabilir
      → Bu saatlerde AI otomatik gönderir

[ ] A5.3 — Meta API gönderim servisi (~2 saat)
    ──────────────────────────────────────────
    
    async def send_whatsapp_message(
        to: str,      # müvekkil numarası
        message: str
    ):
        # Meta Cloud API
        POST https://graph.facebook.com/v17.0/{phone_id}/messages
        Headers: Authorization: Bearer {WHATSAPP_TOKEN}
        Body: {
            "messaging_product": "whatsapp",
            "to": to,
            "text": {"body": message}
        }

[ ] A5.4 — Tauri UI (~5 saat)
    ──────────────────────────
    Dosya: src/components/modules/WhatsApp.tsx
    
    Sol panel — Müvekkil listesi:
      🟢 Mehmet Y. — "Duruşma tarihi..."  14:23
      🟡 Ayşe K.  — "Belge istiyorum"    12:01  ← bekliyor
      ⚪ Ali D.   — "Teşekkürler"        dün
    
    Sağ panel — Konuşma:
      [Konuşma baloncukları]
      
      ┌─────────────────────────────────────┐
      │ 🤖 AI ÖNERİSİ:                      │
      │ "Randevunuz 15 Mayıs Çarşamba       │
      │  saat 14:00'te. Sorularınız için..."│
      │ [✅ Gönder] [✏️ Düzenle] [❌ İptal] │
      └─────────────────────────────────────┘
    
    Üst bar:
      🟢 WhatsApp Bağlı | 3 Bekliyor | [Otomatik Mod: ⚪]

[ ] A5.5 — Test (~2 saat)
    Sandbox'ta test numarasına mesaj gönder
    Webhook'a geldi mi?
    AI önerisi oluştu mu?
    Onay akışı çalışıyor mu?
    Meta API üzerinden yanıt gitti mi?

[ ] A5.6 — Menüye ekle (~0.5 saat)
    "💬 WhatsApp" yan menüde, bekleyen mesaj sayısı badge
```

```
Bu özellik tamamlandığında elimde ne var?
→ Müvekkil WhatsApp'tan yazıyor,
  AI yanıt hazırlıyor, avukat onaylıyor, gönderiliyor.
  Tüm konuşmalar Tauri'de görünüyor.
```

```
AŞAMA 1 TOPLAM ÇIKTI:
→ 5 çalışan modül: Çeviri, Video, Risk Skoru,
  Müvekkil Raporu, WhatsApp AI
→ Avukat test oturumuna götürülebilir ürün

Aşama 2'ye geçiş kriteri:
→ 5 modülün tamamı Tauri'de çalışıyor
→ En az 1 gerçek avukat test etti ve geri bildirim verdi
→ Kritik bug yok
→ WhatsApp production onayı geldi
```

-----

### AŞAMA 2 — ORTA ZORLUK GRUP 1 (8 Hafta)

```
Süre    : 8 hafta (~128 saat)
Amaç    : Yüksek etki, orta zorluk — 4 özellik
Girdi   : Aşama 1 çıktıları + avukat test geri bildirimleri
Çıktı   : 4 yeni modül entegre
```

-----

#### ÖZELLİK A2 — BELGELER ARASI ÇELİŞKİ TESPİTİ

```
Süre   : 2 hafta (~32 saat)
Model  : R1 → Sonnet Pipeline
Rakip  : OveK Strateji Geliştirici
```

```
[ ] A2.1 — Çoklu belge yükleme sistemi (~3 saat)
    ─────────────────────────────────────────────
    POST /api/celiski/yukle
    
    Birden fazla belge yükle:
      - Dilekçeler
      - Sözleşmeler
      - Mahkeme kararları
      - Tanık ifadeleri
      - Bilirkişi raporları
    
    Her belge:
      → Metne çevir (pdfplumber/docx)
      → KVKK anonim yap
      → ChromaDB'ye ekle (oturum bazlı koleksiyon)
      → PostgreSQL'e meta kaydet

[ ] A2.2 — Çelişki analizi prompt mühendisliği (~5 saat)
    ──────────────────────────────────────────────────────
    R1 system prompt:
    
    "Sana birden fazla hukuki belge verildi.
     Bu belgeler arasındaki çelişkileri tespit et.
     
     Çelişki türleri:
       1. Tarih çelişkisi: A belgesinde X tarihi,
                           B belgesinde Y tarihi
       2. Miktar çelişkisi: Sözleşme vs. fatura
       3. İfade çelişkisi: Tanık A vs. Tanık B
       4. Hukuki nitelendirme çelişkisi
       5. İmza/yetkili çelişkisi
     
     Her çelişki için:
       - Hangi belgeler arasında
       - Çelişki konusu
       - Hangi belge daha güvenilir (gerekçeli)
       - Hukuki önemi (kritik/önemli/düşük)
     
     JSON formatında ver."
    
    Sonnet formatla:
    "Bu çelişki analizini avukat için
     okunabilir rapor haline getir.
     Kritik çelişkileri en üste koy."

[ ] A2.3 — Backend endpoint (~3 saat)
    ──────────────────────────────────
    POST /api/celiski/analiz
      Input: belge_id_listesi (zaten yüklenmiş belgeler)
      → ARQ task olarak pipeline'a gönder
      → job_id döndür
    
    GET /api/celiski/sonuc/{job_id}

[ ] A2.4 — Tauri UI (~12 saat)
    ────────────────────────────
    Ekran 1 — Belge Yükleme:
      ┌──────────────────────────────────────┐
      │  Analiz edilecek belgeleri yükle     │
      │                                      │
      │  📄 Kira Sözleşmesi.pdf      [x]    │
      │  📄 01.03 tarihli dilekçe.pdf [x]   │
      │  📄 Tanık ifadesi.docx        [x]   │
      │  [+ Belge Ekle]                      │
      └──────────────────────────────────────┘
      [🔍 Çelişkileri Bul]
    
    Ekran 2 — Sonuç:
      ┌──────────────────────────────────────┐
      │  3 ÇELİŞKİ TESPİT EDİLDİ           │
      │                                      │
      │  🔴 KRİTİK — Tarih Çelişkisi        │
      │  Sözleşme: "01.03.2024"              │
      │  Dilekçe: "15.03.2024"               │
      │  Sözleşme daha güvenilir (noter)     │
      │                                      │
      │  🟡 ÖNEMLİ — Miktar Çelişkisi       │
      │  ...                                 │
      └──────────────────────────────────────┘
      [📄 Rapor İndir] [Davaya Ekle]

[ ] A2.5 — "Davaya Ekle" özelliği (~3 saat)
    ────────────────────────────────────────
    Çelişki raporunu mevcut dava dosyasına (dava_kasasi_db)
    bağla → dava dosyasında "Çelişki Raporu" sekmesi çıksın

[ ] A2.6 — Test (~4 saat)
    3 farklı belge setiyle test
    Kasıtlı çelişki içeren belgeler hazırla
    Tespit oranı ve doğruluğu değerlendir
    Pipeline süresi < 2 dakika mı?

[ ] A2.7 — Menüye ekle (~1 saat)
    "⚡ Çelişki Tespiti" yan menüde
```

-----

#### ÖZELLİK B2 — ADVERSARIAL DAVA SİMÜLATÖRÜ

```
Süre   : 2 hafta (~32 saat)
Model  : R1 → Sonnet Pipeline
Rakip  : Hiçbirinde yok — benzersiz
Seviye : RAKİPSİZ
```

```
[ ] B2.1 — Simülatör mimarisi tasarımı (~3 saat)
    ─────────────────────────────────────────────
    Kavramsal model:
    
    AVUKAT (kullanıcı) → argüman sunar
         ↓
    SİSTEM (Anti-Hakim modu) → karşı tarafı oynar
         ↓
    DEĞERLENDİRME → güçlü/zayıf noktalar puanlanır
         ↓
    SONUÇ → "Bu argümanı güçlendir: ..."
    
    3 mod:
      1. Karşı Taraf Modu: Davacı/Davalı perspektifi
      2. Hakim Modu: Tarafsız değerlendirme
      3. Savcı Modu (ceza davaları için)

[ ] B2.2 — Prompt mühendisliği (~5 saat)
    ──────────────────────────────────────
    
    R1 — Karşı Taraf Modu prompt:
    "Sen davada karşı tarafın avukatısın.
     Kullanıcının sunduğu argümanlara karşı
     en güçlü itirazları üret.
     
     Kullan:
       - Hukuki boşlukları tespit et
       - Delil zayıflıklarını bul  
       - Emsal kararlarla çürüt
       - Usul hatalarını tespit et
     
     Her itiraz için güç skoru ver (1-10).
     JSON çıktı ver."
    
    R1 — Değerlendirme prompt:
    "Avukatın argümanlarını değerlendir:
     
     Güçlü yönler: [bunları listele]
     Zayıf yönler: [bunları listele]
     Kritik eksikler: [bunları listele]
     
     Genel hazırlık skoru: /100
     
     Öneri: Bu argümanları şöyle güçlendir: ..."
    
    Sonnet: Her iki çıktıyı
    "sanki bir deneyimli avukat değerlendiriyor" gibi yaz

[ ] B2.3 — Backend (~3 saat)
    ──────────────────────────
    POST /api/adversarial/baslat
      Input: {dava_ozeti, argümanlar, mod}
      → ARQ task
    
    POST /api/adversarial/yanıt-ver
      Input: {session_id, yeni_argüman}
      → Çok turlu simülasyon için
    
    Session yönetimi: Redis'te konuşma geçmişi

[ ] B2.4 — Tauri UI (~12 saat)
    ────────────────────────────
    
    Kurulum ekranı:
      Dava özeti gir
      Mod seç: [Karşı Taraf] [Hakim] [Savcı]
      [Simülasyonu Başlat]
    
    Simülasyon ekranı:
      ┌─────────────────────────────────────────┐
      │  💼 SEN (Avukat)                        │
      │  "Müvekkil sözleşmeyi TBK 30 uyarınca  │
      │   esaslı hata gerekçesiyle iptal         │
      │   edebilir..."                           │
      ├─────────────────────────────────────────┤
      │  ⚔️ KARŞI TARAF (Anti-Avukat)   [9/10] │
      │  "TBK 30'daki esaslı hata şartı         │
      │   karşılanmamış. Müvekkil sözleşmeyi    │
      │   imzalarken yanılmış olamaz çünkü..."  │
      ├─────────────────────────────────────────┤
      │  📊 HAZIRLIK SKORU: 62/100              │
      │  ⚠️ Kritik Eksik: Delil yetersizliği   │
      └─────────────────────────────────────────┘
      [Yeni Argüman Ekle] [Değerlendir] [Rapor Al]

[ ] B2.5 — Hazırlık raporu (~3 saat)
    ──────────────────────────────────
    Simülasyon sonunda:
    - Toplam hazırlık skoru
    - Güçlü argümanlar listesi
    - Kritik zayıflıklar ve önerilen güçlendirmeler
    - "Bu davada dikkat et:" uyarıları
    PDF olarak indir

[ ] B2.6 — Test (~4 saat)
    3 farklı dava türüyle test:
      Kira uyuşmazlığı, iş davası, tüketici davası
    Anti-avukat argümanları mantıklı mı?
    Skorlar kalibre mi?

[ ] B2.7 — Menüye ekle (~1 saat)
    "⚔️ Dava Simülatörü" yan menüde
```

-----

#### ÖZELLİK B8 — MEVZUAT DEĞİŞİKLİK ZEKASI

```
Süre   : 2 hafta (~32 saat)
Model  : Llama 3.3 70B + mevcut radar.py
Kaynak : Mevcut radar.py → proaktif AI katmanı ekleniyor
Rakip  : Tebli ("kanun değişti" bildirimi — pasif)
         Jussi farkı: "Bu değişiklik aktif davalarını etkiliyor"
```

```
[ ] B8.1 — Mevcut radar.py analizi (~2 saat)
    ──────────────────────────────────────────
    Mevcut radar.py'ın ne yaptığını belgele:
      - Hangi kaynakları takip ediyor?
      - Hangi sıklıkla çalışıyor?
      - Ne tür değişiklik tespit ediyor?
    
    Eksik: Değişikliği aktif davalarla eşleştirme yok

[ ] B8.2 — Dava etkisi analiz servisi (~5 saat)
    ─────────────────────────────────────────────
    radar.py yeni değişiklik tespit edince:
    
    1. Değişikliği analiz et (70B):
       "Bu kanun değişikliği ne anlama geliyor?
        Hangi dava türlerini etkiler?
        Avukatlara ne yapmaları gerektiğini söyle."
    
    2. Aktif davaları tara (PostgreSQL):
       - Dava türü değişiklikle eşleşiyor mu?
       - Dava aşaması değişikliği ilgilendiriyor mu?
       - Duruşma tarihi yakın mı?
    
    3. Kişiselleştirilmiş bildirim üret:
       "TBK 120'de yapılan değişiklik:
        Aktif 3 davanı etkiliyor:
        • Mehmet Y. davası (duruşma: 15 gün sonra) ← KRİTİK
        • Ali K. davası (icra aşaması)
        Önerilen aksiyon: [...]"

[ ] B8.3 — Bildirim sistemi güncellemesi (~3 saat)
    ─────────────────────────────────────────────────
    Mevcut notifications.py'a bağla:
    
    Öncelik seviyeleri:
      🔴 KRİTİK: Değişiklik + yakın duruşma
      🟡 ÖNEMLİ: Değişiklik + aktif dava
      🟢 BİLGİ: Genel mevzuat güncellemesi
    
    Bildirim: Tauri push notification
    Detay: Tauri'de "Mevzuat Zekası" ekranı

[ ] B8.4 — Tauri UI (~8 saat)
    ────────────────────────────
    Ekran 1 — Mevzuat Takip Paneli:
      ┌─────────────────────────────────────────┐
      │  📡 MEVZUAT RADARI                      │
      │  Son güncelleme: 14.05.2026 09:00       │
      ├─────────────────────────────────────────┤
      │  🔴 TBK md.120 değişti — 2 gün önce    │
      │  → 3 aktif davanı etkiliyor             │
      │  [Detayları Gör] [Davaları Göster]      │
      │                                         │
      │  🟢 HMK md.45 — bilgi niteliğinde      │
      │  → Aktif davan etkilenmiyor             │
      │  [Oku]                                  │
      └─────────────────────────────────────────┘
    
    Ekran 2 — Değişiklik Detayı:
      Değişiklik özeti (AI yazılı)
      Etkilenen davalar listesi
      Önerilen aksiyonlar
      [Takvime Ekle] [Hatırlatıcı Kur]

[ ] B8.5 — Takip kaynakları genişletme (~4 saat)
    ──────────────────────────────────────────────
    Mevcut radar.py'a ekle:
      - mevzuat.gov.tr (resmi gazete)
      - anayasa.gov.tr
      - yargitay.gov.tr (içtihat değişiklikleri)
      - danistay.gov.tr

[ ] B8.6 — Test (~4 saat)
    Manuel olarak sahte değişiklik inject et
    Dava eşleştirmesi doğru çalışıyor mu?
    Bildirim öncelikleri doğru mu?
    Gerçek bir mevzuat değişikliğiyle canlı test

[ ] B8.7 — Menüye ekle (~1 saat)
    "📡 Mevzuat Radar" + badge (okunmamış bildirim sayısı)
```

-----

#### ÖZELLİK B6 — ARABULUCULUK KOÇ MODU

```
Süre   : 2 hafta (~32 saat)
Model  : R1 → Sonnet Pipeline
Rakip  : Hiçbirinde yok — benzersiz
```

```
[ ] B6.1 — Arabuluculuk modeli tasarımı (~3 saat)
    ─────────────────────────────────────────────
    Kavramsal model:
    
    Avukat arabuluculuk bilgilerini girer:
      - Dava özeti
      - Müvekkil talebi
      - Karşı tarafın bilinen talebi
      - Müvekkilin kabul edebileceği minimum
    
    Sistem:
      1. BATNA hesapla (Best Alternative to Agreement)
      2. ZOPA hesapla (Zone of Possible Agreement)
      3. Karşı tarafı oyna → avukatı hazırla
      4. Müzakere stratejisi öner

[ ] B6.2 — Prompt mühendisliği (~5 saat)
    ──────────────────────────────────────
    
    R1 — BATNA/ZOPA analizi:
    "Arabuluculuk bağlamında:
     Müvekkil talebi: {talep}
     Dava maliyeti: {maliyet}
     Kazanma olasılığı: {olasılık}
     
     Hesapla:
       BATNA: Anlaşmadan vazgeçilirse beklenen değer
       ZOPA: Her iki tarafın kabul edebileceği aralık
       Optimum teklif: İlk teklif ne olmalı?
       Alt sınır: Minimum kabul edilebilir
     
     Müzakere stratejisi: {stratejiler}
     Karşı tarafın muhtemel pozisyonu: {tahmin}"
    
    R1 — Karşı taraf simülasyonu:
    "Sen karşı tarafın temsilcisisin.
     Avukatın teklifine gerçekçi tepki ver.
     Tipik arabuluculuk dinamiklerini yansıt.
     Israr, taviz, yeni teklif senaryolarını oyna."

[ ] B6.3 — Backend (~3 saat)
    POST /api/arabuluculuk/analiz
    POST /api/arabuluculuk/simule
    POST /api/arabuluculuk/teklif-degerlendir

[ ] B6.4 — Tauri UI (~12 saat)
    ────────────────────────────
    
    Sekme 1 — Hazırlık:
      Dava bilgileri formu
      [BATNA/ZOPA Hesapla] → sonuçlar görünür
      ┌──────────────────────────────────┐
      │  BATNA: ₺45.000 (kazanma - maliyet)│
      │  ZOPA: ₺30.000 - ₺70.000        │
      │  İlk Teklifin: ₺65.000          │
      │  Alt Sınırın: ₺35.000           │
      └──────────────────────────────────┘
    
    Sekme 2 — Simülasyon:
      [Karşı taraf simülasyonunu başlat]
      → Adversarial simülatöre benzer arayüz
      → Ama arabuluculuk senaryosu
      → Her teklif/karşı teklif adımı
      → "Bu teklife kabul et/reddet/karşı teklif yap"
    
    Sekme 3 — Strateji Raporu:
      Hazırlık özeti
      Kritik noktalar
      Müzakere taktikleri
      [PDF İndir]

[ ] B6.5 — Test (~5 saat)
    3 arabuluculuk senaryosu:
      İş davası, kira, ticari uyuşmazlık
    BATNA/ZOPA hesaplamaları makul mü?
    Karşı taraf simülasyonu gerçekçi mi?

[ ] B6.6 — Menüye ekle (~1 saat)
    "🤝 Arabuluculuk Koç" yan menüde
```

```
AŞAMA 2 TOPLAM ÇIKTI:
→ 4 yeni modül: Çelişki Tespiti, Adversarial Simülatör,
  Mevzuat Değişiklik Zekası, Arabuluculuk Koç
→ Toplam 9 modül tamamlandı

Aşama 3'e geçiş kriteri:
→ 4 modül çalışıyor ve test edildi
→ Adversarial simülatör avukat tarafından kullanıldı
→ Mevzuat radar gerçek bir değişiklik yakaladı
```

-----

### AŞAMA 3 — ORTA ZORLUK GRUP 2 (9 Hafta)

```
Süre    : 9 hafta (~144 saat)
Amaç    : 4 özellik — görselleştirme + beceri sistemi
Girdi   : Aşama 2 çıktıları
Çıktı   : 4 yeni modül
```

-----

#### ÖZELLİK A3 — SKILLS / BECERİ SİSTEMİ

```
Süre   : 3 hafta (~48 saat)
Model  : Llama 3.3 70B
Rakip  : LexChat (kısmen)
```

```
[ ] A3.1 — Skill sistemi mimarisi (~4 saat)
    ─────────────────────────────────────────
    Skill nedir?
      Avukatın Jussi'ye öğrettiği, tekrar kullanılabilir
      görev şablonu.
    
    Skill tipleri:
      1. Prompt Skill: "Bu tür davaları şöyle analiz et"
      2. Template Skill: "İtiraz dilekçesi şablonu"
      3. Workflow Skill: "Yeni müvekkil kabul süreci"
      4. Kural Skill: "Bu büronun standart maddeleri"
    
    Skill kaynakları:
      - Avukat manuel oluşturur
      - Sistem önerir ("Bu işlemi 5 kez yaptın, skill yapalım mı?")
      - Skill kütüphanesi (hazır şablonlar)
    
    PostgreSQL şeması:
      skills (
        id, avukat_id, ad, tip, icerik,
        kullanim_sayisi, son_kullanim, aktif
      )

[ ] A3.2 — Skill oluşturucu (~6 saat)
    ────────────────────────────────────
    POST /api/skills/olustur
    
    Avukat skill tanımlar:
      Ad: "Kira Davası İlk Analiz"
      Tip: Workflow
      Adımlar:
        1. Kira sözleşmesini risk analiz et
        2. İcra hesapla
        3. Dilekçe taslağı oluştur
      Parametreler: {müvekkil_adı}, {dava_miktarı}

[ ] A3.3 — Skill yürütücü (~5 saat)
    ────────────────────────────────────
    POST /api/skills/çalıştır/{skill_id}
    
    Input: skill parametreleri
    → Skill adımlarını sırayla çalıştır
    → Her adım ilgili modülü çağırır
    → Sonuçları birleştir
    → Tek rapor olarak sun

[ ] A3.4 — Otomatik skill önerisi (~4 saat)
    ─────────────────────────────────────────
    "Bu işlemi 5 kez yaptın" sistemi:
    
    PostgreSQL'de kullanım loglarını izle
    70B ile pattern tespit et:
      "Avukat her kira davası geldiğinde
       şu 3 işlemi yapıyor → skill öner"
    
    Tauri notification:
      "Bu akışı 5 kez tekrarladın.
       'Kira Davası Rutini' adıyla skill oluşturalım mı?"

[ ] A3.5 — Skill kütüphanesi (~4 saat)
    ─────────────────────────────────────
    Hazır gelen skill şablonları:
      - "Yeni Müvekkil Kabul" workflow
      - "Duruşma Hazırlığı" checklist
      - "İcra Takibi Başlatma" workflow
      - "Sözleşme İnceleme" workflow
    
    Avukat düzenleyebilir veya olduğu gibi kullanabilir

[ ] A3.6 — Tauri UI (~18 saat)
    ────────────────────────────
    
    Skills ana sayfası:
      ┌──────────────────────────────────────────┐
      │  BENİM SKİLLLERİM                        │
      │  [+ Yeni Skill Oluştur]                  │
      │                                          │
      │  ⚡ Kira Davası Rutini  [▶ Çalıştır]     │
      │     Kullanım: 23 kez | Son: 2 gün önce   │
      │     [✏️ Düzenle] [🗑️ Sil] [📤 Paylaş]  │
      │                                          │
      │  📋 Duruşma Hazırlığı  [▶ Çalıştır]     │
      └──────────────────────────────────────────┘
    
    Skill oluşturucu (wizard):
      Adım 1: Skill adı ve tipi
      Adım 2: Adımları tanımla (drag-drop sıralama)
      Adım 3: Parametreleri belirle
      Adım 4: Test et
      [Kaydet]
    
    Skill çalıştırma:
      Parametre formu → [▶ Başlat] → İlerleme göstergesi
      → Sonuç (her adımın çıktısı ayrı sekmede)

[ ] A3.7 — Test (~5 saat)
    3 farklı skill oluştur ve çalıştır
    Otomatik öneri sistemi test et
    Hata durumunda (adım başarısız) davranış test et

[ ] A3.8 — Menüye ekle (~1 saat)
    "⚡ Skills" yan menüde
```

-----

#### ÖZELLİK B3 — UYAP ZEKA KATMANI

```
Süre   : 2 hafta (~32 saat)
Model  : R1 → Sonnet Pipeline
Kaynak : Mevcut chrome-extension/ genişletiliyor
Rakip  : Lawantra (agent var ama pasif)
         Jussi farkı: UYAP'ta dava açılınca otomatik hazırlık
```

```
[ ] B3.1 — Mevcut Chrome extension analizi (~2 saat)
    ─────────────────────────────────────────────────
    chrome-extension/ klasörünü incele:
      - Hangi UYAP sayfalarında çalışıyor?
      - Ne yapıyor şu an?
      - Hangi DOM elementleri yakalanıyor?
    
    Boşluklar: Dava açılma tetikleyicisi yok

[ ] B3.2 — UYAP tetikleyici sistemi (~5 saat)
    ──────────────────────────────────────────
    Chrome extension'a ekle:
    
    UYAP'ta şu olayları izle:
      - Yeni dava oluşturuldu
      - Duruşma tarihi belirlendi
      - Karar verildi
      - Belge yüklendi
    
    Olay tespit edilince:
      → Jussi'ye POST /api/uyap/olay {tip, dava_no, detay}
      → Jussi ilgili işlemi otomatik başlatır

[ ] B3.3 — Otomatik dava dosyası oluşturma (~4 saat)
    ──────────────────────────────────────────────────
    UYAP'ta "yeni dava" tetiklenince:
    
    Jussi otomatik:
      1. Dava dosyası oluştur (dava_kasasi_db)
      2. Dava türüne göre içtihat araması yap
      3. Standart dilekçe şablonu hazırla
      4. Avukata bildirim: "UYAP'ta yeni dava açıldı.
         Dava dosyası hazırlandı, 3 içtihat bulundu."

[ ] B3.4 — Duruşma hazırlık otomasyonu (~5 saat)
    ──────────────────────────────────────────────
    UYAP'ta duruşma tarihi belirlendi → Jussi:
    
    Pipeline ile otomatik:
      1. Dava dosyasını oku
      2. Son gelişmeleri analiz et
      3. Duruşma strateji önerisi üret
      4. Eksik belge uyarısı ver
      5. Takvime duruşma ekle
    
    Avukata: "15 Mayıs duruşması için hazırlık raporu hazır."

[ ] B3.5 — UYAP karar analizi (~4 saat)
    ────────────────────────────────────
    UYAP'tan karar geldi → Jussi:
      1. Kararı oku
      2. Kazandı mı, kaybetti mi?
      3. Temyiz süresi hesapla
      4. Temyiz edilmeli mi? (Pipeline analiz)
      5. Avukata özet: "Karar: Lehine. Temyiz gerekmez."

[ ] B3.6 — Tauri UI güncellemesi (~6 saat)
    ────────────────────────────────────────
    Mevcut arayüze "UYAP Zeka" paneli:
    
    ┌──────────────────────────────────────────┐
    │  🔗 UYAP BAĞLANTISI  ● Bağlı            │
    ├──────────────────────────────────────────┤
    │  Son Aktiviteler:                        │
    │  • 14.05 — Yeni dava: 2024/1234         │
    │    ✅ Dava dosyası otomatik oluşturuldu  │
    │  • 13.05 — Duruşma: 15.06.2026         │
    │    ✅ Hazırlık raporu hazır             │
    │  • 12.05 — Karar: 2023/567 → Lehine    │
    │    ⏳ Temyiz analizi yapılıyor...       │
    └──────────────────────────────────────────┘

[ ] B3.7 — Test (~4 saat)
    UYAP sandbox/test ortamında tetikleyicileri test et
    Otomatik dava dosyası doğrulama
    Bildirim akışı test

[ ] B3.8 — Menüye ekle (~1 saat)
    "🔗 UYAP Zeka" yan menüde + bağlantı durumu göstergesi
```

-----

#### ÖZELLİK B4 — DAVA DNA HARİTASI

```
Süre   : 3 hafta (~48 saat)
Model  : R1 → Sonnet Pipeline + D3.js / React Flow
Kaynak : Çelişki tespiti (A2) altyapısı üzerine
Rakip  : Benzersiz (OveK kısmen var ama görsel değil)
```

```
[ ] B4.1 — Veri modeli tasarımı (~4 saat)
    ──────────────────────────────────────
    Dava DNA'sı 3 katmandan oluşur:
    
    1. ZAMAN ÇİZELGESİ (Timeline)
       Belgelerden otomatik tarih çıkar:
       {tarih, olay, belge_kaynağı, taraf}
    
    2. TARAF AĞI (Party Network)
       Kimler var:
       {isim, rol, ilişkiler, belgeler}
    
    3. DELİL HARİTASİ (Evidence Map)
       Her iddia → destekleyen delil → güç skoru
    
    PostgreSQL şeması:
      dava_dna (
        id, dava_id, tip, icerik_json,
        olusturma_tarihi, son_guncelleme
      )

[ ] B4.2 — Otomatik çıkarım motoru (~8 saat)
    ─────────────────────────────────────────
    R1 prompt:
    "Yüklenen belgelerden şu yapıları çıkar:
     
     1. Zaman çizelgesi: Her belgeden tarihleri ve
        olayları çıkar. Kronolojik sırala.
        Çelişkili tarihleri işaretle.
     
     2. Taraflar: Belgede geçen kişi/kurum adları,
        rolleri ve birbirleriyle ilişkileri.
     
     3. Delil bağlantıları: 'X iddiasını Y belgesi
        destekliyor / çürütüyor' formatında.
     
     SADECE JSON çıktı ver:
     {
       'timeline': [...],
       'parties': [...],
       'evidence_map': [...]
     }"

[ ] B4.3 — Görselleştirme kütüphanesi entegrasyonu (~6 saat)
    ────────────────────────────────────────────────────────
    React Flow (Tauri WebView içinde):
    
    Zaman çizelgesi → yatay timeline component
    Taraf ağı → node-graph (React Flow)
    Delil haritası → bağlantılı node-graph
    
    Renk kodlaması:
      🔵 Davacı taraf bilgileri
      🔴 Davalı taraf bilgileri
      🟡 Tarafsız/bilirkişi
      ⬛ Mahkeme/resmi

[ ] B4.4 — Backend (~3 saat)
    POST /api/dava-dna/olustur
      Input: dava_id (belgeler zaten yüklü)
      → ARQ task (pipeline uzun sürebilir)
    
    GET /api/dava-dna/{dava_id}
      → Kayıtlı DNA verisi

[ ] B4.5 — Tauri UI (~18 saat)
    ────────────────────────────
    
    Ana ekran — 3 sekme:
    
    📅 Zaman Çizelgesi:
      ─────────────────────────────────────────────
      01.03.2024    15.03.2024    02.04.2024
          │              │             │
      [Sözleşme]   [İhtar]      [Dava açıldı]
      📄 Kaynak    📄 Kaynak    📄 Kaynak
      ─────────────────────────────────────────────
      ⚠️ TARİH ÇELİŞKİSİ: Sözleşme vs. Dilekçe
    
    👥 Taraf Ağı (React Flow node graph):
      [Müvekkil] ──sözleşme──> [Karşı Taraf]
          │                          │
      [Avukat]              [Karşı Avukat]
          │                          │
          └────────[Mahkeme]────────┘
    
    🔍 Delil Haritası:
      [İddia: Sözleşme ihlali]
        → ✅ Sözleşme md.5 (GÜÇLÜ)
        → ✅ İhtar yazısı (GÜÇLÜ)
        → ❌ Banka dekontu eksik (ZAYIF)
    
    [📄 PDF Dışa Aktar] [🖼️ PNG İndir] [Davaya Kaydet]

[ ] B4.6 — PDF/PNG export (~4 saat)
    Görselleştirmeleri yüksek çözünürlüklü export
    Mahkemeye sunulabilir format

[ ] B4.7 — Test (~4 saat)
    Gerçek bir dava dosyasıyla test
    Timeline doğruluğu
    Taraf ilişkileri doğru mu?
    Görsel render performansı

[ ] B4.8 — Menüye ekle (~1 saat)
    "🧬 Dava DNA" yan menüde
```

-----

#### ÖZELLİK B9 — YAZIM DNA’SI — DERİN ÜSLUP PROFİLİ

```
Süre   : 2 hafta (~32 saat)
Model  : Claude Sonnet (üslup öğrenme + yazma)
Kaynak : Mevcut uslup_db.py genişletiliyor
Rakip  : Lawantra (üslup var ama yüzeysel)
         Jussi farkı: Argüman sıralaması + atıf tercihleri de öğreniyor
```

```
[ ] B9.1 — Mevcut uslup_db.py analizi (~2 saat)
    ──────────────────────────────────────────────
    Ne öğreniyor şu an?
      - Kelime tercihleri
      - Cümle uzunluğu
    
    Eksik:
      - Argüman sıralaması
      - Atıf tercihleri (hangi Yargıtay kararlarını tercih ediyor)
      - Kapanış kalıpları
      - Başlık formatları
      - Paragraf yapısı

[ ] B9.2 — Derin üslup profili çıkarımı (~6 saat)
    ──────────────────────────────────────────────
    Sonnet system prompt:
    
    "Avukatın geçmiş dilekçelerini analiz et:
     
     Tespit et:
       1. Kelime tercihleri (hangi hukuki terimleri seviyor)
       2. Cümle yapısı (kısa/uzun, aktif/pasif)
       3. Argüman sıralaması (önce kanun mu, önce içtihat mı?)
       4. Atıf stili (Yargıtay HGK'yı mı tercih eder, HD mi?)
       5. Kapanış kalıpları (kaç farklı kapanış kullanıyor?)
       6. Başlık formatı (büyük harf, numaralama sistemi)
       7. Paragraf uzunluğu tercihi
       8. Talep yazımı tarzı
     
     Çıktı: detaylı üslup profili JSON"
    
    Bu profil → uslup_db'ye kaydet

[ ] B9.3 — Üslup uygulamalı yazım (~4 saat)
    ──────────────────────────────────────────
    Dilekçe yazılırken:
    
    Sonnet prompt'una üslup profili inject et:
    "Bu avukatın üslup profili: {profil}
     Şu dilekçeyi bu üslupla yaz: {görev}"
    
    Skor: "Bu dilekçe üslubuna %87 uyuyor"
    Uyumsuzluklar vurgulanır

[ ] B9.4 — Üslup evrimi takibi (~3 saat)
    ──────────────────────────────────────
    Zaman içinde üslup değişiyor mu?
    
    "Son 6 ayda üslubun şöyle değişti:
     Cümle uzunluğu azaldı (daha net)
     Yargıtay atıfları arttı (daha güçlü)"
    
    Grafik: aylık üslup metrikleri

[ ] B9.5 — Tauri UI (~10 saat)
    ────────────────────────────
    
    Ana Üslup Profili sayfası:
      ┌─────────────────────────────────────────┐
      │  ✍️ YAZIM DNA'NI                        │
      │                                         │
      │  Analiz edildi: 47 dilekçe              │
      │                                         │
      │  📊 Üslup Metrikleri:                   │
      │  Ortalama cümle: 18 kelime (orta)       │
      │  Argüman sırası: Kanun → İçtihat → Talep│
      │  Atıf tercihi: Yargıtay 11.HD (%67)    │
      │  Kapanış: 3 farklı kalıp               │
      │                                         │
      │  📈 Üslup Evrimi (son 6 ay)             │
      │  [grafik]                               │
      │                                         │
      │  [🔄 Profili Güncelle]                  │
      └─────────────────────────────────────────┘
    
    Dilekçe yazarken:
      Üst köşede: "Üslup uyumu: %87 ✅"
      Kırmızı vurgu: "Bu paragraf üslubunla uyuşmuyor"

[ ] B9.6 — Test (~5 saat)
    10 gerçek dilekçeyle profil oluştur
    Yeni dilekçe yaz → üslup uyumu %80+ mı?
    Üslup skoru kalibre mi?

[ ] B9.7 — Menüye ekle (~1 saat)
    Dilekçe modülünde üslup uyumu göstergesi
    Ayrı "Yazım DNA'sı" profil sayfası
```

```
AŞAMA 3 TOPLAM ÇIKTI:
→ 4 yeni modül: Skills, UYAP Zeka, Dava DNA, Yazım DNA
→ Toplam 13 modül tamamlandı

Aşama 4'e geçiş kriteri:
→ 4 modül çalışıyor
→ Skills sistemi en az 1 avukat tarafından 
  gerçek iş akışında kullanıldı
→ UYAP chrome extension'ı stabil
```

-----

### AŞAMA 4 — YÜKSEK ZORLUK GRUP 1 (12 Hafta)

```
Süre    : 12 hafta (~192 saat)
Amaç    : 3 yüksek zorluklu, pazar yaratan özellik
Girdi   : Tüm önceki aşama çıktıları (13 modül çalışıyor)
Çıktı   : 3 yeni modül — en güçlü Jussi özellikleri
```

-----

#### ÖZELLİK A1 — KAZANMA OLASILIK ANALİZİ

```
Süre   : 4 hafta (~64 saat)
Model  : R1 → Sonnet Pipeline
Rakip  : OveK (yüzeysel)
         Jussi farkı: Yargıtay içtihadına dayalı, 
                      dava dosyasıyla entegre
```

```
[ ] A1.1 — Kazanma modeli araştırması (~6 saat)
    ────────────────────────────────────────────
    Hukuki faktörler belirle:
    
    Nesnel faktörler:
      - Dava türü (kira, iş, tazminat vb.)
      - İlk derece mahkemesi sonucu
      - Delil gücü (belge kalitesi, tanık)
      - Süre (zamanaşımı durumu)
      - Taraf profili (tüketici mi, tacir mi)
    
    İçtihat faktörleri:
      - Son 3 yılda benzer dava oranları
      - Yargıtay eğilimi (davacı/davalı lehine)
      - Bölge mahkemesi eğilimi
    
    Her faktör için ağırlık belirle

[ ] A1.2 — İçtihat veri tabanı hazırlığı (~8 saat)
    ─────────────────────────────────────────────
    ChromaDB'ye "yargitay_ictihat" koleksiyonu:
    
    Kaynak: 
      - mevzuat.gov.tr/Yargıtay
      - kazanci.com.tr (scraper veya manuel)
      - lexpera.com.tr
    
    Her içtihat:
      {
        "mahkeme": "Yargıtay 11.HD",
        "esas_no": "2023/1234",
        "tarih": "2023-05-15",
        "dava_turu": "ticari",
        "sonuc": "davacı lehine",
        "ozet": "...",
        "emsal_anahtar_kelimeler": [...]
      }
    
    Hedef: 500+ Yargıtay kararı (Hukuk Genel Kurulu öncelikli)

[ ] A1.3 — Kazanma olasılığı prompt mühendisliği (~8 saat)
    ─────────────────────────────────────────────────────
    R1 prompt:
    
    "Hukuki analizci olarak bu davayı değerlendir:
     
     Dava bilgileri: {dava_ozeti}
     İlgili içtihatlar: {rag_sonuçları}
     Delil durumu: {delil_listesi}
     
     Şu faktörleri ağırlıklı değerlendir:
       [faktör listesi ve ağırlıkları]
     
     Çıktı:
       kazanma_olasiligi: %0-100
       guvven_araligi: ±%X
       kritik_faktörler: [en etkili 3]
       risk_faktörleri: [en tehlikeli 3]
       onerilen_strateji: '...'
       karsilastirmali_ictihat: [{karar_no, benzerlik}]
     
     SADECE JSON. Olasılığı gerekçeli ver."
    
    Sonnet: "Bu analizi avukata
    okunabilir, net Türkçeyle sun."

[ ] A1.4 — Güven aralığı kalibrasyonu (~6 saat)
    ──────────────────────────────────────────────
    Model güven aralığını nasıl belirler?
    
    Veri yeterliliği:
      - 10+ benzer içtihat bulundu → ±%10 aralık
      - 3-9 içtihat → ±%20 aralık
      - 1-2 içtihat → ±%30 aralık
      - İçtihat yok → ±%40 aralık
    
    Türkiye hukuk pratiği kalibrasyonu:
      - Emsal karar gücü
      - Mahkeme bağımlılığı faktörü

[ ] A1.5 — Backend (~4 saat)
    POST /api/kazanma/analiz
      Input: dava_id
      → RAG: ilgili içtihatları çek
      → ARQ task: Pipeline'a gönder
    
    GET /api/kazanma/gecmis
      → Önceki analizler + gerçek sonuç karşılaştırması
      (Model ne kadar doğru tahmin etti?)

[ ] A1.6 — Model doğruluk takibi (~5 saat)
    ──────────────────────────────────────────
    Dava sonuçlandığında:
    
    Avukat "Dava sonucu" girer
    Sistem karşılaştırır:
      "Model %75 tahmin etmişti → Kazandı ✅"
      "Model %30 tahmin etmişti → Kaybetti ✅"
    
    Doğruluk istatistiği:
      "Jussi'nin son 20 tahmininde 
       %15 içinde kalma oranı: %78"

[ ] A1.7 — Tauri UI (~15 saat)
    ────────────────────────────
    
    Analiz başlatma:
      Dava seç → [Kazanma Analizi Yap]
    
    Sonuç ekranı:
      ┌─────────────────────────────────────────┐
      │  KAZANMA OLASILIK ANALİZİ              │
      │                                         │
      │         %68                            │
      │    ━━━━━━━━━━━━━━━━━━━━                │
      │    Güven aralığı: %58 - %78            │
      │                                         │
      │  ✅ Güçlü Faktörler:                    │
      │  • Sözleşme açık (9/10)                │
      │  • 3 emsal Yargıtay HGK kararı         │
      │                                         │
      │  ⚠️ Risk Faktörleri:                    │
      │  • Zamanaşımı tartışmalı               │
      │  • Delil zinciri eksik                 │
      │                                         │
      │  📚 Karşılaştırmalı İçtihat:           │
      │  Yargıtay HGK 2023/847 (%89 benzer)   │
      │  Yargıtay 11.HD 2022/234 (%72 benzer) │
      │                                         │
      │  💡 Öneri: Delil zincirini güçlendir   │
      └─────────────────────────────────────────┘
      [📄 Rapora Ekle] [Müvekkile Gönder]

[ ] A1.8 — Test (~8 saat)
    10 sonuçlanmış davayı geriye dönük test et
    Model tahminleri gerçek sonuçlarla karşılaştır
    Kalibrasyonu düzelt

[ ] A1.9 — Menüye ekle (~1 saat)
    "🎯 Kazanma Analizi" yan menüde
```

-----

#### ÖZELLİK B1 — COMPUTABLE LAW STÜDYOSU

```
Süre   : 4 hafta (~64 saat)
Model  : R1 → Sonnet Pipeline + React Flow
Kaynak : legal-methods-lab'daki TBK 27 decision tree çalışması
Rakip  : LexChat Skills → Jussi katbekat derin
Seviye : PAZARYARATıCI — benzersiz
```

```
[ ] B1.1 — Computable Law konsept netleştirme (~4 saat)
    ───────────────────────────────────────────────────
    Ne yapabilecek?
    
    Avukat bir kanun maddesini girer (örn. TBK 27)
    Sistem:
      1. Maddeyi decision tree'ye çevirir
      2. Her yeni davayı o ağaca göre değerlendirir
      3. Hangi daldan hangi sonuca ulaşıldığını gösterir
      4. Rules-as-Code JSON exportu yapar
    
    Bu ne anlama gelir?
      Avukat "TBK 27 — Kesin Hükümsüzlük" stüdyosu açar
      Her yeni sözleşmeyi sisteme sorar
      Sistem: "Bu sözleşme TBK 27/2'ye göre geçersiz 
               çünkü: [adım adım gerekçe]" der
    
    Bu Jus Digitalis'in kurucu misyonu.

[ ] B1.2 — Decision tree çıkarım motoru (~10 saat)
    ─────────────────────────────────────────────
    R1 prompt:
    
    "Sen bir hukuk mühendisisin.
     Verilen kanun maddesini makine-okunabilir
     karar ağacına dönüştür.
     
     Kural: Her madde bir veya daha fazla
     'koşul → sonuç' çifti içerir.
     Bunları tespit et.
     
     Çıktı formatı:
     {
       'kanun': 'TBK',
       'madde': 27,
       'dugumler': [
         {
           'id': 'D1',
           'soru': 'Sözleşme konusu hukuka aykırı mı?',
           'evet_dugum': 'D2',
           'hayir_dugum': 'D3',
           'kaynak': 'TBK md.27/1'
         },
         ...
       ],
       'sonuclar': [
         {
           'id': 'S1',
           'sonuc': 'Sözleşme kesin hükümsüz',
           'hukuki_dayanak': 'TBK md.27',
           'sonuc_tipi': 'geçersizlik'
         }
       ]
     }"
    
    Sonnet: "Bu decision tree'yi avukatlara
    açıklayacak şekilde özetle."

[ ] B1.3 — Dava değerlendirme motoru (~8 saat)
    ─────────────────────────────────────────
    Avukat dava bilgilerini girer
    Sistem ağaçtan geçirir:
    
    def evaluate_case(case: dict, tree: dict) -> dict:
        # Her düğümde soruyu değerlendir
        # Evet/hayır kararını ver
        # Bir sonraki düğüme geç
        # Sonuç düğümüne ulaşınca bitir
        # Tüm geçilen yolu kaydet
        return {
            "sonuc": "...",
            "gecilen_yol": [...],
            "hukuki_dayanak": [...],
            "guven_skoru": 0-100
        }

[ ] B1.4 — Rules-as-Code JSON export (~4 saat)
    ────────────────────────────────────────────
    Decision tree'yi standart formata export et:
    
    OpenFisca formatı (uluslararası standart)
    YAML formatı (insan-okunabilir)
    JSON (makine-okunabilir)
    
    Bu Jus Digitalis'in global vizyonuyla uyumlu:
    "Computable Law" uluslararası ekosistemle entegrasyon

[ ] B1.5 — Backend (~4 saat)
    POST /api/computable-law/madde-analiz
      Input: kanun_madde_metni
      → R1 ile decision tree çıkar
      → PostgreSQL'e kaydet (avukatın kütüphanesi)
    
    POST /api/computable-law/dava-degerlendir
      Input: {tree_id, dava_bilgileri}
      → Davayı ağaçtan geçir
      → Sonuç + gerekçe döndür

[ ] B1.6 — Tauri UI (~18 saat)
    ───────────────────────────
    
    Sekme 1 — Stüdyo (Madde → Tree):
      Kanun metni giriş alanı
      [Karar Ağacı Oluştur]
      
      Sonuç — React Flow görsel:
      ┌─────────────────────────────────────────┐
      │         [Başla]                         │
      │            │                            │
      │   Hukuka aykırı mı?                    │
      │   /            \                        │
      │ [Evet]        [Hayır]                   │
      │   │              │                      │
      │ Geçersiz    Ahlaka aykırı mı?           │
      │              /          \               │
      │           [Evet]      [Hayır]           │
      │             │            │              │
      │          Geçersiz     Devam...          │
      └─────────────────────────────────────────┘
    
    Sekme 2 — Kütüphane (Oluşturulan Ağaçlar):
      TBK 27 — Kesin Hükümsüzlük  [Kullan] [Düzenle]
      TBK 30 — Esaslı Hata         [Kullan] [Düzenle]
      TBK 36 — İkrah               [Kullan] [Düzenle]
    
    Sekme 3 — Dava Değerlendirme:
      Ağaç seç + Dava bilgileri gir
      [Değerlendir]
      
      Sonuç:
        ─ Başla
          ✅ Hukuka aykırı mı? → EVET
          ✅ Kanunun emredici hükmü ihlal mi? → EVET
          📍 SONUÇ: Kesin Hükümsüz (TBK md.27)
      
      Güven skoru: 92/100
      [Rapor Olarak Kaydet] [JSON Export]

[ ] B1.7 — Test (~10 saat)
    TBK 27 ile başla (mevcut legal-methods-lab çalışması)
    Decision tree doğruluk testi:
      → Bilinen geçersiz sözleşme → sistem "geçersiz" demeli
      → Geçerli sözleşme → sistem "geçerli" demeli
    5 farklı kanun maddesiyle test

[ ] B1.8 — Menüye ekle (~1 saat)
    "⚙️ Computable Law Stüdyosu" yan menüde
    (Jussi'nin amiral gemisi özelliği — öne çıkar)
```

-----

#### ÖZELLİK B10 — BÜRO ZEKA PANELİ

```
Süre   : 4 hafta (~64 saat)
Model  : R1 → Sonnet Pipeline + PostgreSQL analitik
Rakip  : OveK (ofis yönetimi var ama AI katmanı yok)
         Jussi farkı: Sıradan CRM değil — AI koç
```

```
[ ] B10.1 — Analitik veri modeli (~6 saat)
    ─────────────────────────────────────────
    PostgreSQL'de analytics tabloları:
    
    dava_performans:
      (dava_id, dava_turu, sure, sonuc, kazanildi,
       toplam_maliyet, tahsil_edilen, avukat_id)
    
    müvekkil_analitik:
      (müvekkil_id, toplam_dava, kazanma_orani,
       odeme_davranisi, memnuniyet_skoru)
    
    gelir_analitik:
      (ay, gelir, gider, tahsilat_orani, 
       bekleyen_alacak)
    
    zaman_analitik:
      (tarih, dava_id, harcanan_sure, gorev_tipi)

[ ] B10.2 — AI koç analiz motoru (~10 saat)
    ─────────────────────────────────────────
    R1 prompt (haftalık çalışır):
    
    "Sen hukuk bürosu performans analistisın.
     
     Veri: {buro_analitikleri}
     
     Tespit et:
       1. En başarılı dava türü ve nedeni
       2. En başarısız dava türü ve nedeni
       3. Tahsilat gecikmesi pattern'i
       4. Müvekkil memnuniyeti etkenleri
       5. Zaman verimsizlikleri
     
     Spesifik, uygulanabilir öneriler üret:
       'Bu ay 3 kira davasını kaybettin.
        Ortak nokta: Geç delil sunumu.
        Öneri: Duruşmadan 2 hafta önce
        delil listesi tamamlanmalı.'
     
     Gelecek ay tahminleri:
       Beklenen gelir, dava sayısı, riskler."
    
    Sonnet: "Bu içgörüleri büro sahibine
    motive edici ama dürüst şekilde sun."

[ ] B10.3 — Gerçek zamanlı dashboard backend (~6 saat)
    ─────────────────────────────────────────────────
    GET /api/buro-zeka/ozet
      Bu ayın temel metrikleri
    
    GET /api/buro-zeka/ai-insight
      → ARQ task: R1 + Sonnet analizi
      → Haftada 1 otomatik çalışır
      → Manuel tetiklenebilir
    
    GET /api/buro-zeka/trend?period=6ay
      → Seçilen dönem için trendler

[ ] B10.4 — Tauri UI (~24 saat)
    ────────────────────────────
    
    Dashboard ana sayfası:
      ┌────────────────────────────────────────────┐
      │  🏢 BÜRO ZEKA PANELİ              Mayıs  │
      ├────────────────────────────────────────────┤
      │  ₺127.500    15 Dava   %71 Kazanma  18gün │
      │  Bu Ay Gelir  Aktif    Oranı       Ort.Süre│
      ├────────────────────────────────────────────┤
      │  🤖 JUSSİ ANALİZİ                         │
      │  "Bu ay 3 kira davasını kaybettin.         │
      │   Ortak nokta: Geç delil sunumu.           │
      │   Öneri: Duruşmadan 2 hafta önce..."       │
      │                                            │
      │  📊 En Başarılı: Tazminat davaları (%85)  │
      │  ⚠️  Dikkat: Tahsilat gecikmesi ↑%12     │
      ├────────────────────────────────────────────┤
      │  [📈 Trendler] [👥 Müvekkil] [💰 Finans]  │
      └────────────────────────────────────────────┘
    
    Trendler sekmesi:
      Grafik: Aylık gelir + dava sayısı (6 ay)
      Grafik: Kazanma oranı trend
      Grafik: Dava türü dağılımı
    
    Müvekkil analitikleri:
      En değerli müvekkiller (gelir bazlı)
      Ödeme davranışı skorları
      "Bu müvekkille çalışmaya devam et/et alma" önerisi
    
    Finans sekmesi:
      Bu ay: Gelir, Gider, Net
      Bekleyen alacaklar listesi
      Tahsilat risk skoru

[ ] B10.5 — Otomatik haftalık rapor (~6 saat)
    ────────────────────────────────────────────
    Her Pazartesi sabahı otomatik:
      AI içgörü üretir
      Avukata Tauri bildirimi:
        "Bu haftanın büro raporu hazır"
    
    Rapor PDF olarak kayıt

[ ] B10.6 — Test (~8 saat)
    6 aylık sahte veri üret
    AI analizleri mantıklı mı?
    Tahminler gerçekçi mi?
    Dashboard performansı

[ ] B10.7 — Menüye ekle (~1 saat)
    "📊 Büro Zekası" yan menüde
```

```
AŞAMA 4 TOPLAM ÇIKTI:
→ 3 yeni modül: Kazanma Analizi, Computable Law, Büro Zekası
→ Toplam 16 modül tamamlandı
→ Jussi'nin en güçlü ve benzersiz özellikleri hayatta

Aşama 5'e geçiş kriteri:
→ 3 modül test edildi
→ Computable Law en az 5 kanun maddesiyle çalışıyor
→ Büro Zekası gerçek büro verisiyle test edildi
→ Kazanma analizi kalibrasyonu tamamlandı
```

-----

### AŞAMA 5 — YÜKSEK ZORLUK GRUP 2 (13 Hafta)

```
Süre    : 13 hafta (~208 saat)
Amaç    : 2 yüksek zorluklu özellik — dış entegrasyonlar
Girdi   : 16 modül çalışıyor
Çıktı   : 18 modülün tamamı tamamlandı
```

-----

#### ÖZELLİK A4 — MÜVEKKİL PORTALI (TAM)

```
Süre   : 5 hafta (~80 saat)
Model  : Claude Sonnet
Rakip  : OveK
NOT: B7'de temel portal altyapısı zaten var.
     Bu aşamada tam müvekkil deneyimi oluşturuluyor.
```

```
[ ] A4.1 — Müvekkil hesap sistemi (~8 saat)
    ──────────────────────────────────────────
    portal.jussi.tr — tam müvekkil uygulaması
    
    Müvekkil kaydı:
      - Avukat müvekkil davet eder (email link)
      - Müvekkil şifre oluşturur
      - 2FA opsiyonel
    
    PostgreSQL şeması:
      müvekkiller (
        id, ad, soyad, email, telefon,
        avukat_id, kayit_tarihi, aktif
      )
      müvekkil_davalar (müvekkil_id, dava_id, erişim_seviyesi)

[ ] A4.2 — Müvekkil ana sayfası (~10 saat)
    ──────────────────────────────────────────
    portal.jussi.tr/anasayfa
    
    Müvekkil görür:
      📁 Davalarım
        Mehmet Y. vs. XYZ Ltd.
        Durum: Temyiz aşaması
        Duruşma: 15 Haziran 2026
        [Detay] [Avukatı Ara]
      
      📄 Belgelerim
        Son yüklenen belgeler
        [İndir] [Yorum Yap]
      
      💰 Finansal Durum
        Vekalet ücreti: ₺15.000
        Ödenen: ₺10.000
        Kalan: ₺5.000
        [Ödeme Yap] (gelecek aşama)
      
      💬 Avukatıma Mesaj (WhatsApp entegrasyonu)

[ ] A4.3 — Dava takip ekranı (~8 saat)
    ──────────────────────────────────────
    portal.jussi.tr/dava/{id}
    
    Dava zaman çizelgesi (Dava DNA'dan):
      ──●──────●──────●──────●──────●────→
      Dava  1.Duruşma  Bilirkişi  Karar  Temyiz
      açıldı  Yapıldı   Raporu
    
    Mevcut durum açıklaması (Sonnet yazıyor):
      "Davanız şu an bilirkişi inceleme
       aşamasındadır. Bilirkişinin raporunu
       mahkemeye sunması beklenmektedir.
       Tahmini süre: 2-3 ay."
    
    Son aktiviteler:
      14.05 — Avukatınız dilekçe yükledi
      10.05 — Duruşma tutanağı eklendi

[ ] A4.4 — Belge paylaşım sistemi (~8 saat)
    ───────────────────────────────────────────
    Avukat Tauri'den:
      [Müvekkile Belge Gönder] → belge seç → erişim süresi
    
    Müvekkil portal'da:
      [📄 İndir] butonu
      İndirme loglansın (avukat görür)
    
    Müvekkil Tauri'den belge yükleyebilir:
      "Avukatımın istediği belgeyi yükle"
      → Avukata bildirim: "Müvekkil belge yükledi"

[ ] A4.5 — AI müvekkil asistanı (~10 saat)
    ───────────────────────────────────────────
    Müvekkil "Bu ne demek?" diye sorabilir
    
    Sonnet system prompt:
    "Sen bir hukuk bürosunun müvekkil asistanısın.
     Müvekkile davasıyla ilgili soruları
     ANLAŞILIR, teknik olmayan Türkçeyle yanıtla.
     Hukuki tavsiye VERME.
     Avukatlıkla ilgili sorularda:
     'Bu soruyu avukatınıza yönlendiriyorum' de."
    
    Örnekler:
      "Temyiz ne demek?" → basit açıklama
      "Ne zaman sonuçlanır?" → avukata yönlendir
      "Bu belge neden lazım?" → genel bilgi

[ ] A4.6 — Mobil uyumluluk (~6 saat)
    ──────────────────────────────────
    Müvekkil çoğunlukla mobilde açar
    Responsive design zorunlu
    PWA (Progressive Web App) olarak kur:
      → Ana ekrana ekle özelliği
      → Push notification desteği

[ ] A4.7 — Avukat Tauri güncellemesi (~10 saat)
    ─────────────────────────────────────────────
    Müvekkil yönetim paneli:
      Tüm müvekkiller listesi
      Her müvekkil: portal erişim durumu, son aktivite
      [Müvekkil Davet Et] [Erişim Kapat]
    
    Dava güncellemesi akışı:
      Avukat dava günceller → 
      "Müvekkile bildir mi?" sorusu →
      Evet → portal'da bildirim + email

[ ] A4.8 — Test (~16 saat)
    End-to-end test:
      Müvekkil daveti → kayıt → portal
      Dava takip doğru mu?
      Belge paylaşımı çalışıyor mu?
      Mobil görünüm
      AI asistan yanıtları uygun mu?

[ ] A4.9 — Menüye ekle (Tauri) (~1 saat)
    "👥 Müvekkil Portalı" yönetim ekranı
```

-----

#### ÖZELLİK A6 — E-TEBLİGAT YÖNETİMİ

```
Süre   : 8 hafta (~128 saat)
Model  : Llama 3.3 70B
Tech   : PTT E-tebligat API
Rakip  : Tebli (bu alan onların ana işi)
         Jussi farkı: Tam entegre — dava dosyasıyla bağlantılı
```

```
[ ] A6.1 — PTT E-tebligat API araştırması (~8 saat)
    ─────────────────────────────────────────────────
    PTT API dokümantasyonu incele:
    
    Sorular:
      - API sandbox var mı?
      - Kimlik doğrulama nasıl?
      - Tebligat gönderme endpoint'leri?
      - Alınan tebligatları listeleme?
      - Webhook desteği var mı?
    
    Kaynak: ptt.gov.tr/e-tebligat
    Gerekirse PTT ile iletişim
    
    Alternatif: 
      UYAP üzerinden e-tebligat (B3 entegrasyonu)
      Eğer PTT API erişimi güçse bu yolu kullan

[ ] A6.2 — Bağlantı ve kimlik doğrulama (~8 saat)
    ──────────────────────────────────────────────
    PTT API bağlantısı:
      - Sertifika tabanlı kimlik doğrulama
      - Her avukat kendi PTT hesabıyla bağlanır
      - OAuth veya API key yönetimi
    
    backend/services/etebligat_service.py:
      class ETebligatService:
          async def baglanti_test()
          async def gelen_tebligatlari_al()
          async def tebligat_gonder()
          async def tebligat_detay(tebligat_id)

[ ] A6.3 — Otomatik tebligat izleme (~10 saat)
    ──────────────────────────────────────────────
    ARQ task: Her 30 dakikada bir PTT'den yeni tebligat çek
    
    Yeni tebligat gelince:
      1. İçeriği oku
      2. AI ile sınıflandır (70B):
         "Bu tebligat hangi davaya ait?
          Acil mi? Ne yapılmalı?"
      3. İlgili davaya bağla (otomatik eşleştir)
      4. Süre hesapla:
         "Tebligat alındı → cevap süresi: 7 gün
          Son gün: 21.05.2026"
      5. Takvime ekle
      6. Avukata acil bildirim

[ ] A6.4 — Tebligat gönderme (~8 saat)
    ────────────────────────────────────
    Avukat Tauri'den:
      Dilekçe hazırla → [E-Tebligat Olarak Gönder]
      → Alıcı adres seçimi (karşı avukat, mahkeme)
      → Gönderim onayı
      → Gönderim kaydı PostgreSQL'e
      → Dava dosyasına işle

[ ] A6.5 — Süre yönetimi motoru (~10 saat)
    ──────────────────────────────────────────
    Türk hukuku'nda kritik süreler:
    
    Tebligat türüne göre süre hesapla:
      İlk derece → itiraz: 7 gün (HMK)
      Temyiz → 30 gün (istinaf/temyiz)
      İcra itirazı → 7 gün
      İdare mahkemesi → 30/60 gün
    
    Süre takvimi:
      Tebligat tarihi → X gün → Son gün
      Son gün -7 gün → "Acil: 1 hafta kaldı"
      Son gün -2 gün → "KRİTİK: 2 gün kaldı"

[ ] A6.6 — Tauri UI (~30 saat)
    ────────────────────────────
    
    Ana e-tebligat ekranı:
      ┌──────────────────────────────────────────┐
      │  📬 E-TEBLİGAT YÖNETİMİ                │
      │  PTT Bağlantısı: ● Bağlı               │
      ├──────────────────────────────────────────┤
      │  🔴 BUGÜN SON GÜN — 1 tebligat!         │
      │  Mehmet Y. davası — İtiraz dilekçesi    │
      │  [Hemen İşle]                           │
      ├──────────────────────────────────────────┤
      │  GELEN TEBLİGATLAR                      │
      │  🔴 14.05 — Kira davası kararı          │
      │     Dava: 2024/1234 | Süre: 5 gün kaldı │
      │     [Aç] [Dava Dosyasına Git] [Yanıtla] │
      │                                          │
      │  🟡 12.05 — Bilirkişi atama             │
      │     Dava: 2023/567 | Süre: 18 gün       │
      │     [Aç] [Davaya Ekle]                  │
      └──────────────────────────────────────────┘
    
    Süre takvimi görünümü:
      Takvim + tebligat süre sonu marker'ları
      Renk kodu: Kırmızı (1-3 gün), Sarı (4-7 gün), Yeşil (7+)
    
    İstatistikler:
      Bu ay: 23 tebligat alındı, 19 işlendi
      Kaçırılan süre: 0 (son 6 ay)

[ ] A6.7 — Entegrasyon testleri (~20 saat)
    ─────────────────────────────────────────
    PTT sandbox ile uçtan uca test
    Süre hesaplamaları Türk hukuku'na uygun mu?
    Acil bildirimler zamanında geliyor mu?
    Dava eşleştirmesi doğru mu?

[ ] A6.8 — Avukatlık Kanunu uyumu kontrolü (~8 saat)
    ────────────────────────────────────────────────
    Avukatlık Kanunu md.35 kapsamında değerlendirme:
      - E-tebligat sistemi mesleği icra etme kapsamında mı?
      - Sorumluluk reddi gerekiyor mu?
      - Kullanım koşulları hazırla

[ ] A6.9 — Menüye ekle (~1 saat)
    "📬 E-Tebligat" yan menüde + acil sayaç badge
```

```
AŞAMA 5 TOPLAM ÇIKTI:
→ 2 yeni modül: Müvekkil Portali, E-Tebligat
→ TOPLAM 18 MODÜL TAMAMLANDI
→ Jussi tam ürün

Tamamlanma kriteri:
→ 18 modülün tamamı Tauri'de çalışıyor
→ Avukat test oturumu yapıldı (tüm modüller)
→ Kritik bug yok
→ Hukuki sorumluluk reddi metinleri hazır
→ KVKK uyum gözden geçirildi
```

-----

## 6. RİSK ANALİZİ

-----

### RİSK 1 — PTT E-Tebligat API Erişimi

```
Risk         : PTT API sandbox erişimi sağlanamaz veya
               dokümantasyon yetersiz
Olasılık     : Yüksek (Türkiye'de kamuAPI'lar genelde zor)
Etki         : Yüksek (A6 tümden etkilenir)
Erken İşaret : Aşama 0'da API dokümantasyonu araştırılınca
               eksiklik tespit edilir
Önlem        : Aşama 0'da PTT ile direkt iletişime geç.
               UYAP üzerinden alternatif yolu araştır.
Plan B       : UYAP Chrome Extension üzerinden e-tebligat
               bilgilerini yansıtmak (A6 kapsamını daralt).
               Tebli API entegrasyonu araştır.
```

### RİSK 2 — Meta WhatsApp Onay Gecikmesi

```
Risk         : Meta Business API production onayı
               2 haftadan uzun sürer
Olasılık     : Orta (Türkiye'de bildirilen gecikmeler var)
Etki         : Orta (A5 aşama 1'e alındı, gecikirse sarkar)
Erken İşaret : Başvuru 7 günde onaylanmazsa
Önlem        : Başvuruyu Aşama 0'ın ilk gününde yap.
               Sandbox'ta geliştirmeye başla.
Plan B       : Twilio WhatsApp Business API (alternatif sağlayıcı)
               veya Telegram Bot (kısa vadeli)
```

### RİSK 3 — DeepSeek R1 Türkçe Yetersizliği

```
Risk         : R1 Türkçe hukuki bağlamı anlayamıyor,
               pipeline çıktısı düşük kaliteli
Olasılık     : Orta (R1 primarily English-trained)
Etki         : Yüksek (pipeline kullanan 7 özellik etkilenir)
Erken İşaret : Aşama 0 testlerinde R1 → Sonnet çıktısı
               beklentinin altında kalırsa
Önlem        : Aşama 0'da kapsamlı prompt mühendisliği.
               R1'e İngilizce prompt, Sonnet Türkçe işlesin.
Plan B       : Claude Opus (pahalı ama Türkçe güçlü) veya
               Llama 3.1 405B (Together.ai'de mevcut)
```

### RİSK 4 — VPS Kararsızlığı

```
Risk         : VPS sağlayıcı sorunları tekrar eder,
               Jitsi ve servisler erişilemez olur
Olasılık     : Orta (geçmişte yaşandı)
Etki         : Yüksek (Video konferans, tüm API endpointler)
Erken İşaret : Uptime monitoring uyarısı
Önlem        : Hetzner yerine Vultr veya DigitalOcean
               değerlendir. Çok bölgeli yedek kur.
               Cloudflare Tunnel ile koruma.
Plan B       : Video konferans için Jitsi cloud (meet.jit.si)
               kısa vadede yeterli
```

### RİSK 5 — Token Tükenmesi / Maliyet Patlaması

```
Risk         : R1 + Sonnet pipeline'ı çok sık kullanılırsa
               API maliyeti kontrolden çıkar
Olasılık     : Orta (bütçe kısıtı yok ama izlenmeli)
Etki         : Orta
Erken İşaret : Aylık fatura geçen aya göre %50+ artar
Önlem        : Her API çağrısında token sayısı logla.
               Dashboard'da aylık maliyet göster.
               Uzun R1 çağrıları için rate limit koy.
Plan B       : Daha kısa context ile çalış,
               ChromaDB RAG ile prompt boyutunu küçült
```

### RİSK 6 — Scope Creep

```
Risk         : Her aşamada yeni fikirler eklenerek
               plan süresi 2x uzar
Olasılık     : Yüksek (her yeni özellik fikir doğurur)
Etki         : Orta
Erken İşaret : Bir aşama planlandığından 2 hafta geç biter
Önlem        : Bu plandaki görevler dışına çıkma.
               Yeni fikirler "backlog" listesine ekle,
               bir sonraki planlama seansına bırak.
Plan B       : Aşamayı yarıda kes, MVP ile devam et.
               Tüm modüller %100 bitmek zorunda değil.
```

### RİSK 7 — Avukatlık Kanunu Uyumu

```
Risk         : Bazı özellikler Avukatlık Kanunu md.35
               kapsamında hukuki tavsiye sayılabilir
Olasılık     : Düşük (dikkatli tasarımla önlenebilir)
Etki         : Yüksek (ürünün kapatılması riski)
Erken İşaret : Herhangi bir modülde "hukuki tavsiye" sınırı
               belirsizleşirse
Önlem        : Her modülde sorumluluk reddi metni.
               "Bu bilgi amaçlıdır, hukuki tavsiye değildir."
               Kazanma olasılığı: "Tahmin, garanti değil."
Plan B       : Bilgi sunumu → avukat kararı akışı.
               AI asistanın öneri sunması,
               nihai kararın avukatta olması modeli
```

### RİSK 8 — Yargıtay İçtihat Verisi Kalitesi

```
Risk         : ChromaDB'ye yüklenen içtihat verileri
               eski, hatalı veya eksik olursa
               kazanma analizi yanlış sonuç verir
Olasılık     : Orta
Etki         : Yüksek (A1 ve B1 doğrudan etkilenir)
Erken İşaret : Sonuçlarda bilinen emsal kararlar eksik
Önlem        : Kazanci.com veya Lexpera API entegrasyonu
               araştır (lisanslı veri).
               İçtihatları 6 ayda bir güncelle (ARQ cron).
Plan B       : Kullanıcı kendi içtihatlarını ekleyebilsin
               (RAG kütüphanesi)
```

-----

## 7. BAĞIMLILIK HARİTASI

```
[Görev / Bileşen]        → Neye bağımlı?         → Kim/ne sağlar?
─────────────────────────────────────────────────────────────────
Tüm pipeline özellikleri → model_router.py        → Aşama 0
Tüm pipeline özellikleri → pipeline_service.py    → Aşama 0
Tüm pipeline özellikleri → ARQ + Redis            → Mevcut
A5 WhatsApp              → Meta API onayı          → Meta (dış)
A6 E-tebligat            → PTT API erişimi         → PTT (dış)
A8 Video Konferans       → Jitsi VPS kurulumu      → VPS düzelmeli
B5 Risk Skoru            → Kanun metinleri ChromaDB → Manuel yükleme
A1 Kazanma Analizi       → Yargıtay içtihat DB     → Aşama 4 başı
A1 Kazanma Analizi       → B5 Risk Skoru altyapısı → Aşama 1
B1 Computable Law        → legal-methods-lab çalış.→ Mevcut repo
B3 UYAP Zeka             → chrome-extension mevcut  → Mevcut
B4 Dava DNA              → A2 Çelişki altyapısı    → Aşama 2
B7 Müvekkil Raporu       → Dava Ekonomisi mevcut   → Mevcut modül
A4 Müvekkil Portalı      → B7 portal altyapısı     → Aşama 1
B8 Mevzuat Zekası        → radar.py mevcut          → Mevcut
B9 Yazım DNA'sı          → uslup_db.py mevcut       → Mevcut
B10 Büro Zekası          → Tüm dava verileri        → Aşama 3+
```

### Kritik Yol (En Uzun Bağımlılık Zinciri)

```
Aşama 0 (model_router + pipeline)
    ↓
Aşama 1 (B5 Risk Skoru — içtihat DB)
    ↓
Aşama 4 (A1 Kazanma Analizi — B5 altyapısı üstünde)
    ↓
Aşama 4 (B10 Büro Zekası — A1 verileri kullanır)

Toplam: ~22 hafta bu zincir üzerinde
```

### Tek Nokta Başarısızlıkları (SPOF)

```
SPOF 1: model_router.py
  Tüm pipeline özellikleri buraya bağlı.
  Hata yaparsa 7 özellik çöker.
  Önlem: Kapsamlı test + fallback mekanizması

SPOF 2: ARQ + Redis
  Tüm async task'lar buraya bağlı.
  Çözüm: Redis yedek sunucu (Sentinel)

SPOF 3: VPS
  Jitsi, portal, API burada.
  Çözüm: Uptime monitoring + otomatik restart

SPOF 4: Together.ai erişimi
  R1 buradan çalışıyor.
  Çözüm: Timeout ve fallback model tanımla
```

### Paralel Yürütülebilecek Görevler

```
Aşama 1'de paralel:
  A7 Çeviri + A8 Video → farklı kişiler aynı anda
  B5 Risk Skoru (içtihat DB hazırlığı) → A5/A7 devam ederken

Aşama 2'de paralel:
  A2 Çelişki + B8 Mevzuat → bağımsız

Aşama 3'te paralel:
  A3 Skills + B9 Yazım DNA → bağımsız
  B3 UYAP + B4 Dava DNA → kısmen bağımlı (A2 altyapısı)

Aşama 4'te paralel:
  A1 Kazanma + B1 Computable Law → bağımsız (farklı kişi)
  B10 Büro Zekası → A1 bitmeden başlayabilir (DB hazırlığı)
```

-----

## 8. BAŞARI KRİTERLERİ

### Aşama Bazlı Kriterler

```
AŞAMA 0:
  [ ] R1 → Sonnet pipeline Türkçe hukuki çıktı veriyor
  [ ] ARQ task başarıyla çalışıyor
  [ ] İki makinede geliştirme ortamı hazır
  [ ] Görev bölümü netleşti

AŞAMA 1:
  [ ] 5 modül Tauri'de çalışıyor
  [ ] En az 1 avukat 5 özelliği test etti
  [ ] Risk skoru pipeline süresi < 90 sn
  [ ] WhatsApp sandbox'ta mesaj alınıp yanıt verildi

AŞAMA 2:
  [ ] Çelişki tespiti gerçek belge setiyle test edildi
  [ ] Adversarial simülatör avukat tarafından kullanıldı
  [ ] Mevzuat radar gerçek bir değişiklik yakaladı

AŞAMA 3:
  [ ] Skills sistemi gerçek iş akışında kullanıldı
  [ ] UYAP tetikleyicisi en az 5 olay yakaladı
  [ ] Dava DNA görselleştirme export çalışıyor
  [ ] Yazım DNA profili 20+ dilekçeyle oluşturuldu

AŞAMA 4:
  [ ] Kazanma analizi 10 geçmiş davayla test edildi
  [ ] Computable Law 5 kanun maddesiyle çalışıyor
  [ ] Büro Zekası gerçek veriyle haftalık rapor üretiyor

AŞAMA 5:
  [ ] Müvekkil portali uçtan uca test edildi
  [ ] E-tebligat PTT ile entegre ve test edildi
  [ ] 18 modülün tamamı çalışıyor
```

### Proje Geneli Kriterler

```
[ ] MVP (Aşama 0 + 1) avukat test oturumuna götürüldü
[ ] 18 özelliğin tamamı entegre, stabil çalışıyor
[ ] Pipeline süresi ortalama < 90 sn
[ ] Hiçbir modülde kritik veri kaybı yaşanmadı
[ ] KVKK uyumu gözden geçirildi
[ ] Her modülde sorumluluk reddi metni var
[ ] Avukatlık Kanunu md.35 uyum değerlendirmesi yapıldı
[ ] Yargıtay içtihat DB 500+ karar içeriyor
[ ] Aylık API maliyeti takip ediliyor
[ ] Tüm özellikler için kullanım kılavuzu var
```

-----

## 9. HIZLI BAŞLANGIÇ

Yarın başlanacak 3 somut görev:

```
1. Meta WhatsApp Business API başvurusu yap (~1 saat)
   Neden önce bu: Onay 2-7 gün sürüyor.
   Geliştirme sandbox'ta başlayabilir ama production
   onayı beklenir. Bugün başvurmazsan Aşama 1'de gecikir.
   → business.facebook.com → WhatsApp → API'ya başvur

2. model_router.py + pipeline_service.py başlat (~4 saat)
   Neden önce bu: 7 özelliğin temeli bu iki dosya.
   Bunlar bitmeden pipeline özelliklerinden hiçbiri yazılamaz.
   Claude Code prompt:
   "backend/services/ altında model_router.py oluştur.
    Task type bazlı routing: sohbet→70B, analiz→pipeline.
    Sonra pipeline_service.py: R1→Sonnet async wrapper."

3. TBK/TTK/TKHK kanun metinlerini topla (~3 saat)
   Neden önce bu: B5 Risk Skoru ve A1 Kazanma Analizi
   için ChromaDB'ye yüklenecek veri gerekiyor.
   Bu veri olmadan bu iki özellik çalışamaz.
   → mevzuat.gov.tr → madde aralıklarını JSON'a dök
   → ChromaDB koleksiyonu için hazırla
```

-----

## ÖZET ZAMAN ÇİZELGESİ

```
Hafta  1- 2 : AŞAMA 0 — Altyapı (model router, pipeline)
Hafta  3- 8 : AŞAMA 1 — Hızlı Kazanımlar (5 özellik)
Hafta  9-16 : AŞAMA 2 — Orta Zorluk Grup 1 (4 özellik)
Hafta 17-25 : AŞAMA 3 — Orta Zorluk Grup 2 (4 özellik)
Hafta 26-37 : AŞAMA 4 — Yüksek Zorluk Grup 1 (3 özellik)
Hafta 38-50 : AŞAMA 5 — Yüksek Zorluk Grup 2 (2 özellik)

MVP (avukat test oturumu): Hafta 8 sonu
Tam ürün: Hafta 50
```

-----

*Jussi · ai-avukat-asistani · Feature Expansion Plan v1.0*
*Umut Can & Ekip · Mayıs 2026*
*Bu plan yaşayan bir belgedir. Her aşama sonunda güncellenmeli.*