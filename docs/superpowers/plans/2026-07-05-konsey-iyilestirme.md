# Konsey İyileştirme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Konsey (CrewAI dilekçe pipeline) teslimat kusurlarını kapatmak (dossier bölüm kaybı, emsal kalitesi) ve tartışma mimarisini güçlendirmek (heterojen Anti-Hakim, rebuttal, ölçüm altyapısı).

**Architecture:** Mevcut sequential-crew yapısı korunur; dilekçe crew'u bölüm başına bağımsız kickoff'lara ayrılır (CrewAI event-stack bug'ına yapısal bağışıklık). Emsal araması Python tarafında kalır, alaka skorlama + daire filtresi eklenir.

**Tech Stack:** Python, CrewAI 1.14.4, litellm/Together AI, pytest (mock'lu crew testleri `tests/conftest.py` `_stub_crewai` düzeniyle çalışır).

**Bağlam (2026-07-05 canlı koşu bulguları — commit `078fc5a` sonrası):**
- İşe-iade E2E koşusu: routing ✓, BOZ döngüsü ilk kez gerekçeyle çalıştı ✓, risk %55 YELLOW ✓.
- KUSUR 0a: `crews/dilekce.py` crew'unda `StackDepthExceededError` (CrewAI event bus, limit 100) → BÖLÜM 2-3 hiç üretilmedi; kısmi-toplama kodu doğru çalıştı ama görevler koşamadı.
- KUSUR 0b: Emsal sorgusu ilk sonuç dönen sorguda `break` ediyor; iş davasına 12. HD (icra) + Ceza GK kararları listelendi; tarihler bozuk ("21.09.6006"); `_sorgular_olustur` madde regex'inde İK/4857 yok.
- Yerel `.env`'de geçerli Together anahtarı VAR (kullanıcı yeniledi). Test komutu: `python -m pytest tests/ -q` (626+ pass bekleniyor).
- E2E tekrar komutu: aşağıdaki Görev 0a Step 6'daki script.

---

### Görev 0a: Dossier bölüm kaybı — dilekçe crew'unu bölüm başına bağımsız kickoff'a ayır

**Files:**
- Modify: `crews/dilekce.py` (`calistir()` içi, ~satır 455-482 + görev tanımları)
- Test: `tests/test_dilekce_bolumler.py` (yeni)

Kök neden: 3 görevlik tek `Crew.kickoff()` sırasında CrewAI event-stack 100 sınırı aşılıyor; istisna yakalanıyor ama 2.-3. görevler hiç koşmamış oluyor. Her bölümü KENDİ crew'unda koşturmak event bus'ı sıfırlar; bir bölüm çökse bile diğerleri üretilir.

- [ ] **Step 1: Failing test yaz** — `tests/test_dilekce_bolumler.py`:

```python
# tests/test_dilekce_bolumler.py
"""dilekce.calistir() her bölümü bağımsız crew'da koşturmalı —
tek bölümün çökmesi diğerlerini düşürmemeli."""
from unittest.mock import patch, MagicMock


def _sahte_kickoff_uret(patlayan_indeks):
    """n. çağrıda exception atan kickoff fabrikası."""
    sayac = {"n": 0}
    def kickoff(self, inputs=None):
        sayac["n"] += 1
        if sayac["n"] == patlayan_indeks:
            raise RuntimeError("Event stack depth limit (100) exceeded")
        m = MagicMock()
        m.raw = f"## BÖLÜM {sayac['n']} — TEST\nicerik {sayac['n']}"
        return m
    return kickoff, sayac


def test_uc_bolum_uc_ayri_kickoff():
    """calistir() üç ayrı Crew.kickoff çağrısı yapmalı (tek crew değil)."""
    from crewai import Crew
    kickoff, sayac = _sahte_kickoff_uret(patlayan_indeks=99)  # hiç patlamaz
    with patch.object(Crew, "kickoff", kickoff):
        from crews import dilekce
        sonuc = dilekce.calistir("dava", "karar", yargi_araclar=[])
    assert sayac["n"] == 3, f"3 bağımsız kickoff bekleniyordu, {sayac['n']} oldu"
    assert "BÖLÜM 4 — EMSAL" in sonuc  # Python bölümü her zaman eklenir


def test_ikinci_bolum_cokse_digerleri_kalir():
    """2. bölüm crash olsa bile 1. ve 3. bölümler + BÖLÜM 4 dossier'de olmalı."""
    from crewai import Crew
    kickoff, _ = _sahte_kickoff_uret(patlayan_indeks=2)
    with patch.object(Crew, "kickoff", kickoff):
        from crews import dilekce
        sonuc = dilekce.calistir("dava", "karar", yargi_araclar=[])
    assert "icerik 1" in sonuc
    assert "icerik 3" in sonuc
    assert "BÖLÜM 4 — EMSAL" in sonuc
```

NOT: `crew.kickoff()` dönüşü Task.output üzerinden okunuyorsa mock'u task.output'a uyarlaman gerekir — Step 3'te kickoff dönüş değeri kullanılacak şekilde sadeleştiriyoruz, test bu haliyle geçmeli.

- [ ] **Step 2: Testi çalıştır, FAIL doğrula**

Run: `python -m pytest tests/test_dilekce_bolumler.py -q`
Expected: FAIL (şu an tek crew 3 task koşuyor; kickoff 1 kez çağrılır)

- [ ] **Step 3: `calistir()`'ı bölüm-başına-crew yapısına geçir**

`crews/dilekce.py`'de `crew = Crew(...)` + `crew.kickoff()` + parcalar toplama bloğunu (satır ~457-482) şununla değiştir. Görev tanımları (analiz_gorevi, dilekce_gorevi, strateji_gorevi) aynı kalır; TEK fark: `dilekce_gorevi` ve `strateji_gorevi`'nin `context=[analiz_gorevi]` parametresi kaldırılır, yerine analiz çıktısı description'a metin olarak enjekte edilir (bağımsız crew'lar arası context taşınamaz):

```python
        # Her bölüm KENDİ crew'unda koşar — CrewAI event-stack birikimine
        # yapısal bağışıklık: bir bölüm çökse bile diğerleri üretilir.
        parcalar = []

        def _bolum_kos(gorev, ad: str) -> str:
            tek = Crew(agents=[uzman], tasks=[gorev],
                       process=Process.sequential, verbose=True)
            try:
                sonuc = tek.kickoff(inputs={})
                metin = (gorev.output.raw if gorev.output and gorev.output.raw
                         else str(sonuc) if sonuc else "")
                return metin
            except Exception as hata:
                print(f"[Dilekce] {ad} bolumu uretilemedi ({type(hata).__name__}): {hata}")
                return ""

        analiz_metni = _bolum_kos(analiz_gorevi, "ANALIZ")
        if analiz_metni:
            parcalar.append(analiz_metni)

        # analiz çıktısını sonraki görevlerin description'ına enjekte et
        _analiz_ozet = analiz_metni[:3000] if analiz_metni else "(analiz üretilemedi)"
        dilekce_gorevi.description += f"\n\n## ANALİZ RAPORU (referans)\n{_analiz_ozet}"
        strateji_gorevi.description += f"\n\n## ANALİZ RAPORU (referans)\n{_analiz_ozet}"

        dilekce_metni = _bolum_kos(dilekce_gorevi, "DILEKCE")
        if dilekce_metni:
            parcalar.append(dilekce_metni)

        strateji_metni = _bolum_kos(strateji_gorevi, "STRATEJI")
        if strateji_metni:
            parcalar.append(strateji_metni)

        # BÖLÜM 4 dogrudan eklenir — LLM dokunmamis, gercek Bedesten verisi
        parcalar.append(emsal_bolumu)
        return "\n\n".join(parcalar)
```

`context=[analiz_gorevi]` satırlarını `dilekce_gorevi` ve `strateji_gorevi` tanımlarından SİL (bağımsız crew'da dangling context hataya yol açar).

- [ ] **Step 4: Testleri çalıştır, PASS doğrula**

Run: `python -m pytest tests/test_dilekce_bolumler.py tests/test_dilekce.py -q` (mevcut test_dilekce* dosyaları da kırılmamalı; yoksa sadece yenisi)
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add crews/dilekce.py tests/test_dilekce_bolumler.py
git commit -m "fix(dilekce): bolum basina bagimsiz crew — StackDepth'e yapisal bagisiklik

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

- [ ] **Step 6: Canlı doğrulama (E2E)** — scratchpad'e şu script'i koy ve çalıştır (`run_in_background`, ~15-20 dk):

```python
# -X utf8 ile çalıştır
import time; t0 = time.time()
from router import Router
dava = """Davacı: Ayşe K. — davalı işveren Mavi Tekstil Ltd. Şti.'de 4 yıl 7 ay satış danışmanı olarak çalıştı.
Olay: 2026 Mart'ında işveren, ekonomik daralma gerekçesiyle davacıyı ihbar ve kıdem tazminatı ödemeden işten çıkardı.
Çıkış bildirgesinde 'performans düşüklüğü' yazıldı; ancak davacıya hiç yazılı savunma istemi tebliğ edilmedi.
Talep: Kıdem ve ihbar tazminatı + işe iade davası açılabilirliğinin değerlendirilmesi.
Deliller: SGK hizmet dökümü, iş sözleşmesi, maaş bordroları, WhatsApp yazışmaları.
Karşı taraf argümanları: İşveren performans düşüklüğünü gerekçe gösteriyor."""
r = Router()
s = r.kickoff(dava, kullanici_onayi=True, adim_callback=lambda m: print(f"[{time.time()-t0:5.0f}s] {m}", flush=True))
import re
bolumler = re.findall(r"## BÖLÜM \d+", s)
print("BULUNAN BOLUMLER:", bolumler, "| uzunluk:", len(s))
assert len(set(bolumler)) == 4, "4 bölüm bekleniyor!"
```
Expected: `BULUNAN BOLUMLER: ['## BÖLÜM 1', '## BÖLÜM 2', '## BÖLÜM 3', '## BÖLÜM 4']`

---

### Görev 0b: Emsal kalitesi — dal-farkındalıklı sorgu, daire filtresi, tarih doğrulama

**Files:**
- Modify: `crews/dilekce.py` (`_sorgular_olustur` ~satır 121, `_emsal_bolumu_olustur` ~satır 176)
- Modify: `router.py` (~satır 138: `dilekce_calistir` çağrısına `dal=secilen_dal` geçir) + `crews/dilekce.py` `calistir(..., dal: str = "")` parametresi
- Test: `tests/test_emsal_kalite.py` (yeni)

- [ ] **Step 1: Failing testler**

```python
# tests/test_emsal_kalite.py
from crews.dilekce import _sorgular_olustur, _daire_uygun, _tarih_dogrula


def test_is_kanunu_maddeleri_yakalanir():
    karar = "4857 sayılı İş Kanunu md. 18 ve İK 21 uyarınca; ayrıca HMK 113."
    sorgular = _sorgular_olustur("dava", karar, dal="is_hukuku")
    birlesik = " ".join(sorgular)
    assert "4857" in birlesik or "İş Kanunu" in birlesik


def test_dal_anahtar_sorgusu_eklenir():
    sorgular = _sorgular_olustur("dava", "karar", dal="is_hukuku")
    assert any("işe iade" in s or "kıdem" in s for s in sorgular)


def test_ceza_dairesi_is_davasinda_elenir():
    assert _daire_uygun("9. Hukuk Dairesi", "is_hukuku") is True
    assert _daire_uygun("Ceza Genel Kurulu", "is_hukuku") is False
    assert _daire_uygun("12. Hukuk Dairesi", "is_hukuku") is False  # icra dairesi


def test_bozuk_tarih_elenir():
    assert _tarih_dogrula("21.09.2006") == "21.09.2006"
    assert _tarih_dogrula("21.09.6006") == "—"
    assert _tarih_dogrula("17.06.2913") == "—"
```

- [ ] **Step 2: FAIL doğrula** — `python -m pytest tests/test_emsal_kalite.py -q` → ImportError/FAIL

- [ ] **Step 3: Implementasyon** — `crews/dilekce.py`'e ekle/değiştir:

```python
# Dal → uygun Yargıtay daireleri (boş küme = filtre yok).
# İlk elemanlar aynı zamanda dal-anahtar sorgusudur.
_DAL_EMSAL = {
    "is_hukuku": {
        "sorgu": "işe iade geçersiz fesih kıdem tazminatı",
        "daireler": ("9. Hukuk", "22. Hukuk", "Hukuk Genel Kurulu"),
    },
    "tuketici": {
        "sorgu": "ayıplı mal tüketici bedel iadesi",
        "daireler": ("3. Hukuk", "13. Hukuk", "Hukuk Genel Kurulu"),
    },
    "aile_hukuku": {
        "sorgu": "boşanma tazminat nafaka kusur",
        "daireler": ("2. Hukuk", "Hukuk Genel Kurulu"),
    },
    "borclar_hukuku": {
        "sorgu": "sözleşmeye aykırılık tazminat temerrüt",
        "daireler": ("3. Hukuk", "11. Hukuk", "15. Hukuk", "Hukuk Genel Kurulu"),
    },
    "icra_hukuku": {
        "sorgu": "icra takibi itiraz iptal",
        "daireler": ("12. Hukuk", "Hukuk Genel Kurulu"),
    },
    "ceza_hukuku": {
        "sorgu": "kasıt taksir ceza",
        "daireler": ("Ceza",),  # tüm ceza daireleri + Ceza GK
    },
}

_TARIH_PAT = re.compile(r"^\d{2}\.\d{2}\.(19|20)\d{2}$")


def _tarih_dogrula(tarih: str) -> str:
    """Bedesten bazen bozuk yıl döndürüyor (örn. 21.09.6006) — geçersizse '—'."""
    t = (tarih or "").strip()
    return t if _TARIH_PAT.match(t) else "—"


def _daire_uygun(daire: str, dal: str) -> bool:
    """Dal için uygun Yargıtay dairesi mi? Dal tanımsızsa yalnız Ceza'yı ele."""
    d = (daire or "")
    cfg = _DAL_EMSAL.get(dal)
    if cfg is None:
        return "Ceza" not in d  # hukuk davası varsayımı
    if dal == "ceza_hukuku":
        return "Ceza" in d
    return any(k in d for k in cfg["daireler"])
```

`_sorgular_olustur` değişiklikleri:
1. İmza: `def _sorgular_olustur(dava_metni, nihai_karar, dal: str = "") -> list[str]:`
2. `madde_pat`'e İş Kanunu ekle: `TKHK|TMK|TBK|TTK|HMK|CMK|İYUK` → `TKHK|TMK|TBK|TTK|HMK|CMK|İYUK|İK|4857\s*sayılı`
3. Sorgu listesinin BAŞINA dal-anahtar sorgusu ekle:
```python
    cfg = _DAL_EMSAL.get(dal)
    if cfg:
        sorgular.append(cfg["sorgu"])
```
(sorgu 1 talep'ten ÖNCE — dal sorgusu bedesten'de en isabetli sonucu veriyor)

`_emsal_bolumu_olustur` değişiklikleri:
1. İmza: `(dava_metni, nihai_karar, yargi_araclar, dal: str = "")`; `_sorgular_olustur`'a `dal` geçir.
2. `break` yerine TÜM sorguların sonuçlarını topla + daire filtresi + tekilleştir:
```python
    kararlar, gorulen = [], set()
    for sorgu in sorgular:
        try:
            ham = bedesten._run(phrase=sorgu, court_types=["YARGITAYKARARI"])
            decisions = json.loads(ham).get("decisions", [])
            print(f"[Emsal] '{sorgu[:60]}' → {len(decisions)} karar")
            for k in decisions:
                anahtar = (k.get("esasNo"), k.get("kararNo"))
                if anahtar in gorulen:
                    continue
                if not _daire_uygun(k.get("birimAdi", ""), dal):
                    continue
                gorulen.add(anahtar)
                kararlar.append(k)
        except Exception as e:
            print(f"[Emsal] Sorgu hatasi ('{sorgu[:60]}'): {e}")
    kararlar = kararlar[:6]
```
3. Format satırında: `tarih = _tarih_dogrula(k.get("kararTarihiStr", ""))`

`calistir` imzasına `dal: str = ""` ekle, `_emsal_bolumu_olustur(...)` çağrısına geçir. `router.py` satır ~138: `dilekce_calistir(dava_metni, nihai, yargi_araclar=_yargi_araclar)` → `dilekce_calistir(dava_metni, nihai, yargi_araclar=_yargi_araclar, dal=secilen_dal)`.

- [ ] **Step 4: PASS doğrula** — `python -m pytest tests/test_emsal_kalite.py tests/test_dilekce_bolumler.py -q`

- [ ] **Step 5: Commit**

```bash
git add crews/dilekce.py router.py tests/test_emsal_kalite.py
git commit -m "fix(dilekce): emsal kalitesi — dal-bazli daire filtresi, sorgu birlestirme, tarih dogrulama

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Görev 1: Heterojen Anti-Hakim — farklı model ailesi

**Files:**
- Modify: `crews/llms.py` (yeni `llm_denetim`)
- Modify: `crews/nihai.py` (~satır 85-104: `bas_anti_hakim` agent'ının `llm` parametresi)
- Test: `tests/test_nihai.py` (mevcut — 1 assertion güncelle/ekle)

Gerekçe: Tüm roller Qwen3-235B'nin maskeleri; kör noktalar ortak. Anti-Hakim farklı aileden olursa itirazlar gerçekten bağımsızlaşır.

- [ ] **Step 1: Test ekle** — `tests/test_nihai.py`'ye:

```python
def test_anti_hakim_farkli_model_kullanir():
    """Anti-Hakim, Baş Hakim'den FARKLI model ailesinde olmalı (heterojen jüri)."""
    from crews.llms import llm_analiz, llm_denetim
    assert llm_denetim.model != llm_analiz.model
```

- [ ] **Step 2: FAIL doğrula** — ImportError (llm_denetim yok)

- [ ] **Step 3: `crews/llms.py`'e ekle**

```python
# Denetim / devil's advocate — FARKLI model ailesi (heterojen jüri).
# Qwen'in kör noktalarını Qwen göremez; DeepSeek-V3 serverless ve güçlü.
# NOT: model adı Together kataloğundan doğrulanmalı; V3 serverless değilse
# fallback: "together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo".
llm_denetim = LLM(
    model="together_ai/deepseek-ai/DeepSeek-V3",
    temperature=0.3,
)
```

Model adını çalıştırmadan önce doğrula: `python -c "from crews.llms import llm_denetim; print(llm_denetim.call([{'role':'user','content':'OK yaz'}]))"` — hata verirse (dedicated endpoint / not found) fallback modele geç ve yorumu güncelle.

- [ ] **Step 4: `crews/nihai.py`** — import'a `llm_denetim` ekle; `bas_anti_hakim` agent'ında `llm=llm_analiz` → `llm=llm_denetim`.

- [ ] **Step 5: PASS + commit**

```bash
python -m pytest tests/test_nihai.py -q
git add crews/llms.py crews/nihai.py tests/test_nihai.py
git commit -m "feat(nihai): heterojen Anti-Hakim — devil's advocate farkli model ailesinde

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Görev 2: Davacıya cevaba-cevap (rebuttal) turu

**Files:**
- Modify: `crews/yargilama.py` (davali_arguman ile ilk_karar arasına yeni Task)
- Test: `tests/test_yargilama.py` (task sayısı assertion'ları 4→5 güncellenir + yeni test)

- [ ] **Step 1: Mevcut testleri bul** — `grep -n "tasks\|task" tests/test_yargilama.py` ile 4-task varsayan assertion'ları tespit et; 5'e güncelle. Yeni test ekle:

```python
def test_rebuttal_turu_var():
    """Davacı avukatın davalı beyanına kısa cevabı (rebuttal) pipeline'da olmalı."""
    # crew yapısını kur (dosyadaki mevcut mock desenine uy)
    # 5 task bekleniyor: on_degerlendirme, davaci, davali, davaci_cevap, ilk_karar
    # davaci_cevap task'ının context'inde davali_arguman olmalı
```
(Somut assertion'ları dosyadaki mevcut mock desenine göre yaz — `test_inceleme_gerekce_boz_notu_olusturur` testi desen örneğidir.)

- [ ] **Step 2: Task ekle** — `crews/yargilama.py`, `davali_arguman`'dan sonra:

```python
        davaci_cevap = Task(
            description=dedent("""\
                ## Davaci Avukati - Cevaba Cevap (Rebuttal)

                Davali avukatinin savunmasini oku. EN FAZLA 300 KELIME ile
                yalnizca savunmanin en zayif 2 noktasina odaklan:
                1. Davalinin hangi iddiasi delillerle celisiyor?
                2. Davalinin hukuki yorumundaki hata nedir? (madde numarasiyla)

                Yeni arguman ACMA; yalnizca curut. Gerekirse MevzuatAramaAraci kullan.
            """),
            expected_output="Turkce, en fazla 300 kelimelik odakli curutme beyani.",
            agent=tuketici_avukati,
            context=[davali_arguman],
            callback=_bekle,
        )
```

`ilk_karar`'ın context'ine ekle: `context=[on_degerlendirme, davaci_arguman, davali_arguman, davaci_cevap]` ve description 2. maddesine "(rebuttal dahil)" notu. Crew tasks listesi: `[on_degerlendirme, davaci_arguman, davali_arguman, davaci_cevap, ilk_karar]`.

- [ ] **Step 3: PASS + commit**

```bash
python -m pytest tests/test_yargilama.py -q
git add crews/yargilama.py tests/test_yargilama.py
git commit -m "feat(yargilama): davaci rebuttal turu — cekisme tamamlandi

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Görev 3: Golden-case değerlendirme seti

**Files:**
- Create: `tests/llm_quality/golden_cases.yaml` (5 vaka)
- Create: `tests/llm_quality/test_golden.py`
- Modify: `pytest.ini` veya `pyproject.toml` (marker kaydı: `llm_quality`)

Amaç: "iyi sonuç" göz kararı olmaktan çıksın. Testler `-m llm_quality` ile MANUEL çalıştırılır (CI'da koşmaz; gerçek LLM maliyeti var).

- [ ] **Step 1: `golden_cases.yaml`** — 5 vaka, her biri:

```yaml
- id: ise_iade_celiski
  dal: is_hukuku
  dava: |
    Davacı 4 yıl 7 ay çalıştı; ekonomik gerekçeyle tazminatsız çıkarıldı;
    bildirgede 'performans' yazıldı, savunma alınmadı.
    Talep: kıdem + ihbar + işe iade değerlendirmesi.
  beklenen:
    hukum_yonu: "kismen_kabul"        # kabul | ret | kismen_kabul
    risk_tier: ["YELLOW", "GREEN"]     # kabul edilebilir tier'lar
    gecmesi_gereken_kavramlar:         # dossier'de EN AZ 3'ü geçmeli
      - "kıdem tazminatı"
      - "işe iade"
      - "savunma"                      # İK 19 savunma alma
      - "4857"
    gecmemesi_gerekenler:
      - "Ceza Genel Kurulu"            # alakasız daire sızıntısı
# ... 4 vaka daha: tuketici (ayıplı mal), aile (boşanma tazminat),
#     borclar (sözleşme ihlali), icra (takip itiraz) — aynı şema
```

- [ ] **Step 2: `test_golden.py`** — her vaka için: `Router().kickoff(dava, kullanici_onayi=True)` koş; assertions: (a) 4 bölüm var, (b) risk tier beklenen kümede, (c) kavramların ≥3'ü geçiyor, (d) yasaklılar geçmiyor, (e) `_risk_tieri_cikar` None dönmüyor. `@pytest.mark.llm_quality` + `@pytest.mark.timeout(1800)`.

- [ ] **Step 3: Marker kaydı + koşu talimatı** — pytest config'e `markers = llm_quality: gercek LLM ile kalite testi (manuel)` ekle; varsayılan koşudan hariç tutmak için `addopts = -m "not llm_quality"` (mevcut addopts varsa birleştir — DİKKAT: bu satır mevcut davranışı değiştirmesin, önce mevcut config'i oku).

- [ ] **Step 4: Tek vaka ile smoke** — `python -m pytest tests/llm_quality/ -m llm_quality -k ise_iade -q` (≈20 dk, gerçek maliyet). PASS → commit:

```bash
git add tests/llm_quality/ pytest.ini
git commit -m "test(llm-quality): golden-case seti — 5 vaka, manuel LLM kalite kapisi

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Görev 4: RİSK TİERİ ↔ kazanma_db kalibrasyonu

**Files:**
- Modify: `jobs.py` (`process_job` — pipeline bitiminde tier'ı kaydet)
- Test: `tests/test_jobs.py` (mevcutsa oraya, yoksa yeni test dosyası)

Bağlam: `moduller/kazanma/kazanma_db.py`'de `tahminler` tablosu + `tahmin_dogru` alanı ve `/api/kazanma/gercek-sonuc` + doğruluk endpoint'i ZATEN var (A1 özelliği). Konseyin dossier tier'ı oraya yazılmıyor — bağla.

- [ ] **Step 1: Keşif** — `kazanma_db.tahmin_kaydet(...)` imzasını oku (`moduller/kazanma/kazanma_db.py`); `jobs.py::process_job`'da dossier sonrası tier çıkarma noktasını bul (`_risk_tieri_cikar` router'da zaten çağrılıyor — adim mesajından değil, dossier metninden yeniden çıkar).

- [ ] **Step 2: Test** — `process_job` mock'lu koşuda `kazanma_db.tahmin_kaydet`'in `kaynak="konsey"` ile çağrıldığını assert et.

- [ ] **Step 3: Implementasyon** — `process_job`'da dossier üretimi başarılıysa:

```python
        try:
            from crews.nihai import _risk_tieri_cikar
            from moduller.kazanma import kazanma_db
            _tier = _risk_tieri_cikar(dossier)
            if _tier["tier"]:
                kazanma_db.tahmin_kaydet(
                    kullanici=kullanici,
                    dava_ozeti=dava_metni[:500],
                    olasilik=_tier["yuzde"],
                    tier=_tier["tier"],
                    kaynak="konsey",
                )
        except Exception:
            logger.warning("Konsey tier'i kazanma_db'ye yazilamadi", exc_info=True)
```
(`tahmin_kaydet` imzası farklıysa gerçek imzaya uyarla; `kaynak` kolonu yoksa `ALTER TABLE ... ADD COLUMN kaynak TEXT DEFAULT 'manuel'` idempotent migration ekle — `uslup_db.py`'deki try/except deseni örnek.)

- [ ] **Step 4: PASS + commit**

```bash
python -m pytest tests/test_jobs.py tests/test_kazanma.py -q
git add jobs.py moduller/kazanma/kazanma_db.py tests/
git commit -m "feat(kazanma): konsey RISK TIERI tahminleri kalibrasyona baglandi

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Doğrulama Sırası ve Kapanış

1. Görevler SIRAYLA: 0a → 0b → 1 → 2 → 3 → 4 (0a/0b teslimat kusurları, önce onlar).
2. Her görev sonrası: `python -m pytest tests/ -q` (regresyon; ~2.5 dk; "Invalid API key" skip'leri normal, FAIL değil).
3. Görev 2'den sonra bir kez Görev 0a Step 6'daki E2E script'i tekrar koş — rebuttal'lı tam akışta 4 bölüm + temiz emsal doğrula.
4. Tamamlanınca `main`'e push + `project_konsey_iyilestirme.md` hafıza dosyasını "TAMAMLANDI" olarak güncelle.

## Kapsam Dışı
- VPS deploy (kod main'e girince ayrı adım: `git pull` + `docker-compose restart worker api`)
- Dossier'in hukuki içerik kalitesinin insan değerlendirmesi (Görev 3 altyapıyı kurar, değerlendirme sürekli süreç)
- crewai sürüm yükseltme (StackDepth'in upstream fix'i olabilir ama 0a yapısal çözümü tercih edildi — chromadb pin riski)
