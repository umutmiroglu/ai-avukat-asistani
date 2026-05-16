/**
 * ZamanCizelgesi.tsx — B13: Otomatik Kronoloji ve Zaman Çizelgesi
 *
 * Dava belgelerinden LLM ile olay zaman çizelgesi üretir.
 * Renk kodlu önem seviyeleri + .ics takvim export.
 */
import { useState, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";

interface KronolojOlay {
    tarih: string;
    tarih_metin: string;
    olay: string;
    kaynak_belge: string;
    onem: "yüksek" | "orta" | "düşük";
}

interface Props {
    davaId: string;
    davaAdi: string;
    onKapat: () => void;
}

const ONEM_STIL: Record<string, { renk: string; bg: string; nokta: string }> = {
    "yüksek": { renk: "#f87171", bg: "rgba(248,113,113,0.10)", nokta: "#f87171" },
    "orta":   { renk: "#fb923c", bg: "rgba(251,146,60,0.10)",  nokta: "#fb923c" },
    "düşük":  { renk: "#4ade80", bg: "rgba(74,222,128,0.10)",  nokta: "#4ade80" },
};

function icsIndir(olaylar: KronolojOlay[], davaAdi: string) {
    const satirlar = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Jussi//TR"];
    olaylar.forEach((o, i) => {
        if (o.tarih === "0000-00-00") return;
        const dtstart = o.tarih.replace(/-/g, "");
        satirlar.push(
            "BEGIN:VEVENT",
            `UID:jussi-${davaAdi}-${i}@jussi.tr`,
            `DTSTART;VALUE=DATE:${dtstart}`,
            `SUMMARY:${o.olay.replace(/\n/g, " ")}`,
            `DESCRIPTION:Kaynak: ${o.kaynak_belge} | Önem: ${o.onem}`,
            "END:VEVENT",
        );
    });
    satirlar.push("END:VCALENDAR");
    const blob = new Blob([satirlar.join("\r\n")], { type: "text/calendar;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `kronoloji-${davaAdi.slice(0, 30)}.ics`;
    a.click();
    URL.revokeObjectURL(url);
}

export default function ZamanCizelgesi({ davaId, davaAdi, onKapat }: Props) {
    const { token } = useAuth();
    const [olaylar,    setOlaylar]    = useState<KronolojOlay[]>([]);
    const [yukleniyor, setYukleniyor] = useState(true);
    const [hata,       setHata]       = useState<string | null>(null);

    useEffect(() => { kronolojiyiYukle(); }, []);

    async function kronolojiyiYukle() {
        setYukleniyor(true);
        setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/kasam/${davaId}/kronoloji`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Kronoloji hatası.");
            }
            const { olaylar: veri } = await res.json();
            setOlaylar(veri);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setYukleniyor(false);
        }
    }

    const takvimOlaylar = olaylar.filter(o => o.tarih !== "0000-00-00");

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
                        Olay Kronolojisi
                    </span>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.1rem" }}>
                        📂 {davaAdi}
                    </p>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                    {takvimOlaylar.length > 0 && (
                        <button
                            onClick={() => icsIndir(olaylar, davaAdi)}
                            title="Takvime eklemek için .ics dosyası indir"
                            style={{
                                padding: "0.25rem 0.65rem", background: "transparent",
                                border: "1px solid var(--border)", borderRadius: "4px",
                                color: "var(--muted)", fontSize: "0.72rem", cursor: "pointer",
                            }}
                        >
                            📅 .ics ↓
                        </button>
                    )}
                    {!yukleniyor && (
                        <button
                            onClick={kronolojiyiYukle}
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
            <div style={{ padding: "1.25rem 1rem" }}>
                {yukleniyor && (
                    <div style={{ textAlign: "center", padding: "2.5rem 0" }}>
                        <div style={{
                            width: "32px", height: "32px", margin: "0 auto 1rem",
                            border: "3px solid var(--border)", borderTop: "3px solid var(--gold)",
                            borderRadius: "50%", animation: "jussi-spin 0.9s linear infinite",
                        }} />
                        <style>{`@keyframes jussi-spin { to { transform: rotate(360deg); } }`}</style>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            Belgeler taranıyor, kronoloji oluşturuluyor… (30–90 sn)
                        </p>
                    </div>
                )}

                {hata && (
                    <div style={{ padding: "0.75rem 1rem", background: "#3a1515", border: "1px solid #6b2020", borderRadius: "6px", color: "#f08080", fontSize: "0.82rem" }}>
                        {hata}
                        <button
                            onClick={kronolojiyiYukle}
                            style={{ marginLeft: "1rem", background: "transparent", border: "1px solid #f08080", borderRadius: "4px", color: "#f08080", fontSize: "0.75rem", padding: "0.2rem 0.5rem", cursor: "pointer" }}
                        >
                            Tekrar Dene
                        </button>
                    </div>
                )}

                {!yukleniyor && !hata && olaylar.length === 0 && (
                    <p style={{ textAlign: "center", color: "var(--muted)", fontSize: "0.82rem", padding: "2rem 0" }}>
                        Kronoloji oluşturulamadı.
                    </p>
                )}

                {!yukleniyor && olaylar.length > 0 && (
                    <>
                        {/* Özet */}
                        <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1.25rem", flexWrap: "wrap", alignItems: "center" }}>
                            {(["yüksek", "orta", "düşük"] as const).map(seviye => {
                                const count = olaylar.filter(o => o.onem === seviye).length;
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
                                Toplam {olaylar.length} olay
                            </span>
                        </div>

                        {/* Zaman çizelgesi */}
                        <div style={{ position: "relative", paddingLeft: "1.5rem" }}>
                            {/* Dikey çizgi */}
                            <div style={{
                                position: "absolute", left: "7px", top: "8px",
                                bottom: "8px", width: "2px",
                                background: "linear-gradient(to bottom, rgba(201,168,76,0.4), rgba(201,168,76,0.05))",
                            }} />

                            <div style={{ display: "flex", flexDirection: "column", gap: "0" }}>
                                {olaylar.map((o, idx) => {
                                    const s = ONEM_STIL[o.onem] ?? ONEM_STIL["düşük"];
                                    const belirsiz = o.tarih === "0000-00-00";
                                    return (
                                        <div key={idx} style={{ position: "relative", paddingBottom: "1rem" }}>
                                            {/* Nokta */}
                                            <div style={{
                                                position: "absolute", left: "-1.5rem",
                                                top: "4px", width: "10px", height: "10px",
                                                borderRadius: "50%",
                                                background: belirsiz ? "var(--muted)" : s.nokta,
                                                border: "2px solid var(--bg)",
                                                boxSizing: "border-box",
                                            }} />

                                            <div style={{
                                                background: s.bg,
                                                border: `1px solid ${belirsiz ? "var(--border)" : s.renk}`,
                                                borderRadius: "6px", padding: "0.65rem 0.875rem",
                                            }}>
                                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem", flexWrap: "wrap" }}>
                                                    <span style={{
                                                        fontSize: "0.78rem", fontWeight: 600,
                                                        color: belirsiz ? "var(--muted)" : s.renk,
                                                        whiteSpace: "nowrap",
                                                    }}>
                                                        {o.tarih_metin}
                                                    </span>
                                                    <span style={{
                                                        fontSize: "0.68rem", color: "var(--muted)",
                                                        background: "var(--surface)",
                                                        padding: "0.1rem 0.4rem",
                                                        borderRadius: "3px",
                                                        border: "1px solid var(--border)",
                                                        whiteSpace: "nowrap",
                                                    }}>
                                                        {o.kaynak_belge}
                                                    </span>
                                                </div>
                                                <p style={{
                                                    fontSize: "0.82rem", color: "var(--text)",
                                                    marginTop: "0.35rem", lineHeight: 1.55,
                                                }}>
                                                    {o.olay}
                                                </p>
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}
