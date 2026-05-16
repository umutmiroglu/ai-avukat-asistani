/**
 * LegalTextRenderer.tsx — Grup A5 + A7
 *
 * A5: Kanun maddesi referansları (TMK m.2…) → altın inline köprü + modal.
 * A7: İçtihat referansları (Yargıtay X. HD, E: YYYY/NNN…) → turuncu chip
 *     + tek tık doğrulama (yargi-mcp) → ✓ yeşil / ⚠ kırmızı halüsinasyon uyarısı.
 */
import { useState } from "react";
import { useAuth, API_BASE } from "./AuthContext";

// ── Regex ───────────────────────────────────────────────────────────────────

// Kanun maddesi: TMK m.2, HMK md.119, TBK m. 96 …
const MADDE_SRC =
    String.raw`\b(TMK|TBK|HMK|TTK|TCK|CMK|[İI][İI]K|[İI]şK|TKHK|KVKK)\s*(?:m\.|md\.|madde)\s*(\d+)`;

// İçtihat atıf: "Yargıtay 9. Hukuk Dairesi, T: 14.03.2024, E: 2024/123, K: 2024/456"
// veya kısa: "Yarg. 9. HD, E. 2024/123"
const ICTIHAT_SRC =
    String.raw`(?:Yargıtay|Yarg\.)\s+\S[^\n]{4,90}?E[.:]\s*(\d{4})\/(\d+)(?:[^\n]{0,30}K[.:]\s*\d{4}\/\d+)?`;

// Derlenmiş regex'ler (global flag — exec ile kullanmak için ayrı instance)
const MADDE_RE   = new RegExp(MADDE_SRC,   "gi");
const ICTIHAT_RE = new RegExp(ICTIHAT_SRC, "gi");

// ── Tipler ───────────────────────────────────────────────────────────────────

interface TextSeg    { type: "text";    content: string }
interface MaddeSeg   { type: "madde";   content: string; kanun: string; madde: number }
interface IctihatSeg { type: "ictihat"; content: string; esas_no: string; daire_text: string }

type Segment = TextSeg | MaddeSeg | IctihatSeg;

interface MaddeBilgi {
    kanun: string; ad: string; madde_no: number;
    metin: string | null; kaynak_url: string | null;
}

interface DogrulamaSonuc {
    yukleniyor: boolean;
    bulundu:    boolean | null;
    aciklama:   string;
    karar_link: string | null;
}

// ── Parsing ──────────────────────────────────────────────────────────────────

function ayristir(text: string): Segment[] {
    // Tüm eşleşmeleri konuma göre topla
    type Hit = { index: number; end: number; seg: MaddeSeg | IctihatSeg };
    const hits: Hit[] = [];

    // Kanun maddeleri
    const mr = new RegExp(MADDE_SRC, "gi");
    let m: RegExpExecArray | null;
    while ((m = mr.exec(text)) !== null) {
        hits.push({
            index: m.index,
            end:   m.index + m[0].length,
            seg:   { type: "madde", content: m[0], kanun: m[1].toUpperCase(), madde: parseInt(m[2]) },
        });
    }

    // İçtihat atıfları
    const ir = new RegExp(ICTIHAT_SRC, "gi");
    while ((m = ir.exec(text)) !== null) {
        // Kanun maddesi eşleşmesiyle çakışıyor mu?
        const overlap = hits.some(h => m!.index < h.end && m!.index + m![0].length > h.index);
        if (overlap) continue;
        // Esas no: YYYY/NNNN
        const esas_no = `${m[1]}/${m[2]}`;
        hits.push({
            index: m.index,
            end:   m.index + m[0].length,
            seg:   { type: "ictihat", content: m[0], esas_no, daire_text: m[0] },
        });
    }

    // Konuma göre sırala
    hits.sort((a, b) => a.index - b.index);

    // Segmentlere dönüştür
    const segs: Segment[] = [];
    let last = 0;
    for (const h of hits) {
        if (h.index > last) segs.push({ type: "text", content: text.slice(last, h.index) });
        segs.push(h.seg);
        last = h.end;
    }
    if (last < text.length) segs.push({ type: "text", content: text.slice(last) });
    return segs;
}

// ── Bileşen ──────────────────────────────────────────────────────────────────

export default function LegalTextRenderer({ text }: { text: string }) {
    const { token } = useAuth();

    // A5: mevzuat modal
    const [aktifMadde,   setAktifMadde]   = useState<MaddeBilgi | null>(null);
    const [maddeYukl,    setMaddeYukl]    = useState(false);

    // A7: içtihat doğrulama (esas_no → sonuç)
    const [dogrulama, setDogrulama] = useState<Record<string, DogrulamaSonuc>>({});

    const segs    = ayristir(text);
    const hasMadde   = segs.some(s => s.type === "madde");
    const hasIctihat = segs.some(s => s.type === "ictihat");

    // ── Mevzuat modal aç ──────────────────────────────────────────────────

    async function maddeAc(kanun: string, madde: number) {
        setMaddeYukl(true);
        setAktifMadde(null);
        try {
            const res = await fetch(
                `${API_BASE}/api/mevzuat/madde?kanun=${encodeURIComponent(kanun)}&madde=${madde}`,
                { headers: { Authorization: `Bearer ${token}` } },
            );
            setAktifMadde(await res.json());
        } catch {
            setAktifMadde({ kanun, ad: kanun, madde_no: madde, metin: null, kaynak_url: null });
        } finally {
            setMaddeYukl(false);
        }
    }

    // ── İçtihat doğrula ──────────────────────────────────────────────────

    async function dogrula(seg: IctihatSeg) {
        const key = seg.esas_no;
        if (dogrulama[key]?.yukleniyor) return;

        setDogrulama(prev => ({ ...prev, [key]: { yukleniyor: true, bulundu: null, aciklama: "", karar_link: null } }));
        try {
            const res = await fetch(`${API_BASE}/api/ictihat/dogrula`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ esas_no: seg.esas_no, daire: "" }),
            });
            const veri = await res.json();
            setDogrulama(prev => ({
                ...prev,
                [key]: {
                    yukleniyor: false,
                    bulundu:    veri.bulundu,
                    aciklama:   veri.aciklama,
                    karar_link: veri.karar?.orijinal_link ?? null,
                },
            }));
        } catch {
            setDogrulama(prev => ({ ...prev, [key]: { yukleniyor: false, bulundu: false, aciklama: "Bağlantı hatası.", karar_link: null } }));
        }
    }

    // ── Render ───────────────────────────────────────────────────────────

    return (
        <>
            {/* İpucu satırı */}
            {(hasMadde || hasIctihat) && (
                <p style={{ fontSize: "0.68rem", color: "var(--muted)", marginBottom: "0.5rem", letterSpacing: "0.04em" }}>
                    {hasMadde   && "Altın: kanun maddesi (tıkla → metin). "}
                    {hasIctihat && "Turuncu: içtihat atıfı (tıkla → doğrula)."}
                </p>
            )}

            <span style={{ whiteSpace: "pre-wrap", fontFamily: "Georgia, serif", fontSize: "0.875rem", lineHeight: 1.8 }}>
                {segs.map((s, i) => {
                    if (s.type === "text") return <span key={i}>{s.content}</span>;

                    if (s.type === "madde") return (
                        <button
                            key={i}
                            onClick={() => maddeAc(s.kanun, s.madde)}
                            title={`${s.kanun} m.${s.madde} — madde metnini görüntüle`}
                            style={{
                                display: "inline", verticalAlign: "baseline",
                                padding: "0 3px",
                                background: "rgba(201,168,76,0.1)",
                                border: "1px solid rgba(201,168,76,0.4)",
                                borderRadius: "3px", color: "var(--gold)",
                                fontSize: "inherit", fontFamily: "inherit",
                                lineHeight: "inherit", cursor: "pointer",
                            }}
                        >
                            {s.content}
                        </button>
                    );

                    // ictihat seg
                    const d = dogrulama[s.esas_no];
                    const verified = d && !d.yukleniyor && d.bulundu !== null;
                    const borderCol = verified
                        ? (d.bulundu ? "#4ade80" : "#f87171")
                        : "rgba(251,146,60,0.5)";
                    const textCol = verified
                        ? (d.bulundu ? "#4ade80" : "#f87171")
                        : "#fb923c";

                    return (
                        <span key={i} style={{ display: "inline", position: "relative" }}>
                            <button
                                onClick={() => !d || (!d.yukleniyor && d.bulundu === null) ? dogrula(s) : undefined}
                                title={
                                    d?.yukleniyor ? "Doğrulanıyor…" :
                                    d?.bulundu === true  ? `✓ Karar doğrulandı — ${d.aciklama}` :
                                    d?.bulundu === false ? `⚠ ${d.aciklama}` :
                                    "Tıkla → yargi-mcp ile doğrula"
                                }
                                style={{
                                    display: "inline", verticalAlign: "baseline",
                                    padding: "0 3px",
                                    background: "rgba(251,146,60,0.08)",
                                    border: `1px solid ${borderCol}`,
                                    borderRadius: "3px", color: textCol,
                                    fontSize: "inherit", fontFamily: "inherit",
                                    lineHeight: "inherit",
                                    cursor: verified && d.bulundu ? "default" : "pointer",
                                }}
                            >
                                {s.content}
                                {d?.yukleniyor && " ⟳"}
                                {verified && d.bulundu  && " ✓"}
                                {verified && !d.bulundu && " ⚠"}
                            </button>
                            {/* Doğrulandıysa ve link varsa küçük "→" bağlantısı */}
                            {verified && d.bulundu && d.karar_link && (
                                <a
                                    href={d.karar_link}
                                    target="_blank"
                                    rel="noreferrer"
                                    title="Karara git"
                                    style={{
                                        fontSize: "0.7rem", color: "#4ade80",
                                        textDecoration: "none", marginLeft: "2px",
                                        verticalAlign: "super",
                                    }}
                                >
                                    ↗
                                </a>
                            )}
                        </span>
                    );
                })}
            </span>

            {/* Mevzuat Modal (A5) */}
            {(maddeYukl || aktifMadde) && (
                <div
                    onClick={() => setAktifMadde(null)}
                    style={{
                        position: "fixed", inset: 0,
                        background: "rgba(0,0,0,0.65)",
                        display: "flex", alignItems: "center", justifyContent: "center",
                        zIndex: 1000, padding: "1rem",
                    }}
                >
                    <div
                        onClick={e => e.stopPropagation()}
                        style={{
                            background: "var(--surface)", border: "1px solid var(--border)",
                            borderRadius: "10px", padding: "1.5rem",
                            maxWidth: "560px", width: "100%",
                            maxHeight: "70vh", overflowY: "auto",
                        }}
                    >
                        {maddeYukl ? (
                            <p style={{ color: "var(--muted)", fontSize: "0.875rem" }}>Yükleniyor…</p>
                        ) : aktifMadde && (
                            <>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                                    <div>
                                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: "0.25rem" }}>
                                            {aktifMadde.ad}
                                        </p>
                                        <p style={{ fontSize: "1rem", fontWeight: 700, color: "var(--text)" }}>
                                            Madde {aktifMadde.madde_no}
                                        </p>
                                    </div>
                                    <button onClick={() => setAktifMadde(null)} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.2rem", cursor: "pointer" }}>×</button>
                                </div>
                                {aktifMadde.metin ? (
                                    <pre style={{
                                        fontSize: "0.82rem", lineHeight: 1.7, color: "var(--text)",
                                        whiteSpace: "pre-wrap", fontFamily: "inherit", marginBottom: "1rem",
                                        background: "var(--bg)", border: "1px solid var(--border)",
                                        borderRadius: "6px", padding: "0.75rem",
                                    }}>
                                        {aktifMadde.metin}
                                    </pre>
                                ) : (
                                    <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1rem" }}>
                                        Bu kanun henüz yerel veritabanında indeksli değil.
                                    </p>
                                )}
                                {aktifMadde.kaynak_url && (
                                    <a href={aktifMadde.kaynak_url} target="_blank" rel="noreferrer"
                                        style={{ display: "inline-block", padding: "0.4rem 1rem", border: "1px solid var(--gold)", borderRadius: "5px", color: "var(--gold)", fontSize: "0.8rem", textDecoration: "none" }}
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
