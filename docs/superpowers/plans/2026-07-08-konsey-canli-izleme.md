# Konsey Canlı İzleme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dilekçe modülünde AI konseyinin (avukatlar + hakimler) argümanlarını üretim sırasında canlı akıtmak ve dosyayla birlikte kaydedip 5. sekmede tekrar izlenebilir kılmak.

**Architecture:** Her CrewAI Task bitince (`callback`) argüman metni ayrı bir Redis kanalına (`job:{id}:konsey`) yazılır; SSE `event: konsey` ile canlı akar, `GET /api/dava/{id}/konsey` ile sonradan okunur. Frontend duruşma düzeninde (role göre balonlar) gösterir. Mevcut ilerleme akışı (`adimlar`) hiç değişmez.

**Tech Stack:** CrewAI (Task callback), Python asyncio (thread→loop köprüsü `run_coroutine_threadsafe`), aioredis, FastAPI + sse-starlette, React 19 + Vite.

**Spec:** `docs/superpowers/specs/2026-07-08-konsey-canli-izleme-design.md`

**Ortam notu:** Backend pytest bu Mac'te YOK (postgres/redis/crewai kurulu değil). Backend test adımlarında `python3 -m pytest` dene; `No module named pytest` alırsan `python3 -m py_compile <dosyalar>` ile doğrula (gerçek testler VPS'te). Frontend vitest/tsc bu makinede çalışır.

---

## Dosya Haritası

| Dosya | İş |
|-------|-----|
| `crews/common.py` (değişir) | `konsey_yayinci(mesaj_callback, rol, ajan, deneme)` callback fabrikası |
| `crews/yargilama.py` (değişir) | `calistir(..., mesaj_callback=None, deneme=0)`; 5 Task callback'i |
| `crews/nihai.py` (değişir) | `calistir(..., mesaj_callback=None)`; 3 Task callback'i |
| `jobs.py` (değişir) | thread→loop konsey köprüsü + rpush + TTL; yargilama/nihai'ye bağla |
| `app.py` (değişir) | SSE'ye `event: konsey`; yeni `GET /api/dava/{id}/konsey` |
| `tests/test_konsey.py` (yeni) | `konsey_yayinci` birim testleri |
| `desktop/src/KonseyTartismasi.tsx` (yeni) | duruşma düzeni bileşeni (canlı + kayıtlı) |
| `desktop/src/DilekceSekmesi.tsx` (değişir) | canlı konsey + 5. sekme + /konsey fetch |
| `desktop/src/test/konsey.test.tsx` (yeni) | bileşen smoke |

---

### Task 1: crews/common.py — konsey_yayinci callback fabrikası (TDD)

**Files:**
- Modify: `crews/common.py`
- Test: `tests/test_konsey.py` (yeni)

- [ ] **Step 1: Failing testleri yaz** — `tests/test_konsey.py`:

```python
"""Konsey canlı izleme — konsey_yayinci callback fabrikası birim testleri."""
from crews.common import konsey_yayinci


class SahteOutput:
    """CrewAI TaskOutput taklidi — .raw taşır."""
    def __init__(self, raw):
        self.raw = raw


def test_yayinci_dogru_mesaj_uretir():
    kayit = []
    cb = konsey_yayinci(kayit.append, "davaci", "Davacı Avukatı")
    cb(SahteOutput("Müvekkilim ayıbı süresinde ihbar etmiştir."))
    assert len(kayit) == 1
    m = kayit[0]
    assert m["rol"] == "davaci"
    assert m["ajan"] == "Davacı Avukatı"
    assert m["icerik"] == "Müvekkilim ayıbı süresinde ihbar etmiştir."
    assert m["deneme"] == 0


def test_yayinci_deneme_numarasi_tasir():
    kayit = []
    cb = konsey_yayinci(kayit.append, "hakim", "İlk Derece Hakim", deneme=1)
    cb(SahteOutput("Ön değerlendirme."))
    assert kayit[0]["deneme"] == 1


def test_yayinci_raw_yoksa_str_fallback():
    kayit = []
    cb = konsey_yayinci(kayit.append, "anti", "Anti-Hakim")
    cb("düz metin çıktı")  # .raw yok
    assert kayit[0]["icerik"] == "düz metin çıktı"


def test_yayinci_callback_none_ise_sessiz():
    cb = konsey_yayinci(None, "davaci", "Davacı Avukatı")
    cb(SahteOutput("x"))  # patlamaMALI


def test_yayinci_callback_hatasi_yutulur():
    def patlayan(_):
        raise RuntimeError("redis yok")
    cb = konsey_yayinci(patlayan, "davali", "Davalı Avukatı")
    cb(SahteOutput("x"))  # istisna yukarı sızMAMALI
```

- [ ] **Step 2: FAIL doğrula**

Run: `python3 -m pytest tests/test_konsey.py -v`
Expected: FAIL — `ImportError: cannot import name 'konsey_yayinci'`.
Pytest yoksa bu adımı atla; Step 4'te py_compile.

- [ ] **Step 3: crews/common.py'ye fabrikayı ekle**

`crews/common.py` sonuna:
```python
import logging as _logging

_konsey_log = _logging.getLogger(__name__)


def konsey_yayinci(mesaj_callback, rol, ajan, deneme=0):
    """CrewAI Task `callback`'i döndürür: Task bitince argüman metnini yayınlar.

    mesaj_callback(dict) çağrılır: {rol, ajan, icerik, deneme}.
    mesaj_callback None ise sessizce geçer. Her istisna yutulur ve loglanır —
    pipeline ASLA düşmemeli (mevcut `bekle` no-op güvenlik felsefesi).
    """
    def _callback(task_output):
        if mesaj_callback is None:
            return
        try:
            icerik = getattr(task_output, "raw", None)
            if icerik is None:
                icerik = str(task_output)
            mesaj_callback({
                "rol": rol,
                "ajan": ajan,
                "icerik": icerik,
                "deneme": deneme,
            })
        except Exception:
            _konsey_log.warning("konsey mesajı yayınlanamadı: ajan=%s", ajan, exc_info=True)

    return _callback
```

- [ ] **Step 4: Testleri çalıştır / doğrula**

Run: `python3 -m pytest tests/test_konsey.py -v` → 5 PASS.
Pytest yoksa: `python3 -m py_compile crews/common.py tests/test_konsey.py`

- [ ] **Step 5: Commit**

```bash
git add crews/common.py tests/test_konsey.py
git commit -m "feat(konsey): konsey_yayinci callback fabrikası (Task çıktısını yayınlar)"
```
Trailer: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

---

### Task 2: crews/yargilama.py + nihai.py — Task callback'lerini bağla

**Files:**
- Modify: `crews/yargilama.py`, `crews/nihai.py`

- [ ] **Step 1: yargilama.py — import + imza**

`crews/yargilama.py` başındaki import satırına `konsey_yayinci` ekle:
```python
from crews.common import bekle as _bekle, yargi_mcp_baglanti as _yargi_mcp_baglanti, konsey_yayinci
```
`calistir(...)` imzasına iki parametre ekle (sonuna, varsayılan uyumlu):
```python
def calistir(
    dava_metni, ilk_derece_hakim_isim, kanunlar, dal="",
    yargi_araclar=None, mesaj_callback=None, deneme=0,
):
```
Not: Mevcut imzayı bozmadan, yeni parametreleri SONA ekle. Gerçek imzayı dosyadan oku ve `mesaj_callback=None, deneme=0`'ı mevcut parametrelerin sonuna yerleştir.

- [ ] **Step 2: yargilama.py — 5 Task callback'ini değiştir**

Şu eşlemeyle her `callback=_bekle`'yi değiştir (Task sırasına göre):
- ön değerlendirme (`on_degerlendirme`, agent=ilk_derece_hakim) → `callback=konsey_yayinci(mesaj_callback, "hakim", "İlk Derece Hakim", deneme)`
- davacı argüman (`davaci_arguman`, agent=tuketici_avukati) → `callback=konsey_yayinci(mesaj_callback, "davaci", "Davacı Avukatı", deneme)`
- davalı argüman (`davali_arguman`, agent=karsi_avukat) → `callback=konsey_yayinci(mesaj_callback, "davali", "Davalı Avukatı", deneme)`
- davacı cevap (`davaci_cevap`, agent=tuketici_avukati) → `callback=konsey_yayinci(mesaj_callback, "davaci", "Davacı Avukatı", deneme)`
- ilk karar (`ilk_karar`, agent=ilk_derece_hakim) → `callback=konsey_yayinci(mesaj_callback, "hakim", "İlk Derece Hakim", deneme)`

Not: `ilk_karar` Task'ı şu an `callback` taşımıyor olabilir — taşımıyorsa `callback=konsey_yayinci(...)` ekle. Her Task'ın agent'ını dosyadan doğrula, doğru role eşle.

- [ ] **Step 3: nihai.py — import + imza + 3 callback**

`crews/nihai.py` import satırına `konsey_yayinci` ekle (yargilama ile aynı biçim).
`calistir(...)` imzasına `mesaj_callback=None` ekle (sona).
3 Task callback'ini değiştir:
- taslak (`taslak_gorev`, agent=bas_hakim) → `callback=konsey_yayinci(mesaj_callback, "hakim", "Baş Hakim")`
- itiraz (`itiraz_gorev`, agent=bas_anti_hakim) → `callback=konsey_yayinci(mesaj_callback, "anti", "Anti-Hakim")`
- yanıt (`yanit_gorev`, agent=bas_hakim) → `callback=konsey_yayinci(mesaj_callback, "hakim", "Baş Hakim")`

- [ ] **Step 4: Sözdizimi doğrula**

Run: `python3 -m py_compile crews/yargilama.py crews/nihai.py`
Expected: sessiz. (Gerçek pipeline testi VPS'te.)

- [ ] **Step 5: Commit**

```bash
git add crews/yargilama.py crews/nihai.py
git commit -m "feat(konsey): yargılama + nihai Task callback'leri konsey_yayinci ile bağlandı"
```
Trailer: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

---

### Task 3: jobs.py + app.py — konsey kanalı (Redis köprü + SSE + endpoint)

**Files:**
- Modify: `jobs.py`, `app.py`

- [ ] **Step 1: jobs.py — thread→loop konsey köprüsü + yargilama/nihai'ye bağla**

`process_job` içinde `async def adim_ekle(...)` tanımının HEMEN ALTINA sync köprü ekle
(`r` ve `loop` bu kapsamda mevcut):
```python
    def _konsey_yaz(m):
        """Executor thread'inden çağrılır — async rpush'u ana loop'a köprüle."""
        try:
            asyncio.run_coroutine_threadsafe(
                r.rpush(f"job:{job_id}:konsey", json.dumps(m, ensure_ascii=False)),
                loop,
            )
        except Exception:
            logger.warning("konsey mesajı yazılamadı: job_id=%s", job_id, exc_info=True)
```

Yargılama executor closure'ında `_yargilama` çağrısına `mesaj_callback` + `deneme` geçir.
Mevcut:
```python
            def _kos_yargilama():
                _event_stack_temizle()
                return _yargilama(dava_metni, ilk_derece_hakim_isim, kanunlar, dal=_dal)
```
Şu hale getir (deneme döngü değişkeni; closure'a sabitlemek için _deneme):
```python
            _deneme = deneme
            def _kos_yargilama():
                _event_stack_temizle()
                return _yargilama(dava_metni, ilk_derece_hakim_isim, kanunlar, dal=_dal,
                                  mesaj_callback=_konsey_yaz, deneme=_deneme)
```

Nihai executor closure'ında `_nihai` çağrısına `mesaj_callback` geçir:
```python
        def _kos_nihai():
            _event_stack_temizle()
            return _nihai(_karar_final, mesaj_callback=_konsey_yaz)
```

- [ ] **Step 2: jobs.py — konsey listesine TTL**

Başarı bloğunda `adimlar` TTL satırının yanına ekle (line ~200):
```python
        await r.expire(f"job:{job_id}:konsey", JOB_TTL_BASARILI)
```
Hata bloğunda `adimlar` TTL satırının yanına ekle (line ~215):
```python
        await r.expire(f"job:{job_id}:konsey", JOB_TTL_HATA)
```

- [ ] **Step 3: py_compile**

Run: `python3 -m py_compile jobs.py`
Expected: sessiz.

- [ ] **Step 4: app.py — SSE'ye konsey eventi**

`/api/dava/{job_id}/events` içindeki `generator()`'da `gonderilen = 0` satırının yanına
ikinci sayaç ekle ve döngüde konsey listesini de oku:
```python
    async def generator():
        gonderilen = 0
        gonderilen_konsey = 0
        while True:
            if await request.is_disconnected():
                return

            adimlar = await r.lrange(f"job:{job_id}:adimlar", gonderilen, -1)
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            konsey = await r.lrange(f"job:{job_id}:konsey", gonderilen_konsey, -1)
            for k in konsey:
                yield {"event": "konsey", "data": k}
                gonderilen_konsey += 1

            durum = await r.hget(f"job:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Dava bulunamadı"}
                return
            if durum != "isleniyor":
                # Son konsey mesajları kaçmasın — bir kez daha oku
                konsey = await r.lrange(f"job:{job_id}:konsey", gonderilen_konsey, -1)
                for k in konsey:
                    yield {"event": "konsey", "data": k}
                    gonderilen_konsey += 1
                yield {"event": "bitti", "data": durum}
                return

            await asyncio.sleep(1)
```

- [ ] **Step 5: app.py — GET /api/dava/{id}/konsey**

`/api/dava/{job_id}` (dava_durumu) endpoint'inin HEMEN ÜSTÜNE ekle:
```python
@app.get("/api/dava/{job_id}/konsey")
async def dava_konsey(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Kaydedilmiş konsey tartışması mesajlarını dizi olarak döner."""
    r = request.app.state.redis
    job_kullanici = await r.hget(f"job:{job_id}", "kullanici")
    if job_kullanici is None:
        raise HTTPException(status_code=404, detail="Dava bulunamadı.")
    _sahiplik_dogrula(
        job_kullanici if isinstance(job_kullanici, str) else job_kullanici.decode(),
        kullanici, job_id,
    )
    ham = await r.lrange(f"job:{job_id}:konsey", 0, -1)
    mesajlar = []
    for x in ham:
        try:
            mesajlar.append(json.loads(x))
        except Exception:
            continue
    return mesajlar
```
Not: `json`, `HTTPException`, `_sahiplik_dogrula`, `require_auth`, `Request`, `Depends` app.py'de zaten import'lu — grep ile doğrula, yeni import ekleme.

- [ ] **Step 6: py_compile**

Run: `python3 -m py_compile app.py jobs.py`
Expected: sessiz.

- [ ] **Step 7: Commit**

```bash
git add jobs.py app.py
git commit -m "feat(konsey): Redis konsey kanalı + SSE event + /konsey endpoint"
```
Trailer: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

---

### Task 4: KonseyTartismasi.tsx — duruşma düzeni bileşeni (vitest)

**Files:**
- Create: `desktop/src/KonseyTartismasi.tsx`
- Test: `desktop/src/test/konsey.test.tsx`

- [ ] **Step 1: Failing smoke testini yaz** — `desktop/src/test/konsey.test.tsx`:

```tsx
/**
 * konsey.test.tsx — KonseyTartismasi smoke testleri
 */
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import KonseyTartismasi from "../KonseyTartismasi";

const MESAJLAR = [
    { rol: "hakim",  ajan: "İlk Derece Hakim", icerik: "Ön değerlendirme metni.", deneme: 0 },
    { rol: "davaci", ajan: "Davacı Avukatı",   icerik: "İddia metni.",            deneme: 0 },
    { rol: "davali", ajan: "Davalı Avukatı",   icerik: "Savunma metni.",          deneme: 0 },
    { rol: "anti",   ajan: "Anti-Hakim",       icerik: "İtiraz metni.",           deneme: 0 },
];

describe("KonseyTartismasi", () => {
    it("boş listede boş-durum mesajı gösterir", () => {
        render(<KonseyTartismasi mesajlar={[]} canli={false} />);
        expect(screen.getByText(/tartışma kaydı bulunmuyor/i)).toBeInTheDocument();
    });

    it("mesajları ajan adı + içerikle render eder", () => {
        render(<KonseyTartismasi mesajlar={MESAJLAR} canli={false} />);
        expect(screen.getByText("İlk Derece Hakim")).toBeInTheDocument();
        expect(screen.getByText("İddia metni.")).toBeInTheDocument();
        expect(screen.getByText("Anti-Hakim")).toBeInTheDocument();
    });

    it("canlı modda 'yazıyor' göstergesini gösterir", () => {
        render(<KonseyTartismasi mesajlar={MESAJLAR} canli={true} yazan="Davacı Avukatı" />);
        expect(screen.getByText(/Davacı Avukatı yazıyor/i)).toBeInTheDocument();
    });
});
```

- [ ] **Step 2: FAIL doğrula**

Run: `cd desktop && npx vitest run src/test/konsey.test.tsx`
Expected: FAIL — `Cannot find module '../KonseyTartismasi'`.

- [ ] **Step 3: KonseyTartismasi.tsx'i yaz**

```tsx
/**
 * KonseyTartismasi.tsx — Konseyin (avukatlar + hakimler) tartışmasını
 * duruşma düzeninde gösterir. Hem canlı (üretim sırasında) hem kayıtlı
 * (5. sekme) modda aynı render.
 *
 * rol → hizalama: davaci sol, davali sağ, hakim/anti tam genişlik (anti vurgulu).
 */
import { useEffect, useRef } from "react";

export interface KonseyMesaji {
    rol: "hakim" | "davaci" | "davali" | "anti" | string;
    ajan: string;
    icerik: string;
    deneme?: number;
}

interface Props {
    mesajlar: KonseyMesaji[];
    canli: boolean;
    yazan?: string | null;
}

const ROL_STIL: Record<string, { hiza: "sol" | "sag" | "orta"; renk: string; bg: string }> = {
    davaci: { hiza: "sol",  renk: "var(--blue)",    bg: "var(--blue-surface)" },
    davali: { hiza: "sag",  renk: "var(--gold)",    bg: "var(--warn-bg)" },
    hakim:  { hiza: "orta", renk: "var(--silver)",  bg: "var(--surface-2)" },
    anti:   { hiza: "orta", renk: "var(--error-text)", bg: "var(--error-bg)" },
};

export default function KonseyTartismasi({ mesajlar, canli, yazan }: Props) {
    const sonRef = useRef<HTMLDivElement | null>(null);

    // Canlı modda yeni mesaj gelince otomatik alta kaydır
    useEffect(() => {
        if (canli && sonRef.current) sonRef.current.scrollIntoView({ behavior: "smooth" });
    }, [mesajlar.length, canli, yazan]);

    if (mesajlar.length === 0 && !canli) {
        return (
            <div style={{ color: "var(--muted)", fontSize: "0.9rem", textAlign: "center", padding: "40px 0" }}>
                Bu dava için tartışma kaydı bulunmuyor.
            </div>
        );
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: 12, padding: "8px 4px" }}>
            {canli && (
                <div style={{ textAlign: "center", fontSize: "0.72rem", color: "var(--gold)", letterSpacing: "0.08em" }}>
                    KONSEY TARTIŞMASI · canlı ●
                </div>
            )}
            {mesajlar.map((m, i) => {
                const stil = ROL_STIL[m.rol] ?? ROL_STIL.hakim;
                const kenar =
                    stil.hiza === "sol"  ? { alignSelf: "flex-start", maxWidth: "78%" } :
                    stil.hiza === "sag"  ? { alignSelf: "flex-end",   maxWidth: "78%" } :
                                           { alignSelf: "stretch",    maxWidth: "100%" };
                return (
                    <div key={i} style={{ ...kenar, display: "flex", flexDirection: "column", gap: 4 }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 8,
                                      justifyContent: stil.hiza === "sag" ? "flex-end" : "flex-start" }}>
                            <span style={{ fontSize: "0.78rem", fontWeight: 700, color: stil.renk }}>{m.ajan}</span>
                            {m.deneme ? (
                                <span style={{ fontSize: "0.66rem", color: "var(--muted)" }}>· {m.deneme + 1}. tur</span>
                            ) : null}
                        </div>
                        <div style={{
                            background: stil.bg, border: `1px solid ${stil.renk}`, borderRadius: 10,
                            padding: "10px 14px", color: "var(--text)", fontSize: "0.85rem",
                            lineHeight: 1.6, whiteSpace: "pre-wrap", wordBreak: "break-word",
                        }}>
                            {m.icerik}
                        </div>
                    </div>
                );
            })}
            {canli && yazan && (
                <div style={{ color: "var(--muted)", fontSize: "0.8rem", fontStyle: "italic", padding: "4px 2px" }}>
                    ✍️ {yazan} yazıyor…
                </div>
            )}
            <div ref={sonRef} />
        </div>
    );
}
```

- [ ] **Step 4: Testleri çalıştır**

Run: `cd desktop && npx vitest run src/test/konsey.test.tsx`
Expected: 3 PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/KonseyTartismasi.tsx desktop/src/test/konsey.test.tsx
git commit -m "feat(web): KonseyTartismasi duruşma-düzeni bileşeni"
```
Trailer: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

---

### Task 5: DilekceSekmesi.tsx — canlı konsey + 5. sekme entegrasyonu

**Files:**
- Modify: `desktop/src/DilekceSekmesi.tsx`

- [ ] **Step 1: import + state + tip**

Dosya başındaki importlara ekle:
```tsx
import KonseyTartismasi, { KonseyMesaji } from "./KonseyTartismasi";
```
`aktifSonuc` state tipini genişlet (mevcut `useState<keyof Bolumler>("analiz")`):
```tsx
    const [aktifSonuc, setAktifSonuc] = useState<keyof Bolumler | "konsey">("analiz");
```
Yeni state'ler (`bolumler` state'inin yanına):
```tsx
    const [konsey, setKonsey] = useState<KonseyMesaji[]>([]);
    const [yazan, setYazan] = useState<string | null>(null);
```

- [ ] **Step 2: SSE — konsey eventini dinle**

`baslaSse` içinde `es.addEventListener("adim", ...)` bloğunun yanına ekle:
```tsx
        es.addEventListener("konsey", (e) => {
            try {
                const m = JSON.parse((e as MessageEvent).data) as KonseyMesaji;
                setKonsey(prev => [...prev, m]);
                setYazan(null);
            } catch { /* yut */ }
        });
```
Ayrıca `adim` listener'ında (ilerleme mesajı) `setYazan` ipucu güncellemesi opsiyonel —
v1'de dokunma; `yazan` yalnızca konsey mesajı gelene kadar null kalır.

- [ ] **Step 3: Yeni analiz başlarken konsey'i sıfırla**

`baslat` (form gönderme) fonksiyonunda, `setBolumler(null)` yapılan yerde (mevcut sıfırlama)
yanına ekle:
```tsx
        setKonsey([]);
        setYazan(null);
```
(Grep: `setBolumler(null)` — o satırın yanına ekle.)

- [ ] **Step 4: Üretim sırasında canlı konsey göster**

`durum === "isleniyor"` (işleniyor) render bloğunu bul (ilerleme çubuğu/mesajı gösterilen yer).
Mevcut `ilerleme` göstergesinin ALTINA konseyi ekle:
```tsx
            {konsey.length > 0 && (
                <div style={{ marginTop: "1rem", maxHeight: 420, overflowY: "auto",
                              background: "var(--bg-1)", border: "1px solid var(--border-silver)",
                              borderRadius: 10, padding: "8px 10px" }}>
                    <KonseyTartismasi mesajlar={konsey} canli yazan={yazan} />
                </div>
            )}
```
Not: `durum` değişkeninin "işleniyor" değeri kodda ne ise ona göre yerleştir (grep `durum ===`).

- [ ] **Step 5: Tamamlanınca konsey'i /konsey'den çek**

`yukleBolumler(job_id)` fonksiyonunun İÇİNDE, bölümler set edildikten sonra konseyi de çek
(canlı akışta kaçan mesajlar için kesin kaynak):
```tsx
    async function yukleBolumler(job_id: string) {
        try {
            const res = await fetch(`${API_BASE}/api/dava/${job_id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const data = await res.json();
            setBolumler((data.bolumler ?? {}) as Bolumler);
            setDurum("tamamlandi");
            // Konsey transkriptini kesin kaynaktan çek
            try {
                const kr = await fetch(`${API_BASE}/api/dava/${job_id}/konsey`, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                if (kr.ok) setKonsey(await kr.json());
            } catch { /* yut — canlı akış zaten var */ }
        } catch {
            setDurum("hata");
            setHata("Sonuç yüklenemedi.");
        }
    }
```

- [ ] **Step 6: 5. sekme butonu**

Sonuç sekmesi render'ında (`SONUC_SEKMELER.map(...)`) hemen SONRASINA 5. sekme butonu ekle:
```tsx
                {SONUC_SEKMELER.map(({ key, label }) => (
                    /* ...mevcut buton... */
                ))}
                <button
                    onClick={() => { setAktifSonuc("konsey"); setEditMod(false); goster("Konsey Tartışması", "AI konseyinin argümanları"); }}
                    style={{
                        padding: "0.5rem 1rem", background: "transparent", border: "none",
                        borderBottom: aktifSonuc === "konsey" ? "2px solid var(--gold)" : "2px solid transparent",
                        color: aktifSonuc === "konsey" ? "var(--gold)" : "var(--muted)",
                        fontFamily: "Georgia, serif", fontWeight: aktifSonuc === "konsey" ? 600 : 400,
                        cursor: "pointer",
                    }}
                >
                    Konsey Tartışması
                </button>
```
Not: Buton stilini mevcut `SONUC_SEKMELER` butonunun stiliyle birebir eşle (dosyadan kopyala; yukarıdaki yalnızca iskelet). `setEditMod`/`goster` mevcutsa kullan, yoksa çıkar.

- [ ] **Step 7: 5. sekme içeriği**

Sonuç içerik render bloğunda (nerede `aktifSonuc === "analiz"` vb. içerik gösteriliyorsa),
konsey dalını ekle:
```tsx
            {aktifSonuc === "konsey" && (
                <div style={{ maxHeight: 520, overflowY: "auto" }}>
                    <KonseyTartismasi mesajlar={konsey} canli={false} />
                </div>
            )}
```
Ayrıca: `aktifSonuc === "konsey"` iken metin editörü / araç çubuğu (Kopyala/Düzenle/Anti-Hakim/HMK...)
GÖSTERİLMEMELİ (bunlar Bolumler metnine özel). O toolbar'ın render koşuluna `aktifSonuc !== "konsey"`
ekle (grep: toolbar'ın göründüğü koşul; örn. `{bolumler && (` → `{bolumler && aktifSonuc !== "konsey" && (`).

- [ ] **Step 8: Doğrula**

Run: `cd desktop && npx vitest run` → tüm testler PASS (yeni konsey.test dahil, mevcut dilekce.test kırılmamalı).
Run: `cd desktop && npx tsc --noEmit 2>&1 | wc -l` → 872 (yeni tip hatası yok; artıyorsa düzelt).

- [ ] **Step 9: Commit**

```bash
git add desktop/src/DilekceSekmesi.tsx
git commit -m "feat(web): dilekçe modülüne canlı konsey akışı + Konsey Tartışması sekmesi"
```
Trailer: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

---

## Deploy Sonrası Manuel Doğrulama (VPS)
1. `pytest tests/test_konsey.py -v` gerçek ortamda.
2. Gerçek bir dava oluştur → üretim sırasında konsey balonlarının canlı aktığını izle
   (Davacı sol, Davalı sağ, Hakim/Anti-Hakim tam genişlik).
3. Tamamlanınca 5. "Konsey Tartışması" sekmesinin transkripti gösterdiğini doğrula.
4. BOZ döngüsü tetiklenen bir davada "2. tur" etiketlerinin göründüğünü kontrol et.
5. Yerelde (stub): `dev_login_stub.py`'ye konsey mesajları eklenmediği için canlı akış
   görünmez; yalnızca gerçek backend'de test edilir (isteğe bağlı: stub'a sahte konsey
   SSE'si eklenebilir, kapsam dışı).
