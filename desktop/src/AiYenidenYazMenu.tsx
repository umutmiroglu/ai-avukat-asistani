import { useEffect, useRef, useState, type ReactNode } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useToast } from "./Toast";
import { Ikon } from "./icons";

interface Props {
    x: number;
    y: number;
    secilenMetin: string;
    onUygula: (yeniMetin: string) => void;
    onKapat: () => void;
}

const PRESETLER: { ikon: ReactNode; etiket: string; talimat: string }[] = [
    { ikon: <Ikon name="ai"    size={14} />, etiket: "Daha agresif yaz",  talimat: "Daha agresif, kararlı ve güçlü bir hukuki dille yeniden yaz" },
    { ikon: <Ikon name="belge" size={14} />, etiket: "Daha resmi yaz",    talimat: "Daha resmi ve akademik bir hukuki dille yeniden yaz" },
    { ikon: <Ikon name="kalem" size={14} />, etiket: "Kısalt",            talimat: "Ana hukuki noktaları koruyarak kısalt" },
    { ikon: <Ikon name="belge" size={14} />, etiket: "Genişlet",          talimat: "Hukuki gerekçeleri ve detayları ekleyerek genişlet" },
    { ikon: <Ikon name="bilgi" size={14} />, etiket: "Sadeleştir",        talimat: "Daha anlaşılır ve sade bir dille yeniden yaz" },
];

const BTN: React.CSSProperties = {
    display:       "flex",
    alignItems:    "center",
    gap:           "0.5rem",
    width:         "100%",
    padding:       "0.42rem 0.6rem",
    background:    "transparent",
    border:        "none",
    borderRadius:  "4px",
    color:         "var(--text)",
    fontSize:      "0.82rem",
    cursor:        "pointer",
    textAlign:     "left",
    whiteSpace:    "nowrap",
    transition:    "background 0.1s",
};

export default function AiYenidenYazMenu({ x, y, secilenMetin, onUygula, onKapat }: Props) {
    const { token } = useAuth();
    const { showToast, ToastContainer } = useToast();
    const [yukleniyor, setYukleniyor] = useState<string | null>(null);
    const [ozelTalimat, setOzelTalimat] = useState("");
    const menuRef = useRef<HTMLDivElement>(null);

    // Ekrandan taşmayı önle — render sonrası pozisyon düzelt
    const [pos, setPos] = useState({ left: x, top: y });
    useEffect(() => {
        const el = menuRef.current;
        if (!el) return;
        const rect = el.getBoundingClientRect();
        let left = x;
        let top  = y;
        if (left + rect.width  > window.innerWidth  - 8) left = window.innerWidth  - rect.width  - 8;
        if (top  + rect.height > window.innerHeight - 8) top  = window.innerHeight - rect.height - 8;
        if (left < 8) left = 8;
        if (top  < 8) top  = 8;
        setPos({ left, top });
    }, [x, y]);

    // Dışarı tıklayınca kapat
    useEffect(() => {
        function handler(e: MouseEvent) {
            if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
                onKapat();
            }
        }
        document.addEventListener("mousedown", handler);
        return () => document.removeEventListener("mousedown", handler);
    }, [onKapat]);

    // Escape tuşuyla kapat
    useEffect(() => {
        function handler(e: KeyboardEvent) {
            if (e.key === "Escape") onKapat();
        }
        document.addEventListener("keydown", handler);
        return () => document.removeEventListener("keydown", handler);
    }, [onKapat]);

    async function uygula(talimat: string, key: string) {
        if (yukleniyor || !secilenMetin.trim()) return;
        setYukleniyor(key);
        try {
            const res = await fetch(`${API_BASE}/api/ai/yeniden-yaz`, {
                method:  "POST",
                headers: {
                    "Content-Type":  "application/json",
                    "Authorization": `Bearer ${token}`,
                },
                body: JSON.stringify({ metin: secilenMetin, talimat }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Hata");
            }
            const { yeni_metin } = (await res.json()) as { yeni_metin: string };
            onUygula(yeni_metin);
        } catch (err) {
            showToast(err instanceof Error ? err.message : "Yapay zeka ile yeniden yazma başarısız.");
            onKapat();
        } finally {
            setYukleniyor(null);
        }
    }

    const hicSecilenYok = !secilenMetin.trim();

    return (<>
        <div
            ref={menuRef}
            style={{
                position:     "fixed",
                left:         pos.left,
                top:          pos.top,
                zIndex:       9999,
                background:   "var(--surface-2)",
                border:       "1px solid var(--border-gold)",
                borderRadius: "8px",
                padding:      "0.4rem",
                minWidth:     "215px",
                boxShadow:    "0 8px 28px rgba(0,0,0,0.65)",
            }}
            onMouseDown={e => e.stopPropagation()}
        >
            <div style={{
                fontSize:      "0.67rem",
                color:         "var(--muted)",
                padding:       "0.15rem 0.6rem 0.35rem",
                borderBottom:  "1px solid var(--border)",
                marginBottom:  "0.3rem",
                letterSpacing: "0.04em",
                textTransform: "uppercase",
            }}>
                Yapay Zeka ile Yeniden Yaz
            </div>

            {hicSecilenYok ? (
                <div style={{ padding: "0.4rem 0.6rem", color: "var(--muted)", fontSize: "0.8rem" }}>
                    Önce bir metin seçin
                </div>
            ) : (
                <>
                    {PRESETLER.map(({ ikon, etiket, talimat }) => {
                        const aktif = yukleniyor === talimat;
                        return (
                            <button
                                key={talimat}
                                onClick={() => uygula(talimat, talimat)}
                                disabled={!!yukleniyor}
                                style={{
                                    ...BTN,
                                    opacity: yukleniyor && !aktif ? 0.45 : 1,
                                }}
                                onMouseEnter={e => { if (!yukleniyor) (e.currentTarget as HTMLElement).style.background = "var(--surface-hover)"; }}
                                onMouseLeave={e => { (e.currentTarget as HTMLElement).style.background = "transparent"; }}
                            >
                                <span style={{ width: "1.1rem", textAlign: "center", display: "inline-flex", justifyContent: "center", alignItems: "center" }}>
                                    {aktif ? <Ikon name="bekle" size={14} /> : ikon}
                                </span>
                                {etiket}
                            </button>
                        );
                    })}

                    <div style={{ borderTop: "1px solid var(--border)", marginTop: "0.35rem", paddingTop: "0.4rem" }}>
                        <div style={{ display: "flex", gap: "0.3rem", padding: "0 0.1rem" }}>
                            <input
                                value={ozelTalimat}
                                onChange={e => setOzelTalimat(e.target.value)}
                                onKeyDown={e => {
                                    if (e.key === "Enter" && ozelTalimat.trim() && !yukleniyor) {
                                        uygula(ozelTalimat.trim(), "ozel");
                                    }
                                }}
                                placeholder="Özel talimat…"
                                disabled={!!yukleniyor}
                                style={{
                                    flex:         1,
                                    padding:      "0.35rem 0.5rem",
                                    background:   "var(--surface)",
                                    border:       "1px solid var(--border)",
                                    borderRadius: "4px",
                                    color:        "var(--text)",
                                    fontSize:     "0.8rem",
                                    outline:      "none",
                                }}
                                autoFocus
                            />
                            <button
                                onClick={() => ozelTalimat.trim() && !yukleniyor && uygula(ozelTalimat.trim(), "ozel")}
                                disabled={!ozelTalimat.trim() || !!yukleniyor}
                                style={{
                                    padding:      "0.35rem 0.6rem",
                                    background:   ozelTalimat.trim() && !yukleniyor ? "var(--blue)" : "transparent",
                                    border:       "1px solid var(--border)",
                                    borderRadius: "4px",
                                    color:        ozelTalimat.trim() && !yukleniyor ? "#fff" : "var(--muted)",
                                    fontSize:     "0.85rem",
                                    cursor:       ozelTalimat.trim() && !yukleniyor ? "pointer" : "default",
                                    fontWeight:   600,
                                    transition:   "background 0.15s, color 0.15s",
                                }}
                            >
                                {yukleniyor === "ozel" ? <Ikon name="bekle" size={13} /> : "→"}
                            </button>
                        </div>
                    </div>
                </>
            )}
        </div>
        <ToastContainer />
    </>);
}
