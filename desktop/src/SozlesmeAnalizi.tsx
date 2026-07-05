/**
 * SozlesmeAnalizi.tsx — C20: Sözleşme İnceleme ve Risk Analizi
 *
 * Sözleşme metnindeki tek taraflı/haksız maddeleri sıralanabilir tablo olarak gösterir.
 */
import { useState, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import MascotSprite from "./components/MascotSprite";

interface SozlesmeRisk {
    madde_no: string;
    risk_turu: string;
    metin_parcasi: string;
    risk_aciklama: string;
    oneri: string;
    risk_seviyesi: "yüksek" | "orta" | "düşük";
}

interface Props {
    davaId:   string;
    belgeId:  string;
    belgeAdi: string;
    onKapat:  () => void;
}

const RISK_STIL: Record<string, { renk: string; bg: string; sira: number }> = {
    "yüksek": { renk: "var(--error-text)", bg: "var(--error-bg)", sira: 0 },
    "orta":   { renk: "var(--warn)", bg: "var(--warn-bg)",  sira: 1 },
    "düşük":  { renk: "var(--success)", bg: "var(--success-bg)",  sira: 2 },
};

const TUR_RENK: Record<string, string> = {
    "Cezai Şart":       "var(--error-text)",
    "Belirsiz Hüküm":   "var(--warn)",
    "Tek Taraflı Hak":  "var(--warn)",
    "Fesih Riski":      "var(--purple)",
    "Ödeme Riski":      "var(--blue)",
    "Gizlilik Açığı":   "var(--success)",
    "Diğer":            "var(--text-muted)",
};

type SiralamaAlan = "risk_seviyesi" | "risk_turu" | "madde_no";
type SiralamaYon  = "asc" | "desc";

export default function SozlesmeAnalizi({ davaId, belgeId, belgeAdi, onKapat }: Props) {
    const { token } = useAuth();
    const [riskler,      setRiskler]      = useState<SozlesmeRisk[]>([]);
    const [yukleniyor,   setYukleniyor]   = useState(true);
    const [hata,         setHata]         = useState<string | null>(null);
    const [siralamaAlan, setSiralamaAlan] = useState<SiralamaAlan>("risk_seviyesi");
    const [siralamaYon,  setSiralamaYon]  = useState<SiralamaYon>("asc");
    const [aktifTur,     setAktifTur]     = useState<string | null>(null);

    useEffect(() => { analizeEt(); }, []);

    async function analizeEt() {
        setYukleniyor(true);
        setHata(null);
        try {
            const res = await fetch(
                `${API_BASE}/api/kasam/${davaId}/belge/${belgeId}/sozlesme`,
                { method: "POST", headers: { Authorization: `Bearer ${token}` } },
            );
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Analiz hatası.");
            }
            const { riskler: veri } = await res.json();
            setRiskler(veri);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setYukleniyor(false);
        }
    }

    function sirala(alan: SiralamaAlan) {
        if (siralamaAlan === alan) setSiralamaYon(y => y === "asc" ? "desc" : "asc");
        else { setSiralamaAlan(alan); setSiralamaYon("asc"); }
    }

    const turler = [...new Set(riskler.map(r => r.risk_turu))].sort();
    const gorunenler = aktifTur ? riskler.filter(r => r.risk_turu === aktifTur) : riskler;

    const siraliTablo = [...gorunenler].sort((a, b) => {
        let fark = 0;
        if (siralamaAlan === "risk_seviyesi") fark = (RISK_STIL[a.risk_seviyesi]?.sira ?? 3) - (RISK_STIL[b.risk_seviyesi]?.sira ?? 3);
        else if (siralamaAlan === "risk_turu") fark = a.risk_turu.localeCompare(b.risk_turu, "tr");
        else fark = a.madde_no.localeCompare(b.madde_no, "tr");
        return siralamaYon === "asc" ? fark : -fark;
    });

    function OkuIkonu({ alan }: { alan: SiralamaAlan }) {
        if (siralamaAlan !== alan) return <span style={{ opacity: 0.3, marginLeft: "0.3rem" }}>↕</span>;
        return <span style={{ marginLeft: "0.3rem" }}>{siralamaYon === "asc" ? "↑" : "↓"}</span>;
    }

    return (
        <div style={{ background: "var(--bg)", border: "1px solid var(--border-gold)", borderTop: "none", borderRadius: "0 0 8px 8px" }}>
            {/* Başlık */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.65rem 1rem", borderBottom: "1px solid var(--border)", background: "var(--surface)" }}>
                <div>
                    <span style={{ fontSize: "0.78rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase" }}>Sözleşme Analizi</span>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.1rem" }}>📋 {belgeAdi}</p>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                    {!yukleniyor && <button onClick={analizeEt} style={{ padding: "0.25rem 0.65rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: "var(--muted)", fontSize: "0.72rem", cursor: "pointer" }}>Yenile</button>}
                    <button onClick={onKapat} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.1rem", cursor: "pointer" }}>×</button>
                </div>
            </div>

            {/* İçerik */}
            <div style={{ padding: "1rem", overflowX: "auto" }}>
                {yukleniyor && (
                    <div style={{ textAlign: "center", padding: "2.5rem 0" }}>
                        <div style={{ display: "flex", justifyContent: "center", marginBottom: "1rem" }}>
                            <MascotSprite anim="run" size={64} />
                        </div>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>Sözleşme analiz ediliyor… (30–60 sn)</p>
                    </div>
                )}

                {hata && (
                    <div style={{ padding: "0.75rem 1rem", background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "6px", color: "var(--error-text)", fontSize: "0.82rem" }}>
                        {hata}
                        <button onClick={analizeEt} style={{ marginLeft: "1rem", background: "transparent", border: "1px solid var(--error-text)", borderRadius: "4px", color: "var(--error-text)", fontSize: "0.75rem", padding: "0.2rem 0.5rem", cursor: "pointer" }}>Tekrar Dene</button>
                    </div>
                )}

                {!yukleniyor && !hata && riskler.length === 0 && (
                    <div style={{ textAlign: "center", padding: "2rem 0" }}>
                        <p style={{ fontSize: "1.5rem", marginBottom: "0.5rem" }}>✅</p>
                        <p style={{ fontSize: "0.85rem", color: "var(--text)", fontWeight: 600 }}>Risk tespit edilmedi</p>
                        <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.3rem" }}>Sözleşmede belirgin haksız madde bulunamadı.</p>
                    </div>
                )}

                {!yukleniyor && riskler.length > 0 && (
                    <>
                        {/* Özet */}
                        <div style={{ display: "flex", gap: "0.75rem", marginBottom: "0.875rem", flexWrap: "wrap", alignItems: "center" }}>
                            {(["yüksek", "orta", "düşük"] as const).map(sev => {
                                const count = riskler.filter(r => r.risk_seviyesi === sev).length;
                                const s = RISK_STIL[sev];
                                return count > 0 ? (
                                    <span key={sev} style={{ padding: "0.2rem 0.65rem", background: s.bg, border: `1px solid ${s.renk}`, borderRadius: "4px", color: s.renk, fontSize: "0.75rem" }}>{count} {sev}</span>
                                ) : null;
                            })}
                            <span style={{ fontSize: "0.72rem", color: "var(--muted)" }}>Toplam {riskler.length} risk</span>
                        </div>

                        {/* Tür filtreleri */}
                        <div style={{ display: "flex", gap: "0.4rem", marginBottom: "0.875rem", flexWrap: "wrap" }}>
                            <button onClick={() => setAktifTur(null)} style={{ padding: "0.2rem 0.6rem", borderRadius: "4px", fontSize: "0.72rem", cursor: "pointer", background: aktifTur === null ? "var(--gold-glow)" : "transparent", border: `1px solid ${aktifTur === null ? "var(--border-gold)" : "var(--border)"}`, color: aktifTur === null ? "var(--gold)" : "var(--muted)" }}>Tümü</button>
                            {turler.map(tur => {
                                const renk = TUR_RENK[tur] ?? "var(--muted)";
                                const aktif = aktifTur === tur;
                                return (
                                    <button key={tur} onClick={() => setAktifTur(aktif ? null : tur)} style={{ padding: "0.2rem 0.6rem", borderRadius: "4px", fontSize: "0.72rem", cursor: "pointer", background: aktif ? `color-mix(in srgb, ${renk} 13%, transparent)` : "transparent", border: `1px solid ${aktif ? renk : "var(--border)"}`, color: aktif ? renk : "var(--muted)" }}>
                                        {tur} ({riskler.filter(r => r.risk_turu === tur).length})
                                    </button>
                                );
                            })}
                        </div>

                        {/* Tablo */}
                        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem" }}>
                            <thead>
                                <tr style={{ borderBottom: "2px solid var(--border)" }}>
                                    {[
                                        { key: "madde_no"      as SiralamaAlan, label: "Madde",      width: "10%" },
                                        { key: "risk_turu"     as SiralamaAlan, label: "Risk Türü",  width: "14%" },
                                        { key: "risk_seviyesi" as SiralamaAlan, label: "Seviye",     width: "8%"  },
                                        { key: null,                            label: "İlgili Hüküm", width: "22%" },
                                        { key: null,                            label: "Risk",        width: "22%" },
                                        { key: null,                            label: "Öneri",       width: "24%" },
                                    ].map((col, ci) => (
                                        <th key={ci} style={{ padding: "0.5rem 0.6rem", textAlign: "left", color: "var(--muted)", fontWeight: 600, fontSize: "0.7rem", letterSpacing: "0.06em", textTransform: "uppercase", cursor: col.key ? "pointer" : "default", userSelect: "none", width: col.width }} onClick={() => col.key && sirala(col.key)}>
                                            {col.label}{col.key && <OkuIkonu alan={col.key} />}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {siraliTablo.map((item, idx) => {
                                    const s = RISK_STIL[item.risk_seviyesi] ?? RISK_STIL["düşük"];
                                    const turRenk = TUR_RENK[item.risk_turu] ?? "var(--muted)";
                                    return (
                                        <tr key={idx} style={{ borderBottom: "1px solid var(--border)", background: idx % 2 === 0 ? "transparent" : "var(--surface-2)" }}>
                                            <td style={{ padding: "0.6rem", color: "var(--muted)", verticalAlign: "top", fontSize: "0.75rem" }}>{item.madde_no}</td>
                                            <td style={{ padding: "0.6rem", verticalAlign: "top" }}>
                                                <span style={{ display: "inline-block", padding: "0.15rem 0.4rem", background: `color-mix(in srgb, ${turRenk} 10%, transparent)`, border: `1px solid color-mix(in srgb, ${turRenk} 40%, transparent)`, borderRadius: "4px", color: turRenk, fontSize: "0.68rem" }}>{item.risk_turu}</span>
                                            </td>
                                            <td style={{ padding: "0.6rem", verticalAlign: "top" }}>
                                                <span style={{ padding: "0.15rem 0.45rem", background: s.bg, border: `1px solid ${s.renk}`, borderRadius: "4px", color: s.renk, fontSize: "0.7rem", whiteSpace: "nowrap" }}>{item.risk_seviyesi}</span>
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--muted)", lineHeight: 1.5, verticalAlign: "top", fontStyle: "italic", fontSize: "0.78rem" }}>{item.metin_parcasi}</td>
                                            <td style={{ padding: "0.6rem", color: "var(--error-text)", lineHeight: 1.55, verticalAlign: "top" }}>{item.risk_aciklama}</td>
                                            <td style={{ padding: "0.6rem", color: "var(--success)", lineHeight: 1.55, verticalAlign: "top" }}>{item.oneri}</td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </>
                )}
            </div>
        </div>
    );
}
