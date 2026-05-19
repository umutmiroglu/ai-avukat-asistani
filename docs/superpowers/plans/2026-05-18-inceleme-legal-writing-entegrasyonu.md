# İnceleme — legal-writing Entegrasyonu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `crews/inceleme.py`'ye Anthropic legal-writing disiplinlerini entegre ederek BOZ döngüsünü yapılandırılmış geri bildirimle beslemek ve halüsinasyon riskini `[DOGRULA]` flagiyle azaltmak.

**Architecture:** `IncelemeOutput`'a 3 yeni alan eklenir (yapisal_sorunlar, analiz_eksiklikleri, usul_ihlalleri). Task description sıralı okuma protokolüne geçer. BOZ döngüsünde `router.py` bu alanları özet olarak `yargilama` ve `nihai` crew'larına iletir.

**Tech Stack:** Python 3.11, CrewAI, Pydantic v2, pytest

---

## Dosya Haritası

| Dosya | İşlem |
|-------|-------|
| `crews/inceleme.py` | Modify — model + agent + task desc |
| `crews/yargilama.py` | Modify — opsiyonel `inceleme_gerekce` param |
| `crews/nihai.py` | Modify — opsiyonel `inceleme_gerekce` param |
| `router.py` | Modify — BOZ özet + yargilama/nihai çağrısı |
| `tests/test_router.py` | Modify — mock güncelle + yeni test |

---

## Task 1: `IncelemeOutput` modeli genişlet + task description'ı yenile

**Files:**
- Modify: `crews/inceleme.py`

- [ ] **Adım 1: Mevcut testleri çalıştır, baseline al**

```bash
cd /Users/asliozdemir/ai-avukat-asistani
pytest tests/test_router.py -v 2>&1 | tail -20
```
Beklenen: tüm testler PASS (mevcut durumu doğrula).

- [ ] **Adım 2: `IncelemeOutput` modeline 3 yeni alan ekle**

`crews/inceleme.py` dosyasında `IncelemeOutput` sınıfını şu hale getir:

```python
class IncelemeOutput(BaseModel):
    karar: str                      # "ONAYLA" veya "BOZ"
    gerekce: str                    # Özet gerekçe
    yapisal_sorunlar: list[str] = []     # Hüküm yapısı sorunları
    analiz_eksiklikleri: list[str] = []  # Analiz eksiklikleri + [DOGRULA] flag
    usul_ihlalleri: list[str] = []       # Prosedür ihlalleri
```

- [ ] **Adım 3: Agent `goal` ve `backstory` güncelle**

`alt_hakim = Agent(...)` bloğunda `goal` ve `backstory` alanlarını şu hale getir:

```python
alt_hakim = Agent(
    role=alt_hakim_isim,
    goal=dedent("""\
        Ilk derece kararini once butunsel oku, karar turunu tespit et.
        Sonra sirayla: yapisal sorunlar → analiz eksiklikleri → usul ihlalleri.
        Hukuka uygunsa onayla, hata varsa bozmak icin 3 alanli yapili cikti uret.
    """),
    backstory=dedent(f"""\
        {alt_hakim_isim} olarak temyiz incelemesinde uzmanlasmis kidemli bir hakimsin.
        Once kararin butununü okur, acele etmezsin.
        Yapisal sorun varsa usul incelemesine gecmeden once onu cozersun.
        Hukuki cikarimlarin emin olmadiklarina [DOGRULA] etiketi koyarsun.
    """),
    verbose=True,
    allow_delegation=False,
    llm=llm_analiz,
)
```

- [ ] **Adım 4: Task `description` ve `expected_output` güncelle**

`inceleme_gorevi = Task(...)` bloğunu şu hale getir:

```python
inceleme_gorevi = Task(
    description=dedent(f"""\
        ## Inceleme Gorevi

        Asagidaki ilk derece kararini incele:

        {ilk_karar}

        Uygulanmasi gereken mevzuat:
        {kanun_listesi}

        ### Inceleme Protokolu (sirayi atla ma)

        **Adim 1 — Butunsel Okuma**
        Karari tepeden tirnaga oku. Ilk gordugune tepki verme.
        Karar turunu tespit et: tazminat / alacak / icra / ceza / idare / diger.

        **Adim 2 — Yapisal Sorunlar (once)**
        - Huküm bolumu var mi?
        - Talep ile sonuc ortusuyor mu?
        - Gerekce ile huküm tutarli mi?
        Sorun yoksa `yapisal_sorunlar` listesi bos kalir.

        **Adim 3 — Analiz Eksiklikleri**
        - Uygulanan kanun maddeleri dogru mu?
        - Madde - olgu baglantisi acikca kurulmus mu?
        - Karsi arguman ele alinmis mi?
        Emin olmadigin her hukuki cikarim icin cumlenin sonuna [DOGRULA] ekle.

        **Adim 4 — Usul Ihlalleri**
        - HMK / CMK proseduru uyuldu mu?
        - Tebligat, sure, yetki kurallari?
        Ihlal yoksa `usul_ihlalleri` listesi bos kalir.

        **Karar Kurali**
        Herhangi bir listede en az bir madde varsa karar "BOZ".
        Her liste bossa karar "ONAYLA".
    """),
    expected_output=dedent("""\
        JSON formatinda:
        {{
          "karar": "ONAYLA" veya "BOZ",
          "gerekce": "<tek cumlelik ozet>",
          "yapisal_sorunlar": ["<sorun 1>", ...],
          "analiz_eksiklikleri": ["<eksiklik 1 [DOGRULA]>", ...],
          "usul_ihlalleri": ["<ihlal 1>", ...]
        }}
        Liste bossa bos dizi [] kullan, null degil.
    """),
    agent=alt_hakim,
    output_json=IncelemeOutput,
)
```

- [ ] **Adım 5: Testleri çalıştır — hâlâ geçmeli**

```bash
pytest tests/test_router.py -v 2>&1 | tail -20
```
Beklenen: PASS (default `[]` sayesinde mevcut mock'lar bozulmaz).

- [ ] **Adım 6: Commit**

```bash
git add crews/inceleme.py
git commit -m "feat(inceleme): legal-writing protokolü — yapısal okuma + 3 alan IncelemeOutput"
```

---

## Task 2: `yargilama.py` — `inceleme_gerekce` opsiyonel param

**Files:**
- Modify: `crews/yargilama.py`

- [ ] **Adım 1: `calistir` imzasına param ekle**

`crews/yargilama.py`'deki `def calistir(...)` satırını bul (şu an: `dal: str = "tuketici"` ile bitiyor). `inceleme_gerekce` parametresini ekle:

```python
def calistir(
    dava_metni: str,
    ilk_derece_hakim_isim: str,
    kanunlar: list,
    dal: str = "tuketici",
    inceleme_gerekce: str = "",
) -> str:
```

- [ ] **Adım 2: `inceleme_gerekce` doluysa task description'a enjekte et**

`kanun_listesi = ...` satırından hemen sonra şu bloğu ekle:

```python
boz_notu = ""
if inceleme_gerekce:
    boz_notu = dedent(f"""\

        ## Onceki Karar Bozulma Gerekçesi
        {inceleme_gerekce}

        Bu sorunlari bu kez gider.
    """)
```

Yargilama task description'ında `{ilk_derece_hakim_isim}` ile başlayan bölümün sonuna `{boz_notu}` ekle. Yargilama task description'ının tam yapısını kontrol etmek için:

```bash
grep -n "description=dedent" /Users/asliozdemir/ai-avukat-asistani/crews/yargilama.py
```

Task description string'inin kapandığı yere `{boz_notu}` ekle — `\"""` kapanışından hemen önce.

- [ ] **Adım 3: Testleri çalıştır**

```bash
pytest tests/test_router.py -v 2>&1 | tail -20
```
Beklenen: PASS (opsiyonel param, mevcut çağrılar değişmez).

- [ ] **Adım 4: Commit**

```bash
git add crews/yargilama.py
git commit -m "feat(yargilama): BOZ gerekçesini retry'da task description'a enjekte et"
```

---

## Task 3: `nihai.py` — `inceleme_gerekce` opsiyonel param

**Files:**
- Modify: `crews/nihai.py`

- [ ] **Adım 1: `calistir` imzasına param ekle**

`crews/nihai.py:41`'deki `def calistir(ilk_karar: str) -> str:` satırını şu hale getir:

```python
def calistir(ilk_karar: str, inceleme_gerekce: str = "") -> str:
```

- [ ] **Adım 2: `inceleme_gerekce` doluysa task description'a enjekte et**

Nihai task description'ının bulunduğu yeri kontrol et:

```bash
grep -n "description=dedent" /Users/asliozdemir/ai-avukat-asistani/crews/nihai.py
```

Task description string'inde `{ilk_karar}` değişkeninin kullanıldığı bölümden sonra şu bloğu ekle:

```python
inceleme_notu = ""
if inceleme_gerekce:
    inceleme_notu = dedent(f"""\

        ## Alt Hakim Inceleme Bulgulari
        {inceleme_gerekce}

        Nihai kararda bu bulgulara yanit ver.
    """)
```

Ve task description string'inin kapandığı yere `{inceleme_notu}` ekle.

- [ ] **Adım 3: Testleri çalıştır**

```bash
pytest tests/test_router.py -v 2>&1 | tail -20
```
Beklenen: PASS.

- [ ] **Adım 4: Commit**

```bash
git add crews/nihai.py
git commit -m "feat(nihai): Alt Hakim bulgularını nihai task description'a enjekte et"
```

---

## Task 4: `router.py` — BOZ özet + güncellenmiş çağrılar

**Files:**
- Modify: `router.py`

- [ ] **Adım 1: BOZ özetini üret ve yargilama retry'ına ilet**

`router.py`'deki `for deneme in range(MAX_RETRY):` döngüsünü bul (satır 84–92). Döngüyü şu hale getir:

```python
ilk_karar = None
inceleme_ozeti = ""
for deneme in range(MAX_RETRY):
    _adim(f"Yargılama başladı (deneme {deneme + 1}/{MAX_RETRY})...")
    ilk_karar = yargilama_calistir(
        dava_metni, ilk_derece_hakim_isim, kanunlar,
        dal=secilen_dal,
        inceleme_gerekce=inceleme_ozeti,
    )
    _adim("İnceleme hakimi kararı inceliyor...")
    inceleme = inceleme_calistir(ilk_karar, kanunlar, alt_hakim_isim)
    if inceleme.karar == "ONAYLA":
        inceleme_ozeti = ""
        break
    inceleme_ozeti = "; ".join([
        *inceleme.yapisal_sorunlar,
        *inceleme.analiz_eksiklikleri,
        *inceleme.usul_ihlalleri,
    ])
    if deneme < MAX_RETRY - 1:
        _adim("Karar bozuldu, yargılama yenileniyor...")
```

- [ ] **Adım 2: `nihai_calistir` çağrısını güncelle**

`router.py:96`'daki satırı bul:

```python
nihai = nihai_calistir(ilk_karar)
```

Şu hale getir:

```python
nihai = nihai_calistir(ilk_karar, inceleme_gerekce=inceleme.gerekce)
```

- [ ] **Adım 3: Testleri çalıştır**

```bash
pytest tests/test_router.py -v 2>&1 | tail -20
```
Beklenen: PASS (`_mock_inceleme` MagicMock spec'i yeni field'ları otomatik kabul eder).

- [ ] **Adım 4: Commit**

```bash
git add router.py
git commit -m "feat(router): BOZ döngüsü yapısal feedback'i yargilama+nihai'ye iletir"
```

---

## Task 5: `test_router.py` — mock güncelle + yeni test

**Files:**
- Modify: `tests/test_router.py`

- [ ] **Adım 1: `_mock_inceleme` helper'ını 3 yeni field'la güncelle**

`tests/test_router.py:22`'deki `_mock_inceleme` fonksiyonunu şu hale getir:

```python
def _mock_inceleme(karar="ONAYLA"):
    i = MagicMock(spec=IncelemeOutput)
    i.karar = karar
    i.gerekce = "test"
    i.yapisal_sorunlar = []
    i.analiz_eksiklikleri = []
    i.usul_ihlalleri = []
    return i
```

- [ ] **Adım 2: BOZ döngüsünün gerekçeyi yargilama'ya ilettiğini doğrulayan test yaz**

`tests/test_router.py` dosyasının sonuna şu testi ekle:

```python
@patch("router.dilekce_calistir", return_value="dossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir")
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt())
@patch("router.rotalama_bas_calistir", return_value=_mock_bas())
def test_boz_sonrasi_retry_inceleme_gerekce_ile_cagirilir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    boz_mock = _mock_inceleme("BOZ")
    boz_mock.yapisal_sorunlar = ["Hükum bölümü eksik"]
    boz_mock.analiz_eksiklikleri = ["m.4/1 uygulaması [DOGRULA]"]
    boz_mock.usul_ihlalleri = []

    mock_inc.side_effect = [boz_mock, _mock_inceleme("ONAYLA")]

    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)

    # İlk çağrı inceleme_gerekce="" ile
    first_call_kwargs = mock_yarg.call_args_list[0][1]
    assert first_call_kwargs.get("inceleme_gerekce", "") == ""

    # İkinci çağrı boz özetini içermeli
    second_call_kwargs = mock_yarg.call_args_list[1][1]
    assert "Hükum bölümü eksik" in second_call_kwargs.get("inceleme_gerekce", "")
    assert "m.4/1 uygulaması [DOGRULA]" in second_call_kwargs.get("inceleme_gerekce", "")
```

- [ ] **Adım 3: Yeni testi çalıştır**

```bash
pytest tests/test_router.py::test_boz_sonrasi_retry_inceleme_gerekce_ile_cagirilir -v
```
Beklenen: PASS.

- [ ] **Adım 4: Tüm test suite'i çalıştır**

```bash
pytest tests/test_router.py -v
```
Beklenen: tüm testler PASS (yeni test dahil).

- [ ] **Adım 5: Commit**

```bash
git add tests/test_router.py
git commit -m "test(router): BOZ→retry feedback iletimi testi + mock yeni field'lar"
```

---

## Self-Review Notu

- `inceleme_ozeti` değişkeni döngü dışında tanımlanıyor — ilk çağrıda boş string, doğru.
- `nihai.py`'deki `inceleme_notu` değişkeni task description ile aynı `dedent` bloğu içinde — f-string kapsamı kontrol edilmeli (Task 3 Adım 2).
- Tüm yeni parametreler `= ""` default'lu — mevcut testler ve doğrudan çağrılar kırılmaz.
- `MagicMock(spec=IncelemeOutput)` — spec güncellendiğinde mock otomatik yeni field'ları tanır; ek mock patching gerekmez.
