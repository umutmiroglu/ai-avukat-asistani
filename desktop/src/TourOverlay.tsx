import { useState, useEffect, useCallback } from "react";
import { TUR_ADIMLARI } from "./tour-config";
import { Ikon } from "./icons";

interface SpotRect { top: number; left: number; width: number; height: number; }
interface Props     { sekme: string; }

export default function TourOverlay({ sekme }: Props) {
    // turKey: ana sekme id'si veya "sekme:altsekme" biçiminde alt-sekme tur anahtarı
    const [turKey,    setTurKey]    = useState(sekme);
    const [aktifAdim, setAktifAdim] = useState(0);
    const [goster,    setGoster]    = useState(false);
    const [spotRect,  setSpotRect]  = useState<SpotRect | null>(null);

    const adimlar = TUR_ADIMLARI[turKey];

    const kapat = useCallback(() => {
        localStorage.setItem(`jussi_tur_${turKey}`, "1");
        setGoster(false);
    }, [turKey]);

    // Ana sekme değişince tur anahtarını ana sekmeye döndür
    useEffect(() => { setTurKey(sekme); }, [sekme]);

    // Alt-sekme turları: data-tur-tetik="<sekme:alt>" taşıyan bir butona
    // tıklanınca, o alt-sekmenin turu (daha önce görülmediyse) başlatılır.
    useEffect(() => {
        function tetikle(e: MouseEvent) {
            const el = (e.target as HTMLElement).closest?.("[data-tur-tetik]");
            if (!el) return;
            const key = el.getAttribute("data-tur-tetik");
            if (!key || !TUR_ADIMLARI[key] || localStorage.getItem(`jussi_tur_${key}`)) return;
            // Alt-sekme içeriği render olduktan sonra göster
            setTimeout(() => setTurKey(key), 200);
        }
        document.addEventListener("click", tetikle);
        return () => document.removeEventListener("click", tetikle);
    }, []);

    // Tur anahtarı değişince: localStorage kontrolü + sıfırlama
    useEffect(() => {
        if (!adimlar || localStorage.getItem(`jussi_tur_${turKey}`)) {
            setGoster(false);
            return;
        }
        setGoster(true);
        setAktifAdim(0);
        setSpotRect(null);
    }, [turKey]); // eslint-disable-line react-hooks/exhaustive-deps

    // Adım değişince: spotlight konumlandır
    useEffect(() => {
        if (!goster || !adimlar) return;
        const step = adimlar[aktifAdim];
        if (!step) return;
        requestAnimationFrame(() => {
            const el = document.querySelector(step.hedef);
            if (!el) {
                // Element yoksa (conditional render) adımı atla
                if (aktifAdim < adimlar.length - 1) setAktifAdim(a => a + 1);
                else kapat();
                return;
            }
            const r = el.getBoundingClientRect();
            setSpotRect({
                top:    r.top    - 6,
                left:   r.left   - 6,
                width:  r.width  + 12,
                height: r.height + 12,
            });
        });
    }, [goster, aktifAdim, turKey, kapat]); // eslint-disable-line react-hooks/exhaustive-deps

    function ileri() {
        if (!adimlar) return;
        if (aktifAdim < adimlar.length - 1) setAktifAdim(a => a + 1);
        else kapat();
    }

    if (!goster || !adimlar || !spotRect) return null;

    const step = adimlar[aktifAdim];
    if (!step) return null;

    const TOOLTIP_H = 140;
    const tipBelow  = spotRect.top + spotRect.height + 12;
    const showAbove = tipBelow + TOOLTIP_H > window.innerHeight - 20;
    const tipTop    = showAbove ? spotRect.top - TOOLTIP_H - 8 : tipBelow;
    const tipLeft   = Math.min(spotRect.left, window.innerWidth - 320);

    return (
        <>
            {/* Tıklama yakalayan transparan overlay — tıklama = Atla */}
            <div
                onClick={kapat}
                style={{ position: "fixed", inset: 0, zIndex: 1000, background: "transparent" }}
            />

            {/* Spotlight */}
            <div style={{
                position:      "fixed",
                top:           spotRect.top,
                left:          spotRect.left,
                width:         spotRect.width,
                height:        spotRect.height,
                borderRadius:  "6px",
                boxShadow:     "0 0 0 3px var(--gold), 0 0 0 9999px rgba(0,0,0,0.72)",
                pointerEvents: "none",
                zIndex:        1001,
                transition:    "top 0.2s ease, left 0.2s ease, width 0.2s ease, height 0.2s ease",
            }} />

            {/* Tooltip */}
            <div
                onClick={e => e.stopPropagation()}
                style={{
                    position:      "fixed",
                    top:           tipTop,
                    left:          tipLeft,
                    zIndex:        1002,
                    background:    "var(--surface)",
                    border:        "1px solid var(--gold)",
                    borderRadius:  "7px",
                    padding:       "12px 14px",
                    minWidth:      "220px",
                    maxWidth:      "300px",
                    boxShadow:     "0 4px 24px rgba(0,0,0,0.6)",
                    fontFamily:    "Georgia, serif",
                    pointerEvents: "auto",
                }}
            >
                {/* Tooltip başlık */}
                <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
                                        <div style={{ fontSize: "0.82rem", color: "var(--gold)", fontWeight: 600 }}>
                        {step.baslik}
                    </div>
                </div>
                <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", lineHeight: 1.5 }}>
                    {step.aciklama}
                </div>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: "10px" }}>
                    <div style={{ display: "flex", gap: "4px" }}>
                        {adimlar.map((_, i) => (
                            <div key={i} style={{
                                width:        "5px",
                                height:       "5px",
                                borderRadius: "50%",
                                background:   i === aktifAdim ? "var(--gold)" : "var(--surface-2)",
                            }} />
                        ))}
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                        <button
                            onClick={ileri}
                            style={{
                                background:   "var(--gold)",
                                color:        "#fff",
                                border:       "none",
                                borderRadius: "4px",
                                padding:      "3px 10px",
                                fontSize:     "0.75rem",
                                fontFamily:   "Georgia, serif",
                                fontWeight:   600,
                                cursor:       "pointer",
                            }}
                        >
                            {aktifAdim < adimlar.length - 1 ? "İleri →" : <>Tamamla <Ikon name="check" size={13} /></>}
                        </button>
                        <span
                            onClick={kapat}
                            style={{ fontSize: "0.72rem", color: "var(--text-muted)", textDecoration: "underline", cursor: "pointer" }}
                        >
                            Atla
                        </span>
                    </div>
                </div>
            </div>
        </>
    );
}
