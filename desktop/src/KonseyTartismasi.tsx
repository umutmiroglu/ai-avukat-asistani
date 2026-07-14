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
        if (canli && sonRef.current) sonRef.current.scrollIntoView?.({ behavior: "smooth" });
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
