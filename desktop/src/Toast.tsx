import { useState, useCallback } from "react";

type ToastTur = "hata" | "basari" | "bilgi";

interface ToastMesaj {
    id: number;
    mesaj: string;
    tur: ToastTur;
}

let _sayac = 0;

export function useToast() {
    const [toastlar, setToastlar] = useState<ToastMesaj[]>([]);

    const showToast = useCallback((mesaj: string, tur: ToastTur = "hata") => {
        const id = ++_sayac;
        setToastlar((prev) => [...prev, { id, mesaj, tur }]);
        setTimeout(() => {
            setToastlar((prev) => prev.filter((t) => t.id !== id));
        }, 4000);
    }, []);

    const ToastContainer = () => (
        <div style={{
            position: "fixed",
            bottom: "1.5rem",
            right: "1.5rem",
            zIndex: 9999,
            display: "flex",
            flexDirection: "column",
            gap: "0.5rem",
            maxWidth: "22rem",
        }}>
            {toastlar.map((t) => (
                <div key={t.id} style={{
                    padding: "0.75rem 1rem",
                    borderRadius: "6px",
                    fontSize: "0.875rem",
                    lineHeight: "1.4",
                    color: "var(--text)",
                    background: t.tur === "hata"
                        ? "color-mix(in srgb, var(--bg-1) 85%, #c0392b)"
                        : t.tur === "basari"
                        ? "color-mix(in srgb, var(--bg-1) 85%, #27ae60)"
                        : "var(--bg-1)",
                    border: `1px solid ${t.tur === "hata" ? "#c0392b66" : t.tur === "basari" ? "#27ae6066" : "var(--border-silver)"}`,
                    boxShadow: "0 4px 12px rgba(0,0,0,0.35)",
                }}>
                    {t.mesaj}
                </div>
            ))}
        </div>
    );

    return { showToast, ToastContainer };
}
