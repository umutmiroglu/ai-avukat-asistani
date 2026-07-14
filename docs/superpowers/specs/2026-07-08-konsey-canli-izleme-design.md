# Konsey Canlı İzleme — Tasarım Dokümanı

**Tarih:** 2026-07-08
**Durum:** Onaylandı (brainstorming) → plan aşamasına geçiliyor
**Amaç:** Dilekçe modülünde AI konseyinin (avukatlar + hakimler) tartışmasını, üretim
sırasında canlı izlenebilir ve sonradan tekrar okunabilir hale getirmek.

## Problem

Konsey pipeline'ı bir "kara kutu": kullanıcı yalnızca üst-düzey ilerleme mesajlarını
("Yargılama başladı", "İnceleme hakimi kararı inceliyor") görüyor. Ajanların gerçek
argümanları (Davacı Avukatı ↔ Davalı Avukatı çekişmesi, Anti-Hakim itirazı) CrewAI
Task çıktılarında kalıyor ve hiç yüzeye çıkmıyor — `callback=_bekle` no-op. Kullanıcı
"neden bu sonuca varıldı" sürecini göremiyor.

## Kullanıcı Kararları (brainstorming)

- **Granülerlik:** Ajan tamamlandıkça — her ajan argümanını bitirince tam metni bir
  mesaj olarak akar (token-token streaming DEĞİL; CrewAI Task callback'iyle birebir).
- **Kapsam:** Tartışma odaklı — yalnızca **yargılama** ve **nihai** aşamaları
  (sınıflandırma/inceleme/montaj yayınlanmaz).
- **Kalıcılık:** Kaydet + sonradan izlenebilir — dosyayla saklanır, 5. sekme olarak
  tekrar okunur.
- **UI:** Duruşma düzeni — role göre balonlar (Davacı solda, Davalı sağda, Hakim tam
  genişlik ortada, Anti-Hakim ayırt edici vurgu).

## Mimari (Yaklaşım A — Ayrı Konsey Kanalı)

Konsey mesajları, mevcut ilerleme akışından (`job:{id}:adimlar`) ayrı bir kanaldan
gider: `job:{id}:konsey` Redis listesi. Bu, mevcut SSE/ilerleme mantığını hiç bozmaz
ve iki farklı endişeyi (mekanik ilerleme vs. konsey içeriği) ayrı tutar.

### Veri Akışı

```
crews/yargilama.py / nihai.py
  Task(callback=_yayin(rol, ajan))   ← _bekle no-op'un yerine
    → Task bitince TaskOutput.raw alınır
    → mesaj_callback({rol, ajan, icerik, sira, deneme})   [crew → router → jobs]
jobs.py
    → r.rpush("job:{id}:konsey", json)  +  TTL (job ile aynı, 7 gün)
    → SSE: event "konsey" ile frontend'e akar
frontend
    → canlı: KonseyTartismasi (duruşma düzeni)
    → tamamlanınca: 5. sekme, GET /api/dava/{id}/konsey ile okur
```

### Rol Eşlemesi

| Aşama | Task | rol | ajan (görünen ad) |
|-------|------|-----|-------------------|
| yargılama | ön değerlendirme | `hakim` | İlk Derece Hakim |
| yargılama | davacı argüman | `davaci` | Davacı Avukatı |
| yargılama | davalı argüman | `davali` | Davalı Avukatı |
| yargılama | davacı cevap | `davaci` | Davacı Avukatı |
| yargılama | ilk karar | `hakim` | İlk Derece Hakim |
| nihai | taslak | `hakim` | Baş Hakim |
| nihai | itiraz | `anti` | Anti-Hakim |
| nihai | yanıt | `hakim` | Baş Hakim |

`rol` değerleri UI hizalamasını belirler: `davaci` → sol, `davali` → sağ,
`hakim` → tam genişlik ortada, `anti` → tam genişlik, ayırt edici (uyarı) renk.

## Bileşenler

### 1. Backend — konsey callback (`crews/`)

- `crews/common.py`'ye `konsey_yayinci(mesaj_callback, rol, ajan, deneme=0)` fabrikası:
  bir CrewAI Task `callback`'i döndürür. Task bitince `TaskOutput.raw`'ı okur,
  `mesaj_callback({"rol": rol, "ajan": ajan, "icerik": raw, "deneme": deneme})`
  çağırır. `mesaj_callback` None ise sessizce geçer. Her istisna yakalanır ve
  loglanır — pipeline ASLA düşmez (mevcut `_bekle` güvenlik felsefesi).
- `crews/yargilama.py` — `calistir(...)` yeni parametre `mesaj_callback=None` alır;
  4-5 Task'ın `callback=_bekle`'si `konsey_yayinci(...)` ile değiştirilir. BOZ
  döngüsünde `deneme` numarası mesaja geçer.
- `crews/nihai.py` — aynı: `mesaj_callback` parametresi + 3 Task callback'i.
- `router.py` — `kickoff(...)` zaten `adim_callback` alıyor; yeni `mesaj_callback`
  parametresi eklenir ve `yargilama.calistir` / `nihai.calistir`'a iletilir.

### 2. Backend — Redis + SSE (`jobs.py`, `app.py`)

- `jobs.py::process_job` — `router.kickoff(..., mesaj_callback=_konsey)` bağlanır;
  `_konsey(m)` → `r.rpush(f"job:{id}:konsey", json.dumps(m))`. Başarı/hata TTL'leri
  `adimlar` ile aynı (`JOB_TTL_BASARILI` / `JOB_TTL_HATA`).
- `app.py::/api/dava/{id}/events` — SSE döngüsü `konsey` listesini de okur; yeni
  mesajları `event: konsey` olarak yollar (mevcut ilerleme eventleri değişmez).
  Gönderilen sayaç ayrı tutulur.
- `app.py` — yeni `GET /api/dava/{id}/konsey` (require_auth + sahiplik): kaydedilmiş
  tüm konsey mesajlarını dizi olarak döner. Kayıt yoksa boş dizi.

### 3. Frontend — `KonseyTartismasi.tsx` (yeni)

- Props: `mesajlar: KonseyMesaji[]`, `canli: boolean`, `yazan?: string | null`.
- Duruşma düzeni: `rol`'e göre hizalama (davaci sol, davali sağ, hakim/anti tam
  genişlik; anti uyarı rengi). Her balon: ajan adı + rol rozeti + `icerik`.
- Canlı modda: yeni mesajda otomatik alta kaydırma; altta `yazan` göstergesi
  ("✍️ {ajan} yazıyor…").
- `DilekceSekmesi.tsx`:
  - Üretim sırasında (`durum === "isleniyor"`) mevcut ilerleme çubuğunun yerine
    `<KonseyTartismasi canli>` gösterilir; SSE `konsey` eventleri `mesajlar`
    state'ine eklenir, `adim` eventleri `yazan` ipucunu güncelleyebilir.
  - Tamamlanınca 4 sonuç sekmesine (Analiz/Dilekçe/Strateji/Emsal) **5.** sekme
    eklenir: "Konsey Tartışması" → `GET /konsey` ile `<KonseyTartismasi>` (canli=false).
    Boşsa "Bu dava için tartışma kaydı bulunmuyor." gösterir.

## Hata / Kenar Durumlar

- **BOZ döngüsü:** yargılama tekrarlanırsa mesajlar `deneme` alanıyla etiketlenir;
  UI bir "2. Tur" ayıracı gösterebilir (v1'de en azından mesajlar karışmaz).
- **Eski dava / kayıt yok:** `/konsey` boş dizi → 5. sekme boş-durum mesajı.
- **Callback hatası:** yakalanır + `logger.warning`; pipeline etkilenmez.
- **SSE kesintisi:** mevcut polling fallback konsey için de geçerli — tamamlanınca
  `/konsey`'den tam liste çekilir (canlı akış kaçsa bile transkript eksiksiz).

## Test

- **Backend birim:** `konsey_yayinci` sahte `TaskOutput`'la doğru `{rol, ajan, icerik,
  deneme}` üretir; `mesaj_callback=None`'da sessiz; istisnada yutar+loglar.
- **Backend:** `/api/dava/{id}/konsey` sahiplik + boş/dolu durum (mevcut test
  desenleriyle, mümkünse).
- **Frontend:** `KonseyTartismasi.tsx` smoke — canlı ve kayıtlı mod render, rol-bazlı
  hizalama sınıfları, boş-durum.

## Kapsam Dışı (YAGNI)

- Token-token (kelime kelime) streaming.
- Sınıflandırma (rotalama) / inceleme (ONAYLA-BOZ) / montaj (dilekçe) aşamalarının
  yayını.
- Tartışmanın PDF/DOCX/UDF export'una dahil edilmesi.
- Arabuluculuk/İcra gibi diğer pipeline'lara genişletme.
