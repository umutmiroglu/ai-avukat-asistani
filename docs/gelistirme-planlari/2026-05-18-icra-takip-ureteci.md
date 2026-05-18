# İcra Takip Üreteci Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Avukatın İİK md.58 uyumlu icra takip talebini, haciz talepnamesini ve ödeme emrine itiraz dilekçesini 5 dakikada hazırlamasını sağla. Günlük kullanım frekansı — en yüksek retention modülü.

**Architecture:** Büyük bölümü deterministik (İİK formu sabit). AI yalnızca değişken bölümleri doldurur. Dava Ekonomisi'nin faiz hesaplama motoru doğrudan import edilir. Tek endpoint, tek crew, hızlı.

**Tech Stack:** CrewAI (minimal — çoğu deterministic), Python faiz hesaplama, FastAPI, Jinja2 şablon (isteğe bağlı)

---

## Dosya Haritası

| Dosya | İşlem | Ne değişiyor |
|-------|-------|-------------|
| `crews/icra.py` | Create | İcra crew — 2 task: takip talebi + haciz talepnamesi |
| `icra_hesap.py` | Create | Deterministik faiz/tutar hesaplama motoru |
| `app.py` | Modify | `POST /api/icra` + `GET /api/icra/{job_id}` |
| `jobs.py` | Modify | `process_icra()` ARQ worker |
| `desktop/src/IcraSekmesi.tsx` | Create | Form + sonuç görüntüleyici |
| `desktop/src/Dashboard.tsx` | Modify | İcra sekmesi ekle |
| `tests/test_icra.py` | Create | Hesaplama + endpoint testleri |

---

### Task 1: icra_hesap.py — Deterministik Hesaplama Motoru

**Files:**
- Create: `icra_hesap.py`
- Test: `tests/test_icra.py`

- [ ] **Adım 1: Failing testleri yaz**

```python
# tests/test_icra.py
from datetime import date
import pytest


def test_yasal_faiz_hesapla():
    """Yasal faiz doğru hesaplanmalı."""
    from icra_hesap import yasal_faiz_hesapla

    # 10.000 TRY, %9 yıllık, 365 gün
    sonuc = yasal_faiz_hesapla(
        anapara=10_000,
        faiz_orani=0.09,
        baslangic=date(2025, 1, 1),
        bitis=date(2026, 1, 1),
    )
    assert abs(sonuc - 900.0) < 1.0, f"Beklenen ~900, gelen {sonuc}"


def test_toplam_alacak_hesapla():
    """Toplam alacak (anapara + faiz) doğru hesaplanmalı."""
    from icra_hesap import toplam_alacak_hesapla

    sonuc = toplam_alacak_hesapla(
        anapara=50_000,
        faiz_orani=0.09,
        baslangic=date(2025, 6, 1),
        bitis=date(2026, 6, 1),
    )
    assert sonuc["anapara"] == 50_000
    assert abs(sonuc["faiz"] - 4500.0) < 5.0
    assert abs(sonuc["toplam"] - 54_500.0) < 5.0


def test_temerrut_faizi():
    """Temerrüt faizi yasal faizden yüksek olmalı."""
    from icra_hesap import yasal_faiz_hesapla

    yasal = yasal_faiz_hesapla(10_000, 0.09, date(2025, 1, 1), date(2026, 1, 1))
    temmerrut = yasal_faiz_hesapla(10_000, 0.12, date(2025, 1, 1), date(2026, 1, 1))
    assert temmerrut > yasal


def test_gun_sayisi_dogru():
    """Gün sayısı doğru hesaplanmalı."""
    from icra_hesap import gun_sayisi_hesapla

    assert gun_sayisi_hesapla(date(2025, 1, 1), date(2025, 1, 31)) == 30
    assert gun_sayisi_hesapla(date(2025, 1, 1), date(2026, 1, 1)) == 365
```

- [ ] **Adım 2: Testleri çalıştır, fail gördüğünü doğrula**

```bash
pytest tests/test_icra.py -v
```

Beklenen: `ModuleNotFoundError: No module named 'icra_hesap'`

- [ ] **Adım 3: icra_hesap.py oluştur**

```python
"""
icra_hesap.py — İcra takip için deterministik hesaplama motoru.

LLM kullanılmaz — tüm hesaplamalar saf Python.
Kaynak: 3095 Sayılı Kanun Uygulamasına İlişkin Tebliğ (yasal faiz oranları)
"""
from datetime import date
from typing import TypedDict


def gun_sayisi_hesapla(baslangic: date, bitis: date) -> int:
    """İki tarih arasındaki gün sayısını döner."""
    return (bitis - baslangic).days


def yasal_faiz_hesapla(
    anapara: float,
    faiz_orani: float,  # Yıllık oran, örn: 0.09 = %9
    baslangic: date,
    bitis: date,
) -> float:
    """
    Basit faiz hesaplar.
    Formül: Faiz = Anapara × Oran × (Gün / 365)
    """
    gun = gun_sayisi_hesapla(baslangic, bitis)
    return round(anapara * faiz_orani * (gun / 365), 2)


class AlacakOzeti(TypedDict):
    anapara: float
    faiz: float
    toplam: float
    faiz_orani: float
    sure_gun: int


def toplam_alacak_hesapla(
    anapara: float,
    faiz_orani: float,
    baslangic: date,
    bitis: date,
) -> AlacakOzeti:
    """Anapara + faiz = toplam alacak özeti döner."""
    faiz = yasal_faiz_hesapla(anapara, faiz_orani, baslangic, bitis)
    return {
        "anapara": anapara,
        "faiz": faiz,
        "toplam": round(anapara + faiz, 2),
        "faiz_orani": faiz_orani,
        "sure_gun": gun_sayisi_hesapla(baslangic, bitis),
    }


# Türkiye yasal faiz oranları (2024-2025 itibarıyla)
# Kaynak: TCMB ve 3095 Sayılı Kanun
YASAL_FAIZ_ORANLARI = {
    "ticari_temerrut": 0.24,   # Ticari alacaklarda temerrüt faizi
    "genel_temerrut": 0.12,    # Genel temerrüt faizi
    "yasal_faiz": 0.09,        # Yasal faiz
}
```

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_icra.py::test_yasal_faiz_hesapla tests/test_icra.py::test_toplam_alacak_hesapla tests/test_icra.py::test_temerrut_faizi tests/test_icra.py::test_gun_sayisi_dogru -v
```

Beklenen: 4 PASSED

- [ ] **Adım 5: Commit**

```bash
git add icra_hesap.py tests/test_icra.py
git commit -m "feat: icra_hesap.py - deterministik faiz/alacak hesaplama motoru"
```

---

### Task 2: crews/icra.py — İcra Crew

**Files:**
- Create: `crews/icra.py`
- Test: `tests/test_icra.py`

- [ ] **Adım 1: Failing test yaz**

```python
# tests/test_icra.py dosyasına ekle:
def test_icra_modulu_yuklenebilir():
    from unittest.mock import MagicMock, patch
    with patch("crews.icra.LLM", MagicMock()), \
         patch("crews.icra.Agent", MagicMock()), \
         patch("crews.icra.Task", MagicMock()), \
         patch("crews.icra.Crew", MagicMock()):
        import crews.icra
        assert hasattr(crews.icra, "calistir")


def test_icra_calistir_string_doner():
    from unittest.mock import MagicMock, patch
    mock_crew = MagicMock()
    mock_task1 = MagicMock()
    mock_task1.output.raw = "## İCRA TAKİP TALEBİ\nTest talep metni"
    mock_task2 = MagicMock()
    mock_task2.output.raw = "## HACİZ TALEPNAMESİ\nTest haciz metni"
    mock_crew.tasks = [mock_task1, mock_task2]

    with patch("crews.icra.LLM", MagicMock()), \
         patch("crews.icra.Agent", MagicMock()), \
         patch("crews.icra.Task", MagicMock()), \
         patch("crews.icra.Crew", return_value=mock_crew):
        import crews.icra as icra_mod
        from datetime import date
        sonuc = icra_mod.calistir(
            alacakli="Ali Yılmaz",
            borçlu="Veli Demir",
            anapara=50000,
            faiz_baslangic=date(2024, 1, 1),
            takip_turu="ilamsiz",
        )
        assert isinstance(sonuc, str)
```

- [ ] **Adım 2: crews/icra.py oluştur**

```python
"""
icra.py — İcra Takip Crew

2 task, 1 icra uzmanı agent:
  1. takip_gorevi  → İİK md.58 uyumlu icra takip talebi
  2. haciz_gorevi  → Haciz talepnamesi
"""
from datetime import date

from crewai import Agent, Crew, Process, Task

from crews.llms import llm_analiz
from icra_hesap import toplam_alacak_hesapla, YASAL_FAIZ_ORANLARI


def _bekle():
    pass


def calistir(
    alacakli: str,
    borçlu: str,
    anapara: float,
    faiz_baslangic: date,
    takip_turu: str = "ilamsiz",  # "ilamsiz" veya "ilamli"
    faiz_turu: str = "yasal_faiz",
    bitis_tarihi: date | None = None,
    adim_callback=None,
) -> str:
    """
    İcra takip belgelerini oluşturur.

    Args:
        alacakli: Alacaklı taraf adı
        borçlu: Borçlu taraf adı
        anapara: Asıl alacak tutarı (TRY)
        faiz_baslangic: Faiz başlangıç tarihi (temerrüt/vade tarihi)
        takip_turu: "ilamsiz" veya "ilamli"
        faiz_turu: YASAL_FAIZ_ORANLARI'ndan bir anahtar
        bitis_tarihi: Faiz bitiş tarihi (None ise bugün)
        adim_callback: İlerleme callback'i
    """
    if bitis_tarihi is None:
        bitis_tarihi = date.today()

    faiz_orani = YASAL_FAIZ_ORANLARI.get(faiz_turu, 0.09)
    alacak = toplam_alacak_hesapla(anapara, faiz_orani, faiz_baslangic, bitis_tarihi)

    def _bildir(mesaj):
        if adim_callback:
            adim_callback(mesaj)

    uzman = Agent(
        role="İcra Hukuku Uzmanı",
        goal="İİK hükümlerine uygun icra takip belgelerini eksiksiz hazırla.",
        backstory=(
            "İcra iflas hukuku alanında uzmanlaşmış, UYAP sistemini yakından bilen "
            "bir hukuk asistanısın. İİK md.58 formatını ve icra dairesi uygulamalarını "
            "çok iyi biliyorsun."
        ),
        llm=llm_analiz,
        allow_delegation=False,
        verbose=True,
    )

    _bildir("İcra takip talebi hazırlanıyor...")

    takip_gorevi = Task(
        description=f"""
        İcra İflas Kanunu md.58 formatına uygun icra takip talebi hazırla.

        TARAF BİLGİLERİ:
        Alacaklı: {alacakli}
        Borçlu: {borçlu}

        ALACAK HESABI (Deterministik):
        Anapara: {alacak['anapara']:,.2f} TRY
        Faiz Türü: {faiz_turu} (%{faiz_orani*100:.0f} yıllık)
        Faiz Başlangıç: {faiz_baslangic.strftime('%d.%m.%Y')}
        Faiz Bitiş: {bitis_tarihi.strftime('%d.%m.%Y')}
        Faiz Tutarı: {alacak['faiz']:,.2f} TRY
        TOPLAM ALACAK: {alacak['toplam']:,.2f} TRY
        Süre: {alacak['sure_gun']} gün

        TAKİP TÜRÜ: {takip_turu.upper()}

        Takip talebinde şunlar bulunmalı:
        - Alacaklı ve borçlu tam bilgileri
        - Alacak miktarı (anapara + faiz ayrıntılı)
        - Takip türü (ilamlı/ilamsız)
        - Ödeme emri türü
        - İcra dairesi başlık formatı
        - İİK md.58 zorunlu unsurları
        - Vekalet ücreti talebi

        Başlık: ## İCRA TAKİP TALEBİ
        UYARI: Bu taslak avukat kontrolünden geçirilmelidir.
        """,
        expected_output="İcra dairesine sunulmaya hazır, İİK md.58 uyumlu takip talebi.",
        agent=uzman,
    )

    _bekle()
    _bildir("Haciz talepnamesi hazırlanıyor...")

    haciz_gorevi = Task(
        description=f"""
        {borçlu} aleyhine haciz talepnamesi hazırla.

        Alacaklı: {alacakli}
        Toplam Alacak: {alacak['toplam']:,.2f} TRY

        Talepname şunları içermeli:
        - Maaş/ücret haczi talebi (varsa işveren bilgileri için yer bırak)
        - Banka hesabı haczi talebi (tüm bankalar)
        - Taşınmaz haczi talebi (tapuda kayıtlı)
        - Araç haczi talebi (trafik siciline)
        - Haciz ihbarnamesi gönderilecek kurumlar listesi

        Başlık: ## HACİZ TALEPNAMESİ
        """,
        expected_output="Kapsamlı haciz talepnamesi, tüm haciz türlerini içerir.",
        agent=uzman,
        context=[takip_gorevi],
    )

    crew = Crew(
        agents=[uzman],
        tasks=[takip_gorevi, haciz_gorevi],
        process=Process.sequential,
        verbose=False,
    )

    _bildir("Belgeler tamamlanıyor...")
    crew.kickoff()

    bolumler = []
    for gorev in crew.tasks:
        if gorev.output and gorev.output.raw:
            bolumler.append(gorev.output.raw.strip())

    return "\n\n---\n\n".join(bolumler)
```

- [ ] **Adım 3: Testleri çalıştır**

```bash
pytest tests/test_icra.py -v
```

Beklenen: 6 PASSED

- [ ] **Adım 4: Commit**

```bash
git add crews/icra.py tests/test_icra.py
git commit -m "feat: crews/icra.py - IIK md.58 uyumlu icra takip crew"
```

---

### Task 3: app.py + jobs.py — API

**Files:**
- Modify: `app.py`
- Modify: `jobs.py`
- Test: `tests/test_icra.py`

- [ ] **Adım 1: Endpoint testleri yaz**

```python
# tests/test_icra.py dosyasına ekle:
def test_icra_endpoint_auth_zorunlu():
    from app import app
    from fastapi.testclient import TestClient
    client = TestClient(app)
    r = client.post("/api/icra", json={
        "alacakli": "Ali", "borclu": "Veli",
        "anapara": 50000, "faiz_baslangic": "2024-01-01"
    })
    assert r.status_code == 401


def test_icra_endpoint_job_id_doner():
    from app import app
    from fastapi.testclient import TestClient
    from unittest.mock import patch, AsyncMock
    import auth as _auth

    client = TestClient(app)
    with patch.object(_auth, "require_auth", return_value="testuser"), \
         patch("app.arq_pool") as mock_arq:
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock())
        r = client.post("/api/icra", json={
            "alacakli": "Ali Yılmaz",
            "borclu": "Veli Demir",
            "anapara": 50000,
            "faiz_baslangic": "2024-01-01",
        })
        assert r.status_code == 202
        assert "job_id" in r.json()
```

- [ ] **Adım 2: app.py'ye model ve endpoint ekle**

```python
class IcraGirdi(BaseModel):
    alacakli: str
    borclu: str
    anapara: float
    faiz_baslangic: str  # "YYYY-MM-DD"
    takip_turu: str = "ilamsiz"
    faiz_turu: str = "yasal_faiz"


@app.post("/api/icra", status_code=202)
async def yeni_icra(
    girdi: IcraGirdi,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    if not girdi.alacakli.strip() or girdi.anapara <= 0:
        return JSONResponse(status_code=400, content={"hata": "Alacaklı ve anapara zorunludur."})

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(f"icra:{job_id}", mapping={
        "durum": "isleniyor",
        "baslangic": datetime.now(timezone.utc).isoformat(),
        "sonuc": "", "hata": "",
    })
    await r.expire(f"icra:{job_id}", 86400 * 7)
    await request.app.state.arq.enqueue_job(
        "process_icra", job_id,
        girdi.alacakli, girdi.borclu, girdi.anapara,
        girdi.faiz_baslangic, girdi.takip_turu, girdi.faiz_turu,
    )
    return {"job_id": job_id}


@app.get("/api/icra/{job_id}")
async def icra_durum(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    r = request.app.state.redis
    veri = await r.hgetall(f"icra:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="Job bulunamadı.")
    return {k.decode(): v.decode() for k, v in veri.items()}
```

- [ ] **Adım 3: jobs.py'ye process_icra ekle**

```python
async def process_icra(
    ctx, job_id, alacakli, borclu, anapara,
    faiz_baslangic_str, takip_turu, faiz_turu,
):
    import redis as sync_redis
    from datetime import date
    r_sync = sync_redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)
    loop = asyncio.get_event_loop()

    try:
        from crews.icra import calistir
        faiz_baslangic = date.fromisoformat(faiz_baslangic_str)

        def _adim(mesaj):
            r_sync.rpush(f"icra:{job_id}:adimlar", mesaj)

        sonuc = await loop.run_in_executor(
            None,
            lambda: calistir(
                alacakli=alacakli, borçlu=borclu, anapara=anapara,
                faiz_baslangic=faiz_baslangic, takip_turu=takip_turu,
                faiz_turu=faiz_turu, adim_callback=_adim,
            ),
        )
        r_sync.hset(f"icra:{job_id}", mapping={
            "durum": "tamamlandi", "sonuc": sonuc,
            "bitis": datetime.now(timezone.utc).isoformat(),
        })
        r_sync.expire(f"icra:{job_id}", 86400 * 7)

    except Exception as e:
        logger.exception("process_icra basarisiz: job_id=%s", job_id)
        r_sync.hset(f"icra:{job_id}", mapping={
            "durum": "hata", "hata": str(e),
            "bitis": datetime.now(timezone.utc).isoformat(),
        })
        r_sync.expire(f"icra:{job_id}", 86400 * 7)
```

`WorkerSettings.functions` listesine `process_icra` ekle.

- [ ] **Adım 4: Testleri çalıştır**

```bash
pytest tests/test_icra.py -v
```

- [ ] **Adım 5: Commit**

```bash
git add app.py jobs.py tests/test_icra.py
git commit -m "feat: icra API endpoint ve ARQ worker - POST /api/icra"
```

---

### Task 4: IcraSekmesi.tsx — Desktop UI

**Files:**
- Create: `desktop/src/IcraSekmesi.tsx`
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Adım 1: IcraSekmesi.tsx oluştur**

```tsx
// desktop/src/IcraSekmesi.tsx
import { useState } from "react";
import { API_BASE } from "./AuthContext";

export default function IcraSekmesi({ token }: { token: string }) {
    const [form, setForm] = useState({
        alacakli: "", borclu: "", anapara: "",
        faiz_baslangic: "", takip_turu: "ilamsiz", faiz_turu: "yasal_faiz",
    });
    const [yukleniyor, setYukleniyor] = useState(false);
    const [sonuc, setSonuc] = useState<string | null>(null);
    const [aktif, setAktif] = useState(0);
    const [hata, setHata] = useState<string | null>(null);

    const bolumler = sonuc ? sonuc.split("\n\n---\n\n") : [];
    const bolumIsimleri = ["Takip Talebi", "Haciz Talepnamesi"];

    async function gonder() {
        if (!form.alacakli || !form.anapara || !form.faiz_baslangic) {
            setHata("Alacaklı, anapara ve faiz başlangıç tarihi zorunludur.");
            return;
        }
        setHata(null);
        setYukleniyor(true);
        setSonuc(null);

        try {
            const r = await fetch(`${API_BASE}/api/icra`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ ...form, anapara: parseFloat(form.anapara) }),
            });
            if (!r.ok) throw new Error((await r.json()).hata || "Hata");
            const { job_id } = await r.json();

            const poll = setInterval(async () => {
                const d = await fetch(`${API_BASE}/api/icra/${job_id}`, {
                    headers: { Authorization: `Bearer ${token}` },
                }).then((x) => x.json());

                if (d.durum === "tamamlandi") {
                    clearInterval(poll);
                    setSonuc(d.sonuc);
                    setYukleniyor(false);
                } else if (d.durum === "hata") {
                    clearInterval(poll);
                    setHata(d.hata);
                    setYukleniyor(false);
                }
            }, 3000);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
            setYukleniyor(false);
        }
    }

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <h2 className="text-xl font-semibold text-amber-300">İcra Takip Üreteci</h2>
            <p className="text-zinc-400 text-sm">İİK md.58 uyumlu icra takip talebi ve haciz talepnamesi.</p>

            <div className="grid grid-cols-2 gap-4">
                {[
                    { key: "alacakli", label: "Alacaklı", placeholder: "Ali Yılmaz" },
                    { key: "borclu", label: "Borçlu", placeholder: "Veli Demir A.Ş." },
                ].map(({ key, label, placeholder }) => (
                    <div key={key}>
                        <label className="text-xs text-zinc-400 mb-1 block">{label}</label>
                        <input
                            className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                            placeholder={placeholder}
                            value={(form as Record<string, string>)[key]}
                            onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                        />
                    </div>
                ))}
                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Anapara (TRY)</label>
                    <input
                        type="number"
                        className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                        placeholder="50000"
                        value={form.anapara}
                        onChange={(e) => setForm({ ...form, anapara: e.target.value })}
                    />
                </div>
                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Faiz Başlangıç Tarihi</label>
                    <input
                        type="date"
                        className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                        value={form.faiz_baslangic}
                        onChange={(e) => setForm({ ...form, faiz_baslangic: e.target.value })}
                    />
                </div>
                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Takip Türü</label>
                    <select
                        className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                        value={form.takip_turu}
                        onChange={(e) => setForm({ ...form, takip_turu: e.target.value })}
                    >
                        <option value="ilamsiz">İlamsız</option>
                        <option value="ilamli">İlamlı</option>
                    </select>
                </div>
                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Faiz Türü</label>
                    <select
                        className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white"
                        value={form.faiz_turu}
                        onChange={(e) => setForm({ ...form, faiz_turu: e.target.value })}
                    >
                        <option value="yasal_faiz">Yasal Faiz (%9)</option>
                        <option value="genel_temerrut">Genel Temerrüt (%12)</option>
                        <option value="ticari_temerrut">Ticari Temerrüt (%24)</option>
                    </select>
                </div>
            </div>

            {hata && <p className="text-red-400 text-sm">{hata}</p>}
            <button
                onClick={gonder}
                disabled={yukleniyor}
                className="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white px-6 py-2 rounded text-sm font-medium"
            >
                {yukleniyor ? "Hazırlanıyor..." : "İcra Belgelerini Oluştur"}
            </button>

            {sonuc && (
                <div className="border border-zinc-700 rounded-lg overflow-hidden">
                    <div className="flex border-b border-zinc-700">
                        {bolumIsimleri.map((isim, i) => (
                            <button
                                key={i}
                                onClick={() => setAktif(i)}
                                className={`px-4 py-2 text-sm ${aktif === i ? "bg-zinc-700 text-amber-300" : "text-zinc-400 hover:text-white"}`}
                            >
                                {isim}
                            </button>
                        ))}
                    </div>
                    <div className="p-4">
                        <pre className="text-sm text-zinc-200 whitespace-pre-wrap font-sans">{bolumler[aktif] ?? ""}</pre>
                        <button
                            onClick={() => navigator.clipboard.writeText(bolumler[aktif] ?? "")}
                            className="mt-3 text-xs text-zinc-400 hover:text-white border border-zinc-600 px-3 py-1 rounded"
                        >
                            Kopyala
                        </button>
                    </div>
                </div>
            )}
            <p className="text-xs text-zinc-500">Bu taslak hukuki tavsiye değildir. Avukat kontrolü zorunludur.</p>
        </div>
    );
}
```

- [ ] **Adım 2: Dashboard.tsx'e ekle**

```tsx
import IcraSekmesi from "./IcraSekmesi";
// Sekme listesine: { id: "icra", label: "İcra Takip", icon: "📋" }
// Render bloğuna: case "icra": return <IcraSekmesi token={token} />;
```

- [ ] **Adım 3: Dev server'da test et**

```bash
cd desktop && npm run dev
```

- [ ] **Adım 4: Commit**

```bash
git add desktop/src/IcraSekmesi.tsx desktop/src/Dashboard.tsx
git commit -m "feat: IcraSekmesi - form + deterministik hesap + 2 bolum sonuc"
```

---

## Test Komutu

```bash
pytest tests/test_icra.py -v
```

Beklenen: 8+ PASSED

## Gerçek Kullanım Testi

```bash
python -c "
from crews.icra import calistir
from datetime import date
sonuc = calistir(
    alacakli='Ali Yılmaz',
    borçlu='Veli Demir A.Ş.',
    anapara=50000,
    faiz_baslangic=date(2024, 1, 1),
    takip_turu='ilamsiz',
)
print(sonuc[:500])
"
```
