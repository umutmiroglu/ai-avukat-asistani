# Arabuluculuk Asistanı Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Avukatın zorunlu arabuluculuk başvurusunu, müzakere stratejisini ve anlaşma tutanak taslağını 10 dakikada hazırlamasını sağla. Türkiye'de tüm ticari/iş/tüketici davalarında zorunlu ön şart — yıllık 1M+ başvuru. Hiçbir rakipte (Lexpera, LexChat, Apilex) yok.

**Architecture:** Mevcut `dilekce.py` crew'u fork edilerek `arabuluculuk.py` oluşturulur. FastAPI'ye 2 endpoint eklenir. Desktop'ta yeni sekme veya DilekceSekmesi içine tab olarak eklenir.

**Tech Stack:** CrewAI, Together AI Llama 3.3-70B (llm_analiz), FastAPI, ARQ job queue, SSE

---

## Dosya Haritası

| Dosya | İşlem | Ne değişiyor |
|-------|-------|-------------|
| `crews/arabuluculuk.py` | Create | Arabuluculuk crew — 3 task: başvuru + strateji + tutanak |
| `app.py` | Modify | `POST /api/arabuluculuk` + `GET /api/arabuluculuk/{job_id}` endpoint |
| `jobs.py` | Modify | `process_arabuluculuk()` ARQ worker fonksiyonu |
| `desktop/src/ArabuluculukSekmesi.tsx` | Create | Form + SSE ilerleme + 3 sekme sonuç |
| `desktop/src/Dashboard.tsx` | Modify | Arabuluculuk sekmesini menüye ekle |
| `tests/test_arabuluculuk.py` | Create | Backend + endpoint testleri |

---

### Task 1: crews/arabuluculuk.py — Crew Oluştur

**Files:**
- Create: `crews/arabuluculuk.py`
- Test: `tests/test_arabuluculuk.py`

- [ ] **Adım 1: Failing test yaz**

```python
# tests/test_arabuluculuk.py
import pytest
from unittest.mock import MagicMock, patch


def test_arabuluculuk_modulu_yuklenebilir():
    """crews/arabuluculuk.py import edilebilmeli."""
    with patch("crews.arabuluculuk.LLM", MagicMock()), \
         patch("crews.arabuluculuk.Agent", MagicMock()), \
         patch("crews.arabuluculuk.Task", MagicMock()), \
         patch("crews.arabuluculuk.Crew", MagicMock()):
        import crews.arabuluculuk
        assert hasattr(crews.arabuluculuk, "calistir")


def test_arabuluculuk_calistir_string_doner():
    """calistir() fonksiyonu string dönmeli."""
    mock_crew = MagicMock()
    mock_crew.kickoff.return_value = MagicMock()

    mock_task1 = MagicMock()
    mock_task1.output.raw = "## ARABULUCULUK BAŞVURUSU\nTest başvuru metni"
    mock_task2 = MagicMock()
    mock_task2.output.raw = "## MÜZAKERe STRATEJİSİ\nTest strateji"
    mock_task3 = MagicMock()
    mock_task3.output.raw = "## ANLAŞMA TUTANAĞI TASLAĞI\nTest tutanak"

    mock_crew.tasks = [mock_task1, mock_task2, mock_task3]

    with patch("crews.arabuluculuk.LLM", MagicMock()), \
         patch("crews.arabuluculuk.Agent", MagicMock()), \
         patch("crews.arabuluculuk.Task", MagicMock()), \
         patch("crews.arabuluculuk.Crew", return_value=mock_crew):
        import crews.arabuluculuk as arb
        sonuc = arb.calistir(
            taraf1="Ali Yılmaz",
            taraf2="Veli Demir A.Ş.",
            anlasmazlik="Mal bedeli ödenmedi, 50.000 TRY alacak var",
            dal="ticaret",
        )
        assert isinstance(sonuc, str)
        assert len(sonuc) > 10
```

- [ ] **Adım 2: Testleri çalıştır, fail gördüğünü doğrula**

```bash
pytest tests/test_arabuluculuk.py::test_arabuluculuk_modulu_yuklenebilir -v
```

Beklenen: `ModuleNotFoundError: No module named 'crews.arabuluculuk'`

- [ ] **Adım 3: crews/arabuluculuk.py oluştur**

```python
"""
arabuluculuk.py — Zorunlu Arabuluculuk Crew

3 task, 1 uzman agent:
  1. basvuru_gorevi   → Arabuluculuk Kanunu md.18/A uyumlu başvuru formu
  2. strateji_gorevi  → Müzakere stratejisi ve BATNA analizi
  3. tutanak_gorevi   → Olası anlaşma tutanak taslağı
"""
from crewai import Agent, Crew, Process, Task

from crews.llms import llm_analiz


def _bekle():
    pass  # Together AI'da rate limit yok


def calistir(
    taraf1: str,
    taraf2: str,
    anlasmazlik: str,
    dal: str = "ticaret",
    adim_callback=None,
) -> str:
    """
    Arabuluculuk sürecini yürütür.

    Args:
        taraf1: Başvurucu taraf (avukatın müvekkili)
        taraf2: Karşı taraf
        anlasmazlik: Anlaşmazlık konusu ve talep miktarı
        dal: Hukuk dalı (ticaret/is/tuketici)
        adim_callback: Opsiyonel ilerleme callback'i

    Returns:
        3 bölümlü arabuluculuk dossieri (başvuru + strateji + tutanak)
    """

    def _bildir(mesaj: str):
        if adim_callback:
            adim_callback(mesaj)

    # ── Agent ────────────────────────────────────────────────────────────────
    uzman = Agent(
        role="Arabuluculuk Uzmanı",
        goal=(
            "Taraflar arasındaki hukuki anlaşmazlığı arabuluculuk süreciyle "
            "etkin biçimde çözmek için gerekli belgeleri ve stratejiyi hazırla."
        ),
        backstory=(
            "On yıllık deneyime sahip bir arabuluculuk uzmanısın. "
            "Arabuluculuk Kanunu, HMK ve ilgili yönetmeliklere hakimsin. "
            "Tarafların çıkarlarını dengeli analiz ederek kalıcı çözümler üretirsin."
        ),
        llm=llm_analiz,
        allow_delegation=False,
        verbose=True,
    )

    # ── Tasks ─────────────────────────────────────────────────────────────────
    _bildir("Arabuluculuk başvurusu hazırlanıyor...")

    basvuru_gorevi = Task(
        description=f"""
        Arabuluculuk Kanunu md.18/A ve ilgili yönetmelik formatına uygun
        resmi arabuluculuk başvurusu hazırla.

        TARAF BİLGİLERİ:
        Başvurucu: {taraf1}
        Karşı Taraf: {taraf2}
        Hukuk Dalı: {dal}

        ANLAŞMAZLIK KONUSU:
        {anlasmazlik}

        Başvuruda şunlar bulunmalı:
        - Taraf bilgileri (ad-soyad/ünvan, adres)
        - Anlaşmazlık konusunun özeti
        - Talep edilen tutar veya konu
        - İlgili hukuki dayanak (kanun maddeleri)
        - Arabuluculuğa başvurma zorunluluğunun dayanağı
        - Uygun arabuluculuk merkezi önerisi

        Başlık: ## ARABULUCULUK BAŞVURUSU
        """,
        expected_output=(
            "Arabuluculuk Kanunu formatında eksiksiz başvuru metni. "
            "Mahkemeye veya arabuluculuk merkezine doğrudan sunulabilir düzeyde."
        ),
        agent=uzman,
    )

    _bekle()
    _bildir("Müzakere stratejisi oluşturuluyor...")

    strateji_gorevi = Task(
        description=f"""
        {taraf1} adına kapsamlı bir müzakere stratejisi hazırla.

        Anlaşmazlık: {anlasmazlik}
        Karşı Taraf: {taraf2}
        Hukuk Dalı: {dal}

        Strateji şunları içermeli:
        1. BATNA (En İyi Alternatif Müzakere Anlaşması) analizi
        2. Müvekkil açısından kabul edilebilir minimum çözüm
        3. Karşı tarafın muhtemel tutumu ve zayıf noktaları
        4. Önerilen açılış teklifi ve taviz sırası
        5. Arabuluculuk seansında dikkat edilecek noktalar
        6. Anlaşmazlığın çözülmemesi durumunda alternatif yollar

        Başlık: ## MÜZAKERE STRATEJİSİ
        """,
        expected_output=(
            "Avukata rehberlik edecek detaylı müzakere stratejisi. "
            "Pratik, uygulanabilir adımlar içermeli."
        ),
        agent=uzman,
        context=[basvuru_gorevi],
    )

    _bekle()
    _bildir("Anlaşma tutanak taslağı hazırlanıyor...")

    tutanak_gorevi = Task(
        description=f"""
        Tarafların anlaşmaya varması durumunda imzalanacak arabuluculuk
        anlaşma tutanağının taslağını hazırla.

        Taraflar: {taraf1} — {taraf2}
        Anlaşmazlık: {anlasmazlik}

        Tutanak şunları içermeli:
        - Taraf bilgileri ve imza blokları
        - Anlaşılan ödeme miktarı/koşulları (yer tutucu ile)
        - Ödeme takvimi (varsa)
        - Karşılıklı feragat hükmü
        - Gizlilik maddesi
        - İcra edilebilirlik şerhi (Arabuluculuk Kanunu md.18 uyarınca)
        - Tarih ve imza alanları

        Başlık: ## ANLAŞMA TUTANAĞI TASLAĞI

        UYARI: Bu taslak hukuki tavsiye değildir. Avukat kontrolü zorunludur.
        """,
        expected_output=(
            "İcra edilebilir nitelikte arabuluculuk anlaşma tutanağı taslağı. "
            "Boş bırakılan yerler [TUTAR], [TARİH] formatında işaretlenmeli."
        ),
        agent=uzman,
        context=[basvuru_gorevi, strateji_gorevi],
    )

    # ── Crew ──────────────────────────────────────────────────────────────────
    crew = Crew(
        agents=[uzman],
        tasks=[basvuru_gorevi, strateji_gorevi, tutanak_gorevi],
        process=Process.sequential,
        verbose=False,
    )

    _bildir("Arabuluculuk dossieri tamamlanıyor...")
    crew.kickoff()

    bolumler = []
    for gorev in crew.tasks:
        if gorev.output and gorev.output.raw:
            bolumler.append(gorev.output.raw.strip())

    return "\n\n---\n\n".join(bolumler)
```

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_arabuluculuk.py -v
```

Beklenen: 2 PASSED

- [ ] **Adım 5: Commit**

```bash
git add crews/arabuluculuk.py tests/test_arabuluculuk.py
git commit -m "feat: crews/arabuluculuk.py - 3 task arabuluculuk crew"
```

---

### Task 2: app.py — API Endpoint'leri

**Files:**
- Modify: `app.py`
- Modify: `jobs.py`
- Test: `tests/test_arabuluculuk.py`

- [ ] **Adım 1: Pydantic model ve endpoint testleri yaz**

```python
# tests/test_arabuluculuk.py dosyasına ekle:
from fastapi.testclient import TestClient


def test_arabuluculuk_endpoint_auth_zorunlu():
    """Auth olmadan 401 döndürmeli."""
    from app import app
    client = TestClient(app)
    r = client.post("/api/arabuluculuk", json={
        "taraf1": "Ali", "taraf2": "Veli", "anlasmazlik": "Alacak"
    })
    assert r.status_code == 401


def test_arabuluculuk_endpoint_bos_alan_400():
    """Boş anlasmazlik alanı 400 döndürmeli."""
    from app import app
    import auth as _auth
    client = TestClient(app)

    with patch.object(_auth, "require_auth", return_value="testuser"):
        r = client.post("/api/arabuluculuk", json={
            "taraf1": "Ali", "taraf2": "Veli", "anlasmazlik": ""
        })
        assert r.status_code == 400


def test_arabuluculuk_endpoint_job_id_doner():
    """Geçerli istek job_id döndürmeli."""
    from app import app
    import auth as _auth
    client = TestClient(app)

    with patch.object(_auth, "require_auth", return_value="testuser"), \
         patch("app.arq_pool") as mock_arq:
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock())
        r = client.post("/api/arabuluculuk", json={
            "taraf1": "Ali Yılmaz",
            "taraf2": "Veli Demir A.Ş.",
            "anlasmazlik": "50.000 TRY mal bedeli alacağı",
            "dal": "ticaret",
        })
        assert r.status_code == 202
        assert "job_id" in r.json()
```

- [ ] **Adım 2: app.py'ye Pydantic model ve endpointleri ekle**

`app.py` içinde mevcut `DavaGirdi` class'ının yanına ekle:

```python
class ArabuluculukGirdi(BaseModel):
    taraf1: str
    taraf2: str
    anlasmazlik: str
    dal: str = "ticaret"


@app.post("/api/arabuluculuk", status_code=202)
async def yeni_arabuluculuk(
    girdi: ArabuluculukGirdi,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    """Arabuluculuk dossieri başlatır."""
    if not girdi.taraf1.strip() or not girdi.anlasmazlik.strip():
        return JSONResponse(
            status_code=400,
            content={"hata": "Taraf1 ve anlaşmazlık alanları zorunludur."},
        )

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(
        f"arb:{job_id}",
        mapping={
            "durum": "isleniyor",
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "sonuc": "",
            "hata": "",
        },
    )
    await r.expire(f"arb:{job_id}", 86400 * 7)

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job(
        "process_arabuluculuk",
        job_id,
        girdi.taraf1,
        girdi.taraf2,
        girdi.anlasmazlik,
        girdi.dal,
    )
    return {"job_id": job_id}


@app.get("/api/arabuluculuk/{job_id}")
async def arabuluculuk_durum(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Arabuluculuk job durumunu döner."""
    r = request.app.state.redis
    veri = await r.hgetall(f"arb:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="Job bulunamadı.")
    return {k.decode(): v.decode() for k, v in veri.items()}
```

- [ ] **Adım 3: jobs.py'ye process_arabuluculuk ekle**

```python
# jobs.py içinde process_job'un altına ekle:
async def process_arabuluculuk(
    ctx,
    job_id: str,
    taraf1: str,
    taraf2: str,
    anlasmazlik: str,
    dal: str,
):
    """ARQ worker: arabuluculuk crew'unu çalıştırır."""
    import redis as sync_redis
    r_sync = sync_redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)

    loop = asyncio.get_event_loop()
    try:
        from crews.arabuluculuk import calistir

        def _adim(mesaj):
            r_sync.rpush(f"arb:{job_id}:adimlar", mesaj)

        sonuc = await loop.run_in_executor(
            None,
            lambda: calistir(
                taraf1=taraf1,
                taraf2=taraf2,
                anlasmazlik=anlasmazlik,
                dal=dal,
                adim_callback=_adim,
            ),
        )

        r_sync.hset(f"arb:{job_id}", mapping={
            "durum": "tamamlandi",
            "sonuc": sonuc,
            "bitis": datetime.now(timezone.utc).isoformat(),
        })
        r_sync.expire(f"arb:{job_id}", 86400 * 7)

    except Exception as e:
        logger.exception("process_arabuluculuk basarisiz: job_id=%s", job_id)
        r_sync.hset(f"arb:{job_id}", mapping={
            "durum": "hata",
            "hata": str(e),
            "bitis": datetime.now(timezone.utc).isoformat(),
        })
        r_sync.expire(f"arb:{job_id}", 86400 * 7)
```

`WorkerSettings.functions` listesine `process_arabuluculuk` ekle.

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_arabuluculuk.py -v
```

- [ ] **Adım 5: Commit**

```bash
git add app.py jobs.py tests/test_arabuluculuk.py
git commit -m "feat: arabuluculuk API endpoint ve ARQ worker"
```

---

### Task 3: Desktop — ArabuluculukSekmesi.tsx

**Files:**
- Create: `desktop/src/ArabuluculukSekmesi.tsx`
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Adım 1: ArabuluculukSekmesi.tsx oluştur**

```tsx
// desktop/src/ArabuluculukSekmesi.tsx
import { useState } from "react";
import { API_BASE } from "./AuthContext";

type Bolum = "basvuru" | "strateji" | "tutanak";

export default function ArabuluculukSekmesi({ token }: { token: string }) {
    const [taraf1, setTaraf1] = useState("");
    const [taraf2, setTaraf2] = useState("");
    const [anlasmazlik, setAnlasmazlik] = useState("");
    const [dal, setDal] = useState("ticaret");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [adim, setAdim] = useState("");
    const [sonuc, setSonuc] = useState<string | null>(null);
    const [aktifBolum, setAktifBolum] = useState<Bolum>("basvuru");
    const [hata, setHata] = useState<string | null>(null);

    const bolumler = sonuc ? sonuc.split("\n\n---\n\n") : [];
    const bolumIsimleri: Record<Bolum, string> = {
        basvuru: "Başvuru",
        strateji: "Strateji",
        tutanak: "Tutanak Taslağı",
    };

    async function gonder() {
        if (!taraf1.trim() || !anlasmazlik.trim()) {
            setHata("Taraf 1 ve anlaşmazlık alanları zorunludur.");
            return;
        }
        setHata(null);
        setYukleniyor(true);
        setSonuc(null);
        setAdim("Başlatılıyor...");

        try {
            const r = await fetch(`${API_BASE}/api/arabuluculuk`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({ taraf1, taraf2, anlasmazlik, dal }),
            });
            if (!r.ok) {
                const err = await r.json();
                throw new Error(err.hata || "Sunucu hatası");
            }
            const { job_id } = await r.json();

            // Polling
            const poll = setInterval(async () => {
                try {
                    const durum = await fetch(`${API_BASE}/api/arabuluculuk/${job_id}`, {
                        headers: { Authorization: `Bearer ${token}` },
                    }).then((d) => d.json());

                    if (durum.durum === "tamamlandi") {
                        clearInterval(poll);
                        setSonuc(durum.sonuc);
                        setYukleniyor(false);
                        setAdim("");
                    } else if (durum.durum === "hata") {
                        clearInterval(poll);
                        setHata(durum.hata || "İşlem başarısız.");
                        setYukleniyor(false);
                    } else {
                        setAdim("İşleniyor...");
                    }
                } catch {
                    // polling geçici hata — devam et
                }
            }, 3000);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
            setYukleniyor(false);
        }
    }

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <h2 className="text-xl font-semibold text-amber-300">Arabuluculuk Asistanı</h2>
            <p className="text-zinc-400 text-sm">
                Zorunlu arabuluculuk başvurusu, müzakere stratejisi ve anlaşma tutanağı taslağı.
            </p>

            {/* Form */}
            <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                    <div>
                        <label className="text-xs text-zinc-400 mb-1 block">Başvurucu Taraf</label>
                        <input
                            className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                            placeholder="Ali Yılmaz"
                            value={taraf1}
                            onChange={(e) => setTaraf1(e.target.value)}
                        />
                    </div>
                    <div>
                        <label className="text-xs text-zinc-400 mb-1 block">Karşı Taraf</label>
                        <input
                            className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                            placeholder="Veli Demir A.Ş."
                            value={taraf2}
                            onChange={(e) => setTaraf2(e.target.value)}
                        />
                    </div>
                </div>

                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Hukuk Dalı</label>
                    <select
                        className="bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                        value={dal}
                        onChange={(e) => setDal(e.target.value)}
                    >
                        <option value="ticaret">Ticaret</option>
                        <option value="is">İş</option>
                        <option value="tuketici">Tüketici</option>
                        <option value="aile">Aile</option>
                    </select>
                </div>

                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Anlaşmazlık Konusu</label>
                    <textarea
                        className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white h-28 resize-none"
                        placeholder="Anlaşmazlık konusunu, talep edilen tutarı ve arka planı açıklayın..."
                        value={anlasmazlik}
                        onChange={(e) => setAnlasmazlik(e.target.value)}
                    />
                </div>

                {hata && <p className="text-red-400 text-sm">{hata}</p>}

                <button
                    onClick={gonder}
                    disabled={yukleniyor}
                    className="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white px-6 py-2 rounded text-sm font-medium"
                >
                    {yukleniyor ? adim || "İşleniyor..." : "Arabuluculuk Dossieri Oluştur"}
                </button>
            </div>

            {/* Sonuç */}
            {sonuc && (
                <div className="border border-zinc-700 rounded-lg overflow-hidden">
                    <div className="flex border-b border-zinc-700">
                        {(["basvuru", "strateji", "tutanak"] as Bolum[]).map((b, i) => (
                            <button
                                key={b}
                                onClick={() => setAktifBolum(b)}
                                className={`px-4 py-2 text-sm ${
                                    aktifBolum === b
                                        ? "bg-zinc-700 text-amber-300"
                                        : "text-zinc-400 hover:text-white"
                                }`}
                            >
                                {bolumIsimleri[b]}
                            </button>
                        ))}
                    </div>
                    <div className="p-4">
                        <pre className="text-sm text-zinc-200 whitespace-pre-wrap font-sans">
                            {bolumler[["basvuru", "strateji", "tutanak"].indexOf(aktifBolum)] ?? ""}
                        </pre>
                        <button
                            onClick={() => navigator.clipboard.writeText(bolumler[["basvuru", "strateji", "tutanak"].indexOf(aktifBolum)] ?? "")}
                            className="mt-3 text-xs text-zinc-400 hover:text-white border border-zinc-600 px-3 py-1 rounded"
                        >
                            Kopyala
                        </button>
                    </div>
                </div>
            )}

            <p className="text-xs text-zinc-500">
                Bu çıktı hukuki tavsiye değildir. Avukat kontrolü zorunludur.
            </p>
        </div>
    );
}
```

- [ ] **Adım 2: Dashboard.tsx'e sekme ekle**

`Dashboard.tsx` içinde sekme listesini bul ve Arabuluculuk'u ekle:

```tsx
// Import ekle:
import ArabuluculukSekmesi from "./ArabuluculukSekmesi";

// Sekme listesine ekle (Şablon ile Kontrol arasına):
{ id: "arabuluculuk", label: "Arabuluculuk", icon: "⚖️" },

// Switch/render bloğuna ekle:
case "arabuluculuk":
    return <ArabuluculukSekmesi token={token} />;
```

- [ ] **Adım 3: Dev server'da test et**

```bash
cd desktop && npm run dev
```

Tarayıcıda aç, Arabuluculuk sekmesine tıkla, form görünüyor mu?

Form doldur, "Oluştur" butonuna bas, API çağrısı gidiyor mu? (Network sekmesinde kontrol et)

- [ ] **Adım 4: Commit**

```bash
git add desktop/src/ArabuluculukSekmesi.tsx desktop/src/Dashboard.tsx
git commit -m "feat: ArabuluculukSekmesi - form + polling + 3 bolum sonuc"
```

---

## Test Komutu

```bash
pytest tests/test_arabuluculuk.py -v
```

Beklenen: 5+ PASSED

## Gerçek Kullanım Testi

```bash
python -c "
from crews.arabuluculuk import calistir
sonuc = calistir(
    taraf1='Ali Yılmaz',
    taraf2='Veli Demir A.Ş.',
    anlasmazlik='50.000 TRY mal bedeli alacağı, 3 aydır ödeme yapılmıyor',
    dal='ticaret'
)
print(sonuc[:500])
"
```

3 bölüm görünmeli: ARABULUCULUK BAŞVURUSU / MÜZAKERE STRATEJİSİ / ANLAŞMA TUTANAĞI TASLAĞI
