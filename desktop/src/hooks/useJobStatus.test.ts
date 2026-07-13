import { renderHook, act } from "@testing-library/react";
import { useJobStatus } from "./useJobStatus";

vi.mock("../AuthContext", () => ({ API_BASE: "http://localhost:8080" }));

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
        const clearSpy = vi.spyOn(globalThis, "clearInterval");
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
        const clearSpy = vi.spyOn(globalThis, "clearInterval");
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
