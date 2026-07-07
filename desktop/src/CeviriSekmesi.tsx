/**
 * CeviriSekmesi.tsx — A7: Hukuki Çeviri (12 Dil)
 *
 * Layout: iki sütun (orijinal ↔ çeviri) + dil seçiciler + işlem butonları.
 * Model: Llama 3.3 70B — POST /api/ceviri
 * Export: GET /api/ceviri/{id}/docx
 */

import { useState, useRef } from "react";
import { useAuth } from "./AuthContext";

/* ── Sabitler ────────────────────────────────────────────────────────────── */

const API_BASE = (window as any).__TAURI__ ? "https://api.jussi.tr" : "http://localhost:8080";

const DILLER: { kod: string; ad: string }[] = [
    { kod: "TR", ad: "Türkçe" },
    { kod: "EN", ad: "İngilizce" },
    { kod: "DE", ad: "Almanca" },
    { kod: "FR", ad: "Fransızca" },
    { kod: "AR", ad: "Arapça" },
    { kod: "RU", ad: "Rusça" },
    { kod: "AZ", ad: "Azerbaycanca" },
    { kod: "ZH", ad: "Çince" },
    { kod: "ES", ad: "İspanyolca" },
    { kod: "IT", ad: "İtalyanca" },
    { kod: "NL", ad: "Hollandaca" },
    { kod: "JA", ad: "Japonca" },
];

const MAX_KARAKTER = 8000;

/* ── Tipler ──────────────────────────────────────────────────────────────── */

interface CeviriSonuc {
    ceviri_id: string;
    cikti: string;
    kaynak_dil: string;
    hedef_dil: string;
    model: string;
    sure: number;
    bitis: string;
}

/* ── İkonlar ─────────────────────────────────────────────────────────────── */

function CopyIcon() {
    return (
        <svg width={14} height={14} viewBox="0 0 24 24" fill="none"
            stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <rect x="9" y="9" width="13" height="13" rx="2" /><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
        </svg>
    );
}

function DownloadIcon() {
    return (
        <svg width={14} height={14} viewBox="0 0 24 24" fill="none"
            stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" />
        </svg>
    );
}

function SwapIcon() {
    return (
        <svg width={16} height={16} viewBox="0 0 24 24" fill="none"
            stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <polyline points="17 1 21 5 17 9" /><path d="M3 11V9a4 4 0 0 1 4-4h14" />
            <polyline points="7 23 3 19 7 15" /><path d="M21 13v2a4 4 0 0 1-4 4H3" />
        </svg>
    );
}

/* ── Ana bileşen ─────────────────────────────────────────────────────────── */

export default function CeviriSekmesi() {
    const { token } = useAuth();

    const [metin, setMetin]             = useState("");
    const [cikti, setCikti]             = useState("");
    const [kaynakDil, setKaynakDil]     = useState("TR");
    const [hedefDil, setHedefDil]       = useState("EN");
    const [yukleniyor, setYukleniyor]   = useState(false);
    const [hata, setHata]               = useState<string | null>(null);
    const [sonuc, setSonuc]             = useState<CeviriSonuc | null>(null);
    const [kopyalandi, setKopyalandi]   = useState(false);
    const [docxYukleniyor, setDocxYukleniyor] = useState(false);

    const ciktiRef = useRef<HTMLTextAreaElement>(null);

    /* -- Yardımcı: dil değiştir ----------------------------------------- */
    function dilDegistir() {
        const eski = kaynakDil;
        setKaynakDil(hedefDil);
        setHedefDil(eski);
        // Metin ve çıktıyı da yer değiştir
        if (cikti) {
            setMetin(cikti);
            setCikti(metin);
        }
    }

    /* -- Çeviri ---------------------------------------------------------- */
    async function ceviriYap() {
        if (!metin.trim()) return;
        if (kaynakDil === hedefDil) {
            setHata("Kaynak ve hedef dil aynı olamaz.");
            return;
        }

        setYukleniyor(true);
        setHata(null);
        setCikti("");
        setSonuc(null);

        try {
            const res = await fetch(`${API_BASE}/api/ceviri`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(token ? { Authorization: `Bearer ${token}` } : {}),
                },
                body: JSON.stringify({
                    metin,
                    kaynak_dil: kaynakDil,
                    hedef_dil: hedefDil,
                }),
            });

            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail ?? `Sunucu hatası (${res.status})`);
            }

            const data: CeviriSonuc = await res.json();
            setCikti(data.cikti);
            setSonuc(data);
        } catch (e: any) {
            setHata(e.message ?? "Bilinmeyen hata");
        } finally {
            setYukleniyor(false);
        }
    }

    /* -- Kopyala --------------------------------------------------------- */
    async function kopyala() {
        if (!cikti) return;
        await navigator.clipboard.writeText(cikti);
        setKopyalandi(true);
        setTimeout(() => setKopyalandi(false), 1800);
    }

    /* -- Word indir ------------------------------------------------------ */
    async function wordIndir() {
        if (!sonuc?.ceviri_id) return;
        setDocxYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/ceviri/${sonuc.ceviri_id}/docx`, {
                headers: token ? { Authorization: `Bearer ${token}` } : {},
            });
            if (!res.ok) throw new Error("DOCX indirilemedi");
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `Ceviri_${DILLER.find(d => d.kod === hedefDil)?.ad ?? hedefDil}_${new Date().toISOString().slice(0, 10)}.docx`;
            a.click();
            URL.revokeObjectURL(url);
        } catch (e: any) {
            setHata("Word dosyası indirilemedi: " + e.message);
        } finally {
            setDocxYukleniyor(false);
        }
    }

    /* -- Enter kısayolu -------------------------------------------------- */
    function handleKeyDown(e: React.KeyboardEvent) {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
            e.preventDefault();
            ceviriYap();
        }
    }

    const karakterSayisi = metin.length;
    const asimVar = karakterSayisi > MAX_KARAKTER;

    /* ── Render ─────────────────────────────────────────────────────────── */
    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem", height: "100%" }}>

            {/* ── Dil seçiciler satırı ─────────────────────────────────── */}
            <div style={{
                display: "flex", alignItems: "center", gap: "0.75rem",
                flexWrap: "wrap",
            }}>
                {/* Kaynak dil */}
                <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem", flex: 1, minWidth: 140 }}>
                    <label style={{ fontSize: "0.72rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
                        Kaynak Dil
                    </label>
                    <select
                        data-tur="ceviri-kaynak"
                        value={kaynakDil}
                        onChange={e => setKaynakDil(e.target.value)}
                        style={selectStyle}
                    >
                        {DILLER.map(d => (
                            <option key={d.kod} value={d.kod}>{d.ad}</option>
                        ))}
                    </select>
                </div>

                {/* Dil değiştir butonu */}
                <button
                    onClick={dilDegistir}
                    title="Dilleri değiştir"
                    style={{
                        ...iconBtnStyle,
                        marginTop: "1.2rem",
                        color: "var(--gold)",
                        border: "1px solid var(--border-gold)",
                    }}
                >
                    <SwapIcon />
                </button>

                {/* Hedef dil */}
                <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem", flex: 1, minWidth: 140 }}>
                    <label style={{ fontSize: "0.72rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
                        Hedef Dil
                    </label>
                    <select
                        data-tur="ceviri-hedef"
                        value={hedefDil}
                        onChange={e => setHedefDil(e.target.value)}
                        style={selectStyle}
                    >
                        {DILLER.map(d => (
                            <option key={d.kod} value={d.kod}>{d.ad}</option>
                        ))}
                    </select>
                </div>

                {/* Çevir butonu */}
                <button
                    data-tur="ceviri-cevir"
                    onClick={ceviriYap}
                    disabled={yukleniyor || !metin.trim() || asimVar}
                    style={{
                        ...btnPrimaryStyle,
                        marginTop: "1.2rem",
                        minWidth: 110,
                        opacity: (yukleniyor || !metin.trim() || asimVar) ? 0.5 : 1,
                    }}
                >
                    {yukleniyor ? "Çevriliyor…" : "Çevir"}
                </button>
            </div>

            {/* ── İki sütun alan ───────────────────────────────────────── */}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem", flex: 1, minHeight: 0 }}>

                {/* Sol — Orijinal metin */}
                <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span style={labelStyle}>Orijinal Metin</span>
                        <span style={{
                            fontSize: "0.72rem",
                            color: asimVar ? "var(--error-text)" : "var(--muted)",
                        }}>
                            {karakterSayisi.toLocaleString("tr-TR")} / {MAX_KARAKTER.toLocaleString("tr-TR")}
                        </span>
                    </div>
                    <textarea
                        data-tur="ceviri-metin"
                        value={metin}
                        onChange={e => setMetin(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder={`${DILLER.find(d => d.kod === kaynakDil)?.ad ?? kaynakDil} hukuki metni buraya yapıştırın…\n\nKısayol: Ctrl+Enter`}
                        style={{ ...textareaStyle, flex: 1 }}
                        spellCheck={false}
                    />
                    {asimVar && (
                        <div style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>
                            Metin 8.000 karakteri aşıyor. Lütfen parçalara bölün.
                        </div>
                    )}
                </div>

                {/* Sağ — Çeviri çıktısı */}
                <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span style={labelStyle}>Çeviri</span>

                        {/* Aksiyon butonları */}
                        {cikti && (
                            <div style={{ display: "flex", gap: "0.4rem" }}>
                                <button onClick={kopyala} style={iconBtnStyle} title="Kopyala">
                                    <CopyIcon />
                                    <span style={{ fontSize: "0.72rem" }}>
                                        {kopyalandi ? "Kopyalandı" : "Kopyala"}
                                    </span>
                                </button>
                                <button
                                    onClick={wordIndir}
                                    disabled={docxYukleniyor}
                                    style={{ ...iconBtnStyle, opacity: docxYukleniyor ? 0.5 : 1 }}
                                    title="Word olarak indir"
                                >
                                    <DownloadIcon />
                                    <span style={{ fontSize: "0.72rem" }}>
                                        {docxYukleniyor ? "İndiriliyor…" : "Word"}
                                    </span>
                                </button>
                            </div>
                        )}
                    </div>

                    <textarea
                        ref={ciktiRef}
                        value={yukleniyor ? "" : cikti}
                        readOnly
                        placeholder={
                            yukleniyor
                                ? "Çevriliyor, lütfen bekleyin…"
                                : "Çeviri burada görünecek"
                        }
                        style={{
                            ...textareaStyle,
                            flex: 1,
                            background: "var(--bg-1)",
                            color: cikti ? "var(--text)" : "var(--muted)",
                            cursor: "default",
                        }}
                        spellCheck={false}
                    />
                </div>
            </div>

            {/* ── Meta bilgi satırı ─────────────────────────────────────── */}
            {sonuc && (
                <div style={{
                    display: "flex", gap: "1.5rem", alignItems: "center",
                    fontSize: "0.72rem", color: "var(--muted)",
                    borderTop: "1px solid var(--border)",
                    paddingTop: "0.6rem",
                }}>
                    <span>Model: <strong style={{ color: "var(--gold)" }}>Llama 3.3 70B</strong></span>
                    <span>Süre: <strong>{sonuc.sure}s</strong></span>
                    <span style={{ marginLeft: "auto" }}>
                        Hukuki terimler ve madde numaraları korunmuştur.
                    </span>
                </div>
            )}

            {/* ── Hata ──────────────────────────────────────────────────── */}
            {hata && (
                <div style={{
                    padding: "0.75rem 1rem",
                    background: "var(--error-bg)",
                    border: "1px solid var(--error-border)",
                    borderRadius: 6,
                    color: "var(--error-text)",
                    fontSize: "0.82rem",
                }}>
                    {hata}
                </div>
            )}
        </div>
    );
}

/* ── Stil sabitleri ──────────────────────────────────────────────────────── */

const selectStyle: React.CSSProperties = {
    background:   "var(--surface)",
    border:       "1px solid var(--border)",
    borderRadius: 6,
    color:        "var(--text)",
    padding:      "0.45rem 0.7rem",
    fontSize:     "0.85rem",
    fontFamily:   "var(--font-body)",
    cursor:       "pointer",
    width:        "100%",
};

const textareaStyle: React.CSSProperties = {
    background:   "var(--surface)",
    border:       "1px solid var(--border)",
    borderRadius: 6,
    color:        "var(--text)",
    padding:      "0.75rem",
    fontSize:     "0.85rem",
    fontFamily:   "var(--font-body)",
    resize:       "none",
    lineHeight:   1.6,
    minHeight:    280,
};

const btnPrimaryStyle: React.CSSProperties = {
    background:   "var(--blue)",
    color:        "#fff",
    border:       "none",
    borderRadius: 6,
    padding:      "0.52rem 1.2rem",
    fontSize:     "0.85rem",
    fontWeight:   600,
    cursor:       "pointer",
    fontFamily:   "var(--font-body)",
    transition:   "opacity 0.15s",
};

const iconBtnStyle: React.CSSProperties = {
    display:      "flex",
    alignItems:   "center",
    gap:          "0.35rem",
    background:   "transparent",
    border:       "1px solid var(--border)",
    borderRadius: 6,
    color:        "var(--muted)",
    padding:      "0.38rem 0.65rem",
    fontSize:     "0.8rem",
    cursor:       "pointer",
    fontFamily:   "var(--font-body)",
    transition:   "color 0.15s, border-color 0.15s",
};

const labelStyle: React.CSSProperties = {
    fontSize:      "0.72rem",
    color:         "var(--muted)",
    textTransform: "uppercase",
    letterSpacing: "0.06em",
};
