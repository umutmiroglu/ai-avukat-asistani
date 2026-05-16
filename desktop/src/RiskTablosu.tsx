/**
 * RiskTablosu.tsx — B12: Tablo Bazlı Analiz ve Veri Çıkarımı
 *
 * PDF'den LLM ile risk/tutarsızlık tablosu üretir.
 * Sıralanabilir sütunlar + CSV indirme.
 */
import { useState, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";

interface RiskItem {
    id: number;
    konu: string;
    risk_seviyesi: "yüksek" | "orta" | "düşük";
    aciklama: string;
    oneri: string;
}

interface Props {
    davaId:   string;
    belgeId:  string;
    belgeAdi: string;
    onKapat:  () => void;
}

const RISK_RENK: Record<string, { renk: string; bg: string; sirala: number }> = {
    "yüksek": { renk: "#f87171", bg: "rgba(248,113,113,0.12)", sirala: 0 },
    "orta":   { renk: "#fb923c", bg: "rgba(251,146,60,0.12)",  sirala: 1 },
    "düşük":  { renk: "#4ade80", bg: "rgba(74,222,128,0.12)",  sirala: 2 },
};

type SiralamaAlan = "risk_seviyesi" | "konu" | "id";
type SiralamaYon  = "asc" | "desc";

function csvIndir(tablo: RiskItem[], belgeAdi: string) {
    const satirlar = [
        ["ID", "Konu", "Risk Seviyesi", "Açıklama", "Öneri"],
        ...tablo.map(r => [
            String(r.id),
            `"${r.konu.replace(/"/g, '""')}"`,
            r.risk_seviyesi,
            `"${r.aciklama.replace(/"/g, '""')}"`,
            `"${r.oneri.replace(/"/g, '""')}"`,
        ]),
    ];
    const csv = "﻿" + satirlar.map(r => r.join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `risk-analizi-${belgeAdi.replace(/\.pdf$/i, "")}.csv`;
    a.click();
    URL.revokeObjectURL(url);
}

export default function RiskTablosu({ davaId, belgeId, belgeAdi, onKapat }: Props) {
    const { token } = useAuth();

    const [tablo,      setTablo]      = useState<RiskItem[]>([]);
    const [yukleniyor, setYukleniyor] = useState(true);
    const [hata,       setHata]       = useState<string | null>(null);
    const [siralamaAlan, setSiralamaAlan] = useState<SiralamaAlan>("risk_seviyesi");
    const [siralamaYon,  setSiralamaYon]  = useState<SiralamaYon>("asc");

    useEffect(() => { analizeEt(); }, []);

    async function analizeEt() {
        setYukleniyor(true);
        setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/kasam/${davaId}/belge/${belgeId}/analiz`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Analiz hatası.");
            }
            const { tablo: veri } = await res.json();
            setTablo(veri);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setYukleniyor(false);
        }
    }

    function sirala(alan: SiralamaAlan) {
        if (siralamaAlan === alan) {
            setSiralamaYon(y => y === "asc" ? "desc" : "asc");
        } else {
            setSiralamaAlan(alan);
            setSiralamaYon("asc");
        }
    }

    const siraliTablo = [...tablo].sort((a, b) => {
        let fark = 0;
        if (siralamaAlan === "risk_seviyesi") {
            fark = (RISK_RENK[a.risk_seviyesi]?.sirala ?? 3) - (RISK_RENK[b.risk_seviyesi]?.sirala ?? 3);
        } else if (siralamaAlan === "konu") {
            fark = a.konu.localeCompare(b.konu, "tr");
        } else {
            fark = a.id - b.id;
        }
        return siralamaYon === "asc" ? fark : -fark;
    });

    function SiralamaOku({ alan }: { alan: SiralamaAlan }) {
        if (siralamaAlan !== alan) return <span style={{ opacity: 0.3, marginLeft: "0.3rem" }}>↕</span>;
        return <span style={{ marginLeft: "0.3rem" }}>{siralamaYon === "asc" ? "↑" : "↓"}</span>;
    }

    return (
        <div style={{
            background: "var(--bg)",
            border: "1px solid rgba(201,168,76,0.3)",
            borderTop: "none",
            borderRadius: "0 0 8px 8px",
        }}>
            {/* Başlık */}
            <div style={{
                display: "flex", justifyContent: "space-between", alignItems: "center",
                padding: "0.65rem 1rem",
                borderBottom: "1px solid var(--border)",
                background: "var(--surface)",
            }}>
                <div>
                    <span style={{ fontSize: "0.78rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase" }}>
                        Risk Analizi
                    </span>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.1rem" }}>
                        📄 {belgeAdi}
                    </p>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                    {tablo.length > 0 && (
                        <button
                            onClick={() => csvIndir(siraliTablo, belgeAdi)}
                            style={{
                                padding: "0.25rem 0.65rem", background: "transparent",
                                border: "1px solid var(--border)", borderRadius: "4px",
                                color: "var(--muted)", fontSize: "0.72rem", cursor: "pointer",
                            }}
                        >
                            CSV ↓
                        </button>
                    )}
                    {!yukleniyor && (
                        <button
                            onClick={analizeEt}
                            style={{
                                padding: "0.25rem 0.65rem", background: "transparent",
                                border: "1px solid var(--border)", borderRadius: "4px",
                                color: "var(--muted)", fontSize: "0.72rem", cursor: "pointer",
                            }}
                        >
                            Yenile
                        </button>
                    )}
                    <button
                        onClick={onKapat}
                        style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.1rem", cursor: "pointer" }}
                    >
                        ×
                    </button>
                </div>
            </div>

            {/* İçerik */}
            <div style={{ padding: "1rem", overflowX: "auto" }}>
                {yukleniyor && (
                    <div style={{ textAlign: "center", padding: "2.5rem 0" }}>
                        <div style={{
                            width: "32px", height: "32px", margin: "0 auto 1rem",
                            border: "3px solid var(--border)", borderTop: "3px solid var(--gold)",
                            borderRadius: "50%", animation: "jussi-spin 0.9s linear infinite",
                        }} />
                        <style>{`@keyframes jussi-spin { to { transform: rotate(360deg); } }`}</style>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            Belge analiz ediliyor… (30–60 sn sürebilir)
                        </p>
                    </div>
                )}

                {hata && (
                    <div style={{ padding: "0.75rem 1rem", background: "#3a1515", border: "1px solid #6b2020", borderRadius: "6px", color: "#f08080", fontSize: "0.82rem" }}>
                        {hata}
                        <button onClick={analizeEt} style={{ marginLeft: "1rem", background: "transparent", border: "1px solid #f08080", borderRadius: "4px", color: "#f08080", fontSize: "0.75rem", padding: "0.2rem 0.5rem", cursor: "pointer" }}>
                            Tekrar Dene
                        </button>
                    </div>
                )}

                {!yukleniyor && !hata && tablo.length === 0 && (
                    <p style={{ textAlign: "center", color: "var(--muted)", fontSize: "0.82rem", padding: "2rem 0" }}>
                        Analiz sonucu bulunamadı.
                    </p>
                )}

                {!yukleniyor && tablo.length > 0 && (
                    <>
                        {/* Özet satırı */}
                        <div style={{ display: "flex", gap: "1rem", marginBottom: "0.875rem", flexWrap: "wrap" }}>
                            {(["yüksek", "orta", "düşük"] as const).map(seviye => {
                                const count = tablo.filter(r => r.risk_seviyesi === seviye).length;
                                const s = RISK_RENK[seviye];
                                return count > 0 ? (
                                    <span key={seviye} style={{
                                        padding: "0.2rem 0.65rem", background: s.bg,
                                        border: `1px solid ${s.renk}`, borderRadius: "4px",
                                        color: s.renk, fontSize: "0.75rem",
                                    }}>
                                        {count} {seviye}
                                    </span>
                                ) : null;
                            })}
                            <span style={{ fontSize: "0.72rem", color: "var(--muted)", alignSelf: "center" }}>
                                Toplam {tablo.length} madde
                            </span>
                        </div>

                        {/* Tablo */}
                        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem" }}>
                            <thead>
                                <tr style={{ borderBottom: "2px solid var(--border)" }}>
                                    {[
                                        { key: "id" as SiralamaAlan, label: "#", width: "3%" },
                                        { key: "konu" as SiralamaAlan, label: "Konu", width: "20%" },
                                        { key: "risk_seviyesi" as SiralamaAlan, label: "Risk", width: "10%" },
                                        { key: null, label: "Açıklama", width: "37%" },
                                        { key: null, label: "Öneri", width: "30%" },
                                    ].map((col, ci) => (
                                        <th
                                            key={ci}
                                            style={{
                                                padding: "0.5rem 0.6rem", textAlign: "left",
                                                color: "var(--muted)", fontWeight: 600, fontSize: "0.7rem",
                                                letterSpacing: "0.06em", textTransform: "uppercase",
                                                cursor: col.key ? "pointer" : "default",
                                                userSelect: "none",
                                                width: col.width,
                                            }}
                                            onClick={() => col.key && sirala(col.key)}
                                        >
                                            {col.label}
                                            {col.key && <SiralamaOku alan={col.key} />}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {siraliTablo.map((item, idx) => {
                                    const s = RISK_RENK[item.risk_seviyesi] ?? RISK_RENK["düşük"];
                                    return (
                                        <tr
                                            key={item.id}
                                            style={{
                                                borderBottom: "1px solid var(--border)",
                                                background: idx % 2 === 0 ? "transparent" : "rgba(255,255,255,0.02)",
                                            }}
                                        >
                                            <td style={{ padding: "0.6rem", color: "var(--muted)", verticalAlign: "top" }}>{item.id}</td>
                                            <td style={{ padding: "0.6rem", color: "var(--text)", fontWeight: 500, verticalAlign: "top" }}>{item.konu}</td>
                                            <td style={{ padding: "0.6rem", verticalAlign: "top" }}>
                                                <span style={{
                                                    padding: "0.15rem 0.5rem",
                                                    background: s.bg,
                                                    border: `1px solid ${s.renk}`,
                                                    borderRadius: "4px",
                                                    color: s.renk,
                                                    fontSize: "0.7rem",
                                                    whiteSpace: "nowrap",
                                                }}>
                                                    {item.risk_seviyesi}
                                                </span>
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--text)", lineHeight: 1.55, verticalAlign: "top", opacity: 0.85 }}>{item.aciklama}</td>
                                            <td style={{ padding: "0.6rem", color: "var(--muted)", lineHeight: 1.55, verticalAlign: "top", fontStyle: "italic" }}>{item.oneri}</td>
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
