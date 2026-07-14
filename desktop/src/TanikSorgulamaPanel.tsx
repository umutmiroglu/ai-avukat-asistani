/**
 * TanikSorgulamaPanel.tsx — C24: Karşı Taraf Sorgusu ve İtiraz Hazırlığı
 *
 * İki sekme:
 *   Sorgu Soruları — iddiaya göre gruplanmış çapraz sorgulama soruları
 *   İtiraz Yanıtları — muhtemel itirazlar + yanıt taslakları
 */
import { useEffect, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { Ikon } from "./icons";

interface SorguGrubu {
    iddia:   string;
    sorular: string[];
    amac:    string;
}

interface Itiraz {
    olasi_itiraz:  string;
    yanit_taslagi: string;
    dayanak:       string;
}

interface Props {
    davaId:   string;
    belgeId:  string;
    belgeAdi: string;
    onKapat:  () => void;
}

type Sekme = "sorgu" | "itiraz";

export default function TanikSorgulamaPanel({ davaId, belgeId, belgeAdi, onKapat }: Props) {
    const { token } = useAuth();
    const [sorguGruplari, setSorguGruplari] = useState<SorguGrubu[]>([]);
    const [itirazlar,     setItirazlar]     = useState<Itiraz[]>([]);
    const [yukleniyor,    setYukleniyor]    = useState(true);
    const [hata,          setHata]          = useState<string | null>(null);
    const [aktifSekme,    setAktifSekme]    = useState<Sekme>("sorgu");
    const [kopyalandi,    setKopyalandi]    = useState<number | null>(null);

    useEffect(() => { analizeEt(); }, []);

    async function analizeEt() {
        setYukleniyor(true);
        setHata(null);
        try {
            const res = await fetch(
                `${API_BASE}/api/kasam/${davaId}/belge/${belgeId}/sorgulama`,
                { method: "POST", headers: { Authorization: `Bearer ${token}` } },
            );
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Analiz hatası.");
            }
            const veri = await res.json();
            setSorguGruplari(veri.sorgu_gruplari ?? []);
            setItirazlar(veri.itirazlar ?? []);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setYukleniyor(false);
        }
    }

    async function soruKopyala(soru: string, idx: number) {
        try {
            await navigator.clipboard.writeText(soru);
            setKopyalandi(idx);
            setTimeout(() => setKopyalandi(null), 1500);
        } catch { /* ignore */ }
    }

    const SEK_BTN = (aktif: boolean): React.CSSProperties => ({
        padding:      "0.45rem 1rem",
        background:   "transparent",
        border:       "none",
        borderBottom: aktif ? "2px solid var(--gold)" : "2px solid transparent",
        color:        aktif ? "var(--gold)" : "var(--muted)",
        fontSize:     "0.8rem",
        fontWeight:   aktif ? 600 : 400,
        cursor:       "pointer",
        fontFamily:   "Georgia, serif",
        transition:   "color 0.15s",
    });

    return (
        <div style={{
            background:   "var(--bg)",
            border:       "1px solid var(--purple-border)",
            borderTop:    "none",
            borderRadius: "0 0 8px 8px",
        }}>
            {/* Başlık */}
            <div style={{
                display:        "flex",
                justifyContent: "space-between",
                alignItems:     "center",
                padding:        "0.65rem 1rem",
                borderBottom:   "1px solid var(--border)",
                background:     "var(--surface)",
            }}>
                <div>
                    <span style={{ fontSize: "0.78rem", color: "var(--purple)", letterSpacing: "0.06em", textTransform: "uppercase" }}>
                        Tanık Sorgusu &amp; İtiraz Hazırlığı
                    </span>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.1rem", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                        <Ikon name="hedef" size={13} /> {belgeAdi}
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

            {/* Sekmeler */}
            {!yukleniyor && !hata && (
                <div style={{ display: "flex", borderBottom: "1px solid var(--border)", padding: "0 1rem" }}>
                    <button style={SEK_BTN(aktifSekme === "sorgu")}  onClick={() => setAktifSekme("sorgu")}>
                        Sorgu Soruları
                        {sorguGruplari.length > 0 && (
                            <span style={{ marginLeft: "0.4rem", fontSize: "0.7rem", opacity: 0.7 }}>
                                ({sorguGruplari.reduce((acc, g) => acc + g.sorular.length, 0)})
                            </span>
                        )}
                    </button>
                    <button style={SEK_BTN(aktifSekme === "itiraz")} onClick={() => setAktifSekme("itiraz")}>
                        İtiraz Yanıtları
                        {itirazlar.length > 0 && (
                            <span style={{ marginLeft: "0.4rem", fontSize: "0.7rem", opacity: 0.7 }}>
                                ({itirazlar.length})
                            </span>
                        )}
                    </button>
                </div>
            )}

            {/* İçerik */}
            <div style={{ padding: "1rem" }}>
                {/* Yükleniyor */}
                {yukleniyor && (
                    <div style={{ textAlign: "center", padding: "2.5rem 0" }}>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            Sorgulama stratejisi hazırlanıyor… (30–60 sn)
                        </p>
                    </div>
                )}

                {/* Hata */}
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

                {/* Boş durum */}
                {!yukleniyor && !hata && sorguGruplari.length === 0 && itirazlar.length === 0 && (
                    <div style={{ textAlign: "center", padding: "2rem 0" }}>
                        <p style={{ marginBottom: "0.5rem", display: "flex", justifyContent: "center", color: "var(--muted)" }}><Ikon name="hedef" size={24} /></p>
                        <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Belge içeriğinden sorgulama stratejisi oluşturulamadı.</p>
                    </div>
                )}

                {/* Sorgu Soruları sekmesi */}
                {!yukleniyor && !hata && aktifSekme === "sorgu" && sorguGruplari.length > 0 && (
                    <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
                        {sorguGruplari.map((grup, gi) => (
                            <div key={gi} style={{
                                background:   "var(--surface)",
                                border:       "1px solid var(--border)",
                                borderRadius: "8px",
                                overflow:     "hidden",
                            }}>
                                {/* Grup başlığı */}
                                <div style={{
                                    padding:    "0.6rem 0.875rem",
                                    background: "var(--purple-bg)",
                                    borderBottom: "1px solid var(--border)",
                                }}>
                                    <p style={{ fontSize: "0.82rem", color: "var(--purple)", fontWeight: 600 }}>
                                        {gi + 1}. İddia: {grup.iddia}
                                    </p>
                                    {grup.amac && (
                                        <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.2rem" }}>
                                            Strateji: {grup.amac}
                                        </p>
                                    )}
                                </div>

                                {/* Sorular */}
                                <div style={{ padding: "0.5rem 0" }}>
                                    {grup.sorular.map((soru, si) => {
                                        const globalIdx = gi * 100 + si;
                                        return (
                                            <div key={si} style={{
                                                display:       "flex",
                                                alignItems:    "flex-start",
                                                gap:           "0.5rem",
                                                padding:       "0.55rem 0.875rem",
                                                borderBottom:  si < grup.sorular.length - 1 ? "1px solid var(--border-subtle)" : "none",
                                            }}>
                                                <span style={{
                                                    flexShrink:  0,
                                                    width:       "1.4rem",
                                                    height:      "1.4rem",
                                                    background:  "var(--purple-bg)",
                                                    borderRadius: "50%",
                                                    display:     "flex",
                                                    alignItems:  "center",
                                                    justifyContent: "center",
                                                    fontSize:    "0.65rem",
                                                    color:       "var(--purple)",
                                                    fontWeight:  600,
                                                    marginTop:   "0.05rem",
                                                }}>
                                                    {si + 1}
                                                </span>
                                                <p style={{ flex: 1, fontSize: "0.82rem", color: "var(--text)", lineHeight: 1.55 }}>
                                                    {soru}
                                                </p>
                                                <button
                                                    onClick={() => soruKopyala(soru, globalIdx)}
                                                    title="Kopyala"
                                                    style={{
                                                        flexShrink:   0,
                                                        padding:      "0.2rem 0.45rem",
                                                        background:   "transparent",
                                                        border:       "1px solid var(--border)",
                                                        borderRadius: "4px",
                                                        color:        kopyalandi === globalIdx ? "var(--success)" : "var(--muted)",
                                                        fontSize:     "0.7rem",
                                                        cursor:       "pointer",
                                                        display:      "inline-flex",
                                                        alignItems:   "center",
                                                    }}
                                                >
                                                    {kopyalandi === globalIdx ? <Ikon name="check" size={13} /> : <Ikon name="liste" size={13} />}
                                                </button>
                                            </div>
                                        );
                                    })}
                                </div>
                            </div>
                        ))}
                    </div>
                )}

                {/* İtiraz Yanıtları sekmesi */}
                {!yukleniyor && !hata && aktifSekme === "itiraz" && itirazlar.length > 0 && (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.875rem" }}>
                        {itirazlar.map((item, idx) => (
                            <div key={idx} style={{
                                background:   "var(--surface)",
                                border:       "1px solid var(--border)",
                                borderRadius: "8px",
                                overflow:     "hidden",
                            }}>
                                {/* İtiraz */}
                                <div style={{
                                    padding:      "0.55rem 0.875rem",
                                    background:   "var(--error-bg)",
                                    borderBottom: "1px solid var(--border)",
                                }}>
                                    <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.2rem" }}>
                                        Muhtemel İtiraz
                                    </p>
                                    <p style={{ fontSize: "0.82rem", color: "var(--error-text)", lineHeight: 1.5 }}>
                                        {item.olasi_itiraz}
                                    </p>
                                </div>

                                {/* Yanıt */}
                                <div style={{ padding: "0.55rem 0.875rem", borderBottom: "1px solid var(--border)" }}>
                                    <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.2rem" }}>
                                        Yanıt Taslağı
                                    </p>
                                    <p style={{ fontSize: "0.82rem", color: "var(--success)", lineHeight: 1.55 }}>
                                        {item.yanit_taslagi}
                                    </p>
                                </div>

                                {/* Dayanak */}
                                {item.dayanak && (
                                    <div style={{ padding: "0.45rem 0.875rem", background: "var(--blue-surface)" }}>
                                        <p style={{ fontSize: "0.72rem", color: "var(--blue)", lineHeight: 1.45, display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                            <Ikon name="terazi" size={13} /> {item.dayanak}
                                        </p>
                                    </div>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
