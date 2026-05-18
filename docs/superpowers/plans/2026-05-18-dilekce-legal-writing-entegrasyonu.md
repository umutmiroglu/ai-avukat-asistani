# Dilekçe — legal-writing Entegrasyonu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `crews/dilekce.py`'deki 3 LLM task'ına sıralı okuma protokolü ve `[DOGRULA]` disiplini ekleyerek dossier üretim kalitesini güçlendirmek.

**Architecture:** Tek dosya değişikliği — `crews/dilekce.py`. Agent goal/backstory'ye 2 yeni disiplin kuralı; 3 task description'a adım-adım protokol ve Anti-Tekrar Kuralı eklenir. `calistir()` imzası, çıktı formatı ve testler değişmez.

**Tech Stack:** Python 3.11, CrewAI, Pydantic v2, pytest

---

## Dosya Haritası

| Dosya | İşlem |
|-------|-------|
| `crews/dilekce.py` | Modify — Agent goal/backstory + 3 task description |

---

## Task 1: Agent goal/backstory güncelle

**Files:**
- Modify: `crews/dilekce.py:258-278`

- [ ] **Adım 1: Baseline testleri çalıştır**

```bash
cd /Users/asliozdemir/ai-avukat-asistani
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -15
```
Beklenen: tüm testler PASS.

- [ ] **Adım 2: Agent `goal`'ü güncelle**

`crews/dilekce.py`'de `uzman = Agent(...)` bloğundaki `goal` alanını şu hale getir:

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

- [ ] **Adım 3: Agent `backstory`'yi güncelle**

Aynı blokta `backstory` alanını şu hale getir:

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

- [ ] **Adım 4: Testleri çalıştır — hâlâ geçmeli**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -15
```
Beklenen: PASS (Agent değişikliği string içeriği, mock'ları kırmaz).

- [ ] **Adım 5: Commit**

```bash
git add crews/dilekce.py
git commit -m "feat(dilekce): Agent — bütünsel okuma + [DOGRULA] disiplini"
```

---

## Task 2: analiz_gorevi — 4-adım sıralı protokol

**Files:**
- Modify: `crews/dilekce.py:281-318`

- [ ] **Adım 1: analiz_gorevi description'ı bul**

```bash
grep -n "BÖLÜM 1\|ANALİZ RAPORU\|Güçlü Taraflar" /Users/asliozdemir/ai-avukat-asistani/crews/dilekce.py
```

- [ ] **Adım 2: analiz_gorevi description'ı güncelle**

`analiz_gorevi = Task(description=dedent(f"""...""")` bloğundaki `description` alanını şu hale getir:

```python
        description=dedent(f"""\
            Aşağıdaki dava dosyasını ve nihai mahkeme kararını oku.
            İlgili kanun maddelerini MevzuatAramaAraci ile ara.

            DAVA METNİ:
            {dava_metni}

            NİHAİ KARAR:
            {nihai_karar}

            Tam olarak şu başlıkla başla:
            ## BÖLÜM 1 — ANALİZ RAPORU

            ### İnceleme Protokolü (sırayı atlama)

            **Adım 1 — Bütünsel Okuma**
            Dava metnini ve nihai kararı tepeden tırnağa oku.
            Dava türünü tespit et: tazminat / alacak / is / aile / ticaret / ceza / diger.
            Dava türünü belirlemeden Adım 2'ye geçme.

            **Adım 2 — Güçlü Taraflar**
            Davacının elindeki en güçlü 2-3 hukuki argümanı listele.
            Her argüman için: hangi madde (no ile) + neden güçlü olduğu.
            Her madde için 2-4 cümle. Emin olmadığın her hukuki çıkarım için [DOGRULA] ekle.

            **Adım 3 — Zayıf Taraflar ve Riskler**
            Davanın zayıf noktalarını ve karşı tarafın kullanabileceği
            açıkları listele. Spesifik ol — "belirsizlik var" değil,
            "ispat yükü X nedenle davacıda" gibi.

            **Adım 4 — Tahmini Kazanma İhtimali**
            %0-100 arası somut tahmin ver ve tek paragrafta gerekçele.
            Hem destekleyen hem zayıflatan faktörleri say.

            **Anti-Tekrar Kuralı**
            Bu bölümdeki her fikir yalnızca bir kez geçmeli.
        """),
```

- [ ] **Adım 3: Testleri çalıştır**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -15
```
Beklenen: PASS.

- [ ] **Adım 4: Commit**

```bash
git add crews/dilekce.py
git commit -m "feat(dilekce): analiz_gorevi — 4-adım sıralı protokol + [DOGRULA]"
```

---

## Task 3: dilekce_gorevi — 3-adım yazım protokolü

**Files:**
- Modify: `crews/dilekce.py:320-365`

- [ ] **Adım 1: dilekce_gorevi description'ı bul**

```bash
grep -n "BÖLÜM 2\|DİLEKÇE TASLAĞI\|Analiz raporunu" /Users/asliozdemir/ai-avukat-asistani/crews/dilekce.py
```

- [ ] **Adım 2: dilekce_gorevi description'ı güncelle**

`dilekce_gorevi = Task(description=dedent(f"""...""")` bloğundaki `description` alanını şu hale getir:

```python
        description=dedent(f"""\
            Analiz raporunu ve orijinal dava metnini kullanarak
            mahkemeye sunulmaya hazır resmi dilekçe taslağı yaz.

            DAVA METNİNDEKİ BİLGİLER:
            {dava_metni}

            Tam olarak şu başlıkla başla:
            ## BÖLÜM 2 — DİLEKÇE TASLAĞI

            ### Yazım Protokolü (sırayı atlama)

            **Adım 1 — Analiz Raporunu Oku**
            Bölüm 1'deki tespitleri oku. Aynı argümanları buraya kopyalama —
            dilekçe argümanları hukuki dil ve resmi format içinde yeniden çerçeveler.

            **Adım 2 — Dava Metninden Gerçek Bilgileri Çek**
            Davacı adı, davalı adı, tarihler, tutarlar → dava metninden al.
            Köşeli parantez [] bırakma. Bilgi yoksa "belirtilmemiş" yaz.

            **Adım 3 — Dilekçeyi Yaz**
            Resmi dilekçe formatını kullan:

            [İlgili mahkeme adı] MAHKEMESİ SAYIN BAŞKANLIĞINA

            DAVACI      : [dava metninden gerçek ad ve adres]
            VEKİLİ      : (varsa)
            DAVALI      : [dava metninden gerçek ad ve adres]
            KONU        : [tek cümle — somut talep]
            AÇIKLAMALAR : (aşağıda)

            OLGULAR:
            1. [tarihe göre sıralı olay özeti — dava metnindeki bilgileri kullan]
            2. ...
            3. ...

            HUKUKİ DAYANAK:
            - [Kanun adı] [madde no]: [bu maddenin davaya nasıl uygulandığı — 1 cümle]
            - ...

            SONUÇ VE İSTEM:
            [Somut talep — iade mi, tazminat mı, ceza mı? Miktarı varsa yaz.]

            Saygılarımla,
            [Tarih]
            [Davacı adı / Avukat adı]

            Kanun maddesini kopyalama; madde numarasını ver, davaya nasıl
            uygulandığını 1 cümleyle açıkla.
            Emin olmadığın madde numarası için [DOGRULA] ekle.
        """),
```

- [ ] **Adım 3: Testleri çalıştır**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -15
```
Beklenen: PASS.

- [ ] **Adım 4: Commit**

```bash
git add crews/dilekce.py
git commit -m "feat(dilekce): dilekce_gorevi — 3-adım yazım protokolü + [DOGRULA]"
```

---

## Task 4: strateji_gorevi — 4-adım strateji protokolü

**Files:**
- Modify: `crews/dilekce.py:367-401`

- [ ] **Adım 1: strateji_gorevi description'ı bul**

```bash
grep -n "BÖLÜM 3\|DAVA STRATEJİSİ\|Ana Argüman" /Users/asliozdemir/ai-avukat-asistani/crews/dilekce.py
```

- [ ] **Adım 2: strateji_gorevi description'ı güncelle**

`strateji_gorevi = Task(description=dedent("""...""")` bloğundaki `description` alanını şu hale getir. Dikkat: bu task f-string **değil** (dava_metni veya nihai_karar içermiyor):

```python
        description=dedent("""\
            Analiz raporundaki tespitleri kullanarak avukat için
            somut bir dava stratejisi yaz.

            Tam olarak şu başlıkla başla:
            ## BÖLÜM 3 — DAVA STRATEJİSİ

            ### Strateji Protokolü (sırayı atlama)

            **Adım 1 — Bölüm 1 ve 2'yi Oku**
            Analiz ve dilekçe bölümlerini oku. Bu bölümlerdeki hiçbir cümleyi
            buraya kopyalama — strateji bunların üzerine inşa eder, tekrar etmez.

            **Adım 2 — Üç Ana Argüman (A)**
            Her argüman için şu formatı kullan:
            → Argüman: [tek cümle — ne iddia ediyoruz]
               Dayanak: [Kanun no + madde no]
               Neden güçlü: [1-2 cümle — bu argüman neden kazandırır]
            Her argüman Bölüm 1'de geçmemiş yeni bir çerçevede sunulmalı.
            Emin olmadığın kanun maddesi için [DOGRULA] ekle.

            **Adım 3 — Karşı Tarafın Savunması ve Yanıtlar (B)**
            Karşı tarafın öne süreceği 2-3 itiraza karşı somut yanıt ver.
            Her itiraz için:
            → İtiraz: [karşı tarafın argümanı]
               Yanıt: [hukuki çürütme — madde no veya delil ile]

            **Adım 4 — Delil Öncelikleri (C)**
            En kritik 3 delilin adını yaz ve her birinin hangi
            argümanı desteklediğini tek cümleyle açıkla.

            **Anti-Tekrar Kuralı**
            Bölüm 1 ve 2'de yazdıklarını buraya kopyalama.
            Her fikir bu bölümde yalnızca bir kez geçmeli.
        """),
```

- [ ] **Adım 3: Tüm testleri çalıştır**

```bash
python3 -m pytest tests/test_dilekce.py -v 2>&1 | tail -15
```
Beklenen: PASS.

- [ ] **Adım 4: Syntax doğrula**

```bash
python3 -c "import ast; ast.parse(open('crews/dilekce.py').read()); print('syntax OK')"
```
Beklenen: `syntax OK`

- [ ] **Adım 5: Commit**

```bash
git add crews/dilekce.py
git commit -m "feat(dilekce): strateji_gorevi — 4-adım strateji protokolü + Anti-Tekrar Kuralı"
```

---

## Self-Review Notu

- Task 3'teki `strateji_gorevi` description'da `dedent("""...""")` — f-string **değil**, `{dava_metni}` veya `{nihai_karar}` içermiyor. Task 2'deki `analiz_gorevi` ve Task 3'teki `dilekce_gorevi` ise `dedent(f"""...""")` — f-string. Karıştırma.
- `[İlgili mahkeme adı]`, `[dava metninden gerçek ad ve adres]` gibi köşeli parantezler dilekçe **şablonu** içinde bilerek bırakılmış yönergelerdir — LLM bunları dava metninden dolduracak. Boş bırakılmış placeholder değil.
- Tüm yeni parametreler yok — `calistir()` imzası, `dossier_to_docx()` ve `_emsal_bolumu_olustur()` değişmez.
