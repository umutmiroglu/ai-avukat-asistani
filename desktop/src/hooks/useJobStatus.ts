import { useState, useRef, useEffect, useCallback } from "react";
import { API_BASE } from "../AuthContext";

export type JobStatus = "bos" | "isleniyor" | "tamamlandi" | "hata";

interface UseJobStatusOptions {
    interval?: number;
    maxAttempts?: number;
    headers?: Record<string, string>;
    onDone?: (sonuc: string, reasoning?: string) => void;
    onError?: (hata: string) => void;
}

export interface JobState {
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
    const { interval = 1500, maxAttempts = 80, headers, onDone, onError } = options;

    const [state, setState] = useState<JobState>(BOSLUK);
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const attemptsRef = useRef(0);

    // Store callbacks in refs to avoid stale closures
    const onDoneRef = useRef(onDone);
    const onErrorRef = useRef(onError);
    useEffect(() => { onDoneRef.current = onDone; });
    useEffect(() => { onErrorRef.current = onError; });

    const dur = useCallback(() => {
        if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
    }, []);

    useEffect(() => () => dur(), []);

    const baslat = useCallback((jobId: string) => {
        if (!pollingUrl) return;
        dur();
        attemptsRef.current = 0;
        setState({ ...BOSLUK, durum: "isleniyor" });

        const url = `${API_BASE}${pollingUrl}/${jobId}`;
        const t0 = Date.now();

        pollRef.current = setInterval(async () => {
            attemptsRef.current += 1;
            if (attemptsRef.current > maxAttempts) {
                dur();
                const msg = "Zaman aşımı — işlem çok uzun sürdü.";
                setState(s => ({ ...s, durum: "hata", hata: msg }));
                onErrorRef.current?.(msg);
                return;
            }
            try {
                const d = await fetch(url, { headers }).then(r => r.json());
                const sure = Math.round((Date.now() - t0) / 1000);
                if (d.durum === "tamamlandi") {
                    dur();
                    const sonucVal = d.sonuc ?? d.insight
                        ?? (d.analiz !== undefined ? JSON.stringify(d.analiz) : "");
                    setState({
                        durum: "tamamlandi",
                        sonuc: sonucVal,
                        reasoning: d.reasoning ?? "",
                        hata: "",
                        adimlar: d.adimlar ?? [],
                        sure,
                    });
                    onDoneRef.current?.(sonucVal, d.reasoning);
                } else if (d.durum === "hata") {
                    dur();
                    setState(s => ({ ...s, durum: "hata", hata: d.hata ?? "Bilinmeyen hata.", sure }));
                    onErrorRef.current?.(d.hata ?? "");
                } else if (d.adimlar) {
                    setState(s => ({ ...s, adimlar: d.adimlar, sure }));
                }
            } catch {
                // network hatası — sessizce atlar
            }
        }, interval);
    }, [pollingUrl, interval, maxAttempts, headers, dur]);

    const sifirla = useCallback(() => { dur(); setState(BOSLUK); }, [dur]);

    return { state, baslat, sifirla };
}
