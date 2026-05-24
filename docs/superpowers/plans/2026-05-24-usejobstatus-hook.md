# useJobStatus Hook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace 26 scattered `setInterval` polling blocks across 12 sekme files with a single `useJobStatus` custom React hook, eliminating ~400 lines of duplicated boilerplate.

**Architecture:** Create `desktop/src/hooks/useJobStatus.ts` first, then refactor each sekme one by one. Each sekme keeps its own form state and UI; only the polling boilerplate is replaced. The hook exposes `{ state, baslat, sifirla }` — callers pass `jobId` to `baslat()` after a successful POST.

**Tech Stack:** React 19, TypeScript, Vitest 3, `@testing-library/react` 16, jsdom, `vi.useFakeTimers()`

---

## File Map

| Action | File |
|--------|------|
| Create | `desktop/src/hooks/useJobStatus.ts` |
| Create | `desktop/src/hooks/useJobStatus.test.ts` |
| Modify | `desktop/src/ArabuluculukSekmesi.tsx` |
| Modify | `desktop/src/ArabuluculukKocSekmesi.tsx` |
| Modify | `desktop/src/AdversarialSekmesi.tsx` |
| Modify | `desktop/src/CeliskiSekmesi.tsx` |
| Modify | `desktop/src/RiskSkoruSekmesi.tsx` |
| Modify | `desktop/src/KazanmaSekmesi.tsx` |
| Modify | `desktop/src/ComputableLawSekmesi.tsx` |
| Modify | `desktop/src/BuroZekaSekmesi.tsx` |
| Modify | `desktop/src/IcraSekmesi.tsx` |
| Modify | `desktop/src/DavaDnaSekmesi.tsx` |
| Modify | `desktop/src/SkillsSekmesi.tsx` |
| Skip   | `desktop/src/EtebligatSekmesi.tsx` — no `setInterval` calls; already compliant |

---

## Task 1: Create useJobStatus hook + tests

**Files:**
- Create: `desktop/src/hooks/useJobStatus.ts`
- Create: `desktop/src/hooks/useJobStatus.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
// desktop/src/hooks/useJobStatus.test.ts
import { renderHook, act } from "@testing-library/react";
import { useJobStatus } from "./useJobStatus";

beforeEach(() => {
    vi.useFakeTimers();
});
afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
});

describe("useJobStatus", () => {
    it("tamamlandi response gelince state güncellenir ve onDone çağrılır", async () => {
        const onDone = vi.fn();
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
            json: () => Promise.resolve({ durum: "tamamlandi", sonuc: "Analiz tamam.", adimlar: [] }),
        }));

        const { result } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100, onDone })
        );

        act(() => { result.current.baslat("job-1"); });
        await act(async () => { vi.advanceTimersByTime(200); });

        expect(result.current.state.durum).toBe("tamamlandi");
        expect(result.current.state.sonuc).toBe("Analiz tamam.");
        expect(onDone).toHaveBeenCalledWith("Analiz tamam.", undefined);
    });

    it("hata response gelince state.durum hata olur ve onError çağrılır", async () => {
        const onError = vi.fn();
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
            json: () => Promise.resolve({ durum: "hata", hata: "İşlem başarısız." }),
        }));

        const { result } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100, onError })
        );

        act(() => { result.current.baslat("job-2"); });
        await act(async () => { vi.advanceTimersByTime(200); });

        expect(result.current.state.durum).toBe("hata");
        expect(result.current.state.hata).toBe("İşlem başarısız.");
        expect(onError).toHaveBeenCalledWith("İşlem başarısız.");
    });

    it("maxAttempts aşıldığında zaman aşımı hatası verir", async () => {
        const onError = vi.fn();
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
            json: () => Promise.resolve({ durum: "isleniyor" }),
        }));

        const { result } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100, maxAttempts: 3, onError })
        );

        act(() => { result.current.baslat("job-3"); });
        await act(async () => { vi.advanceTimersByTime(500); });

        expect(result.current.state.durum).toBe("hata");
        expect(result.current.state.hata).toContain("Zaman aşımı");
        expect(onError).toHaveBeenCalled();
    });

    it("unmount sırasında interval aktifse clearInterval çağrılır", async () => {
        const clearSpy = vi.spyOn(global, "clearInterval");
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
            json: () => Promise.resolve({ durum: "isleniyor" }),
        }));

        const { result, unmount } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100 })
        );

        act(() => { result.current.baslat("job-4"); });
        unmount();

        expect(clearSpy).toHaveBeenCalled();
    });

    it("sifirla() state BOSLUK'a döndürür", async () => {
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
            json: () => Promise.resolve({ durum: "isleniyor" }),
        }));

        const { result } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100 })
        );

        act(() => { result.current.baslat("job-5"); });
        act(() => { result.current.sifirla(); });

        expect(result.current.state.durum).toBe("bos");
        expect(result.current.state.sonuc).toBe("");
    });

    it("pollingUrl null iken baslat güvenli şekilde işlem yapmaz", () => {
        const { result } = renderHook(() => useJobStatus(null));
        expect(() => act(() => result.current.baslat("job-6"))).not.toThrow();
        expect(result.current.state.durum).toBe("bos");
    });

    it("baslat iki kez çağrılınca önceki interval iptal edilir", async () => {
        const clearSpy = vi.spyOn(global, "clearInterval");
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
            json: () => Promise.resolve({ durum: "isleniyor" }),
        }));

        const { result } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100 })
        );

        act(() => { result.current.baslat("job-7a"); });
        act(() => { result.current.baslat("job-7b"); });

        expect(clearSpy).toHaveBeenCalled();
    });

    it("network hatası sessizce atlanır ve polling devam eder", async () => {
        let callCount = 0;
        vi.stubGlobal("fetch", vi.fn().mockImplementation(() => {
            callCount++;
            if (callCount < 3) return Promise.reject(new Error("Network error"));
            return Promise.resolve({
                json: () => Promise.resolve({ durum: "tamamlandi", sonuc: "OK", adimlar: [] }),
            });
        }));

        const onDone = vi.fn();
        const { result } = renderHook(() =>
            useJobStatus("/api/test/durum", { interval: 100, onDone })
        );

        act(() => { result.current.baslat("job-8"); });
        await act(async () => { vi.advanceTimersByTime(400); });

        expect(onDone).toHaveBeenCalled();
    });
});
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd desktop && npx vitest run src/hooks/useJobStatus.test.ts
```

Expected: FAIL — `useJobStatus.ts` doesn't exist yet.

- [ ] **Step 3: Create the hook**

```ts
// desktop/src/hooks/useJobStatus.ts
import { useState, useRef, useEffect, useCallback } from "react";

type JobStatus = "bos" | "isleniyor" | "tamamlandi" | "hata";

interface UseJobStatusOptions {
    interval?: number;
    maxAttempts?: number;
    onDone?: (sonuc: string, reasoning?: string) => void;
    onError?: (hata: string) => void;
}

interface JobState {
    durum: JobStatus;
    sonuc: string;
    reasoning: string;
    hata: string;
    adimlar: string[];
    sure: number;
}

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

    useEffect(() => () => dur(), []);

    const baslat = useCallback((jobId: string) => {
        if (!pollingUrl) return;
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
                        sonuc: d.sonuc ?? d.insight ?? "",
                        reasoning: d.reasoning ?? "",
                        hata: "",
                        adimlar: d.adimlar ?? [],
                        sure,
                    });
                    onDone?.(d.sonuc ?? d.insight ?? "", d.reasoning);
                } else if (d.durum === "hata") {
                    dur();
                    setState(s => ({ ...s, durum: "hata", hata: d.hata ?? "Bilinmeyen hata.", sure }));
                    onError?.(d.hata ?? "");
                } else if (d.adimlar) {
                    setState(s => ({ ...s, adimlar: d.adimlar, sure }));
                }
            } catch {
                // network hatası — sessizce atlar
            }
        }, interval);
    }, [pollingUrl, interval, maxAttempts, onDone, onError, dur]);

    const sifirla = useCallback(() => { dur(); setState(BOSLUK); }, [dur]);

    return { state, baslat, sifirla };
}
```

> **Not:** `d.sonuc ?? d.insight ?? ""` — BuroZekaSekmesi endpoint'i `insight` alanı döner, diğerleri `sonuc` döner. Hook her ikisini de destekler.

- [ ] **Step 4: Run tests to verify all pass**

```bash
cd desktop && npx vitest run src/hooks/useJobStatus.test.ts
```

Expected: 8 PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/hooks/useJobStatus.ts desktop/src/hooks/useJobStatus.test.ts
git commit -m "feat(desktop): useJobStatus hook — polling boilerplate tek yerde"
```

---

## Task 2: Refactor ArabuluculukSekmesi

**Files:**
- Modify: `desktop/src/ArabuluculukSekmesi.tsx`

**Current pattern (satır 9-13, 61-79):**
- `const pollRef = useRef<...>(null)`
- `useEffect cleanup`
- `state: yukleniyor, adim, sonuc, hata`
- `pollRef.current = setInterval(3000)` block inside `gonder()`

- [ ] **Step 1: Update imports and replace polling state**

```ts
// ÖNCE (satır 2):
import { useState, useRef, useEffect } from "react";

// SONRA:
import { useState } from "react";
import { useJobStatus } from "./hooks/useJobStatus";
```

Remove these state declarations and refs:
```ts
// SİL:
const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
useEffect(() => () => {
    if (pollRef.current) clearInterval(pollRef.current);
}, []);
// ve:
const [yukleniyor, setYukleniyor] = useState(false);
const [adim, setAdim] = useState("");
const [sonuc, setSonuc] = useState<string | null>(null);
const [hata, setHata] = useState<string | null>(null);
```

Add hook:
```ts
const { state, baslat: jobBaslat, sifirla } = useJobStatus("/api/arabuluculuk", {
    interval: 3000,
});
const yukleniyor = state.durum === "isleniyor";
const sonuc = state.durum === "tamamlandi" ? state.sonuc : null;
const hata = state.durum === "hata" ? state.hata : null;
```

- [ ] **Step 2: Replace polling block in `gonder()`**

```ts
// SİL (tüm setInterval bloğu):
pollRef.current = setInterval(async () => {
    try {
        const durum = await fetch(...).then(d => d.json());
        if (durum.durum === "tamamlandi") {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setSonuc(durum.sonuc);
            setYukleniyor(false);
            setAdim("");
        } else if (durum.durum === "hata") {
            clearInterval(pollRef.current!);
            pollRef.current = null;
            setHata(durum.hata || "İşlem başarısız.");
            setYukleniyor(false);
        } else {
            setAdim("İşleniyor...");
        }
    } catch { }
}, 3000);

// EKLE (setInterval bloğunun yerine):
jobBaslat(job_id);
```

Also remove the `setYukleniyor(true); setSonuc(null); setAdim("Başlatılıyor...");` lines and the `setHata(null)` call — replace error catch with:
```ts
} catch (e: unknown) {
    // form submit hatası (POST başarısız)
}
```

The form validation error (empty fields) should use a local `formHata` state separate from `state.hata`:
```ts
const [formHata, setFormHata] = useState<string | null>(null);
```

- [ ] **Step 3: Update UI references**

Replace `{hata && <p className="text-red-400">{hata}</p>}` → distinguish form vs job hata in UI.

- [ ] **Step 4: Verify smoke test still passes**

```bash
cd desktop && npx vitest run src/test/arabuluculuk.test.tsx
```

Expected: PASS (all existing tests).

- [ ] **Step 5: Commit**

```bash
git add desktop/src/ArabuluculukSekmesi.tsx
git commit -m "refactor(desktop): ArabuluculukSekmesi → useJobStatus"
```

---

## Task 3: Refactor AdversarialSekmesi

**Files:**
- Modify: `desktop/src/AdversarialSekmesi.tsx`

**Current pattern:** `pollRef + setInterval` polls `/api/adversarial/durum/${jid}` at default interval.

- [ ] **Step 1: Update imports**

```ts
// ÖNCE:
import { useState, useRef, useEffect, useCallback } from "react";

// SONRA — kaldırılan import'ları çıkar (useRef, useEffect kalabilir eğer başka yerde kullanılıyorsa):
import { useState, useCallback } from "react";
import { useJobStatus } from "./hooks/useJobStatus";
```

- [ ] **Step 2: Replace pollRef + polling state**

```ts
// SİL:
const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
// ... cleanup useEffect
// ... setInterval block inside baslat()

// EKLE:
const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus("/api/adversarial/durum");
```

In the `baslat(jid)` function, replace the `pollRef.current = setInterval(...)` block with:
```ts
jobBaslat(jid);
```

Replace state reads in JSX:
- `yukleniyor` → `jobState.durum === "isleniyor"`
- `sonuc` → `jobState.sonuc`
- `hata` → `jobState.hata`
- adimlar (if shown) → `jobState.adimlar`

- [ ] **Step 3: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/adversarial.test.tsx
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add desktop/src/AdversarialSekmesi.tsx
git commit -m "refactor(desktop): AdversarialSekmesi → useJobStatus"
```

---

## Task 4: Refactor CeliskiSekmesi

**Files:**
- Modify: `desktop/src/CeliskiSekmesi.tsx`

**Current pattern:** `pollDurum(jobId)` async for-loop with `setTimeout(1000)`, polls `/api/celiski/durum/${jobId}`. MAX = 150 attempts.

- [ ] **Step 1: Update imports and add hook**

```ts
// ÖNCE içinde import:
import { useState, useRef, useEffect, useCallback } from "react";  // (veya benzeri)

// SONRA:
import { useState, useCallback } from "react";
import { useJobStatus } from "./hooks/useJobStatus";
```

```ts
// EKLE (component başına):
const { state: jobState, baslat: jobBaslat } = useJobStatus("/api/celiski/durum", {
    interval: 1000,
    maxAttempts: 150,
});
```

- [ ] **Step 2: Delete `pollDurum` function**

```ts
// SİL — tüm `pollDurum` async function (yaklaşık 30 satır):
const pollDurum = async (jobId: string) => {
    const MAX = 150;
    for (let i = 0; i < MAX; i++) {
        await new Promise(r => setTimeout(r, 1000));
        try { ... } catch { }
    }
    setHata("Zaman aşımı. Lütfen tekrar deneyin.");
    setAnalizEdiliyor(false);
};
```

- [ ] **Step 3: Replace call site in `analizBaslat()`**

```ts
// ÖNCE (analizBaslat içinde):
const { job_id } = await res.json();
await pollDurum(job_id);   // blocking await

// SONRA:
const { job_id } = await res.json();
jobBaslat(job_id);          // fire-and-forget
```

Also remove `setAnalizEdiliyor(false)` and `setSure(data.duration_total ?? 0)` from the old polling path — replace with hook state:
- `analizEdiliyor` → `jobState.durum === "isleniyor"`
- `sonuc` → `jobState.sonuc`
- `hata` → `jobState.hata`
- `sure` → `jobState.sure`

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/celiski.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/CeliskiSekmesi.tsx
git commit -m "refactor(desktop): CeliskiSekmesi → useJobStatus (async loop kaldırıldı)"
```

---

## Task 5: Refactor RiskSkoruSekmesi

**Files:**
- Modify: `desktop/src/RiskSkoruSekmesi.tsx`

**Current pattern:** `pollDurum(jobId)` async for-loop with `setTimeout(1000)`, polls `/api/risk-skoru/durum/${jobId}`. MAX_DENEME = 120.

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: jobState, baslat: jobBaslat } = useJobStatus("/api/risk-skoru/durum", {
    interval: 1000,
    maxAttempts: 120,
});
```

- [ ] **Step 2: Delete `pollDurum` function**

```ts
// SİL — tüm pollDurum async function (~25 satır):
const pollDurum = async (jobId: string) => {
    const MAX_DENEME = 120;
    for (let i = 0; i < MAX_DENEME; i++) {
        await new Promise(r => setTimeout(r, 1000));
        try {
            const res = await fetch(`${API}/api/risk-skoru/durum/${jobId}`, ...);
            ...
        } catch { }
    }
};
```

- [ ] **Step 3: Replace call site**

```ts
// ÖNCE:
const { job_id } = await res.json();
await pollDurum(job_id);
setYukleniyor(false);

// SONRA:
const { job_id } = await res.json();
jobBaslat(job_id);
```

Replace state reads:
- `yukleniyor` → `jobState.durum === "isleniyor"`
- `sonuc` (DurumCevap tipi) → map from `jobState` (`sonuc`, `reasoning`, `adimlar`)
- `hata` → `jobState.hata`
- `ilerleme` → `jobState.adimlar.at(-1) ?? ""`

> **Not:** RiskSkoruSekmesi `sonuc` state bir `DurumCevap` objesi. Refactor sonrası `state.sonuc` string olacak. Eğer JSON parse gerekiyorsa `JSON.parse(jobState.sonuc)` kullan; aksi hâlde backend'in `d.sonuc` alanı string ise doğrudan kullan.

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/risk.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/RiskSkoruSekmesi.tsx
git commit -m "refactor(desktop): RiskSkoruSekmesi → useJobStatus"
```

---

## Task 6: Refactor KazanmaSekmesi

**Files:**
- Modify: `desktop/src/KazanmaSekmesi.tsx`

**Current pattern:** `useEffect([jobId, analiz])` with `setInterval(2000)`, polls `/api/kazanma/sonuc/${jobId}`. Note: URL uses "sonuc" not "durum".

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
    "/api/kazanma/sonuc",
    { interval: 2000 }
);
```

- [ ] **Step 2: Remove the useEffect polling block**

```ts
// SİL — tüm useEffect polling bloğu:
useEffect(() => {
    if (!jobId || !analiz) return;
    const id = setInterval(async () => {
        try {
            const veri = await fetch(`${API}/api/kazanma/sonuc/${jobId}`, ...).then(r => r.json());
            if (veri.durum === "tamamlandi") {
                clearInterval(id);
                setAnaliz(veri);  // ya da benzeri state güncelleme
            } else if (veri.durum === "hata") {
                clearInterval(id);
                setHata(veri.hata);
            } else {
                setAdimlar(veri.adimlar);
            }
        } catch { }
    }, 2000);
    return () => clearInterval(id);
}, [jobId, analiz]);
```

- [ ] **Step 3: Replace call site in submit handler**

```ts
// ÖNCE:
const { job_id } = await res.json();
setJobId(job_id);  // triggers useEffect

// SONRA:
const { job_id } = await res.json();
jobBaslat(job_id);
```

Replace state reads in JSX and `sifirla`-equivalent logic:
- `analiz` (loading flag or result) → `jobState.durum === "isleniyor"` / `jobState.sonuc`
- `adimlar` → `jobState.adimlar`
- `hata` → `jobState.hata`
- Reset on new submit: call `jobSifirla()` at start of submit handler

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/kazanma.test.tsx
```

Expected: 3 PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/KazanmaSekmesi.tsx
git commit -m "refactor(desktop): KazanmaSekmesi → useJobStatus (useEffect polling kaldırıldı)"
```

---

## Task 7: Refactor ComputableLawSekmesi

**Files:**
- Modify: `desktop/src/ComputableLawSekmesi.tsx`

**Current pattern:** `pollRef + setInterval` polls `/api/computable-law/sonuc/${data.job_id}`. Note: URL uses "sonuc" not "durum".

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
    "/api/computable-law/sonuc"
);
```

- [ ] **Step 2: Remove pollRef + cleanup useEffect + setInterval block**

```ts
// SİL:
const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); }, []);

// ve setInterval bloğu:
pollRef.current = setInterval(async () => {
    const r = await fetch(`${API}/api/computable-law/sonuc/${data.job_id}`, { headers });
    ...
    clearInterval(pollRef.current!);
    ...
}, ...);
```

- [ ] **Step 3: Replace call site**

```ts
// ÖNCE:
pollRef.current = setInterval(...);

// SONRA:
jobBaslat(data.job_id);
```

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/computable_law.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/ComputableLawSekmesi.tsx
git commit -m "refactor(desktop): ComputableLawSekmesi → useJobStatus"
```

---

## Task 8: Refactor BuroZekaSekmesi

**Files:**
- Modify: `desktop/src/BuroZekaSekmesi.tsx`

**Current pattern:** `pollRef + setInterval(2500)` polls `/api/buro-zeka/ai-insight/${d.job_id}`. Response field is `insight` (not `sonuc`). Hook handles this via `d.sonuc ?? d.insight ?? ""`.

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: jobState, baslat: jobBaslat } = useJobStatus(
    "/api/buro-zeka/ai-insight",
    { interval: 2500 }
);
```

- [ ] **Step 2: Remove pollRef + setInterval block**

```ts
// SİL (satır ~104 ve ~108):
const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
useEffect(() => () => { if (pollRef.current) clearInterval(pollRef.current); }, []);

// SİL (insightBaslat içindeki setInterval bloğu, satır ~159):
pollRef.current = setInterval(async () => {
    const r = await fetch(`${API}/api/buro-zeka/ai-insight/${d.job_id}`, { headers });
    const rd = await r.json();
    if (rd.durum === "tamamlandi") {
        clearInterval(pollRef.current!);
        setInsightYuk(false);
        parseInsight(rd.insight);
    } else if (rd.durum === "hata") {
        clearInterval(pollRef.current!);
        setInsightYuk(false);
        setInsightHata(rd.hata || "Bilinmeyen hata");
    }
}, 2500);
```

- [ ] **Step 3: Replace call site in `insightBaslat()`**

```ts
// ÖNCE:
setJobId(d.job_id);
pollRef.current = setInterval(...);

// SONRA:
jobBaslat(d.job_id);
```

Update state reads:
- `insightYuk` → `jobState.durum === "isleniyor"`
- `insightHata` → `jobState.hata`
- When `jobState.durum === "tamamlandi"` → call `parseInsight(jobState.sonuc)` via `onDone` callback:

```ts
const { state: jobState, baslat: jobBaslat } = useJobStatus(
    "/api/buro-zeka/ai-insight",
    {
        interval: 2500,
        onDone: (insightStr) => {
            setInsightYuk(false);
            parseInsight(insightStr);
        },
        onError: (msg) => {
            setInsightYuk(false);
            setInsightHata(msg);
        },
    }
);
```

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/buro_zeka.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/BuroZekaSekmesi.tsx
git commit -m "refactor(desktop): BuroZekaSekmesi → useJobStatus"
```

---

## Task 9: Refactor IcraSekmesi

**Files:**
- Modify: `desktop/src/IcraSekmesi.tsx`

**Current pattern:** `pollRef + setInterval` polls `/api/icra/${job_id}` (no "durum" sub-path).

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus("/api/icra");
```

- [ ] **Step 2: Remove pollRef + cleanup + setInterval block**

```ts
// SİL (satır 7-10):
const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
// satır 9-11 cleanup useEffect
// ve satır 46-60 setInterval bloğu
```

- [ ] **Step 3: Replace call site**

```ts
// ÖNCE (satır 44-60 civarı):
const { job_id } = await r.json();
pollRef.current = setInterval(async () => {
    const d = await fetch(`${API_BASE}/api/icra/${job_id}`, { headers }).then(r => r.json());
    if (d.durum === "tamamlandi") { clearInterval(pollRef.current!); ... }
    if (d.durum === "hata") { clearInterval(pollRef.current!); ... }
}, ...);

// SONRA:
const { job_id } = await r.json();
jobBaslat(job_id);
```

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/icra.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/IcraSekmesi.tsx
git commit -m "refactor(desktop): IcraSekmesi → useJobStatus"
```

---

## Task 10: Refactor DavaDnaSekmesi

**Files:**
- Modify: `desktop/src/DavaDnaSekmesi.tsx`

**Current pattern:** `pollRef + sureRef` (two intervals!) — `pollRef` polls `/api/dava-dna/durum/${job_id}`, `sureRef` ticks elapsed seconds. The hook already tracks `state.sure`, so `sureRef` gets removed.

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
    "/api/dava-dna/durum"
);
```

- [ ] **Step 2: Remove BOTH pollRef and sureRef + their cleanup**

```ts
// SİL (satır 143-155 civarı):
const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
const sureRef = useRef<ReturnType<typeof setInterval> | null>(null);
// ... cleanup useEffect (two clearInterval calls)
// ... sureRef.current = setInterval(() => setSure(s => s + 1), 1000) call
// ... pollRef.current = setInterval(...) call
// ... the two clearInterval calls inside polling conditionals
```

- [ ] **Step 3: Replace call site**

```ts
// ÖNCE (submit handler içinde):
sureRef.current = setInterval(() => setSure(s => s + 1), 1000);
// ...
pollRef.current = setInterval(async () => {
    const r2 = await fetch(`${API}/api/dava-dna/durum/${job_id}`, ...);
    if (r2.durum === "tamamlandi") {
        clearInterval(pollRef.current);
        clearInterval(sureRef.current);
        ...
    }
}, ...);

// SONRA:
jobBaslat(job_id);
```

Replace elapsed time display: `{sure}s` → `{jobState.sure}s`

Also: if a local `sure` state was used, remove it; use `jobState.sure` from hook directly.

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/dava_dna.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/DavaDnaSekmesi.tsx
git commit -m "refactor(desktop): DavaDnaSekmesi → useJobStatus (sureRef de kaldırıldı)"
```

---

## Task 11: Refactor SkillsSekmesi

**Files:**
- Modify: `desktop/src/SkillsSekmesi.tsx`

**Current pattern:** Inline `iv = setInterval(async () => {...}, interval)` polls `/api/skills/calistir/${jobId}`.

- [ ] **Step 1: Add hook**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const { state: skillJobState, baslat: skillJobBaslat, sifirla: skillJobSifirla } = useJobStatus(
    "/api/skills/calistir"
);
```

- [ ] **Step 2: Remove inline setInterval block**

```ts
// SİL (satır 202-218 civarı):
const iv = setInterval(async () => {
    ...
    clearInterval(iv);
    ...
    clearInterval(iv);
    ...
}, interval);
```

- [ ] **Step 3: Replace call site**

```ts
// ÖNCE:
const { job_id: jobId } = await r.json();
// ... then setInterval block

// SONRA:
const { job_id: jobId } = await r.json();
skillJobBaslat(jobId);
```

Update state reads in JSX:
- `yukleniyor` (skill execution) → `skillJobState.durum === "isleniyor"`
- `ciktı` (skill output) → `skillJobState.sonuc`
- `hata` (skill error) → `skillJobState.hata`

- [ ] **Step 4: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/skills.test.tsx
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add desktop/src/SkillsSekmesi.tsx
git commit -m "refactor(desktop): SkillsSekmesi → useJobStatus"
```

---

## Task 12: Refactor ArabuluculukKocSekmesi

**Files:**
- Modify: `desktop/src/ArabuluculukKocSekmesi.tsx`

**Current pattern:** Standalone helper function `pollInterval(endpointPath, authH, onDone, onError)` at 1000ms, called for TWO different jobs:
1. Analiz: `/api/arb-koc/durum/${d.job_id}`
2. Simülasyon: `/api/arb-koc/sim-durum/${d.job_id}`

Requires **two** hook instances.

- [ ] **Step 1: Add two hook instances**

```ts
import { useJobStatus } from "./hooks/useJobStatus";

// component içinde:
const analizJob = useJobStatus("/api/arb-koc/durum", { interval: 1000, maxAttempts: 120 });
const simuleJob = useJobStatus("/api/arb-koc/sim-durum", { interval: 1000, maxAttempts: 120 });
```

- [ ] **Step 2: Delete the `pollInterval` helper function**

```ts
// SİL (satır 70-86 civarı, tüm function):
function pollInterval(
    endpointPath: string,
    authH: Record<string, string>,
    onDone: (data: Record<string, unknown>) => void,
    onError: (msg: string) => void,
) {
    let deneme = 0;
    const iv = setInterval(async () => { ... }, 1000);
    return iv;
}
```

- [ ] **Step 3: Replace analiz call site**

In the analiz submit handler, find where `pollInterval` is called with `/api/arb-koc/durum/${d.job_id}`:

```ts
// ÖNCE:
pollInterval(
    `/api/arb-koc/durum/${d.job_id}`,
    authH,
    (data) => { /* set analiz sonucu */ onDone(data); },
    (msg) => { onError(msg); }
);

// SONRA:
analizJob.baslat(d.job_id);
```

Update analiz result reads:
- `analizYukleniyor` → `analizJob.state.durum === "isleniyor"`
- analiz sonuç data → `analizJob.state.sonuc`
- analiz hata → `analizJob.state.hata`

- [ ] **Step 4: Replace simülasyon call site**

```ts
// ÖNCE:
pollInterval(
    `/api/arb-koc/sim-durum/${d.job_id}`,
    authH,
    (data) => { /* set simule sonucu */ },
    (msg) => { /* set simule hata */ }
);

// SONRA:
simuleJob.baslat(d.job_id);
```

Update simülasyon result reads similarly.

- [ ] **Step 5: Verify smoke test**

```bash
cd desktop && npx vitest run src/test/arbkoc.test.tsx
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add desktop/src/ArabuluculukKocSekmesi.tsx
git commit -m "refactor(desktop): ArabuluculukKocSekmesi → 2x useJobStatus (pollInterval helper kaldırıldı)"
```

---

## Task 13: Verify ArabuluculukSekmesi (Task 2 cleanup check) + full test run

**Files:**
- Verify all 12 refactored files are correct

- [ ] **Step 1: Run full desktop test suite**

```bash
cd desktop && npx vitest run
```

Expected: All existing tests pass. No new failures. Count of `setInterval` calls in sekme files should drop to 0.

- [ ] **Step 2: Verify setInterval count**

```bash
grep -rl "setInterval" desktop/src/ --include="*.tsx" | grep -v hooks/useJobStatus
```

Expected: empty output (no sekme files contain setInterval outside the hook).

- [ ] **Step 3: Verify EtebligatSekmesi is unchanged**

```bash
grep -c "setInterval" desktop/src/EtebligatSekmesi.tsx
```

Expected: `0` — this file had no polling and remains unchanged.

- [ ] **Step 4: Final commit (if any cleanup needed)**

```bash
git add -p  # review any remaining changes
git commit -m "refactor(desktop): useJobStatus cleanup — 26 setInterval → hook tamamlandı"
```

---

## Self-Review

**Spec coverage:**
- ✅ Hook `useJobStatus.ts` implementasyonu (spec §İç İmplementasyon)
- ✅ 8 Vitest testi (spec §Test Planı — tüm satırlar karşılandı)
- ✅ 11 sekme refactor (EtebligatSekmesi hariç — 0 setInterval var)
- ✅ ArabuluculukKocSekmesi: iki ayrı hook instance (iki polling flow)
- ✅ DavaDnaSekmesi: `sureRef` de kaldırıldı (hook `state.sure` kullanılıyor)
- ✅ `DilekceSekmesi.tsx` kapsam dışı tutuldu

**Eksik/ek işler:**
- RiskSkoruSekmesi `sonuc` state tipi: backend `d.sonuc` string döndürüyorsa doğrudan kullanılır; JSON ise `JSON.parse` gerekir. Implementasyonda kontrol edilmeli.
- BuroZekaSekmesi `insight` alanı: hook `d.sonuc ?? d.insight ?? ""` ile handle ediyor (Task 1 hook koduna eklendi).
