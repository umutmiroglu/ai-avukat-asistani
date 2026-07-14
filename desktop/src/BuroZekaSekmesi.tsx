/**
 * BuroZekaSekmesi.tsx — B10: Büro Zeka Paneli
 *
 * 2 alt sekme:
 *   dashboard  — Anlık metrikler (finans + kazanma + skill + aktivite)
 *   insight    — Yapay zeka koç haftalık brifing
 */

import { useState, useEffect } from "react";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

const API = import.meta.env.VITE_API_BASE ?? "https://api.jussi.tr";

/* ── Tip tanımları ────────────────────────────────────────────────────────── */
interface FinansOzet {
    toplam_dava: number;
    toplam_ucret: number;
    tahsil_edilen: number;
    bekleyen_alacak: number;
    muvekkil_sayisi: number;
    tahsilat_orani: number;
    toplam_gider: number;
    net_kar: number;
    aylik_gelir?: { ay: string; ucret: number; tahsilat: number }[];
}
interface KazanmaOzet { toplam: number; dogru: number; oran: number; }
interface Skill        { ad: string; kullanim_sayisi: number; }
interface BuroOzet {
    finans:   FinansOzet;
    kazanma:  KazanmaOzet;
    skills:   Skill[];
    aktivite: { son_30_gun_job: number };
}
interface Aksiyon { aksiyon: string; oncelik: string; }
interface InsightJson {
    saglik: "iyi" | "dikkat" | "acil";
    ozet: string;
    riskler: string[];
    firsatlar: string[];
    aksiyonlar: Aksiyon[];
    finans_yorum: string;
    kazanma_yorum: string;
    aktivite_yorum: string;
}

type AltSekme = "dashboard" | "insight";

/* ── Yardımcılar ─────────────────────────────────────────────────────────── */
function para(n: number) {
    return new Intl.NumberFormat("tr-TR", { style: "currency", currency: "TRY", maximumFractionDigits: 0 }).format(n);
}
function saglikRenk(s?: string) {
    if (s === "iyi")    return "var(--success)";
    if (s === "acil")   return "var(--error-text)";
    return "var(--gold)";
}
function saglikEmoji(s?: string) {
    if (s === "iyi")    return <Ikon name="check" size={14} />;
    if (s === "acil")   return <Ikon name="x" size={14} />;
    return <Ikon name="warn" size={14} />;
}
function oncelikRenk(o: string) {
    if (o === "yüksek") return "var(--error-text)";
    if (o === "orta")   return "var(--gold)";
    return "var(--success)";
}

/* ── Metrik kart ─────────────────────────────────────────────────────────── */
function MetrikKart({ baslik, deger, renk, alt }: {
    baslik: string; deger: string; renk?: string; alt?: string;
}) {
    return (
        <div style={{
            background: "var(--surface)", border: "1px solid var(--border)",
            borderRadius: 10, padding: "1rem 1.2rem", flex: 1, minWidth: 140,
        }}>
            <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginBottom: 6, letterSpacing: 0.5 }}>
                {baslik.toUpperCase()}
            </div>
            <div style={{ fontSize: "1.35rem", fontWeight: 700, color: renk ?? "var(--text)", lineHeight: 1 }}>
                {deger}
            </div>
            {alt && <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 4 }}>{alt}</div>}
        </div>
    );
}

/* ── Ana bileşen ─────────────────────────────────────────────────────────── */
const BURO_ZEKA_ACIKLAMALAR: Record<AltSekme, [string, string]> = {
    dashboard: ["Büro Metrikleri",  "Finans, kazanma oranı, beceri kullanımı ve aktivite özeti"],
    insight:   ["Yapay Zeka Koç Analizi", "Haftalık brifing, riskler, fırsatlar ve önerilen aksiyonlar"],
};

export default function BuroZekaSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();
    const [altSekme, setAltSekme] = useState<AltSekme>("dashboard");

    // Dashboard state
    const [ozet, setOzet]             = useState<BuroOzet | null>(null);
    const [ozetYuk, setOzetYuk]       = useState(false);
    const [ozetHata, setOzetHata]     = useState("");

    // Insight state
    const [insight, setInsight]         = useState<InsightJson | null>(null);
    const [hamInsight, setHamInsight]   = useState("");
    const [insightYuk, setInsightYuk]   = useState(false);
    const [insightHata, setInsightHata] = useState("");

    const headers = { "Content-Type": "application/json", "Authorization": `Bearer ${token}` };

    const { baslat: jobBaslat } = useJobStatus("/api/buro-zeka/ai-insight", {
        interval: 2500,
        headers,
        onDone: (s) => { setInsightYuk(false); parseInsight(s); },
        onError: (msg) => { setInsightYuk(false); setInsightHata(msg); },
    });

    /* -- Özet yükle -- */
    async function ozetYukle() {
        setOzetYuk(true); setOzetHata("");
        try {
            const res = await fetch(`${API}/api/buro-zeka/ozet`, { headers });
            if (!res.ok) throw new Error(await res.text());
            setOzet(await res.json());
        } catch (e: any) { setOzetHata(e.message); }
        finally { setOzetYuk(false); }
    }

    /* -- Son insight yükle -- */
    async function sonInsightYukle() {
        try {
            const res = await fetch(`${API}/api/buro-zeka/son-insight`, { headers });
            const d = await res.json();
            if (d.insight) parseInsight(d.insight);
        } catch (_) { /* sessiz */ }
    }

    // Dashboard sekmesine geçince yükle
    useEffect(() => {
        if (altSekme === "dashboard") ozetYukle();
        if (altSekme === "insight")   sonInsightYukle();
    }, [altSekme]);

    function parseInsight(raw: string) {
        setHamInsight(raw);
        try {
            let temiz = raw.trim();
            if (temiz.startsWith("```")) {
                const satirlar = temiz.split("\n");
                const bitis = satirlar[satirlar.length - 1].startsWith("```")
                    ? satirlar.length - 1 : satirlar.length;
                temiz = satirlar.slice(1, bitis).join("\n");
            }
            setInsight(JSON.parse(temiz));
        } catch (_) { setInsight(null); }
    }

    /* -- AI insight başlat -- */
    async function insightBaslat() {
        setInsightYuk(true); setInsightHata(""); setInsight(null); setHamInsight("");
        try {
            const res = await fetch(`${API}/api/buro-zeka/ai-insight`, { method: "POST", headers });
            if (!res.ok) throw new Error(await res.text());
            const d = await res.json();
            jobBaslat(d.job_id);
        } catch (e: any) { setInsightYuk(false); setInsightHata(e.message); }
    }

    /* ── Tab stili ── */
    const tabBtn = (id: AltSekme): React.CSSProperties => ({
        padding: "0.5rem 1.1rem",
        background: "transparent",
        border: "none",
        borderBottom: altSekme === id ? "2px solid var(--blue)" : "2px solid transparent",
        color: altSekme === id ? "var(--blue)" : "var(--muted)",
        fontSize: "0.82rem",
        fontWeight: altSekme === id ? 600 : 400,
        cursor: "pointer",
        fontFamily: "var(--font-body)",
        transition: "color 0.15s, border-color 0.15s",
    });

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            {/* Alt sekme nav */}
            <div data-tur="buro_zeka-nav" style={{ display: "flex", borderBottom: "1px solid var(--border)", gap: 4 }}>
                <button style={tabBtn("dashboard")} onClick={() => { setAltSekme("dashboard"); goster(...BURO_ZEKA_ACIKLAMALAR.dashboard); }}>Büro Metrikleri</button>
                <button data-tur="buro_zeka-insight" data-tur-tetik="buro_zeka:insight" style={tabBtn("insight")}   onClick={() => { setAltSekme("insight");   goster(...BURO_ZEKA_ACIKLAMALAR.insight);   }}>Yapay Zeka Koç Analizi</button>
            </div>

            {/* ═══ DASHBOARD ════════════════════════════════════════════════ */}
            {altSekme === "dashboard" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
                    {ozetHata && (
                        <div style={{ color: "var(--error-text)", fontSize: "0.83rem", background: "var(--error-bg)",
                                      border: "1px solid var(--error-text)", borderRadius: 8, padding: "0.7rem 1rem" }}>
                            {ozetHata}
                        </div>
                    )}
                    {ozetYuk && <div style={{ color: "var(--muted)", fontSize: "0.83rem" }}>Veriler yükleniyor...</div>}

                    {ozet && (
                        <>
                            {/* Finans */}
                            <div>
                                <div style={{ fontSize: "0.72rem", color: "var(--muted)", fontWeight: 700,
                                              letterSpacing: 1, marginBottom: "0.6rem" }}>
                                    FİNANS
                                </div>
                                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem" }}>
                                    <MetrikKart baslik="Toplam Ücret"
                                        deger={para(ozet.finans?.toplam_ucret ?? 0)}
                                        alt={`${ozet.finans?.toplam_dava ?? 0} dava`} />
                                    <MetrikKart baslik="Tahsil Edilen"
                                        deger={para(ozet.finans?.tahsil_edilen ?? 0)}
                                        renk="var(--success)"
                                        alt={`%${Math.round(ozet.finans?.tahsilat_orani ?? 0)} tahsilat`} />
                                    <MetrikKart baslik="Bekleyen Alacak"
                                        deger={para(ozet.finans?.bekleyen_alacak ?? 0)}
                                        renk={(ozet.finans?.bekleyen_alacak ?? 0) > 0 ? "var(--error-text)" : "var(--text)"} />
                                    <MetrikKart baslik="Müvekkil Sayısı"
                                        deger={String(ozet.finans?.muvekkil_sayisi ?? 0)} />
                                </div>
                            </div>

                            {/* Kazanma + Aktivite */}
                            <div>
                                <div style={{ fontSize: "0.72rem", color: "var(--muted)", fontWeight: 700,
                                              letterSpacing: 1, marginBottom: "0.6rem" }}>
                                    PERFORMANS
                                </div>
                                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem" }}>
                                    <MetrikKart baslik="Tahmin Doğruluğu"
                                        deger={ozet.kazanma?.toplam ? `%${ozet.kazanma.oran}` : "—"}
                                        renk={(ozet.kazanma?.oran ?? 0) >= 60 ? "var(--success)" : "var(--gold)"}
                                        alt={`${ozet.kazanma?.dogru ?? 0}/${ozet.kazanma?.toplam ?? 0} tahmin`} />
                                    <MetrikKart baslik="Yapay Zeka Analizi (30 gün)"
                                        deger={String(ozet.aktivite?.son_30_gun_job ?? 0)}
                                        alt="yapılan analiz sayısı" />
                                </div>
                            </div>

                            {/* Skill kullanımı */}
                            {ozet.skills && ozet.skills.length > 0 && (
                                <div>
                                    <div style={{ fontSize: "0.72rem", color: "var(--muted)", fontWeight: 700,
                                                  letterSpacing: 1, marginBottom: "0.6rem" }}>
                                        EN ÇOK KULLANILAN BECERİLER
                                    </div>
                                    <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", maxWidth: 480 }}>
                                        {ozet.skills.map((s, i) => (
                                            <div key={i} style={{
                                                display: "flex", alignItems: "center", gap: "0.75rem",
                                                background: "var(--surface)", borderRadius: 8,
                                                padding: "0.5rem 0.9rem",
                                                border: "1px solid var(--border)",
                                            }}>
                                                <span style={{ color: "var(--gold)", fontWeight: 700, minWidth: 20 }}>
                                                    #{i + 1}
                                                </span>
                                                <span style={{ flex: 1, fontSize: "0.83rem" }}>{s.ad}</span>
                                                <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                                                    {s.kullanim_sayisi} kez
                                                </span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            <button onClick={ozetYukle} style={{
                                alignSelf: "flex-start", padding: "0.45rem 1rem",
                                background: "transparent", border: "1px solid var(--border)",
                                borderRadius: 7, color: "var(--muted)", cursor: "pointer", fontSize: "0.78rem",
                            }}>
                                ↻ Yenile
                            </button>
                        </>
                    )}
                </div>
            )}

            {/* ═══ AI INSIGHT ═══════════════════════════════════════════════ */}
            {altSekme === "insight" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
                        <button
                            data-tur="buro_zeka-baslat"
                            onClick={insightBaslat}
                            disabled={insightYuk}
                            style={{
                                padding: "0.65rem 1.4rem", background: "var(--blue)",
                                border: "none", borderRadius: 8, color: "#fff",
                                fontWeight: 600, fontSize: "0.87rem",
                                cursor: insightYuk ? "not-allowed" : "pointer",
                                opacity: insightYuk ? 0.65 : 1,
                            }}
                        >
                            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                                {insightYuk
                                    ? <><Ikon name="bekle" size={14} /> Analiz yapılıyor...</>
                                    : <><Ikon name="ai"    size={14} /> Yapay Zeka Koç Analizi Başlat</>}
                            </span>
                        </button>
                        {insight && (
                            <div style={{
                                display: "flex", alignItems: "center", gap: 6,
                                fontWeight: 700, fontSize: "0.9rem",
                                color: saglikRenk(insight.saglik),
                            }}>
                                {saglikEmoji(insight.saglik)} Büro Sağlığı: {insight.saglik.charAt(0).toUpperCase() + insight.saglik.slice(1)}
                            </div>
                        )}
                    </div>

                    {insightHata && (
                        <div style={{ color: "var(--error-text)", fontSize: "0.83rem", background: "var(--error-bg)",
                                      border: "1px solid var(--error-text)", borderRadius: 8, padding: "0.7rem 1rem" }}>
                            {insightHata}
                        </div>
                    )}

                    {insightYuk && (
                        <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>
                            Yapay zeka büro verilerini analiz ediyor, brifing hazırlanıyor...
                        </div>
                    )}

                    {insight && (
                        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                            {/* Özet */}
                            <div style={{
                                background: "var(--surface)", border: `1.5px solid ${saglikRenk(insight.saglik)}`,
                                borderRadius: 12, padding: "1rem 1.2rem",
                            }}>
                                <div style={{ fontSize: "0.72rem", color: saglikRenk(insight.saglik),
                                              fontWeight: 700, letterSpacing: 1, marginBottom: 8 }}>
                                    GENEL DEĞERLENDİRME
                                </div>
                                <div style={{ fontSize: "0.9rem", lineHeight: 1.6 }}>{insight.ozet}</div>
                            </div>

                            {/* Riskler + Fırsatlar */}
                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
                                {insight.riskler?.length > 0 && (
                                    <div style={{ background: "var(--surface)", border: "1px solid var(--error-text)",
                                                  borderRadius: 10, padding: "0.9rem 1rem" }}>
                                        <div style={{ fontSize: "0.72rem", color: "var(--error-text)", fontWeight: 700,
                                                      letterSpacing: 1, marginBottom: 8, display: "flex", alignItems: "center", gap: 4 }}>
                                            <Ikon name="warn" size={12} /> RİSKLER
                                        </div>
                                        {insight.riskler.map((r, i) => (
                                            <div key={i} style={{ fontSize: "0.82rem", lineHeight: 1.5,
                                                                   marginBottom: 4, color: "var(--text)" }}>
                                                • {r}
                                            </div>
                                        ))}
                                    </div>
                                )}
                                {insight.firsatlar?.length > 0 && (
                                    <div style={{ background: "var(--surface)", border: "1px solid var(--success)",
                                                  borderRadius: 10, padding: "0.9rem 1rem" }}>
                                        <div style={{ fontSize: "0.72rem", color: "var(--success)", fontWeight: 700,
                                                      letterSpacing: 1, marginBottom: 8, display: "flex", alignItems: "center", gap: 4 }}>
                                            <Ikon name="ai" size={12} /> FIRSATLAR
                                        </div>
                                        {insight.firsatlar.map((f, i) => (
                                            <div key={i} style={{ fontSize: "0.82rem", lineHeight: 1.5,
                                                                   marginBottom: 4, color: "var(--text)" }}>
                                                • {f}
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>

                            {/* Aksiyonlar */}
                            {insight.aksiyonlar?.length > 0 && (
                                <div>
                                    <div style={{ fontSize: "0.72rem", color: "var(--muted)", fontWeight: 700,
                                                  letterSpacing: 1, marginBottom: "0.5rem" }}>
                                        AKSİYONLAR
                                    </div>
                                    <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                                        {insight.aksiyonlar.map((a, i) => (
                                            <div key={i} style={{
                                                display: "flex", gap: "0.75rem", alignItems: "flex-start",
                                                background: "var(--surface)", borderRadius: 8,
                                                padding: "0.6rem 0.9rem",
                                                border: "1px solid var(--border)",
                                                borderLeft: `3px solid ${oncelikRenk(a.oncelik)}`,
                                            }}>
                                                <span style={{ fontWeight: 700, fontSize: "0.78rem",
                                                               color: oncelikRenk(a.oncelik), minWidth: 52 }}>
                                                    {a.oncelik.toUpperCase()}
                                                </span>
                                                <span style={{ fontSize: "0.83rem", lineHeight: 1.5 }}>{a.aksiyon}</span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Alt yorumlar */}
                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "0.75rem" }}>
                                {[
                                    { baslik: "Finans", yorum: insight.finans_yorum },
                                    { baslik: "Kazanma Modeli", yorum: insight.kazanma_yorum },
                                    { baslik: "Aktivite", yorum: insight.aktivite_yorum },
                                ].map(({ baslik, yorum }) => yorum ? (
                                    <div key={baslik} style={{
                                        background: "var(--surface)", border: "1px solid var(--border)",
                                        borderRadius: 10, padding: "0.8rem 1rem",
                                    }}>
                                        <div style={{ fontSize: "0.68rem", color: "var(--muted)", fontWeight: 700,
                                                      letterSpacing: 1, marginBottom: 6 }}>
                                            {baslik.toUpperCase()}
                                        </div>
                                        <div style={{ fontSize: "0.8rem", lineHeight: 1.5, color: "var(--text)" }}>
                                            {yorum}
                                        </div>
                                    </div>
                                ) : null)}
                            </div>
                        </div>
                    )}

                    {/* Ham JSON fallback */}
                    {!insight && hamInsight && (
                        <pre style={{ fontSize: "0.78rem", color: "var(--muted)", overflow: "auto",
                                      background: "var(--surface)", borderRadius: 8, padding: "0.8rem",
                                      maxHeight: 400 }}>
                            {hamInsight}
                        </pre>
                    )}
                </div>
            )}
        </div>
    );
}
