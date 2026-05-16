/**
 * DilekceSekmesi.tsx — 6 alan form + SSE ilerleme + 4 sekme sonuç + PDF/Word indirme.
 *
 * Akış:
 *   Form gönder → POST /api/dava (Bearer token)
 *   → SSE /api/dava/{id}/events?token=... (adim / bitti eventi)
 *   → Sonuç polling fallback (SSE kesilirse)
 *   → GET /api/dava/{id} → bolumler
 *   → PDF / Word: fetch + blob + <a download>
 */
import { useState, useRef } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import LegalTextRenderer from "./LegalTextRenderer";

// ── Sabitler ─────────────────────────────────────────────────────────────────

const ALANLAR = [
    { key: "davaci",                   label: "Davacı Bilgisi",           rows: 2 },
    { key: "davali",                   label: "Davalı Bilgisi",           rows: 2 },
    { key: "olay_ozeti",               label: "Olay Özeti",               rows: 5 },
    { key: "talep",                    label: "Talep",                    rows: 3 },
    { key: "deliller",                 label: "Deliller",                 rows: 3 },
    { key: "karsi_taraf_argumanlari",  label: "Karşı Taraf Argümanları",  rows: 3 },
] as const;

type Alan = (typeof ALANLAR)[number]["key"];

const SONUC_SEKMELER: { key: keyof Bolumler; label: string }[] = [
    { key: "analiz",   label: "Hukuki Analiz"   },
    { key: "dilekce",  label: "Dilekçe Taslağı" },
    { key: "strateji", label: "Strateji"         },
    { key: "emsal",    label: "Emsal Kararlar"   },
];

// ── Tipler ───────────────────────────────────────────────────────────────────

interface Bolumler {
    analiz:   string;
    dilekce:  string;
    strateji: string;
    emsal:    string;
}

type Durum = "bos" | "isleniyor" | "tamamlandi" | "hata";

// ── Yardımcı stiller ─────────────────────────────────────────────────────────

const inputStyle: React.CSSProperties = {
    width:        "100%",
    padding:      "0.65rem 0.875rem",
    background:   "#0f1117",
    border:       "1px solid var(--border)",
    borderRadius: "6px",
    color:        "var(--text)",
    fontSize:     "0.9rem",
    fontFamily:   "Georgia, serif",
    resize:       "vertical",
    outline:      "none",
};

const labelStyle: React.CSSProperties = {
    display:       "block",
    fontSize:      "0.75rem",
    color:         "var(--muted)",
    marginBottom:  "0.35rem",
    textTransform: "uppercase",
    letterSpacing: "0.04em",
};

// ── Bileşen ───────────────────────────────────────────────────────────────────

export default function DilekceSekmesi() {
    const { token } = useAuth();

    const [form, setForm] = useState<Record<Alan, string>>({
        davaci: "", davali: "", olay_ozeti: "",
        talep: "", deliller: "", karsi_taraf_argumanlari: "",
    });
    const [durum,      setDurum]      = useState<Durum>("bos");
    const [ilerleme,   setIlerleme]   = useState("");
    const [hata,       setHata]       = useState<string | null>(null);
    const [jobId,      setJobId]      = useState<string | null>(null);
    const [bolumler,   setBolumler]   = useState<Bolumler | null>(null);
    const [aktifSonuc, setAktifSonuc] = useState<keyof Bolumler>("analiz");
    const [indiriliyor, setIndiriliyor] = useState<"pdf" | "docx" | "udf" | null>(null);

    // C16: Dilekçe Stüdyosu — editör state
    const [editMod,      setEditMod]      = useState(false);
    const [duzenlemeler, setDuzenlemeler] = useState<Partial<Bolumler>>({});
    const [kopyalandi,   setKopyalandi]   = useState(false);

    const esRef   = useRef<EventSource | null>(null);
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    function temizleRef() {
        esRef.current?.close();
        esRef.current = null;
        if (pollRef.current) {
            clearInterval(pollRef.current);
            pollRef.current = null;
        }
    }

    // ── Dava gönder ──────────────────────────────────────────────────────────

    async function gonder() {
        if (!token) return;
        temizleRef();
        setDurum("isleniyor");
        setHata(null);
        setIlerleme("Dava gönderiliyor…");
        setBolumler(null);

        try {
            const res = await fetch(`${API_BASE}/api/dava`, {
                method:  "POST",
                headers: {
                    "Content-Type":  "application/json",
                    "Authorization": `Bearer ${token}`,
                },
                body: JSON.stringify(form),
            });

            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { hata?: string }).hata ?? "Dava başlatılamadı.");
            }

            const { job_id } = (await res.json()) as { job_id: string };
            setJobId(job_id);
            setIlerleme("Konsey toplanıyor…");
            baslaSse(job_id);

        } catch (err) {
            setDurum("hata");
            setHata(err instanceof Error ? err.message : "Bağlantı hatası.");
        }
    }

    // ── SSE ──────────────────────────────────────────────────────────────────

    function baslaSse(job_id: string) {
        const url = `${API_BASE}/api/dava/${job_id}/events?token=${encodeURIComponent(token!)}`;
        const es   = new EventSource(url);
        esRef.current = es;

        es.addEventListener("adim", (e) => {
            setIlerleme((e as MessageEvent).data);
        });

        es.addEventListener("bitti", async (e) => {
            es.close();
            esRef.current = null;
            const data = (e as MessageEvent).data;
            if (data === "tamamlandi") {
                await yukleBolumler(job_id);
            } else {
                setDurum("hata");
                setHata("Pipeline hatası: " + data);
            }
        });

        es.addEventListener("hata", (e) => {
            es.close();
            esRef.current = null;
            setDurum("hata");
            setHata((e as MessageEvent).data || "SSE bağlantı hatası.");
        });

        es.onerror = () => {
            // SSE kesilirse polling'e geç
            es.close();
            esRef.current = null;
            baslaPollling(job_id);
        };
    }

    // ── Polling (SSE fallback) ────────────────────────────────────────────────

    function baslaPollling(job_id: string) {
        pollRef.current = setInterval(async () => {
            try {
                const res = await fetch(`${API_BASE}/api/dava/${job_id}`, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                const data = await res.json();
                if (data.durum === "tamamlandi") {
                    clearInterval(pollRef.current!);
                    pollRef.current = null;
                    const b = (data.bolumler ?? {}) as Bolumler;
                    setBolumler(b);
                    setDurum("tamamlandi");
                } else if (data.durum === "hata") {
                    clearInterval(pollRef.current!);
                    pollRef.current = null;
                    setDurum("hata");
                    setHata("Pipeline hatası.");
                }
            } catch {
                // Geçici ağ hatası — polling devam etsin
            }
        }, 5000);
    }

    // ── Sonuç yükle ──────────────────────────────────────────────────────────

    async function yukleBolumler(job_id: string) {
        try {
            const res = await fetch(`${API_BASE}/api/dava/${job_id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const data = await res.json();
            setBolumler((data.bolumler ?? {}) as Bolumler);
            setDurum("tamamlandi");
        } catch {
            setDurum("hata");
            setHata("Sonuç yüklenemedi.");
        }
    }

    // ── İndirme ──────────────────────────────────────────────────────────────

    async function indir(tip: "pdf" | "docx" | "udf") {
        if (!jobId || !token || indiriliyor) return;
        setIndiriliyor(tip);
        try {
            const res = await fetch(`${API_BASE}/api/dava/${jobId}/${tip}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) throw new Error("İndirme başarısız.");
            const blob    = await res.blob();
            const blobUrl = URL.createObjectURL(blob);
            const a       = document.createElement("a");
            a.href        = blobUrl;
            a.download    = `jussi-dossier.${tip}`;
            a.click();
            URL.revokeObjectURL(blobUrl);
        } catch (err) {
            alert(err instanceof Error ? err.message : "İndirme başarısız.");
        } finally {
            setIndiriliyor(null);
        }
    }

    // ── Sıfırla ──────────────────────────────────────────────────────────────

    function yeniDava() {
        temizleRef();
        setDurum("bos");
        setJobId(null);
        setBolumler(null);
        setIlerleme("");
        setHata(null);
        setDuzenlemeler({});
        setEditMod(false);
    }

    // C16: aktif sekmenin gösterilecek metni (düzenlenmiş varsa o, yoksa orijinal)
    function aktifMetin(): string {
        const key = aktifSonuc;
        return duzenlemeler[key] ?? bolumler?.[key] ?? "";
    }

    async function kopyala() {
        try {
            await navigator.clipboard.writeText(aktifMetin());
            setKopyalandi(true);
            setTimeout(() => setKopyalandi(false), 1800);
        } catch { /* ignore */ }
    }

    // ── Render: Form ─────────────────────────────────────────────────────────

    if (durum === "bos" || durum === "hata") {
        return (
            <div style={{ maxWidth: "760px", margin: "0 auto" }}>
                <h2 style={{ color: "var(--text)", fontSize: "1.1rem", fontWeight: 600, marginBottom: "1.5rem" }}>
                    Dava Bilgilerini Girin
                </h2>

                {ALANLAR.map(({ key, label, rows }) => (
                    <div key={key} style={{ marginBottom: "1rem" }}>
                        <label style={labelStyle}>{label}</label>
                        <textarea
                            rows={rows}
                            value={form[key]}
                            onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
                            style={inputStyle}
                        />
                    </div>
                ))}

                {hata && (
                    <div style={{
                        padding:      "0.65rem 0.875rem",
                        background:   "#3a1515",
                        border:       "1px solid #6b2020",
                        borderRadius: "6px",
                        color:        "#f08080",
                        fontSize:     "0.85rem",
                        marginBottom: "1rem",
                    }}>
                        {hata}
                    </div>
                )}

                <button
                    onClick={gonder}
                    disabled={!form.davaci.trim() || !form.olay_ozeti.trim()}
                    style={{
                        padding:      "0.75rem 2rem",
                        background:   "var(--gold)",
                        color:        "#0f1117",
                        border:       "none",
                        borderRadius: "6px",
                        fontSize:     "0.95rem",
                        fontWeight:   600,
                        cursor:       "pointer",
                        fontFamily:   "Georgia, serif",
                        opacity:      !form.davaci.trim() || !form.olay_ozeti.trim() ? 0.4 : 1,
                        transition:   "opacity 0.15s",
                    }}
                >
                    Davayı Gönder
                </button>
            </div>
        );
    }

    // ── Render: Yükleniyor ───────────────────────────────────────────────────

    if (durum === "isleniyor") {
        return (
            <div style={{
                display:        "flex",
                flexDirection:  "column",
                alignItems:     "center",
                justifyContent: "center",
                height:         "60vh",
                gap:            "1.5rem",
            }}>
                {/* Spinner */}
                <div style={{
                    width:        "40px",
                    height:       "40px",
                    border:       "3px solid var(--border)",
                    borderTop:    "3px solid var(--gold)",
                    borderRadius: "50%",
                    animation:    "jussi-spin 1s linear infinite",
                }} />
                <style>{`@keyframes jussi-spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>

                <p style={{ color: "var(--gold)", fontSize: "0.95rem", fontWeight: 500 }}>
                    {ilerleme}
                </p>
                <p style={{ color: "var(--muted)", fontSize: "0.8rem" }}>
                    Bu işlem 5–10 dakika sürebilir
                </p>
            </div>
        );
    }

    // ── Render: Tamamlandı ───────────────────────────────────────────────────

    return (
        <div style={{ maxWidth: "900px", margin: "0 auto" }}>
            {/* Sonuç sekme başlıkları + stüdyo araçları */}
            <div style={{
                display:      "flex",
                alignItems:   "center",
                gap:          "0.25rem",
                borderBottom: "1px solid var(--border)",
                marginBottom: "1.25rem",
            }}>
                {SONUC_SEKMELER.map(({ key, label }) => (
                    <button
                        key={key}
                        onClick={() => { setAktifSonuc(key); setEditMod(false); }}
                        style={{
                            padding:      "0.6rem 1.25rem",
                            background:   "transparent",
                            border:       "none",
                            borderBottom: aktifSonuc === key
                                ? "2px solid var(--gold)"
                                : "2px solid transparent",
                            color:      aktifSonuc === key ? "var(--gold)" : "var(--muted)",
                            fontSize:   "0.875rem",
                            fontWeight: aktifSonuc === key ? 600 : 400,
                            cursor:     "pointer",
                            fontFamily: "Georgia, serif",
                        }}
                    >
                        {label}
                        {duzenlemeler[key] && (
                            <span style={{ marginLeft: "0.3rem", fontSize: "0.65rem", color: "#fb923c" }} title="Düzenlenmiş">●</span>
                        )}
                    </button>
                ))}

                {/* C16: Stüdyo araçları — sağa it */}
                <div style={{ marginLeft: "auto", display: "flex", gap: "0.4rem", alignItems: "center", paddingBottom: "2px" }}>
                    <button
                        onClick={kopyala}
                        title="Aktif bölümü panoya kopyala"
                        style={{
                            padding: "0.3rem 0.7rem", background: "transparent",
                            border: "1px solid var(--border)", borderRadius: "4px",
                            color: kopyalandi ? "#4ade80" : "var(--muted)", fontSize: "0.75rem", cursor: "pointer",
                        }}
                    >
                        {kopyalandi ? "✓ Kopyalandı" : "📋 Kopyala"}
                    </button>
                    <button
                        onClick={() => setEditMod(m => !m)}
                        title={editMod ? "Önizlemeye dön" : "Metni düzenle"}
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: editMod ? "rgba(201,168,76,0.15)" : "transparent",
                            border: `1px solid ${editMod ? "rgba(201,168,76,0.6)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: editMod ? "var(--gold)" : "var(--muted)",
                            fontSize: "0.75rem", cursor: "pointer",
                        }}
                    >
                        {editMod ? "👁 Önizle" : "✏ Düzenle"}
                    </button>
                </div>
            </div>

            {/* Sonuç içerik — önizleme veya editör */}
            <div style={{
                background:   "var(--surface)",
                border:       `1px solid ${editMod ? "rgba(201,168,76,0.4)" : "var(--border)"}`,
                borderRadius: "8px",
                padding:      editMod ? "0" : "1.5rem",
                minHeight:    "320px",
                color:        "var(--text)",
            }}>
                {editMod ? (
                    <textarea
                        value={aktifMetin()}
                        onChange={e => setDuzenlemeler(prev => ({ ...prev, [aktifSonuc]: e.target.value }))}
                        style={{
                            width: "100%", minHeight: "420px",
                            padding: "1.5rem",
                            background: "transparent", border: "none",
                            color: "var(--text)", fontFamily: "Georgia, serif",
                            fontSize: "0.875rem", lineHeight: 1.7,
                            resize: "vertical", outline: "none",
                            boxSizing: "border-box",
                        }}
                        spellCheck={false}
                        autoFocus
                    />
                ) : (
                    aktifMetin()
                        ? <LegalTextRenderer text={aktifMetin()} />
                        : <span style={{ color: "var(--muted)", fontSize: "0.875rem" }}>(İçerik yüklenemedi)</span>
                )}
            </div>
            {editMod && (
                <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.4rem", textAlign: "right" }}>
                    Düzenlemeler yerel olarak saklanır — PDF/Word export orijinal AI çıktısını indirir.
                </p>
            )}

            {/* İndirme ve yeni dava */}
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1.25rem", flexWrap: "wrap" }}>
                <button
                    onClick={() => indir("pdf")}
                    disabled={!!indiriliyor}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "#7f1d1d",
                        color:        "#fca5a5",
                        border:       "1px solid #991b1b",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        fontWeight:   500,
                        cursor:       indiriliyor ? "not-allowed" : "pointer",
                        opacity:      indiriliyor === "pdf" ? 0.6 : 1,
                    }}
                >
                    {indiriliyor === "pdf" ? "İndiriliyor…" : "PDF İndir"}
                </button>
                <button
                    onClick={() => indir("docx")}
                    disabled={!!indiriliyor}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "#1e3a5f",
                        color:        "#93c5fd",
                        border:       "1px solid #1e40af",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        fontWeight:   500,
                        cursor:       indiriliyor ? "not-allowed" : "pointer",
                        opacity:      indiriliyor === "docx" ? 0.6 : 1,
                    }}
                >
                    {indiriliyor === "docx" ? "İndiriliyor…" : "Word İndir"}
                </button>
                <button
                    onClick={() => indir("udf")}
                    disabled={!!indiriliyor}
                    title="UYAP UDF (XML) formatında indir"
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "#1a3320",
                        color:        "#86efac",
                        border:       "1px solid #166534",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        fontWeight:   500,
                        cursor:       indiriliyor ? "not-allowed" : "pointer",
                        opacity:      indiriliyor === "udf" ? 0.6 : 1,
                    }}
                >
                    {indiriliyor === "udf" ? "İndiriliyor…" : "UYAP (.udf)"}
                </button>
                <button
                    onClick={yeniDava}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "transparent",
                        color:        "var(--muted)",
                        border:       "1px solid var(--border)",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        cursor:       "pointer",
                    }}
                    onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
                    onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
                >
                    Yeni Dava
                </button>
            </div>
        </div>
    );
}
