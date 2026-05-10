# Avukatlık Asistanı Demo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jus Digitalis'i serbest avukatlara yönelik çalışan bir demo'ya dönüştür: 6 alanlı form → 4 bölümlü Hukuki Dossier (Analiz + Dilekçe + Strateji + Emsal) + PDF export.

**Architecture:** Mevcut 5-crew pipeline (routing, yargilama, inceleme, nihai) değişmez. `llm_analiz` Gemini 2.0 Flash'a taşınır (Groq TPD limiti yok). Yeni `dilekce.py` crew'u pipeline sonuna eklenir ve nihai kararı 4 bölümlü dossier'e dönüştürür. `app.py` yapılandırılmış form + 4 sekme çıktı + PDF indirme ile güncellenir.

**Tech Stack:** CrewAI 1.14.4, LiteLLM (Gemini desteği), Google Gemini 2.0 Flash, FastAPI, fpdf2, yargi-mcp STDIO, ChromaDB

---

## Dosya Haritası

| Dosya | İşlem | Açıklama |
|---|---|---|
| `crews/llms.py` | Değiştir | `llm_analiz` → `gemini/gemini-2.0-flash` |
| `crews/dilekce.py` | Oluştur | Hukuki Dossier crew — 4 bölümlü çıktı |
| `router.py` | Değiştir | Pipeline sonuna `dilekce_calistir` ekle |
| `app.py` | Değiştir | 6 alanlı form + 4 sekme çıktı + PDF endpoint |
| `tests/test_dilekce.py` | Oluştur | dilekce.calistir() birim testleri |
| `tests/test_router.py` | Değiştir | dilekce mock'u ekle |
| `tests/test_app.py` | Oluştur | Form parsing + PDF endpoint testleri |

---

## Task 1: Gemini LLM Geçişi

**Files:**
- Modify: `crews/llms.py`
- Modify: `.env` (manuel — GEMINI_API_KEY ekle)

- [ ] **Step 1: Bağımlılıkları kur**

```bash
pip install google-generativeai
```

LiteLLM zaten kurulu; `google-generativeai` Gemini API erişimi için yeterli.

- [ ] **Step 2: GEMINI_API_KEY'i .env'e ekle**

`.env` dosyasını aç ve şu satırı ekle:
```
GEMINI_API_KEY=AIza...
```

Google AI Studio'dan alınır: https://aistudio.google.com/app/apikey

- [ ] **Step 3: llms.py'yi güncelle**

`crews/llms.py` dosyasını aşağıdaki içerikle değiştir:

```python
# crews/llms.py
"""
Paylaşılan LLM örnekleri — model adı yalnızca burada değişir.

llm_triage : Yönlendirme / sınıflandırma görevleri için hafif model.
             Bağlam kısadır, derin analiz gerekmez.
llm_analiz : Hukuki analiz, argüman, karar ve dossier için güçlü model.
             Avukatlar, hakimler ve inceleme ajanları bu modeli kullanır.
"""
from crewai import LLM

# Sınıflandırma / triage — hızlı ve token cimrisi (Groq ücretsiz)
llm_triage = LLM(
    model="groq/llama-3.1-8b-instant",
    temperature=0.1,
)

# Hukuki analiz — Gemini 2.0 Flash (günlük limit yok, ~$0.02-0.05/oturum)
llm_analiz = LLM(
    model="gemini/gemini-2.0-flash",
    temperature=0.2,
)
```

- [ ] **Step 4: Bağlantıyı doğrula**

```bash
cd C:\Users\umutm\ai-avukat-asistanı
python -c "
from dotenv import load_dotenv; load_dotenv()
from crews.llms import llm_analiz
print('Model:', llm_analiz.model)
assert 'gemini' in llm_analiz.model
print('OK')
"
```

Beklenen çıktı:
```
Model: gemini/gemini-2.0-flash
OK
```

- [ ] **Step 5: Commit**

```bash
git add crews/llms.py
git commit -m "feat: llm_analiz Groq 70B -> Gemini 2.0 Flash gecisi"
```

---

## Task 2: Hukuki Dossier Crew — `crews/dilekce.py`

**Files:**
- Create: `crews/dilekce.py`
- Create: `tests/test_dilekce.py`

- [ ] **Step 1: Test dosyasını yaz**

`tests/test_dilekce.py` oluştur:

```python
# tests/test_dilekce.py
from unittest.mock import MagicMock, patch


@patch("crews.dilekce._yargi_mcp_baglanti", return_value=(None, []))
@patch("crews.dilekce.Crew")
def test_calistir_donusu_string_olmali(mock_crew_cls, mock_mcp):
    from crews.dilekce import calistir

    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = "## BÖLÜM 1 — ANALİZ RAPORU\ntest"
    mock_crew_cls.return_value = mock_crew

    sonuc = calistir("dava metni", "nihai karar")
    assert isinstance(sonuc, str)
    assert len(sonuc) > 0


@patch("crews.dilekce._yargi_mcp_baglanti", return_value=(None, []))
@patch("crews.dilekce.Crew")
def test_calistir_dava_metni_ve_nihai_karar_alir(mock_crew_cls, mock_mcp):
    from crews.dilekce import calistir

    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = "dossier"
    mock_crew_cls.return_value = mock_crew

    # Hata vermeden çalışmalı
    sonuc = calistir("dava metni örneği", "kilitlenmiş hüküm örneği")
    assert mock_crew.kickoff.called
```

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
pytest tests/test_dilekce.py -v
```

Beklenen: `ImportError: cannot import name 'calistir' from 'crews.dilekce'`

- [ ] **Step 3: `crews/dilekce.py`'yi oluştur**

```python
# crews/dilekce.py
"""
Hukuki Dossier Crew.
Girdi : dava_metni (str) + nihai_karar (str)
Cikis : 4 bolumlü Hukuki Dossier (str)

Bolumler:
  ## BÖLÜM 1 — ANALİZ RAPORU
  ## BÖLÜM 2 — DİLEKÇE TASLAĞI
  ## BÖLÜM 3 — DAVA STRATEJİSİ
  ## BÖLÜM 4 — EMSAL KARARLAR
"""
import time
from textwrap import dedent
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_analiz
from crews.tools import MevzuatAramaAraci


def _bekle(_):
    time.sleep(5)


def _yargi_mcp_baglanti(tool_names: list[str]):
    """
    Yargi-MCP STDIO sunucusuna baglanir, istenen araclari dondurur.
    Basarisiz olursa bos liste dondurur (ChromaDB fallback).
    Donenler: (adapter | None, [tool, ...])
    """
    try:
        from mcp import StdioServerParameters
        from crewai_tools import MCPServerAdapter
        adapter = MCPServerAdapter(
            StdioServerParameters(command="yargi-mcp", args=[]),
            *tool_names,
            connect_timeout=30,
        )
        araclar = adapter.tools
        print(f"[Yargi MCP] {len(araclar)} canli mahkeme karari araci baglandi.")
        return adapter, araclar
    except Exception as hata:
        print(f"[UYARI] Yargi MCP baglanamaadi ({hata}) — sadece ChromaDB kullaniliyor.")
        return None, []


def calistir(dava_metni: str, nihai_karar: str) -> str:
    """
    Hukuki Dossier oturumunu calistirir.
    Dondrulen deger: 4 bolumlü dossier belgesi (string).
    """
    mevzuat_araci = MevzuatAramaAraci()

    _mcp, yargi_araclar = _yargi_mcp_baglanti([
        "search_bedesten_unified",
        "search_emsal_detailed_decisions",
    ])
    tum_araclar = [mevzuat_araci] + yargi_araclar

    try:
        uzman = Agent(
            role="Hukuki Dossier Uzmani",
            goal=dedent("""\
                Nihai mahkeme kararini ve dava metnini analiz ederek
                avukatin dogrudan kullanabilecegi 4 bolumlu Hukuki Dossier
                belgesi hazirlamak. Her bolum icin ilgili araclari kullan:
                - Kanun maddeleri icin MevzuatAramaAraci
                - Emsal kararlar icin search_bedesten_unified veya
                  search_emsal_detailed_decisions
            """),
            backstory=dedent("""\
                20 yillik deneyimli bir hukuk danismanisin. Karmasik
                mahkeme kararlarini avukatin anlayacagi, dogrudan
                kullanabilecegi belgelere donusturmekte uzmansin.
                Dilekce bicimine, strateji yazimina ve emsal karar
                analizine hakimsin. Bellekten hukuki kaynak uretmezsin;
                araclari kullanarak gercek mevzuat ve kararlar bulursun.
            """),
            verbose=True,
            allow_delegation=False,
            llm=llm_analiz,
            tools=tum_araclar,
        )

        analiz_gorevi = Task(
            description=dedent(f"""\
                ## BÖLÜM 1 — ANALİZ RAPORU

                Asagidaki dava metnini ve nihai mahkeme kararini incele:

                DAVA METNİ:
                {dava_metni}

                NİHAİ KARAR:
                {nihai_karar}

                MevzuatAramaAraci ile ilgili kanun maddelerini ara.
                Asagidaki baslikla baslayan analiz raporu yaz:

                ## BÖLÜM 1 — ANALİZ RAPORU

                Icermesi gerekenler:
                1. Guclu taraflar (madde numarasiyla)
                2. Zayif taraflar ve riskler
                3. Tahmini kazanma ihtimali ve gerekce
            """),
            expected_output=dedent("""\
                '## BÖLÜM 1 — ANALİZ RAPORU' basligi ile baslayan,
                Turkce analiz raporu. Kanun maddesi numaralari icermeli.
            """),
            agent=uzman,
            callback=_bekle,
        )

        dilekce_gorevi = Task(
            description=dedent("""\
                ## BÖLÜM 2 — DİLEKÇE TASLAĞI

                Analiz raporunu baz alarak bicimsel mahkeme dilekce taslagini yaz.
                Gerekirse MevzuatAramaAraci ile ek kanun maddesi ara.

                ## BÖLÜM 2 — DİLEKÇE TASLAĞI basligi ile basla.

                Dilekce sekli (zorunlu):
                - [Mahkeme adi] MAHKEMESI SAYIN BASKANLIGINA
                - DAVACI: [ad - adres]
                - DAVALI: [ad - adres]
                - KONU: [tek cumle]
                - OLGULAR: (numarali paragraflar)
                - HUKUKI DAYANAK: (madde numaralariyla)
                - SONUC VE ISTEM: (net talep)
                - Tarih ve imza yeri
            """),
            expected_output=dedent("""\
                '## BÖLÜM 2 — DİLEKÇE TASLAĞI' basligi ile baslayan,
                Turkce bicimsel dilekce taslagi. Madde numaralari icermeli.
            """),
            agent=uzman,
            context=[analiz_gorevi],
            callback=_bekle,
        )

        strateji_gorevi = Task(
            description=dedent("""\
                ## BÖLÜM 3 — DAVA STRATEJİSİ

                Analiz raporunu baz alarak avukat icin dava stratejisi yaz.

                ## BÖLÜM 3 — DAVA STRATEJİSİ basligi ile basla.

                Icermesi gerekenler:
                1. One cikarilacak 3 ana arguman (gerekce ve madde numarasiyla)
                2. Karsi tarafin muhtemel 2-3 itirazi ve onerilecek yanitlar
                3. Delil kullanim onerileri (hangi delil hangi argumani destekler)
            """),
            expected_output=dedent("""\
                '## BÖLÜM 3 — DAVA STRATEJİSİ' basligi ile baslayan,
                Turkce dava stratejisi belgesi.
            """),
            agent=uzman,
            context=[analiz_gorevi],
            callback=_bekle,
        )

        emsal_gorevi = Task(
            description=dedent("""\
                ## BÖLÜM 4 — EMSAL KARARLAR

                search_bedesten_unified veya search_emsal_detailed_decisions
                araciyla bu davayla ilgili Yargitay/UYAP kararlarini ara.
                En az 3, en fazla 6 emsal karar bul.

                ## BÖLÜM 4 — EMSAL KARARLAR basligi ile basla.

                Her karar icin:
                - Karar numarasi ve dairesi
                - Karar tarihi
                - Davanin bu emasal kararla baglantisi (1-2 cumle)

                Emsal bulamazsan bunu acikca belirt.
            """),
            expected_output=dedent("""\
                '## BÖLÜM 4 — EMSAL KARARLAR' basligi ile baslayan,
                Turkce emsal karar listesi. Karar numaralari icermeli.
            """),
            agent=uzman,
            context=[analiz_gorevi],
        )

        crew = Crew(
            agents=[uzman],
            tasks=[analiz_gorevi, dilekce_gorevi, strateji_gorevi, emsal_gorevi],
            process=Process.sequential,
            verbose=True,
        )
        sonuc = crew.kickoff(inputs={})
        return str(sonuc)
    finally:
        if _mcp is not None:
            _mcp.stop()
```

- [ ] **Step 4: Testleri çalıştır**

```bash
pytest tests/test_dilekce.py -v
```

Beklenen:
```
tests/test_dilekce.py::test_calistir_donusu_string_olmali PASSED
tests/test_dilekce.py::test_calistir_dava_metni_ve_nihai_karar_alir PASSED
```

- [ ] **Step 5: Syntax kontrolü**

```bash
python -c "import ast; ast.parse(open('crews/dilekce.py', encoding='utf-8').read()); print('OK')"
```

Beklenen: `OK`

- [ ] **Step 6: Commit**

```bash
git add crews/dilekce.py tests/test_dilekce.py
git commit -m "feat: dilekce crew - 4 bolumlu Hukuki Dossier uretici"
```

---

## Task 3: Router Güncellemesi

**Files:**
- Modify: `router.py:10-14,83-84`
- Modify: `tests/test_router.py`

- [ ] **Step 1: test_router.py'yi güncelle**

`tests/test_router.py` dosyasına şu satırı ekle — diğer `@patch` dekoratörlerinin **üstüne** (en dışa):

```python
# Dosyanın başına import ekle (varsa atla):
# from unittest.mock import MagicMock, patch  ← zaten mevcut

# test_onayla_durumunda_yargilama_bir_kez_calisir fonksiyonunu güncelle:
@patch("router.dilekce_calistir", return_value="## BÖLÜM 1 — ANALİZ RAPORU\ndossier")
@patch("router.nihai_calistir", return_value="nihai karar")
@patch("router.inceleme_calistir", return_value=_mock_inceleme("ONAYLA"))
@patch("router.yargilama_calistir", return_value="ilk karar")
@patch("router.rotalama_alt_calistir", return_value=_mock_alt())
@patch("router.rotalama_bas_calistir", return_value=_mock_bas())
def test_onayla_durumunda_yargilama_bir_kez_calisir(
    mock_bas, mock_alt, mock_yarg, mock_inc, mock_nihai, mock_dilekce
):
    from router import Router
    r = Router()
    r.kickoff("test dava", kullanici_onayi=True)
    assert mock_bas.call_count == 1
    assert mock_dilekce.call_count == 1
```

Aynı şekilde `test_boz_durumunda_yargilama_iki_kez_calisir` fonksiyonuna da `@patch("router.dilekce_calistir", return_value="dossier")` dekoratörünü ve `mock_dilekce` parametresini ekle.

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
pytest tests/test_router.py -v
```

Beklenen: `ImportError` veya `AttributeError: router has no attribute 'dilekce_calistir'`

- [ ] **Step 3: router.py'yi güncelle**

`router.py` dosyasındaki import bloğunu şu şekilde değiştir:

```python
from crews.rotalama_bas import calistir as rotalama_bas_calistir
from crews.rotalama_alt import calistir as rotalama_alt_calistir
from crews.yargilama import calistir as yargilama_calistir
from crews.inceleme import calistir as inceleme_calistir
from crews.nihai import calistir as nihai_calistir
from crews.dilekce import calistir as dilekce_calistir
```

`kickoff` metodunun sonunu şu şekilde değiştir:

```python
        # 5. Nihai karar
        nihai = nihai_calistir(ilk_karar)

        # 6. Hukuki Dossier
        dossier = dilekce_calistir(dava_metni, nihai)
        return dossier
```

- [ ] **Step 4: Testleri çalıştır**

```bash
pytest tests/test_router.py -v
```

Beklenen: Tüm testler PASSED.

- [ ] **Step 5: Commit**

```bash
git add router.py tests/test_router.py
git commit -m "feat: router pipeline sonuna dilekce dossier adimi eklendi"
```

---

## Task 4: app.py — Yapılandırılmış Form + 4 Bölüm Çıktı

**Files:**
- Modify: `app.py`
- Create: `tests/test_app.py`

- [ ] **Step 1: Test dosyasını yaz**

`tests/test_app.py` oluştur:

```python
# tests/test_app.py
"""app.py form parsing ve endpoint testleri."""
import os
os.environ["GROQ_API_KEY"] = "test"
os.environ["GEMINI_API_KEY"] = "test"
os.environ["OPENAI_API_KEY"] = "NA"

from unittest.mock import patch, MagicMock


def test_dava_girdi_alanlari():
    """DavaGirdi 6 alan icermeli."""
    with patch("router.Router"):
        from app import DavaGirdi
        girdi = DavaGirdi(
            davaci="Ali Veli, 1000 TL",
            davali="Satici A.S.",
            olay_ozeti="Telefon bozuldu",
            talep="Ucretsiz onarim",
            deliller="Goruntu kaydi",
            karsi_taraf_argumanlari="Dusturme hasari",
        )
        assert girdi.davaci == "Ali Veli, 1000 TL"
        assert girdi.karsi_taraf_argumanlari == "Dusturme hasari"


def test_dava_metni_birlestirme():
    """6 alan dava_metni stringine dogru birlestirilmeli."""
    with patch("router.Router"):
        from app import _alanlari_birlestir
        metin = _alanlari_birlestir(
            davaci="Ali Veli",
            davali="Satici",
            olay_ozeti="Telefon bozuldu",
            talep="Iade",
            deliller="Fotograf",
            karsi_taraf_argumanlari="Normal asınma",
        )
        assert "DAVACI" in metin
        assert "Ali Veli" in metin
        assert "DAVALI" in metin
        assert "Normal asınma" in metin


def test_bos_alan_400_dondurmeli():
    """Bos alan gonderilirse 400 donmeli."""
    from fastapi.testclient import TestClient
    with patch("router.Router"):
        from app import app
        client = TestClient(app)
        resp = client.post("/api/dava", json={
            "davaci": "",
            "davali": "X",
            "olay_ozeti": "Y",
            "talep": "Z",
            "deliller": "W",
            "karsi_taraf_argumanlari": "V",
        })
        assert resp.status_code == 400
```

- [ ] **Step 2: Testlerin başarısız olduğunu doğrula**

```bash
pip install httpx  # TestClient icin gerekli
pytest tests/test_app.py -v
```

Beklenen: `ImportError` veya `AttributeError` — `DavaGirdi` henüz 6 alana sahip değil.

- [ ] **Step 3: app.py'yi güncelle — model ve yardımcı fonksiyon**

`app.py`'nin ilgili bölümlerini aşağıdaki gibi değiştir:

```python
# --- Pydantic Model --------------------------------------------------------

class DavaGirdi(BaseModel):
    davaci: str                    # Ad, talep edilen miktar/hak
    davali: str                    # Ad, temel savunması/iddiası
    olay_ozeti: str                # Ne oldu, ne zaman, nasıl
    talep: str                     # Müvekkil ne istiyor?
    deliller: str                  # Belgeler, tanıklar, kayıtlar
    karsi_taraf_argumanlari: str   # Bilinen savunma/itirazlar


def _alanlari_birlestir(
    davaci: str,
    davali: str,
    olay_ozeti: str,
    talep: str,
    deliller: str,
    karsi_taraf_argumanlari: str,
) -> str:
    """6 form alanını router'ın beklediği tek dava_metni'ne dönüştürür."""
    return (
        f"DAVACI: {davaci}\n\n"
        f"DAVALI: {davali}\n\n"
        f"OLAY ÖZETİ: {olay_ozeti}\n\n"
        f"TALEP: {talep}\n\n"
        f"MEVCUT DELİLLER: {deliller}\n\n"
        f"KARŞI TARAF ARGÜMANLARI: {karsi_taraf_argumanlari}"
    )
```

`_isle` fonksiyonunu güncelle — `dava_metni: str` parametresi aynı kalır (çağıran `_alanlari_birlestir` sonucunu geçer).

`yeni_dava` endpoint'ini güncelle:

```python
@app.post("/api/dava", status_code=202)
def yeni_dava(girdi: DavaGirdi):
    if not girdi.davaci.strip() or not girdi.olay_ozeti.strip():
        return JSONResponse(status_code=400, content={"hata": "Davacı ve olay özeti zorunludur."})

    dava_metni = _alanlari_birlestir(
        davaci=girdi.davaci,
        davali=girdi.davali,
        olay_ozeti=girdi.olay_ozeti,
        talep=girdi.talep,
        deliller=girdi.deliller,
        karsi_taraf_argumanlari=girdi.karsi_taraf_argumanlari,
    )

    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {
            "durum": "isleniyor",
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "bitis": None,
            "sonuc": None,
            "bolumler": None,
            "hata": None,
        }

    t = threading.Thread(target=_isle, args=(job_id, dava_metni), daemon=True)
    t.start()
    return {"job_id": job_id, "durum": "isleniyor"}
```

`_isle` fonksiyonunda `"sonuc"` yazıldıktan sonra `"bolumler"` da doldur:

```python
def _isle(job_id: str, dava_metni: str) -> None:
    try:
        router = Router()
        sonuc = router.kickoff(dava_metni, kullanici_onayi=True)
        sonuc_str = str(sonuc)
        bolumler = _bolumler_ayir(sonuc_str)
        with _jobs_lock:
            _jobs[job_id]["durum"] = "tamamlandi"
            _jobs[job_id]["sonuc"] = sonuc_str
            _jobs[job_id]["bolumler"] = bolumler
            _jobs[job_id]["bitis"] = datetime.now(timezone.utc).isoformat()
    except Exception as hata:
        with _jobs_lock:
            _jobs[job_id]["durum"] = "hata"
            _jobs[job_id]["hata"] = str(hata)
            _jobs[job_id]["bitis"] = datetime.now(timezone.utc).isoformat()
```

Bölüm ayrıştırıcısını ekle:

```python
def _bolumler_ayir(dossier: str) -> dict:
    """
    Dossier stringini 4 bölüme ayırır.
    Bölüm başlıkları: '## BÖLÜM N — ' ile başlar.
    """
    import re
    bolumler = {"analiz": "", "dilekce": "", "strateji": "", "emsal": ""}
    eslesme = {
        "ANALİZ": "analiz",
        "DİLEKÇE": "dilekce",
        "STRATEJİ": "strateji",
        "EMSAL": "emsal",
    }
    parcalar = re.split(r"## BÖLÜM \d+ —", dossier)
    for parca in parcalar[1:]:  # ilk parça boş
        for anahtar, alan in eslesme.items():
            if parca.strip().upper().startswith(anahtar):
                bolumler[alan] = parca.strip()
                break
    # Hiç ayrıştırılamazsa tüm metni analiz bölümüne koy
    if not any(bolumler.values()):
        bolumler["analiz"] = dossier
    return bolumler
```

- [ ] **Step 4: HTML_FORM sabitini güncelle**

`app.py`'deki `HTML_FORM` string değişkenini şu 6 alanlı formla değiştir (mevcut tek textarea'nın yerine):

```html
<!-- Eski tek textarea yerine 6 alan -->
<div style="display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-bottom:1rem">
  <div>
    <label for="davaci">Davacı</label>
    <textarea id="davaci" rows="3" placeholder="Ad, talep edilen miktar veya hak"></textarea>
  </div>
  <div>
    <label for="davali">Davalı</label>
    <textarea id="davali" rows="3" placeholder="Ad, temel savunması veya iddiası"></textarea>
  </div>
</div>
<div style="margin-bottom:1rem">
  <label for="olay_ozeti">Olay Özeti</label>
  <textarea id="olay_ozeti" rows="4" placeholder="Ne oldu, ne zaman, nasıl gelişti..."></textarea>
</div>
<div style="margin-bottom:1rem">
  <label for="talep">Talep</label>
  <textarea id="talep" rows="2" placeholder="Müvekkil ne istiyor? (iade, tazminat, onarım...)"></textarea>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-bottom:1rem">
  <div>
    <label for="deliller">Mevcut Deliller</label>
    <textarea id="deliller" rows="3" placeholder="Belgeler, fotoğraflar, tanıklar, kayıtlar..."></textarea>
  </div>
  <div>
    <label for="karsi_taraf">Karşı Taraf Argümanları</label>
    <textarea id="karsi_taraf" rows="3" placeholder="Bilinen savunma veya itirazlar..."></textarea>
  </div>
</div>
```

JavaScript `gonderiDava` fonksiyonunu güncelle:

```javascript
async function gonderiDava() {
  const davaci = document.getElementById('davaci').value.trim();
  const olay_ozeti = document.getElementById('olay_ozeti').value.trim();
  if (!davaci || !olay_ozeti) {
    alert('Davacı ve olay özeti zorunludur.');
    return;
  }

  const btn = document.getElementById('gonder');
  btn.disabled = true;
  document.getElementById('sonuc').style.display = 'none';
  setDurum('isleniyor', 'Dava dosyası gönderildi, konsey toplanıyor...');

  const payload = {
    davaci,
    davali: document.getElementById('davali').value.trim(),
    olay_ozeti,
    talep: document.getElementById('talep').value.trim(),
    deliller: document.getElementById('deliller').value.trim(),
    karsi_taraf_argumanlari: document.getElementById('karsi_taraf').value.trim(),
  };

  try {
    const r = await fetch('/api/dava', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    if (!r.ok) { throw new Error(data.hata || 'Sunucu hatası'); }
    pollDurum(data.job_id);
  } catch (e) {
    setDurum('hata', 'Hata: ' + e.message);
    btn.disabled = false;
  }
}
```

Çıktı bölümünü 4 sekme gösterecek şekilde güncelle — `pollDurum` içindeki `tamamlandi` bloğunu şu şekilde değiştir:

```javascript
if (data.durum === 'tamamlandi') {
  clearInterval(_pollTimer);
  setDurum('tamamlandi', 'Hukuki Dossier hazır.');
  const b = data.bolumler || {};
  document.getElementById('bolum-analiz').textContent = b.analiz || data.sonuc;
  document.getElementById('bolum-dilekce').textContent = b.dilekce || '';
  document.getElementById('bolum-strateji').textContent = b.strateji || '';
  document.getElementById('bolum-emsal').textContent = b.emsal || '';
  document.getElementById('sonuc').style.display = 'block';
  document.getElementById('pdf-btn').style.display = 'block';
  document.getElementById('pdf-btn').setAttribute('data-job', data.job_id);  // ← Task 5'te kullanılacak
  document.getElementById('gonder').disabled = false;
}
```

Çıktı HTML'ini 4 sekme yapısına güncelle (mevcut `#sonuc` div'ini değiştir):

```html
<div id="sonuc" style="display:none;margin-top:1.5rem">
  <!-- Sekme başlıkları -->
  <div style="display:flex;gap:0.5rem;margin-bottom:1rem;border-bottom:1px solid #2a2d3a;padding-bottom:0.5rem">
    <button class="sekme-btn aktif" onclick="sekmeGoster('analiz',this)">Analiz</button>
    <button class="sekme-btn" onclick="sekmeGoster('dilekce',this)">Dilekçe</button>
    <button class="sekme-btn" onclick="sekmeGoster('strateji',this)">Strateji</button>
    <button class="sekme-btn" onclick="sekmeGoster('emsal',this)">Emsal Kararlar</button>
  </div>
  <!-- Sekme içerikleri -->
  <pre id="bolum-analiz" class="bolum aktif-bolum"></pre>
  <pre id="bolum-dilekce" class="bolum" style="display:none"></pre>
  <pre id="bolum-strateji" class="bolum" style="display:none"></pre>
  <pre id="bolum-emsal" class="bolum" style="display:none"></pre>
  <!-- PDF butonu (Task 5'te aktif olur) -->
  <button id="pdf-btn" style="display:none;margin-top:1rem" onclick="pdfIndir()">PDF İndir</button>
</div>
```

JavaScript sekme fonksiyonu:

```javascript
function sekmeGoster(id, btn) {
  document.querySelectorAll('.bolum').forEach(el => el.style.display = 'none');
  document.getElementById('bolum-' + id).style.display = 'block';
  document.querySelectorAll('.sekme-btn').forEach(b => b.classList.remove('aktif'));
  btn.classList.add('aktif');
}
```

CSS eklemeleri (mevcut `<style>` bloğuna):

```css
.sekme-btn {
  background: transparent;
  border: 1px solid #2a2d3a;
  color: #888;
  padding: 0.4rem 0.9rem;
  border-radius: 5px;
  cursor: pointer;
  font-family: inherit;
  font-size: 0.82rem;
  transition: all 0.2s;
}
.sekme-btn.aktif, .sekme-btn:hover { border-color: #c9a84c; color: #c9a84c; }
.bolum {
  background: #0f1117;
  border: 1px solid #2a2d3a;
  border-radius: 6px;
  padding: 1rem;
  white-space: pre-wrap;
  font-family: 'Courier New', monospace;
  font-size: 0.82rem;
  line-height: 1.7;
  color: #c8c5be;
  max-height: 600px;
  overflow-y: auto;
}
```

- [ ] **Step 5: Testleri çalıştır**

```bash
pytest tests/test_app.py -v
```

Beklenen:
```
tests/test_app.py::test_dava_girdi_alanlari PASSED
tests/test_app.py::test_dava_metni_birlestirme PASSED
tests/test_app.py::test_bos_alan_400_dondurmeli PASSED
```

- [ ] **Step 6: Syntax kontrolü**

```bash
python -c "import ast; ast.parse(open('app.py', encoding='utf-8').read()); print('OK')"
```

- [ ] **Step 7: Commit**

```bash
git add app.py tests/test_app.py
git commit -m "feat: app.py 6 alanli form + 4 sekme dossier ciktisi"
```

---

## Task 5: PDF Export

**Files:**
- Modify: `app.py` — `/api/dava/{id}/pdf` endpoint ekle
- Modify: `app.py` — `pdfIndir()` JS fonksiyonu ekle

- [ ] **Step 1: fpdf2 kur**

```bash
pip install fpdf2
```

- [ ] **Step 2: PDF endpoint'i app.py'ye ekle**

`app.py`'ye şu import'u ekle (dosyanın üstündeki import bloğuna):

```python
from fastapi.responses import StreamingResponse
import io
```

Şu endpoint'i ekle (`dava_durumu` endpoint'inin hemen altına):

```python
@app.get("/api/dava/{job_id}/pdf")
def dava_pdf(job_id: str):
    """Dossier'i PDF olarak indirir."""
    with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None or job["durum"] != "tamamlandi":
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi veya henuz tamamlanmadi."})

    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "JUS DIGITALIS - HUKUKI DOSSIER", ln=True, align="C")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Tarih: {job.get('bitis', '')[:10]}", ln=True, align="C")
    pdf.ln(6)

    bolumler = job.get("bolumler") or {}
    sonuc = job.get("sonuc", "")

    basliklar = [
        ("analiz",   "BÖLÜM 1 — ANALİZ RAPORU"),
        ("dilekce",  "BÖLÜM 2 — DİLEKÇE TASLAĞI"),
        ("strateji", "BÖLÜM 3 — DAVA STRATEJİSİ"),
        ("emsal",    "BÖLÜM 4 — EMSAL KARARLAR"),
    ]

    for anahtar, baslik in basliklar:
        icerik = bolumler.get(anahtar) or (sonuc if anahtar == "analiz" else "")
        if not icerik:
            continue
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, baslik, ln=True)
        pdf.set_font("Helvetica", "", 9)
        # ASCII dışı karakterleri kaldır (fpdf2 Latin-1 kullanır)
        temiz = icerik.encode("latin-1", errors="replace").decode("latin-1")
        pdf.multi_cell(0, 5, temiz)
        pdf.ln(4)

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=dossier-{job_id[:8]}.pdf"},
    )
```

- [ ] **Step 3: JS pdfIndir fonksiyonunu HTML_FORM'a ekle**

`HTML_FORM` string'indeki `<script>` bloğuna şu fonksiyonu ekle:

```javascript
function pdfIndir() {
  const jobId = document.getElementById('pdf-btn').getAttribute('data-job');
  window.open('/api/dava/' + jobId + '/pdf', '_blank');
}
```

- [ ] **Step 4: Endpoint'i doğrula**

```bash
python -c "
import ast
ast.parse(open('app.py', encoding='utf-8').read())
print('Syntax OK')

# fpdf2 kurulumunu kontrol et
from fpdf import FPDF
print('fpdf2 OK')
"
```

Beklenen:
```
Syntax OK
fpdf2 OK
```

- [ ] **Step 5: Commit**

```bash
git add app.py
git commit -m "feat: PDF export endpoint - /api/dava/{id}/pdf"
```

---

## Task 6: Entegrasyon Testi ve Son Kontrol

**Files:**
- Test: tüm testler
- Test: uvicorn ile manuel UI kontrolü

- [ ] **Step 1: Tüm testleri çalıştır**

```bash
pytest tests/ -v
```

Beklenen: Tüm testler PASSED (8 mevcut + yeni testler).

- [ ] **Step 2: Sunucuyu başlat ve formu test et**

```bash
uvicorn app:app --port 8080
```

Tarayıcıda http://localhost:8080 aç:
- [ ] 6 alan görünüyor
- [ ] Form gönderilebiliyor (dava_metni terminale basılıyor)
- [ ] 4 sekme görünüyor (Analiz / Dilekçe / Strateji / Emsal)
- [ ] "PDF İndir" butonu görünüyor ve tıklanabiliyor

- [ ] **Step 3: CLAUDE.md güncelle**

`CLAUDE.md`'deki bağımlılıklar listesine `fpdf2` ve `google-generativeai` ekle.

`llm_analiz` satırını güncelle:
```python
llm_analiz = LLM(model="gemini/gemini-2.0-flash", temperature=0.2)  # hukuki analiz
```

- [ ] **Step 4: Final commit**

```bash
git add CLAUDE.md
git commit -m "docs: CLAUDE.md Gemini + fpdf2 bagimlilik ve llm guncellendi"
```

---

## Self-Review

**Spec coverage:**
- ✅ Gemini geçişi → Task 1
- ✅ 6 alanlı form → Task 4 (DavaGirdi + _alanlari_birlestir)
- ✅ dilekce.py crew (4 bölüm) → Task 2
- ✅ router pipeline güncellemesi → Task 3
- ✅ 4 sekme çıktı UI → Task 4
- ✅ PDF export → Task 5
- ✅ Groq TPD limitini çözme → Task 1 (Gemini)
- ✅ yargi-mcp entegrasyonu korunuyor → dilekce.py'de _yargi_mcp_baglanti

**Placeholder taraması:** Yok — tüm adımlarda gerçek kod var.

**Tip tutarlılığı:**
- `_alanlari_birlestir()` Task 4'te tanımlandı, aynı Task 4'te `yeni_dava`'da kullanıldı ✅
- `_bolumler_ayir()` Task 4'te tanımlandı, `_isle()`'de kullanıldı ✅
- `dilekce_calistir` Task 2'de `calistir` adıyla export, Task 3'te `dilekce_calistir` alias'ıyla import ✅
- `bolumler` job store'a Task 4'te eklendi, PDF endpoint'i Task 5'te `job.get("bolumler")`'ı kullanıyor ✅
