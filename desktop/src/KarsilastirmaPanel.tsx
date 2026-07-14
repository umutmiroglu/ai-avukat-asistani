/**
 * KarsilastirmaPanel.tsx — B14: Çapraz Belge Karşılaştırma ve Tutarsızlık Tespiti
 *
 * İki belge arasındaki çelişkileri sıralanabilir tablo olarak gösterir.
 */
import { useState, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import { Ikon } from "./icons";

interface Tutarsizlik {
    konu: string;
    belge1_ifade: string;
    belge2_ifade: string;
    tutarsizlik: string;
    onem: "yüksek" | "orta" | "düşük";
}

interface Props {
    davaId: string;
    belge1Id: string;
    belge2Id: string;
    belge1Adi: string;
    belge2Adi: string;
    onKapat: () => void;
}

const ONEM_STIL: Record<string, { renk: string; bg: string }> = {
    "yüksek": { renk: "var(--error-text)", bg: "var(--error-bg)" },
    "orta":   { renk: "var(--warn)", bg: "var(--warn-bg)"  },
    "düşük":  { renk: "var(--success)", bg: "var(--success-bg)"  },
};

const ONEM_SIRA: Record<string, number> = { "yüksek": 0, "orta": 1, "düşük": 2 };

type SiralamaAlan = "onem" | "konu";
type SiralamaYon  = "asc" | "desc";

export default function KarsilastirmaPanel({
    davaId, belge1Id, belge2Id, belge1Adi, belge2Adi, onKapat,
}: Props) {
    const { token } = useAuth();
    const [tutarsizliklar, setTutarsizliklar] = useState<Tutarsizlik[]>([]);
    const [yukleniyor,     setYukleniyor]     = useState(true);
    const [hata,           setHata]           = useState<string | null>(null);
    const [siralamaAlan,   setSiralamaAlan]   = useState<SiralamaAlan>("onem");
    const [siralamaYon,    setSiralamaYon]    = useState<SiralamaYon>("asc");

    useEffect(() => { karsilastir(); }, []);

    async function karsilastir() {
        setYukleniyor(true);
        setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/kasam/${davaId}/karsilastir`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ belge1_id: belge1Id, belge2_id: belge2Id }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Karşılaştırma hatası.");
            }
            const { tutarsizliklar: veri } = await res.json();
            setTutarsizliklar(veri);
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

    const siraliTablo = [...tutarsizliklar].sort((a, b) => {
        let fark = 0;
        if (siralamaAlan === "onem") {
            fark = (ONEM_SIRA[a.onem] ?? 3) - (ONEM_SIRA[b.onem] ?? 3);
        } else {
            fark = a.konu.localeCompare(b.konu, "tr");
        }
        return siralamaYon === "asc" ? fark : -fark;
    });

    function OkuIkonu({ alan }: { alan: SiralamaAlan }) {
        if (siralamaAlan !== alan) return <span style={{ opacity: 0.3, marginLeft: "0.3rem" }}>↕</span>;
        return <span style={{ marginLeft: "0.3rem" }}>{siralamaYon === "asc" ? "↑" : "↓"}</span>;
    }

    return (
        <div style={{
            background: "var(--bg)",
            border: "1px solid var(--border-gold)",
            borderTop: "none",
            borderRadius: "0 0 8px 8px",
        }}>
            {/* Başlık */}
            <div style={{
                display: "flex", justifyContent: "space-between", alignItems: "flex-start",
                padding: "0.65rem 1rem",
                borderBottom: "1px solid var(--border)",
                background: "var(--surface)",
                gap: "0.5rem",
            }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                    <span style={{ fontSize: "0.78rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase" }}>
                        Çapraz Karşılaştırma
                    </span>
                    <div style={{ display: "flex", gap: "0.4rem", marginTop: "0.2rem", flexWrap: "wrap" }}>
                        <span style={{
                            fontSize: "0.7rem", color: "var(--muted)",
                            background: "var(--gold-glow)", border: "1px solid var(--border-gold)",
                            borderRadius: "3px", padding: "0.1rem 0.4rem",
                            maxWidth: "200px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                            display: "inline-flex", alignItems: "center", gap: "0.25rem",
                        }}>
                            <Ikon name="belge" size={12} /> {belge1Adi}
                        </span>
                        <span style={{ fontSize: "0.7rem", color: "var(--muted)", alignSelf: "center" }}>
                            <Ikon name="tokmak" size={13} />
                        </span>
                        <span style={{
                            fontSize: "0.7rem", color: "var(--muted)",
                            background: "var(--gold-glow)", border: "1px solid var(--border-gold)",
                            borderRadius: "3px", padding: "0.1rem 0.4rem",
                            maxWidth: "200px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                            display: "inline-flex", alignItems: "center", gap: "0.25rem",
                        }}>
                            <Ikon name="belge" size={12} /> {belge2Adi}
                        </span>
                    </div>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexShrink: 0 }}>
                    {!yukleniyor && (
                        <button
                            onClick={karsilastir}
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
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            Belgeler karşılaştırılıyor… (30–60 sn)
                        </p>
                    </div>
                )}

                {hata && (
                    <div style={{ padding: "0.75rem 1rem", background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "6px", color: "var(--error-text)", fontSize: "0.82rem" }}>
                        {hata}
                        <button
                            onClick={karsilastir}
                            style={{ marginLeft: "1rem", background: "transparent", border: "1px solid var(--error-text)", borderRadius: "4px", color: "var(--error-text)", fontSize: "0.75rem", padding: "0.2rem 0.5rem", cursor: "pointer" }}
                        >
                            Tekrar Dene
                        </button>
                    </div>
                )}

                {!yukleniyor && !hata && tutarsizliklar.length === 0 && (
                    <div style={{ textAlign: "center", padding: "2rem 0" }}>
                        <p style={{ fontSize: "1.5rem", marginBottom: "0.5rem" }}>
                            <Ikon name="check" size={24} />
                        </p>
                        <p style={{ fontSize: "0.85rem", color: "var(--text)", fontWeight: 600 }}>
                            Çelişki tespit edilmedi
                        </p>
                        <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.3rem" }}>
                            İki belge arasında önemli bir tutarsızlık bulunamadı.
                        </p>
                    </div>
                )}

                {!yukleniyor && tutarsizliklar.length > 0 && (
                    <>
                        {/* Özet */}
                        <div style={{ display: "flex", gap: "1rem", marginBottom: "0.875rem", flexWrap: "wrap", alignItems: "center" }}>
                            {(["yüksek", "orta", "düşük"] as const).map(seviye => {
                                const count = tutarsizliklar.filter(t => t.onem === seviye).length;
                                const s = ONEM_STIL[seviye];
                                return count > 0 ? (
                                    <span key={seviye} style={{
                                        padding: "0.2rem 0.65rem",
                                        background: s.bg, border: `1px solid ${s.renk}`,
                                        borderRadius: "4px", color: s.renk, fontSize: "0.75rem",
                                    }}>
                                        {count} {seviye}
                                    </span>
                                ) : null;
                            })}
                            <span style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                                Toplam {tutarsizliklar.length} çelişki
                            </span>
                        </div>

                        {/* Tablo */}
                        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem" }}>
                            <thead>
                                <tr style={{ borderBottom: "2px solid var(--border)" }}>
                                    {[
                                        { key: "konu" as SiralamaAlan, label: "Konu",          width: "18%" },
                                        { key: "onem" as SiralamaAlan, label: "Önem",          width: "8%"  },
                                        { key: null,                   label: belge1Adi.length > 18 ? belge1Adi.slice(0, 16) + "…" : belge1Adi, width: "22%" },
                                        { key: null,                   label: belge2Adi.length > 18 ? belge2Adi.slice(0, 16) + "…" : belge2Adi, width: "22%" },
                                        { key: null,                   label: "Çelişki Açıklaması", width: "30%" },
                                    ].map((col, ci) => (
                                        <th
                                            key={ci}
                                            style={{
                                                padding: "0.5rem 0.6rem", textAlign: "left",
                                                color: "var(--muted)", fontWeight: 600, fontSize: "0.7rem",
                                                letterSpacing: "0.06em", textTransform: "uppercase",
                                                cursor: col.key ? "pointer" : "default",
                                                userSelect: "none", width: col.width,
                                            }}
                                            onClick={() => col.key && sirala(col.key)}
                                        >
                                            {col.label}
                                            {col.key && <OkuIkonu alan={col.key} />}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {siraliTablo.map((item, idx) => {
                                    const s = ONEM_STIL[item.onem] ?? ONEM_STIL["düşük"];
                                    return (
                                        <tr
                                            key={idx}
                                            style={{
                                                borderBottom: "1px solid var(--border)",
                                                background: idx % 2 === 0 ? "transparent" : "var(--surface-2)",
                                            }}
                                        >
                                            <td style={{ padding: "0.6rem", color: "var(--text)", fontWeight: 500, verticalAlign: "top" }}>
                                                {item.konu}
                                            </td>
                                            <td style={{ padding: "0.6rem", verticalAlign: "top" }}>
                                                <span style={{
                                                    padding: "0.15rem 0.45rem",
                                                    background: s.bg, border: `1px solid ${s.renk}`,
                                                    borderRadius: "4px", color: s.renk,
                                                    fontSize: "0.7rem", whiteSpace: "nowrap",
                                                }}>
                                                    {item.onem}
                                                </span>
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--text)", lineHeight: 1.5, verticalAlign: "top", opacity: 0.9, borderLeft: "2px solid var(--gold-glow)" }}>
                                                {item.belge1_ifade}
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--text)", lineHeight: 1.5, verticalAlign: "top", opacity: 0.9, borderLeft: "2px solid var(--warn-border)" }}>
                                                {item.belge2_ifade}
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--muted)", lineHeight: 1.55, verticalAlign: "top", fontStyle: "italic" }}>
                                                {item.tutarsizlik}
                                            </td>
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
