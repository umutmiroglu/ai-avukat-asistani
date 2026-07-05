/**
 * KarsiTarafAnalizi.tsx — B15: Karşı Taraf Dilekçesi Analizi ve Zayıflık Tespiti
 *
 * Seçilen belgeyi karşı taraf dilekçesi olarak okuyup LLM ile zayıflıkları çıkarır.
 * Kategoriye göre gruplanmış, sıralanabilir tablo.
 */
import { useState, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import MascotSprite from "./components/MascotSprite";

interface Zayiflik {
    kategori: string;
    iddia: string;
    zayiflik: string;
    karsi_arguman: string;
    onem: "yüksek" | "orta" | "düşük";
}

interface Props {
    davaId:   string;
    belgeId:  string;
    belgeAdi: string;
    onKapat:  () => void;
}

const ONEM_STIL: Record<string, { renk: string; bg: string; sira: number }> = {
    "yüksek": { renk: "var(--error-text)", bg: "var(--error-bg)", sira: 0 },
    "orta":   { renk: "var(--warn)", bg: "var(--warn-bg)",  sira: 1 },
    "düşük":  { renk: "var(--success)", bg: "var(--success-bg)",  sira: 2 },
};

const KATEGORI_RENK: Record<string, string> = {
    "Usul Hatası":              "var(--purple)",
    "Hukuki Argüman Zayıflığı": "var(--blue)",
    "Delil Yetersizliği":       "var(--warn)",
    "İçtihat Zayıflığı":        "var(--error-text)",
    "Strateji":                 "var(--success)",
};

type SiralamaAlan = "onem" | "kategori" | "iddia";
type SiralamaYon  = "asc" | "desc";

export default function KarsiTarafAnalizi({ davaId, belgeId, belgeAdi, onKapat }: Props) {
    const { token } = useAuth();
    const [zayifliklar, setZayifliklar] = useState<Zayiflik[]>([]);
    const [yukleniyor,  setYukleniyor]  = useState(true);
    const [hata,        setHata]        = useState<string | null>(null);
    const [siralamaAlan, setSiralamaAlan] = useState<SiralamaAlan>("onem");
    const [siralamaYon,  setSiralamaYon]  = useState<SiralamaYon>("asc");
    const [aktifKategori, setAktifKategori] = useState<string | null>(null);

    useEffect(() => { analizeEt(); }, []);

    async function analizeEt() {
        setYukleniyor(true);
        setHata(null);
        try {
            const res = await fetch(
                `${API_BASE}/api/kasam/${davaId}/belge/${belgeId}/karsitaraf`,
                { method: "POST", headers: { Authorization: `Bearer ${token}` } },
            );
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Analiz hatası.");
            }
            const { zayifliklar: veri } = await res.json();
            setZayifliklar(veri);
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

    const kategoriler = [...new Set(zayifliklar.map(z => z.kategori))].sort();

    const gorunenler = aktifKategori
        ? zayifliklar.filter(z => z.kategori === aktifKategori)
        : zayifliklar;

    const siraliTablo = [...gorunenler].sort((a, b) => {
        let fark = 0;
        if (siralamaAlan === "onem") {
            fark = (ONEM_STIL[a.onem]?.sira ?? 3) - (ONEM_STIL[b.onem]?.sira ?? 3);
        } else if (siralamaAlan === "kategori") {
            fark = a.kategori.localeCompare(b.kategori, "tr");
        } else {
            fark = a.iddia.localeCompare(b.iddia, "tr");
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
                display: "flex", justifyContent: "space-between", alignItems: "center",
                padding: "0.65rem 1rem",
                borderBottom: "1px solid var(--border)",
                background: "var(--surface)",
            }}>
                <div>
                    <span style={{ fontSize: "0.78rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase" }}>
                        Karşı Taraf Analizi
                    </span>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.1rem" }}>
                        ⚔ {belgeAdi}
                    </p>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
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
                        <div style={{ display: "flex", justifyContent: "center", marginBottom: "1rem" }}>
                            <MascotSprite anim="run" size={64} />
                        </div>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            Karşı taraf argümanları analiz ediliyor… (30–60 sn)
                        </p>
                    </div>
                )}

                {hata && (
                    <div style={{ padding: "0.75rem 1rem", background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "6px", color: "var(--error-text)", fontSize: "0.82rem" }}>
                        {hata}
                        <button
                            onClick={analizeEt}
                            style={{ marginLeft: "1rem", background: "transparent", border: "1px solid var(--error-text)", borderRadius: "4px", color: "var(--error-text)", fontSize: "0.75rem", padding: "0.2rem 0.5rem", cursor: "pointer" }}
                        >
                            Tekrar Dene
                        </button>
                    </div>
                )}

                {!yukleniyor && !hata && zayifliklar.length === 0 && (
                    <div style={{ textAlign: "center", padding: "2rem 0" }}>
                        <p style={{ fontSize: "1.5rem", marginBottom: "0.5rem" }}>🛡</p>
                        <p style={{ fontSize: "0.85rem", color: "var(--text)", fontWeight: 600 }}>Zayıflık tespit edilmedi</p>
                        <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.3rem" }}>
                            Karşı tarafın argümanlarında belirgin bir açık bulunamadı.
                        </p>
                    </div>
                )}

                {!yukleniyor && zayifliklar.length > 0 && (
                    <>
                        {/* Özet + önem chip'leri */}
                        <div style={{ display: "flex", gap: "0.75rem", marginBottom: "0.875rem", flexWrap: "wrap", alignItems: "center" }}>
                            {(["yüksek", "orta", "düşük"] as const).map(seviye => {
                                const count = zayifliklar.filter(z => z.onem === seviye).length;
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
                                Toplam {zayifliklar.length} zayıflık
                            </span>
                        </div>

                        {/* Kategori filtreleri */}
                        <div style={{ display: "flex", gap: "0.4rem", marginBottom: "0.875rem", flexWrap: "wrap" }}>
                            <button
                                onClick={() => setAktifKategori(null)}
                                style={{
                                    padding: "0.2rem 0.6rem", borderRadius: "4px", fontSize: "0.72rem", cursor: "pointer",
                                    background: aktifKategori === null ? "var(--gold-glow)" : "transparent",
                                    border: `1px solid ${aktifKategori === null ? "var(--border-gold)" : "var(--border)"}`,
                                    color: aktifKategori === null ? "var(--gold)" : "var(--muted)",
                                }}
                            >
                                Tümü
                            </button>
                            {kategoriler.map(kat => {
                                const renk = KATEGORI_RENK[kat] ?? "var(--muted)";
                                const aktif = aktifKategori === kat;
                                return (
                                    <button
                                        key={kat}
                                        onClick={() => setAktifKategori(aktif ? null : kat)}
                                        style={{
                                            padding: "0.2rem 0.6rem", borderRadius: "4px", fontSize: "0.72rem", cursor: "pointer",
                                            background: aktif ? `color-mix(in srgb, ${renk} 13%, transparent)` : "transparent",
                                            border: `1px solid ${aktif ? renk : "var(--border)"}`,
                                            color: aktif ? renk : "var(--muted)",
                                        }}
                                    >
                                        {kat} ({zayifliklar.filter(z => z.kategori === kat).length})
                                    </button>
                                );
                            })}
                        </div>

                        {/* Tablo */}
                        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem" }}>
                            <thead>
                                <tr style={{ borderBottom: "2px solid var(--border)" }}>
                                    {[
                                        { key: "kategori" as SiralamaAlan, label: "Kategori",     width: "14%" },
                                        { key: "onem"     as SiralamaAlan, label: "Önem",         width: "8%"  },
                                        { key: "iddia"    as SiralamaAlan, label: "Karşı Taraf İddiası", width: "22%" },
                                        { key: null,                       label: "Zayıf Yönü",   width: "22%" },
                                        { key: null,                       label: "Karşı Argüman", width: "34%" },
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
                                    const katRenk = KATEGORI_RENK[item.kategori] ?? "var(--muted)";
                                    return (
                                        <tr
                                            key={idx}
                                            style={{
                                                borderBottom: "1px solid var(--border)",
                                                background: idx % 2 === 0 ? "transparent" : "var(--surface-2)",
                                            }}
                                        >
                                            <td style={{ padding: "0.6rem", verticalAlign: "top" }}>
                                                <span style={{
                                                    display: "inline-block",
                                                    padding: "0.15rem 0.45rem",
                                                    background: `color-mix(in srgb, ${katRenk} 10%, transparent)`,
                                                    border: `1px solid color-mix(in srgb, ${katRenk} 40%, transparent)`,
                                                    borderRadius: "4px", color: katRenk,
                                                    fontSize: "0.68rem", lineHeight: 1.4,
                                                }}>
                                                    {item.kategori}
                                                </span>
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
                                            <td style={{ padding: "0.6rem", color: "var(--text)", lineHeight: 1.55, verticalAlign: "top", opacity: 0.9 }}>
                                                {item.iddia}
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--error-text)", lineHeight: 1.55, verticalAlign: "top", opacity: 0.9 }}>
                                                {item.zayiflik}
                                            </td>
                                            <td style={{ padding: "0.6rem", color: "var(--success)", lineHeight: 1.55, verticalAlign: "top" }}>
                                                {item.karsi_arguman}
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
