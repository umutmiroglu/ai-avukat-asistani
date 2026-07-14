/**
 * VideoKonferansSekmesi.tsx — A8: Video Konferans
 *
 * Avukat:
 *   1. "Yeni Toplantı Başlat" → backend'den oda linki alır
 *   2. Linki kopyalar / müvekkile iletir
 *   3. "Katıl" → sistem tarayıcısında Jitsi açılır
 *   4. Geçmiş toplantılar listelenir
 *
 * Jitsi şu an: meet.jit.si (VPS düzelince meet.jussi.tr'ye geçilir)
 */

import { useState, useEffect, useCallback } from "react";
import { useAuth } from "./AuthContext";

const API_BASE = (window as any).__TAURI__ ? "https://api.jussi.tr" : "http://localhost:8080";

/* ── Tipler ──────────────────────────────────────────────────────────────── */

interface Toplanti {
    id: string;
    muvekkil: string;
    baslik: string;
    link: string;
    oda_adi: string;
    tarih: string;
    sure_dk: number;
    aktif: boolean | number;
}

/* ── İkonlar ─────────────────────────────────────────────────────────────── */

const W = 16;
const svg = (d: string | string[]) => (
    <svg width={W} height={W} viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
        {(Array.isArray(d) ? d : [d]).map((p, i) => <path key={i} d={p} />)}
    </svg>
);

const VideoIcon   = () => svg(["M23 7l-7 5 7 5V7z", "M1 5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V5z"]);
const CopyIcon    = () => svg(["M20 9H11a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2v-9a2 2 0 0 0-2-2z", "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 0 2 2v1"]);
const ExternalIcon = () => svg(["M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6", "M15 3h6v6", "M10 14L21 3"]);
const ClockIcon   = () => (
    <svg width={W} height={W} viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" />
    </svg>
);

/* ── Yardımcılar ─────────────────────────────────────────────────────────── */

function tarihFormat(iso: string): string {
    try {
        return new Date(iso).toLocaleString("tr-TR", {
            day: "2-digit", month: "2-digit", year: "numeric",
            hour: "2-digit", minute: "2-digit",
        });
    } catch {
        return iso;
    }
}

async function linkAc(url: string) {
    // Her ortamda sistem tarayıcısında aç
    window.open(url, "_blank", "noopener,noreferrer");
}

/* ── Ana bileşen ─────────────────────────────────────────────────────────── */

export default function VideoKonferansSekmesi() {
    const { token } = useAuth();

    const [muvekkil, setMuvekkil]     = useState("");
    const [baslik, setBaslik]         = useState("Hukuki Görüşme");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata]             = useState<string | null>(null);
    const [aktifTopl, setAktifTopl]   = useState<Toplanti | null>(null);
    const [gecmis, setGecmis]         = useState<Toplanti[]>([]);
    const [kopyalandi, setKopyalandi] = useState(false);
    const [gecmisYukleniyor, setGecmisYukleniyor] = useState(false);

    const authHeaders: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};

    /* -- Geçmiş yükle ----------------------------------------------------- */
    const gecmisYukle = useCallback(async () => {
        setGecmisYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/toplanti/gecmis`, {
                headers: authHeaders,
            });
            if (res.ok) {
                const data = await res.json();
                setGecmis(data.toplantılar ?? []);
            }
        } catch {
            // sessizce geç
        } finally {
            setGecmisYukleniyor(false);
        }
    }, [token]);

    useEffect(() => { gecmisYukle(); }, [gecmisYukle]);

    /* -- Toplantı oluştur ------------------------------------------------- */
    async function toplantiBaşlat() {
        setYukleniyor(true);
        setHata(null);
        setAktifTopl(null);

        try {
            const res = await fetch(`${API_BASE}/api/toplanti/olustur`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({ muvekkil: muvekkil.trim(), baslik: baslik.trim() }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail ?? `Sunucu hatası (${res.status})`);
            }
            const data: Toplanti = await res.json();
            setAktifTopl(data);
            setMuvekkil("");
            setBaslik("Hukuki Görüşme");
            gecmisYukle();
        } catch (e: any) {
            setHata(e.message ?? "Bilinmeyen hata");
        } finally {
            setYukleniyor(false);
        }
    }

    /* -- Kopyala ---------------------------------------------------------- */
    async function kopyala(link: string) {
        await navigator.clipboard.writeText(link);
        setKopyalandi(true);
        setTimeout(() => setKopyalandi(false), 1800);
    }

    /* -- Sonlandır -------------------------------------------------------- */
    async function sonlandir(id: string) {
        const sure = aktifTopl ? Math.round((Date.now() - new Date(aktifTopl.tarih).getTime()) / 60000) : 0;
        try {
            await fetch(`${API_BASE}/api/toplanti/${id}/sonlandir`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({ sure_dk: sure }),
            });
        } catch { /* sessizce */ }
        setAktifTopl(null);
        gecmisYukle();
    }

    /* ── Render ─────────────────────────────────────────────────────────── */
    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>

            {/* ── Yeni toplantı formu ─────────────────────────────────── */}
            <div style={kartStyle}>
                <h3 style={baslikStyle}>Yeni Toplantı Başlat</h3>

                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                    <div style={formSatirStyle}>
                        <label style={etiketStyle}>Başlık</label>
                        <input
                            data-tur="video-baslik"
                            value={baslik}
                            onChange={e => setBaslik(e.target.value)}
                            placeholder="Hukuki Görüşme"
                            style={inputStyle}
                        />
                    </div>
                    <div style={formSatirStyle}>
                        <label style={etiketStyle}>Müvekkil <span style={{ color: "var(--muted)" }}>(opsiyonel)</span></label>
                        <input
                            data-tur="video-muvekkil"
                            value={muvekkil}
                            onChange={e => setMuvekkil(e.target.value)}
                            placeholder="Müvekkil adı"
                            style={inputStyle}
                        />
                    </div>

                    <button
                        data-tur="video-baslat"
                        onClick={toplantiBaşlat}
                        disabled={yukleniyor}
                        style={{ ...btnPrimaryStyle, alignSelf: "flex-start", opacity: yukleniyor ? 0.5 : 1 }}
                    >
                        <VideoIcon />
                        {yukleniyor ? "Oluşturuluyor…" : "Toplantı Başlat"}
                    </button>
                </div>
            </div>

            {/* ── Hata ──────────────────────────────────────────────────── */}
            {hata && (
                <div style={hataStyle}>{hata}</div>
            )}

            {/* ── Aktif toplantı kartı ──────────────────────────────────── */}
            {aktifTopl && (
                <div style={{ ...kartStyle, borderColor: "var(--border-gold)", background: "var(--gold-glow)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "0.5rem" }}>
                        <div>
                            <div style={{ fontSize: "0.72rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: "0.25rem" }}>
                                Aktif Toplantı
                            </div>
                            <h3 style={{ ...baslikStyle, margin: 0 }}>{aktifTopl.baslik}</h3>
                            {aktifTopl.muvekkil && (
                                <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginTop: "0.2rem" }}>
                                    {aktifTopl.muvekkil}
                                </div>
                            )}
                        </div>
                        <button
                            onClick={() => sonlandir(aktifTopl.id)}
                            style={{ ...btnSecStyle, fontSize: "0.78rem", padding: "0.35rem 0.8rem" }}
                        >
                            Bitir
                        </button>
                    </div>

                    {/* Link kutusu */}
                    <div style={{
                        marginTop: "1rem",
                        padding: "0.75rem 1rem",
                        background: "var(--bg-1)",
                        border: "1px solid var(--border)",
                        borderRadius: 6,
                        fontFamily: "monospace",
                        fontSize: "0.82rem",
                        color: "var(--text)",
                        wordBreak: "break-all",
                    }}>
                        {aktifTopl.link}
                    </div>

                    {/* Butonlar */}
                    <div style={{ display: "flex", gap: "0.6rem", marginTop: "0.75rem", flexWrap: "wrap" }}>
                        <button onClick={() => kopyala(aktifTopl.link)} style={iconBtnStyle}>
                            <CopyIcon />
                            {kopyalandi ? "Kopyalandı!" : "Bağlantıyı Kopyala"}
                        </button>
                        <button onClick={() => linkAc(aktifTopl.link)} style={iconBtnStyle}>
                            <ExternalIcon />
                            Toplantıya Katıl
                        </button>
                    </div>

                    <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.6rem" }}>
                        Bu bağlantıyı müvekkilinize gönderin — tarayıcıdan bağlanabilirler, uygulama gerekmez.
                    </div>
                </div>
            )}

            {/* ── Geçmiş toplantılar ───────────────────────────────────── */}
            <div style={kartStyle}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
                    <h3 style={{ ...baslikStyle, margin: 0 }}>Geçmiş Toplantılar</h3>
                    <button onClick={gecmisYukle} style={{ ...iconBtnStyle, fontSize: "0.72rem" }} disabled={gecmisYukleniyor}>
                        {gecmisYukleniyor ? "Yükleniyor…" : "Yenile"}
                    </button>
                </div>

                {gecmis.length === 0 ? (
                    <div style={{ color: "var(--muted)", fontSize: "0.85rem", padding: "1rem 0" }}>
                        Henüz toplantı yapılmadı.
                    </div>
                ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                        {gecmis.map(t => (
                            <div key={t.id} style={{
                                display: "flex", alignItems: "center", gap: "0.75rem",
                                padding: "0.6rem 0.75rem",
                                background: "var(--bg-1)",
                                border: "1px solid var(--border)",
                                borderRadius: 6,
                                flexWrap: "wrap",
                            }}>
                                {/* Durum noktası */}
                                <span style={{
                                    width: 8, height: 8, borderRadius: "50%", flexShrink: 0,
                                    background: (t.aktif === true || t.aktif === 1) ? "var(--blue)" : "var(--muted)",
                                }} />

                                {/* Bilgi */}
                                <div style={{ flex: 1, minWidth: 120 }}>
                                    <div style={{ fontSize: "0.85rem", fontWeight: 500, color: "var(--text)" }}>
                                        {t.baslik}{t.muvekkil ? ` — ${t.muvekkil}` : ""}
                                    </div>
                                    <div style={{ fontSize: "0.72rem", color: "var(--muted)", display: "flex", gap: "0.75rem", marginTop: "0.15rem", flexWrap: "wrap" }}>
                                        <span>{tarihFormat(t.tarih)}</span>
                                        {t.sure_dk > 0 && (
                                            <span style={{ display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                                <ClockIcon /> {t.sure_dk} dk
                                            </span>
                                        )}
                                    </div>
                                </div>

                                {/* Tekrar Başlat */}
                                <button
                                    onClick={() => linkAc(t.link)}
                                    style={{ ...iconBtnStyle, fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}
                                    title="Aynı odaya tekrar gir"
                                >
                                    <ExternalIcon />
                                    Katıl
                                </button>
                                <button
                                    onClick={() => kopyala(t.link)}
                                    style={{ ...iconBtnStyle, fontSize: "0.75rem", padding: "0.3rem 0.6rem" }}
                                >
                                    <CopyIcon />
                                    Kopyala
                                </button>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

/* ── Stil sabitleri ──────────────────────────────────────────────────────── */

const kartStyle: React.CSSProperties = {
    background:   "var(--surface)",
    border:       "1px solid var(--border)",
    borderRadius: 8,
    padding:      "1.25rem",
};

const baslikStyle: React.CSSProperties = {
    fontSize:   "0.95rem",
    fontWeight: 600,
    color:      "var(--text)",
    margin:     "0 0 1rem 0",
};

const formSatirStyle: React.CSSProperties = {
    display:       "flex",
    flexDirection: "column",
    gap:           "0.3rem",
};

const etiketStyle: React.CSSProperties = {
    fontSize:      "0.72rem",
    color:         "var(--muted)",
    textTransform: "uppercase",
    letterSpacing: "0.06em",
};

const inputStyle: React.CSSProperties = {
    background:   "var(--bg-1)",
    border:       "1px solid var(--border)",
    borderRadius: 6,
    color:        "var(--text)",
    padding:      "0.45rem 0.7rem",
    fontSize:     "0.85rem",
    fontFamily:   "var(--font-body)",
};

const btnPrimaryStyle: React.CSSProperties = {
    display:      "flex",
    alignItems:   "center",
    gap:          "0.5rem",
    background:   "var(--blue)",
    color:        "#fff",
    border:       "none",
    borderRadius: 6,
    padding:      "0.55rem 1.2rem",
    fontSize:     "0.85rem",
    fontWeight:   600,
    cursor:       "pointer",
    fontFamily:   "var(--font-body)",
};

const btnSecStyle: React.CSSProperties = {
    background:   "transparent",
    border:       "1px solid var(--border)",
    borderRadius: 6,
    color:        "var(--muted)",
    padding:      "0.45rem 0.9rem",
    fontSize:     "0.82rem",
    cursor:       "pointer",
    fontFamily:   "var(--font-body)",
};

const iconBtnStyle: React.CSSProperties = {
    display:      "flex",
    alignItems:   "center",
    gap:          "0.35rem",
    background:   "transparent",
    border:       "1px solid var(--border)",
    borderRadius: 6,
    color:        "var(--muted)",
    padding:      "0.4rem 0.75rem",
    fontSize:     "0.82rem",
    cursor:       "pointer",
    fontFamily:   "var(--font-body)",
};

const hataStyle: React.CSSProperties = {
    padding:      "0.75rem 1rem",
    background:   "var(--error-bg)",
    border:       "1px solid var(--error-border)",
    borderRadius: 6,
    color:        "var(--error-text)",
    fontSize:     "0.82rem",
};
