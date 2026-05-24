# useJobStatus Hook — Tasarım Dokümanı

**Tarih:** 2026-05-24  
**Kapsam:** Frontend refactor — 12 sekmede tekrarlanan polling pattern'ını custom hook'a taşıma  
**Durum:** Onaylandı

---

## Amaç

26 adet `setInterval` çağrısı, her sekme dosyasında 30–50 satır aynı polling boilerplate kodu üretiyor:
- `pollRef` + `useEffect` cleanup
- Attempt sayacı + maxAttempts kontrolü
- `durum === "tamamlandi" | "hata"` branch'leri
- `onDone` / `onError` callback'leri

Bu tasarım, projedeki `job_id → /api/xxx/durum/{jobId}` pattern'ını tek bir `useJobStatus` hook'unda toplar. 12 sekme refactor edilecek; DilekceSekmesi'nin SSE katmanına dokunulmayacak.

---

## Hook API

```ts
// desktop/src/hooks/useJobStatus.ts

type JobStatus = "bos" | "isleniyor" | "tamamlandi" | "hata";

interface UseJobStatusOptions {
  interval?: number;      // ms, varsayılan 1500
  maxAttempts?: number;   // varsayılan 80 (~2 dakika)
  onDone?: (sonuc: string, reasoning?: string) => void;
  onError?: (hata: string) => void;
}

interface JobState {
  durum: JobStatus;
  sonuc: string;
  reasoning: string;
  hata: string;
  adimlar: string[];
  sure: number;          // saniye (t0'dan itibaren)
}

function useJobStatus(
  pollingUrl: string | null,   // null → hook pasif
  options?: UseJobStatusOptions
): {
  state: JobState;
  baslat: (jobId: string) => void;
  sifirla: () => void;
}
```

`pollingUrl` sabit tutulur (örn. `"/api/kazanma/durum"`). `baslat(jobId)` çağrıldığında `pollingUrl + "/" + jobId` her `interval` ms'de sorgulanır.

---

## İç İmplementasyon

```ts
const BOSLUK: JobState = {
  durum: "bos", sonuc: "", reasoning: "", hata: "", adimlar: [], sure: 0,
};

export function useJobStatus(
  pollingUrl: string | null,
  options: UseJobStatusOptions = {}
) {
  const { interval = 1500, maxAttempts = 80, onDone, onError } = options;

  const [state, setState] = useState<JobState>(BOSLUK);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const attemptsRef = useRef(0);

  const dur = useCallback(() => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
  }, []);

  useEffect(() => () => dur(), []);   // unmount cleanup

  const baslat = useCallback((jobId: string) => {
    dur();
    attemptsRef.current = 0;
    setState({ ...BOSLUK, durum: "isleniyor" });

    const url = `${pollingUrl}/${jobId}`;
    const t0 = Date.now();

    pollRef.current = setInterval(async () => {
      attemptsRef.current += 1;
      if (attemptsRef.current > maxAttempts) {
        dur();
        const msg = "Zaman aşımı — işlem çok uzun sürdü.";
        setState(s => ({ ...s, durum: "hata", hata: msg }));
        onError?.(msg);
        return;
      }
      try {
        const d = await fetch(url).then(r => r.json());
        const sure = Math.round((Date.now() - t0) / 1000);
        if (d.durum === "tamamlandi") {
          dur();
          setState({
            durum: "tamamlandi",
            sonuc: d.sonuc ?? "",
            reasoning: d.reasoning ?? "",
            hata: "",
            adimlar: d.adimlar ?? [],
            sure,
          });
          onDone?.(d.sonuc ?? "", d.reasoning);
        } else if (d.durum === "hata") {
          dur();
          setState(s => ({ ...s, durum: "hata", hata: d.hata ?? "Bilinmeyen hata.", sure }));
          onError?.(d.hata ?? "");
        } else if (d.adimlar) {
          setState(s => ({ ...s, adimlar: d.adimlar, sure }));
        }
      } catch {
        // network hatası — sessizce atlar, bir sonraki tick dener
      }
    }, interval);
  }, [pollingUrl, interval, maxAttempts, onDone, onError, dur]);

  const sifirla = useCallback(() => { dur(); setState(BOSLUK); }, [dur]);

  return { state, baslat, sifirla };
}
```

---

## Hata Yönetimi

| Durum | Davranış |
|-------|----------|
| Network hatası (fetch throw) | Sessizce atlar, bir sonraki tick tekrar dener |
| `maxAttempts` aşıldı | `durum: "hata"` + "Zaman aşımı" mesajı |
| Unmount sırasında interval aktif | `useEffect` cleanup — `clearInterval` otomatik |
| `baslat` iki kez çağrıldı | Önceki interval durdurulur, yenisi başlar |
| `pollingUrl` null | Hook pasif kalır, `baslat` güvenli ama işlem yapmaz |

---

## Refactor Edilecek Sekmeler (12)

| Sekme | pollingUrl |
|-------|------------|
| `ArabuluculukSekmesi.tsx` | `/api/arabuluculuk` |
| `ArabuluculukKocSekmesi.tsx` | `/api/arb-koc/durum` |
| `AdversarialSekmesi.tsx` | `/api/adversarial/durum` |
| `CeliskiSekmesi.tsx` | `/api/celiski/durum` |
| `RiskSkoruSekmesi.tsx` | `/api/risk-skoru/durum` |
| `KazanmaSekmesi.tsx` | `/api/kazanma/durum` |
| `ComputableLawSekmesi.tsx` | `/api/computable-law/durum` |
| `BuroZekaSekmesi.tsx` | `/api/buro-zeka/durum` |
| `IcraSekmesi.tsx` | `/api/icra` |
| `EtebligatSekmesi.tsx` | `/api/etebligat/durum` (kısmi) |
| `DavaDnaSekmesi.tsx` | `/api/dava-dna/durum` |
| `SkillsSekmesi.tsx` | `/api/skills/calistir` (prompt tipi) |

**Kapsam dışı:** `DilekceSekmesi.tsx` — SSE + polling fallback karmaşık mimarisi korunur.

---

## Sekme Dönüşüm Paterni

```ts
// ÖNCE (~30-50 satır her sekmede)
const pollRef = useRef<NodeJS.Timeout | null>(null);
useEffect(() => {
  return () => { if (pollRef.current) clearInterval(pollRef.current); };
}, []);
const baslat = async () => {
  const res = await fetch("/api/xxx", { method: "POST", ... });
  const { job_id } = await res.json();
  pollRef.current = setInterval(async () => {
    const d = await fetch(`/api/xxx/durum/${job_id}`).then(r => r.json());
    if (d.durum === "tamamlandi") { clearInterval(pollRef.current!); setSonuc(d.sonuc); }
    if (d.durum === "hata") { clearInterval(pollRef.current!); setHata(d.hata); }
  }, 1500);
};

// SONRA (3-5 satır)
const { state, baslat: jobBaslat, sifirla } = useJobStatus("/api/xxx/durum");
// form submit'te:
const { job_id } = await fetch("/api/xxx", { method: "POST", ... }).then(r => r.json());
jobBaslat(job_id);
// UI'da: state.durum, state.sonuc, state.hata, state.adimlar kullan
```

---

## Dosya Yapısı

```
desktop/src/
  hooks/
    useJobStatus.ts          ← YENİ — hook implementasyonu
    useJobStatus.test.ts     ← YENİ — Vitest testleri
  ArabuluculukSekmesi.tsx    ← GÜNCELLE
  ArabuluculukKocSekmesi.tsx ← GÜNCELLE
  AdversarialSekmesi.tsx     ← GÜNCELLE
  CeliskiSekmesi.tsx         ← GÜNCELLE
  RiskSkoruSekmesi.tsx       ← GÜNCELLE
  KazanmaSekmesi.tsx         ← GÜNCELLE
  ComputableLawSekmesi.tsx   ← GÜNCELLE
  BuroZekaSekmesi.tsx        ← GÜNCELLE
  IcraSekmesi.tsx            ← GÜNCELLE
  EtebligatSekmesi.tsx       ← GÜNCELLE
  DavaDnaSekmesi.tsx         ← GÜNCELLE
  SkillsSekmesi.tsx          ← GÜNCELLE
```

---

## Test Planı

`desktop/src/hooks/useJobStatus.test.ts` — Vitest + `@testing-library/react`:

| Test | Beklenti |
|------|----------|
| `durum: "tamamlandi"` response gelince | `state.durum === "tamamlandi"`, `onDone` çağrıldı |
| `durum: "hata"` response gelince | `state.durum === "hata"`, `onError` çağrıldı |
| `maxAttempts` aşıldı | `state.hata` zaman aşımı mesajı içeriyor |
| Unmount sırasında interval aktif | Bellek sızıntısı yok, `clearInterval` çağrıldı |
| `sifirla()` çağrıldı | `state` BOSLUK'a döndü |
| `pollingUrl` null | Hook güvenli, işlem yapmaz |
| `baslat` iki kez | Önceki interval iptal edildi |
| Network hatası | Sessizce atlar, denemeye devam eder |

---

## Kapsam Dışı

- `DilekceSekmesi.tsx` SSE katmanı
- `styles.ts` / `utils/formatters.ts` refactor (ayrı iş)
- Sidebar kategori navigasyonu (ayrı iş)
- Backend değişikliği yok
