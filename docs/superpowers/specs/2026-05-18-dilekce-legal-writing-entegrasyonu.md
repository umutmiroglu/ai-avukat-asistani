# Dilekçe — legal-writing Entegrasyonu Spec

## Özet

`crews/dilekce.py`'deki Kıdemli Hukuk Danışmanı'nın dossier üretim kalitesini
Anthropic'in `legal-writing` disiplinleriyle güçlendirme. Agent goal/backstory'ye
bütünsel okuma ve `[DOGRULA]` disiplini; 3 LLM task'ına sıralı adım protokolü ve
Anti-Tekrar Kuralı eklenir.

## Motivasyon

`inceleme.py`'ye uygulanan legal-writing protokolüyle tutarlılık; önleyici kalite
güvencesi. Spesifik sorunlar henüz gözlemlenmemiş olsa da aynı LLM (Llama-3.3-70B)
üretim görevlerinde aşağıdaki riskleri taşır:

1. **Paralel üretim** — 3 task bağımsız prompt alırsa dava türünü tekrar tespit eder,
   birbirinden habersiz aynı argümanı farklı dilde tekrarlayabilir.
2. **Sessiz halüsinasyon** — kanun maddesi numarası veya içeriği uydurulan çıkarımlar
   işaretlenmez.
3. **Köşeli parantez kalıntısı** — `[ad]`, `[tarih]` gibi doldurulmamış yerler.
4. **Erken üretim** — dava türü tespit edilmeden ilk bölüm yazılır, sonraki bölümler
   yanlış çerçeveye oturur.

## Değişiklikler

### 1 — Agent goal/backstory (`crews/dilekce.py`)

**goal** — 2 yeni disiplin eklenir (mevcut 4 kural korunur):

```python
goal=dedent("""\
    Verilen dava dosyasını ve mahkeme kararını yorumlayarak avukata
    kullanıma hazır, özlü ve özgün üç belge hazırlamak.
    KURALLAR:
    - Her bölümü yazmadan önce tüm dava metnini ve nihai kararı
      tepeden tırnağa oku; dava türünü tespit et.
    - Kanun metnini kopyalama; madde numarasını ver, yorumunu yaz.
    - Aynı cümleyi veya fikri iki kez yazma.
    - Köşeli parantez [] bırakma; dava metnindeki gerçek ad/tarih/yer kullan.
    - Her bölümü verilen başlıkla başlat, başka başlık ekleme.
    - Emin olmadığın her hukuki çıkarıma [DOGRULA] ekle.
"""),
```

**backstory** — "önce oku, sonra yaz" ve `[DOGRULA]` davranışı eklenir:

```python
backstory=dedent("""\
    İstanbul Barosu'na kayıtlı, tüketici ve sözleşme hukukunda
    uzmanlaşmış 20 yıllık kıdemli avukatsın. Mahkeme dilini
    yerinde kullanır, gereksiz tekrardan kaçınırsın.
    Her davada önce tüm dosyayı okur, dava türünü tespit eder,
    sonra yazmaya başlarsın.
    MevzuatAramaAraci ile mevzuat okur, bellekten madde metni üretmezsin.
    Hukuki çıkarımların emin olmadıklarına [DOGRULA] etiketi koyarsun.
"""),
```

### 2 — analiz_gorevi description

Mevcut 3 başlıklı paralel kontrol → 4 adımlı sıralı protokol:

```
Adım 1 — Bütünsel Okuma
Dava metnini ve nihai kararı tepeden tırnağa oku.
Dava türünü tespit et: tazminat / alacak / is / aile / ticaret / ceza / diger.
Dava türünü belirlemeden Adım 2'ye geçme.

Adım 2 — Güçlü Taraflar
[mevcut talimat korunur]
Emin olmadığın her hukuki çıkarım için [DOGRULA] ekle.

Adım 3 — Zayıf Taraflar ve Riskler
[mevcut talimat korunur]

Adım 4 — Tahmini Kazanma İhtimali
[mevcut talimat korunur]

Anti-Tekrar Kuralı: Bu bölümdeki her fikir yalnızca bir kez geçmeli.
```

### 3 — dilekce_gorevi description

Mevcut tek blok talimat → 3 adımlı protokol:

```
Adım 1 — Analiz Raporunu Oku
Bölüm 1'deki tespitleri oku. Aynı argümanları buraya kopyalama —
dilekçe argümanları hukuki dil ve resmi format içinde yeniden çerçeveler.

Adım 2 — Dava Metninden Gerçek Bilgileri Çek
Davacı adı, davalı adı, tarihler, tutarlar → dava metninden al.
Köşeli parantez [] bırakma. Bilgi yoksa "belirtilmemiş" yaz.

Adım 3 — Dilekçeyi Yaz
[mevcut resmi dilekçe formatı korunur]
Kanun maddesini kopyalama; madde numarasını ver, davaya nasıl
uygulandığını 1 cümleyle açıkla.
Emin olmadığın madde numarası için [DOGRULA] ekle.
```

### 4 — strateji_gorevi description

Mevcut tek blok + "analiz raporundaki cümleleri tekrar yazma" kuralı → 4 adımlı protokol:

```
Adım 1 — Bölüm 1 ve 2'yi Oku
Analiz ve dilekçe bölümlerini oku. Bu bölümlerdeki hiçbir cümleyi
buraya kopyalama — strateji bunların üzerine inşa eder, tekrar etmez.

Adım 2 — Üç Ana Argüman (A)
[mevcut → Argüman / Dayanak / Neden güçlü formatı korunur]
Her argüman Bölüm 1'de geçmemiş yeni bir çerçevede sunulmalı.
Emin olmadığın kanun maddesi için [DOGRULA] ekle.

Adım 3 — Karşı Tarafın Savunması ve Yanıtlar (B)
[mevcut → İtiraz / Yanıt formatı korunur]

Adım 4 — Delil Öncelikleri (C)
[mevcut format korunur]

Anti-Tekrar Kuralı: Bölüm 1 ve 2'de yazdıklarını buraya kopyalama.
Her fikir bu bölümde yalnızca bir kez geçmeli.
```

## Etkilenen Dosyalar

| Dosya | Değişiklik türü |
|-------|----------------|
| `crews/dilekce.py` | Agent goal/backstory + 3 task description |

## Değişmeyen Yapı

- `calistir(dava_metni, nihai_karar)` imzası — değişmez
- `_emsal_bolumu_olustur()` — Python üretimi, LLM yok, dokunulmaz
- `dossier_to_docx()` — değişmez
- `DilekceOutput` modeli — yok, gerek yok (plain text çıktı korunur)
- `output_json` — yok, eklenmez

## Geriye Uyumluluk

- `calistir()` imzası değişmez → `router.py` ve `app.py` çağrıları kırılmaz
- Çıktı formatı (`## BÖLÜM N —` başlıkları) değişmez → `_bolumler_ayir()` çalışmaya devam eder
- `[DOGRULA]` etiketleri LLM'in eklediği opsiyonel işaretçilerdir; frontend'de özel işlem gerekmez
