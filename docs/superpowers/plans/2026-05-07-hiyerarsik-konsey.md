# Jus Digitalis — Hiyerarşik Konsey Mimarisi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `council.py`'deki tek-dosya yapısını; config-driven hiyerarşik yönlendirme, temyiz döngüsü ve devil's advocate nihai denetim içeren çok-katmanlı bir mimariye dönüştürmek.

**Architecture:** `router.py` bir Python orkestratörü olarak dört ayrı CrewAI crew'unu sırasıyla çağırır: sınıflandırma → yargılama → inceleme (onayla/boz döngüsü) → nihai. Tüm hukuk dalı ve ajan tanımları `config/hierarchy.yaml`'dan okunur; yeni dal eklemek için Python koduna dokunulmaz.

**Tech Stack:** Python 3.12, crewai 1.14.4, pydantic 2, pyyaml, python-dotenv, groq/llama-3.3-70b-versatile (hakimler), groq/llama-3.1-8b-instant (avukatlar), pytest 9

---

## Dosya Haritası

| Dosya | Durum | Sorumluluk |
|---|---|---|
| `config/hierarchy.yaml` | Yeni | Tüm dal/alt-dal/hakim/kanun tanımları |
| `crews/__init__.py` | Yeni | Boş paket işaretleyici |
| `crews/llms.py` | Yeni | Paylaşılan LLM örnekleri (70B + 8B) |
| `crews/siniflandirma.py` | Yeni | Baş Hakim sınıflandırma crew'u |
| `crews/yargilama.py` | Yeni | İlk Derece Hakim + 2 avukat crew'u |
| `crews/inceleme.py` | Yeni | Alt Hakim onayla/boz crew'u |
| `crews/nihai.py` | Yeni | Baş Hakim + Baş Anti-Hakim crew'u |
| `router.py` | Yeni | Orkestratör; boz döngüsü, kullanıcı onayı |
| `council.py` | Güncelle | `router.py`'yi çağıran ince entry point |
| `tests/test_hierarchy.py` | Yeni | YAML yükleme ve doğrulama testleri |
| `tests/test_router.py` | Yeni | Boz döngüsü ve routing logic testleri |

---

## Task 1: Proje Yapısı ve `config/hierarchy.yaml`

**Files:**
- Create: `config/hierarchy.yaml`
- Create: `crews/__init__.py`
- Create: `tests/__init__.py`

- [ ] **Adım 1: Dizinleri oluştur**

```bash
mkdir -p config crews tests
```

- [ ] **Adım 2: `crews/__init__.py` ve `tests/__init__.py` oluştur**

`crews/__init__.py` — boş dosya.

`tests/__init__.py` — boş dosya.

- [ ] **Adım 3: `config/hierarchy.yaml` yaz**

```yaml
# config/hierarchy.yaml
# Yeni dal eklemek için bu dosyaya yeni bir blok ekle — Python koduna dokunma.

dallar:
  tuketici:
    isim: "Tüketici Hukuku"
    alt_hakim: "Kıdemli Tüketici Hukuku Hakimi"
    alt_dallar:
      eticaret:
        isim: "E-Ticaret Uyuşmazlıkları"
        ilk_derece_hakim: "E-Ticaret İlk Derece Hakimi"
        ilgili_kanunlar:
          - "6502 sayılı Tüketicinin Korunması Hakkında Kanun"
          - "TBK md. 207-231"
      ayipli_urun:
        isim: "Ayıplı Ürün / Hizmet"
        ilk_derece_hakim: "Ayıplı Ürün İlk Derece Hakimi"
        ilgili_kanunlar:
          - "6502 sayılı Kanun md. 56-63"
          - "TBK md. 219"

  ticaret:
    isim: "Ticaret Hukuku"
    alt_hakim: "Kıdemli Ticaret Hakimi"
    alt_dallar:
      sirketler:
        isim: "Şirketler Hukuku"
        ilk_derece_hakim: "Şirketler İlk Derece Hakimi"
        ilgili_kanunlar:
          - "TTK md. 124-644"
      sozlesme:
        isim: "Ticari Sözleşme Uyuşmazlıkları"
        ilk_derece_hakim: "Ticari Sözleşme Hakimi"
        ilgili_kanunlar:
          - "TBK md. 1-82"
          - "TTK md. 19-20"
```

- [ ] **Adım 4: YAML yükleme testini yaz (`tests/test_hierarchy.py`)**

```python
# tests/test_hierarchy.py
import yaml
import pytest
from pathlib import Path

YAML_PATH = Path(__file__).parent.parent / "config" / "hierarchy.yaml"


def load():
    with open(YAML_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_yaml_yuklenir():
    data = load()
    assert "dallar" in data


def test_en_az_iki_dal_var():
    data = load()
    assert len(data["dallar"]) >= 2


def test_her_dalin_alt_hakim_ve_alt_dallari_var():
    data = load()
    for dal_key, dal in data["dallar"].items():
        assert "alt_hakim" in dal, f"{dal_key}: alt_hakim eksik"
        assert "alt_dallar" in dal, f"{dal_key}: alt_dallar eksik"
        assert len(dal["alt_dallar"]) >= 1


def test_her_alt_dalin_zorunlu_alanlari_var():
    data = load()
    for dal_key, dal in data["dallar"].items():
        for alt_key, alt in dal["alt_dallar"].items():
            assert "ilk_derece_hakim" in alt, f"{dal_key}.{alt_key}: ilk_derece_hakim eksik"
            assert "ilgili_kanunlar" in alt, f"{dal_key}.{alt_key}: ilgili_kanunlar eksik"
            assert isinstance(alt["ilgili_kanunlar"], list)
```

- [ ] **Adım 5: Testi çalıştır — geçmeli**

```bash
pytest tests/test_hierarchy.py -v
```

Beklenen: 4 test PASS

- [ ] **Adım 6: Commit**

```bash
git add config/hierarchy.yaml crews/__init__.py tests/__init__.py tests/test_hierarchy.py
git commit -m "feat: proje yapisi ve hierarchy.yaml"
```

---

## Task 2: Paylaşılan LLM Tanımları (`crews/llms.py`)

**Files:**
- Create: `crews/llms.py`

- [ ] **Adım 1: `crews/llms.py` yaz**

```python
# crews/llms.py
"""
Paylaşılan LLM örnekleri.
Tüm crew dosyaları buradan import eder — model adı tek yerde değişir.
"""
from crewai import LLM

# Hakimler için: güçlü, akıllı
llm_hakim = LLM(
    model="groq/llama-3.3-70b-versatile",
    temperature=0.2,
)

# Avukatlar için: hızlı, ekonomik
llm_avukat = LLM(
    model="groq/llama-3.1-8b-instant",
    temperature=0.4,
)
```

- [ ] **Adım 2: Import testi**

```bash
python -c "from crews.llms import llm_hakim, llm_avukat; print('LLM import OK')"
```

Beklenen: `LLM import OK`

- [ ] **Adım 3: Commit**

```bash
git add crews/llms.py
git commit -m "feat: paylasilan LLM tanimlari"
```

---

## Task 3: Sınıflandırma Crew (`crews/siniflandirma.py`)

**Files:**
- Create: `crews/siniflandirma.py`

- [ ] **Adım 1: `crews/siniflandirma.py` yaz**

```python
# crews/siniflandirma.py
"""
Baş Hakim dava metnini okur, hukuk dalı ve alt dalı tespit eder.
Çıkış: SiniflandirmaOutput (pydantic model)
"""
import yaml
from pathlib import Path
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_hakim


class SiniflandirmaOutput(BaseModel):
    dal: str       # hierarchy.yaml'daki dal anahtarı (örn: "tuketici")
    alt_dal: str   # hierarchy.yaml'daki alt_dal anahtarı (örn: "eticaret")
    gerekce: str   # Neden bu kategoriye atandığının kısa gerekçesi


def _dal_listesi() -> str:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    satirlar = []
    for dal_key, dal in data["dallar"].items():
        for alt_key, alt in dal["alt_dallar"].items():
            satirlar.append(f"  - dal: {dal_key}, alt_dal: {alt_key} → {alt['isim']}")
    return "\n".join(satirlar)


bas_hakim = Agent(
    role="Hukuk Sınıflandırma Uzmanı",
    goal="Dava metnini okuyarak doğru hukuk dalı ve alt dalını tespit etmek.",
    backstory=dedent("""\
        Türk hukuk sisteminin tüm dallarına hâkim, 25 yıllık deneyimli
        bir baş hakimsin. Bir dava metnini okuyunca hangi mahkemenin
        yetkili olduğunu anında belirlersin.
    """),
    verbose=True,
    allow_delegation=False,
    llm=llm_hakim,
)


def calistir(dava_metni: str) -> SiniflandirmaOutput:
    """Dava metnini sınıflandırır. SiniflandirmaOutput döner."""
    siniflandirma_gorevi = Task(
        description=dedent(f"""\
            Aşağıdaki dava metnini incele ve hangi hukuk dalı ile alt dalına
            girdiğini belirle.

            Dava Metni:
            {dava_metni}

            Kullanılabilir kategoriler:
            {_dal_listesi()}

            Yalnızca listede yer alan dal ve alt_dal anahtarlarını kullan.
            Gerekçeni kısaca açıkla.
        """),
        expected_output=dedent("""\
            JSON formatında:
            {
              "dal": "<dal_anahtari>",
              "alt_dal": "<alt_dal_anahtari>",
              "gerekce": "<kisa_gerekce>"
            }
        """),
        agent=bas_hakim,
        output_json=SiniflandirmaOutput,
    )

    crew = Crew(
        agents=[bas_hakim],
        tasks=[siniflandirma_gorevi],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    return sonuc.pydantic
```

- [ ] **Adım 2: Import testi**

```bash
python -c "from crews.siniflandirma import calistir, SiniflandirmaOutput; print('siniflandirma import OK')"
```

Beklenen: `siniflandirma import OK`

- [ ] **Adım 3: Commit**

```bash
git add crews/siniflandirma.py
git commit -m "feat: siniflandirma crew"
```

---

## Task 4: Yargılama Crew (`crews/yargilama.py`)

**Files:**
- Create: `crews/yargilama.py`

- [ ] **Adım 1: `crews/yargilama.py` yaz**

```python
# crews/yargilama.py
"""
İlk Derece Hakim + Tüketici Avukatı + Karşı Avukat.
Akış: Hakim ön değerlendirme → iki avukat argüman → Hakim ilk karar.
Çıkış: İlk derece karar metni (str)
"""
import time
from textwrap import dedent
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_hakim, llm_avukat


def _bekle(_):
    time.sleep(5)


def calistir(dava_metni: str, ilk_derece_hakim_isim: str, kanunlar: list) -> str:
    """
    İlk derece yargılama oturumunu çalıştırır.
    Döndürülen değer: ilk derece karar belgesi (string).
    """
    kanun_listesi = "\n".join(f"  - {k}" for k in kanunlar)

    ilk_derece_hakim = Agent(
        role=ilk_derece_hakim_isim,
        goal=dedent("""\
            Davayı tarafsız biçimde değerlendirip her iki avukatı dinleyerek
            gerekçeli bir ilk derece kararı vermek.
        """),
        backstory=dedent(f"""\
            {ilk_derece_hakim_isim} olarak görev yapan, ilgili hukuk alanında
            15 yıllık deneyime sahip uzman bir hâkimsin.
            Kararlarında delil üstünlüğü ilkesini ve hakkaniyet dengesini gözetirsin.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_hakim,
    )

    tuketici_avukati = Agent(
        role="Tüketici / Davacı Hakları Avukatı",
        goal="Davacı lehine en güçlü hukuki argümanı oluşturmak.",
        backstory=dedent("""\
            Tüketici ve davacı hakları alanında uzmanlaşmış, 12 yıllık
            deneyimli bir avukatsın. Delilleri sistematik sunar,
            kanun maddelerini davacı lehine yorumlarsın.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_avukat,
    )

    karsi_avukat = Agent(
        role="Davalı / Satıcı Avukatı",
        goal="Davalı lehine tüm itirazları ortaya koyup davayı düşürmek.",
        backstory=dedent("""\
            Kurumsal ve ticari hukukta uzmanlaşmış, agresif bir savunma
            avukatısın. İspat yükü eksikliklerini bulur, alternatif
            hukuki yorumlar üretirsin.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_avukat,
    )

    on_degerlendirme = Task(
        description=dedent(f"""\
            ## Ön Değerlendirme

            Aşağıdaki davayı incele:
            {dava_metni}

            Uygulanacak mevzuat:
            {kanun_listesi}

            Tarafsız bir ön değerlendirme yap:
            1. Uyuşmazlığın özeti
            2. Uygulanacak hukuki normlar (madde numarasıyla)
            3. Açık kalan sorular
        """),
        expected_output="Yapılandırılmış Türkçe ön değerlendirme raporu.",
        agent=ilk_derece_hakim,
        callback=_bekle,
    )

    davaci_arguman = Task(
        description=dedent("""\
            ## Davacı Avukatı — Açılış Beyanı

            Ön değerlendirmeyi ve dava metnini dikkate alarak
            davacı lehine güçlü bir hukuki argüman yaz:
            1. Hukuki dayanak (madde numarasıyla)
            2. Delil analizi (davacı lehine yorum)
            3. Talep (somut ve açık)
        """),
        expected_output="Türkçe, numaralı maddeler hâlinde davacı beyanı.",
        agent=tuketici_avukati,
        context=[on_degerlendirme],
        callback=_bekle,
    )

    davali_arguman = Task(
        description=dedent("""\
            ## Davalı Avukatı — Savunma Beyanı

            Davacı avukatının beyanını ve ön değerlendirmeyi dikkate alarak
            davalı lehine kapsamlı savunma yaz:
            1. İspat yükü itirazları
            2. Alternatif hukuki yorum
            3. Prosedürel itirazlar (varsa)
            4. Sonuç talebi (reddet / düşür)
        """),
        expected_output="Türkçe, agresif ve numaralı savunma beyanı.",
        agent=karsi_avukat,
        context=[on_degerlendirme, davaci_arguman],
        callback=_bekle,
    )

    ilk_karar = Task(
        description=dedent("""\
            ## İlk Derece Karar

            Her iki tarafın beyanlarını değerlendirerek ilk derece kararını ver:
            1. Uyuşmazlık tespiti
            2. Davacı argümanlarının değerlendirmesi (kabul/ret + gerekçe)
            3. Davalı argümanlarının değerlendirmesi (kabul/ret + gerekçe)
            4. Hukuki gerekçe (hangi madde ve ilkeye dayandığı)
            5. HÜKÜM: Tek cümlelik net karar
            6. Uygulama talimatları
        """),
        expected_output=dedent("""\
            Türkçe, mahkeme kararı formatında ilk derece karar belgesi.
            5. maddede tek cümlelik hüküm açıkça yer almalı.
        """),
        agent=ilk_derece_hakim,
        context=[on_degerlendirme, davaci_arguman, davali_arguman],
    )

    crew = Crew(
        agents=[ilk_derece_hakim, tuketici_avukati, karsi_avukat],
        tasks=[on_degerlendirme, davaci_arguman, davali_arguman, ilk_karar],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    return str(sonuc)
```

- [ ] **Adım 2: Import testi**

```bash
python -c "from crews.yargilama import calistir; print('yargilama import OK')"
```

Beklenen: `yargilama import OK`

- [ ] **Adım 3: Commit**

```bash
git add crews/yargilama.py
git commit -m "feat: yargilama crew (hakim + 2 avukat)"
```

---

## Task 5: İnceleme Crew (`crews/inceleme.py`)

**Files:**
- Create: `crews/inceleme.py`

- [ ] **Adım 1: `crews/inceleme.py` yaz**

```python
# crews/inceleme.py
"""
Alt Hakim ilk derece kararını inceler: ONAYLA veya BOZ.
Çıkış: IncelemeOutput (pydantic model)
"""
import time
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_hakim


class IncelemeOutput(BaseModel):
    karar: str    # "ONAYLA" veya "BOZ"
    gerekce: str  # Onay/boz gerekçesi


def calistir(ilk_karar: str, kanunlar: list, alt_hakim_isim: str) -> IncelemeOutput:
    """
    Alt hakim incelemesi. IncelemeOutput döner.
    karar == "ONAYLA" → router nihai aşamaya geçer.
    karar == "BOZ"    → router yargılamayı tekrar çalıştırır.
    """
    kanun_listesi = "\n".join(f"  - {k}" for k in kanunlar)

    alt_hakim = Agent(
        role=alt_hakim_isim,
        goal=dedent("""\
            İlk derece kararını madde madde inceleyip hataları tespit etmek;
            hukuka uygunsa onaylamak, hata varsa bozmak.
        """),
        backstory=dedent(f"""\
            {alt_hakim_isim} olarak görev yapan, temyiz incelemesinde
            uzmanlaşmış kıdemli bir hâkimsin. Hukuki hataları, delil
            değerlendirme eksikliklerini ve usul ihlallerini tespit edersin.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_hakim,
    )

    inceleme_gorevi = Task(
        description=dedent(f"""\
            ## İnceleme Görevi

            Aşağıdaki ilk derece kararını incele:

            {ilk_karar}

            Uygulanması gereken mevzuat:
            {kanun_listesi}

            Şunları kontrol et:
            1. Uygulanan kanun maddeleri doğru mu?
            2. Delil değerlendirmesi yeterli ve mantıklı mı?
            3. Hüküm açık ve uygulanabilir mi?
            4. Usul kurallarına uyulmuş mu?

            Karar: yalnızca "ONAYLA" veya "BOZ" yaz.
            Gerekçeni kısaca açıkla.
        """),
        expected_output=dedent("""\
            JSON formatında:
            {
              "karar": "ONAYLA" veya "BOZ",
              "gerekce": "<kisa_gerekce>"
            }
        """),
        agent=alt_hakim,
        output_json=IncelemeOutput,
    )

    crew = Crew(
        agents=[alt_hakim],
        tasks=[inceleme_gorevi],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    return sonuc.pydantic
```

- [ ] **Adım 2: Import testi**

```bash
python -c "from crews.inceleme import calistir, IncelemeOutput; print('inceleme import OK')"
```

Beklenen: `inceleme import OK`

- [ ] **Adım 3: Commit**

```bash
git add crews/inceleme.py
git commit -m "feat: inceleme crew (onayla/boz)"
```

---

## Task 6: Nihai Crew (`crews/nihai.py`)

**Files:**
- Create: `crews/nihai.py`

- [ ] **Adım 1: `crews/nihai.py` yaz**

```python
# crews/nihai.py
"""
Baş Hakim taslak nihai hüküm yazar.
Baş Anti-Hakim devil's advocate itirazı yapar.
Baş Hakim itirazı yanıtlar ve hükmü kilitler.
Çıkış: Nihai karar belgesi (str)
"""
import time
from textwrap import dedent
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_hakim


def _bekle(_):
    time.sleep(5)


bas_hakim = Agent(
    role="Baş Hakim",
    goal=dedent("""\
        İncelemeden geçmiş ilk derece kararını esas alarak bağlayıcı,
        tartışmaya kapalı nihai hükmü kurmak.
    """),
    backstory=dedent("""\
        Türk yargısının en üst kademesinde 25 yıl görev yapmış,
        emsal oluşturan kararlarıyla tanınan bir baş hâkimsin.
        Kararların hem hukuka hem hakkaniyete uygun olmasını sağlarsın.
    """),
    verbose=True,
    allow_delegation=False,
    llm=llm_hakim,
)

bas_anti_hakim = Agent(
    role="Baş Denetim Hâkimi (Devil's Advocate)",
    goal=dedent("""\
        Nihai hükmün en zayıf hukuki noktasını bulmak ve güçlü bir
        itiraz geliştirmek — kararın sağlamlığını test etmek.
    """),
    backstory=dedent("""\
        Hukuki hataların önüne geçmek için görevlendirilmiş bağımsız
        bir denetim hâkimisin. Kararı savunmak değil, zayıf yönlerini
        ortaya çıkarmak senin görevin. İtirazın güçlüyse karar revize edilir.
    """),
    verbose=True,
    allow_delegation=False,
    llm=llm_hakim,
)


def calistir(ilk_karar: str) -> str:
    """
    Nihai oturumu çalıştırır. Nihai karar belgesini string olarak döner.
    """
    taslak_gorev = Task(
        description=dedent(f"""\
            ## Nihai Hüküm Taslağı

            Aşağıdaki onaylanmış ilk derece kararını esas al:

            {ilk_karar}

            Bağlayıcı nihai hükmü yaz:
            1. Nihai uyuşmazlık tespiti
            2. Hukuki gerekçe (kanun maddesi + içtihat)
            3. HÜKÜM: Tek cümlelik, kesin karar
            4. Uygulama talimatları (süreler dahil)
        """),
        expected_output="Türkçe, mahkeme kararı formatında nihai hüküm taslağı.",
        agent=bas_hakim,
        callback=_bekle,
    )

    itiraz_gorev = Task(
        description=dedent("""\
            ## Devil's Advocate İtirazı

            Baş Hâkim'in nihai hüküm taslağını oku.
            Kararın EN ZAYIF tek hukuki noktasını belirle ve
            güçlü bir itiraz geliştir:
            - Hangi madde yanlış uygulanmış?
            - Hangi delil göz ardı edilmiş?
            - Alternatif yorumla sonuç nasıl değişirdi?

            Amacın kararı bozmak değil, sağlamlığını test etmek.
        """),
        expected_output="Türkçe, odaklı ve gerekçeli tek-nokta itiraz belgesi.",
        agent=bas_anti_hakim,
        context=[taslak_gorev],
        callback=_bekle,
    )

    yanit_gorev = Task(
        description=dedent("""\
            ## Nihai Hükmün Kilitlenmesi

            Denetim Hâkimi'nin itirazını oku ve yanıtla:
            1. İtirazın kabul edilen yönleri (varsa) ve revizyon
            2. İtirazın reddedilen yönleri ve gerekçesi
            3. KİLİTLENMİŞ NİHAİ HÜKÜM: Tek cümlelik kesin karar

            Bu karar tartışmaya kapalıdır.
        """),
        expected_output=dedent("""\
            Türkçe nihai karar belgesi. İtiraz yanıtı ve
            "KİLİTLENMİŞ NİHAİ HÜKÜM" başlığı altında tek cümlelik hüküm içermeli.
        """),
        agent=bas_hakim,
        context=[taslak_gorev, itiraz_gorev],
    )

    crew = Crew(
        agents=[bas_hakim, bas_anti_hakim],
        tasks=[taslak_gorev, itiraz_gorev, yanit_gorev],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    return str(sonuc)
```

- [ ] **Adım 2: Import testi**

```bash
python -c "from crews.nihai import calistir; print('nihai import OK')"
```

Beklenen: `nihai import OK`

- [ ] **Adım 3: Commit**

```bash
git add crews/nihai.py
git commit -m "feat: nihai crew (bas hakim + bas anti-hakim)"
```

---

## Task 7: Router (`router.py`)

**Files:**
- Create: `router.py`
- Create: `tests/test_router.py`

- [ ] **Adım 1: Router testini yaz (`tests/test_router.py`)**

```python
# tests/test_router.py
from unittest.mock import MagicMock, patch
from crews.siniflandirma import SiniflandirmaOutput
from crews.inceleme import IncelemeOutput


def _mock_sinif(dal="tuketici", alt_dal="eticaret"):
    s = MagicMock(spec=SiniflandirmaOutput)
    s.dal = dal
    s.alt_dal = alt_dal
    s.gerekce = "test gerekçe"
    return s


def _mock_inceleme(karar="ONAYLA"):
    i = MagicMock(spec=IncelemeOutput)
    i.karar = karar
    i.gerekce = "test"
    return i


@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir", return_value=_mock_inceleme("ONAYLA"))
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.siniflandirma_calistir", return_value=_mock_sinif())
def test_onayla_durumunda_yargilama_bir_kez_calisir(
    mock_sinif, mock_yarg, mock_inc, mock_nihai
):
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_yarg.call_count == 1
    assert mock_nihai.call_count == 1


@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir")
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.siniflandirma_calistir", return_value=_mock_sinif())
def test_boz_durumunda_yargilama_iki_kez_calisir(
    mock_sinif, mock_yarg, mock_inc, mock_nihai
):
    mock_inc.side_effect = [
        _mock_inceleme("BOZ"),
        _mock_inceleme("ONAYLA"),
    ]
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_yarg.call_count == 2


@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir", return_value=_mock_inceleme("BOZ"))
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.siniflandirma_calistir", return_value=_mock_sinif())
def test_max_retry_asilirsa_nihai_yine_calisir(
    mock_sinif, mock_yarg, mock_inc, mock_nihai
):
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_yarg.call_count == 2   # MAX_RETRY = 2
    assert mock_nihai.call_count == 1  # yine de nihai çalışır
```

- [ ] **Adım 2: Testi çalıştır — FAIL etmeli (router.py yok)**

```bash
pytest tests/test_router.py -v 2>&1 | head -20
```

Beklenen: `ModuleNotFoundError: No module named 'router'`

- [ ] **Adım 3: `router.py` yaz**

```python
# router.py
"""
Jus Digitalis orkestratörü.
Dört crew'u sırasıyla çağırır; boz döngüsünü yönetir.
"""
import os
import sys
import yaml
from pathlib import Path

# --- Module-level fonksiyon referansları (mock için patch noktaları) ---
from crews.siniflandirma import calistir as siniflandirma_calistir
from crews.yargilama import calistir as yargilama_calistir
from crews.inceleme import calistir as inceleme_calistir
from crews.nihai import calistir as nihai_calistir

MAX_RETRY = 2
YAML_PATH = Path(__file__).parent / "config" / "hierarchy.yaml"


def _hiyerarsi_yukle() -> dict:
    with open(YAML_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Router:
    def __init__(self):
        self.hiyerarsi = _hiyerarsi_yukle()

    def _sinif_bilgisi(self, dal: str, alt_dal: str) -> dict:
        """YAML'dan dal/alt_dal için config sözlüğü döner."""
        return self.hiyerarsi["dallar"][dal]["alt_dallar"][alt_dal]

    def kickoff(self, dava_metni: str, kullanici_onayi: bool = False) -> str:
        """
        Tam yargılama akışını çalıştırır.
        kullanici_onayi=True  → sınıflandırma onayı interaktif sorulmaz (test modu).
        kullanici_onayi=False → kullanıcıdan terminal onayı alır.
        Döndürülen değer: nihai karar belgesi (string).
        """
        # 1. Sınıflandırma
        sinif = siniflandirma_calistir(dava_metni)

        # 2. Kullanıcı onayı
        if not kullanici_onayi:
            print(f"\n[Sınıflandırma Önerisi]")
            print(f"  Dal     : {sinif.dal}")
            print(f"  Alt Dal : {sinif.alt_dal}")
            print(f"  Gerekçe : {sinif.gerekce}")
            cevap = input("\nOnaylıyor musunuz? (e/h): ").strip().lower()
            if cevap != "e":
                sinif.dal = input("Dal girin: ").strip()
                sinif.alt_dal = input("Alt Dal girin: ").strip()

        # 3. Config yükle
        try:
            alt_dal_config = self._sinif_bilgisi(sinif.dal, sinif.alt_dal)
        except KeyError:
            raise ValueError(
                f"'{sinif.dal}.{sinif.alt_dal}' hierarchy.yaml'da bulunamadı."
            )

        ilk_derece_hakim_isim = alt_dal_config["ilk_derece_hakim"]
        alt_hakim_isim = self.hiyerarsi["dallar"][sinif.dal]["alt_hakim"]
        kanunlar = alt_dal_config["ilgili_kanunlar"]

        # 4. Yargılama + inceleme döngüsü (max MAX_RETRY kez)
        ilk_karar = None
        for deneme in range(MAX_RETRY):
            ilk_karar = yargilama_calistir(dava_metni, ilk_derece_hakim_isim, kanunlar)
            inceleme = inceleme_calistir(ilk_karar, kanunlar, alt_hakim_isim)
            if inceleme.karar == "ONAYLA":
                break

        # 5. Nihai karar
        nihai = nihai_calistir(ilk_karar)
        return nihai
```

- [ ] **Adım 4: Testleri çalıştır — geçmeli**

```bash
pytest tests/test_router.py -v
```

Beklenen: 3 test PASS

- [ ] **Adım 5: Commit**

```bash
git add router.py tests/test_router.py
git commit -m "feat: router (orkestrator + boz dongusu) ve router testleri"
```

---

## Task 8: Entry Point Güncelleme (`council.py`)

**Files:**
- Modify: `council.py`

- [ ] **Adım 1: `council.py`'yi ince entry point'e dönüştür**

`council.py` dosyasının tüm içeriğini aşağıdakiyle değiştir:

```python
"""
Jus Digitalis — Entry Point
============================
Hiyerarşik konsey mimarisini başlatır.

Çalıştırmak için:
  python council.py

.env dosyasında GROQ_API_KEY tanımlı olmalı.
"""
import os
import sys
from dotenv import load_dotenv

# Windows terminali için UTF-8 çıktısını zorla
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()

if not os.environ.get("GROQ_API_KEY"):
    raise EnvironmentError(
        "GROQ_API_KEY bulunamadı.\n"
        "Proje klasöründeki .env dosyasına şu satırı ekleyin:\n"
        "  GROQ_API_KEY=gsk_..."
    )

os.environ.setdefault("OPENAI_API_KEY", "NA")

from router import Router

if __name__ == "__main__":
    dava_metni = (
        "30 Nisan 2026 tarihinde bir e-ticaret platformundan 4.500 TL'ye "
        "aldığım akıllı telefon 10 gün içinde ekranında çatlak oluştu. "
        "Satıcı, 'düşme sonucu hasar' olduğunu öne sürerek garanti kapsamı "
        "dışında tuttu ve ücretsiz onarım/iade talebimi reddetti. "
        "Telefonu düşürmediğimi kanıtlayan görüntü kaydım mevcut. "
        "Satıcı savunması: Kargo teslim fotoğrafları ürünün sağlam teslim "
        "edildiğini gösteriyor; ekran hasarı 6502 md. 56 uyarınca garanti dışı."
    )

    print("\n" + "=" * 70)
    print("  JUS DIGITALIS — HİYERARŞİK KONSEY OTURUMU BAŞLIYOR")
    print("=" * 70 + "\n")

    router = Router()
    nihai_karar = router.kickoff(dava_metni)

    print("\n" + "=" * 70)
    print("  KİLİTLENMİŞ NİHAİ KARAR")
    print("=" * 70)
    print(nihai_karar)
```

- [ ] **Adım 2: Tüm testleri çalıştır**

```bash
pytest tests/ -v
```

Beklenen: 7 test PASS (4 hierarchy + 3 router)

- [ ] **Adım 3: Import zincirini doğrula**

```bash
python -c "from router import Router; print('Tüm importlar OK')"
```

Beklenen: `Tüm importlar OK`

- [ ] **Adım 4: Commit**

```bash
git add council.py
git commit -m "feat: council.py ince entry point'e donusturuldu"
```

---

## Task 9: Uçtan Uca Smoke Test

**Files:** Değişiklik yok — sadece çalıştırma.

- [ ] **Adım 1: Tüm testleri son kez çalıştır**

```bash
pytest tests/ -v
```

Beklenen: 7 test PASS

- [ ] **Adım 2: Uygulamayı çalıştır**

```bash
python council.py
```

Terminal sınıflandırma önerisini gösterecek, `e` girerek onayla.
Beklenen akış: siniflandirma → yargilama → inceleme → nihai → "KİLİTLENMİŞ NİHAİ HÜKÜM"

- [ ] **Adım 3: CLAUDE.md güncelle**

`CLAUDE.md` dosyasında komutlar bölümünü güncelle:

```markdown
## Testleri Çalıştırma

```bash
pytest tests/ -v          # tüm testler
pytest tests/test_hierarchy.py -v   # sadece YAML testleri
pytest tests/test_router.py -v      # sadece router testleri
```
```

- [ ] **Adım 4: Final commit**

```bash
git add CLAUDE.md
git commit -m "chore: CLAUDE.md test komutlari guncellendi"
```
