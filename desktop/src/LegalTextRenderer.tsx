/**
 * LegalTextRenderer.tsx — Grup A5
 * Düz metindeki kanun maddesi referanslarını (TMK m.2, HMK md.119…)
 * tıklanabilir inline köprülere dönüştürür; tıklayınca mevzuat modal açılır.
 */
import { useState } from "react";
import { useAuth, API_BASE } from "./AuthContext";

// Hem Türkçe "İ" hem Latin "i" varyantlarını yakalar
const MADDE_RE =
    /\b(TMK|TBK|HMK|TTK|TCK|CMK|[İI][İI]K|[İI]şK|TKHK|KVKK)\s*(?:m\.|md\.|madde)\s*(\d+)/gi;

interface Segment {
    type: "text" | "ref";
    content: string;
    kanun?: string;
    madde?: number;
}

interface MaddeBilgi {
    kanun:      string;
    ad:         string;
    madde_no:   number;
    metin:      string | null;
    kaynak_url: string | null;
}

function ayristir(text: string): Segment[] {
    const segs: Segment[] = [];
    let last = 0;
    const re = new RegExp(MADDE_RE.source, "gi");
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
        if (m.index > last) segs.push({ type: "text",  content: text.slice(last, m.index) });
        segs.push({ type: "ref", content: m[0], kanun: m[1].toUpperCase(), madde: parseInt(m[2]) });
        last = m.index + m[0].length;
    }
    if (last < text.length) segs.push({ type: "text", content: text.slice(last) });
    return segs;
}

export default function LegalTextRenderer({ text }: { text: string }) {
    const { token } = useAuth();
    const [aktif,      setAktif]      = useState<MaddeBilgi | null>(null);
    const [yukleniyor, setYukleniyor] = useState(false);

    const segs = ayristir(text);
    const hasRef = segs.some(s => s.type === "ref");

    async function ac(kanun: string, madde: number) {
        setYukleniyor(true);
        setAktif(null);
        try {
            const res = await fetch(
                `${API_BASE}/api/mevzuat/madde?kanun=${encodeURIComponent(kanun)}&madde=${madde}`,
                { headers: { Authorization: `Bearer ${token}` } },
            );
            setAktif(await res.json());
        } catch {
            setAktif({ kanun, ad: kanun, madde_no: madde, metin: null, kaynak_url: null });
        } finally {
            setYukleniyor(false);
        }
    }

    return (
        <>
            {hasRef && (
                <p style={{ fontSize: "0.68rem", color: "var(--muted)", marginBottom: "0.5rem", letterSpacing: "0.04em" }}>
                    Altın renkli kanun maddeleri tıklanabilir.
                </p>
            )}

            <span style={{ whiteSpace: "pre-wrap", fontFamily: "Georgia, serif", fontSize: "0.875rem", lineHeight: 1.8 }}>
                {segs.map((s, i) =>
                    s.type === "text" ? (
                        <span key={i}>{s.content}</span>
                    ) : (
                        <button
                            key={i}
                            onClick={() => ac(s.kanun!, s.madde!)}
                            title={`${s.kanun} m.${s.madde} — madde metnini görüntüle`}
                            style={{
                                display:        "inline",
                                verticalAlign:  "baseline",
                                padding:        "0 3px",
                                background:     "rgba(201,168,76,0.1)",
                                border:         "1px solid rgba(201,168,76,0.4)",
                                borderRadius:   "3px",
                                color:          "var(--gold)",
                                fontSize:       "inherit",
                                fontFamily:     "inherit",
                                lineHeight:     "inherit",
                                cursor:         "pointer",
                            }}
                        >
                            {s.content}
                        </button>
                    )
                )}
            </span>

            {/* Madde Modal */}
            {(yukleniyor || aktif) && (
                <div
                    onClick={() => setAktif(null)}
                    style={{
                        position:       "fixed",
                        inset:          0,
                        background:     "rgba(0,0,0,0.65)",
                        display:        "flex",
                        alignItems:     "center",
                        justifyContent: "center",
                        zIndex:         1000,
                        padding:        "1rem",
                    }}
                >
                    <div
                        onClick={e => e.stopPropagation()}
                        style={{
                            background:   "var(--surface)",
                            border:       "1px solid var(--border)",
                            borderRadius: "10px",
                            padding:      "1.5rem",
                            maxWidth:     "560px",
                            width:        "100%",
                            maxHeight:    "70vh",
                            overflowY:    "auto",
                        }}
                    >
                        {yukleniyor ? (
                            <p style={{ color: "var(--muted)", fontSize: "0.875rem" }}>Yükleniyor…</p>
                        ) : aktif && (
                            <>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                                    <div>
                                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: "0.25rem" }}>
                                            {aktif.ad}
                                        </p>
                                        <p style={{ fontSize: "1rem", fontWeight: 700, color: "var(--text)" }}>
                                            Madde {aktif.madde_no}
                                        </p>
                                    </div>
                                    <button
                                        onClick={() => setAktif(null)}
                                        style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.2rem", cursor: "pointer" }}
                                    >
                                        ×
                                    </button>
                                </div>

                                {aktif.metin ? (
                                    <pre style={{
                                        fontSize:    "0.82rem",
                                        lineHeight:  1.7,
                                        color:       "var(--text)",
                                        whiteSpace:  "pre-wrap",
                                        fontFamily:  "inherit",
                                        marginBottom: "1rem",
                                        background:  "var(--bg)",
                                        border:      "1px solid var(--border)",
                                        borderRadius: "6px",
                                        padding:     "0.75rem",
                                    }}>
                                        {aktif.metin}
                                    </pre>
                                ) : (
                                    <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1rem" }}>
                                        Bu kanun henüz yerel veritabanında indeksli değil.
                                    </p>
                                )}

                                {aktif.kaynak_url && (
                                    <a
                                        href={aktif.kaynak_url}
                                        target="_blank"
                                        rel="noreferrer"
                                        style={{
                                            display:     "inline-block",
                                            padding:     "0.4rem 1rem",
                                            border:      "1px solid var(--gold)",
                                            borderRadius: "5px",
                                            color:       "var(--gold)",
                                            fontSize:    "0.8rem",
                                            textDecoration: "none",
                                        }}
                                    >
                                        Mevzuat.gov.tr'de Görüntüle ↗
                                    </a>
                                )}
                            </>
                        )}
                    </div>
                </div>
            )}
        </>
    );
}
