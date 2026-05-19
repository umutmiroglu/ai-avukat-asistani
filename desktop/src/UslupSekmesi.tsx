/**
 * UslupSekmesi.tsx — C22: Bespoke AI / Üslup Öğrenme
 *
 * 1. Örnek dilekçe yükle (PDF veya metin yapıştır)
 * 2. "Profil Oluştur" → LLM üslup profili çıkarır
 * 3. Profil DilekceSekmesi'nde "🎭 Üslup" butonu ile uygulanır
 */
import { useEffect, useRef, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useToast } from "./Toast";

// ── Tipler ──────────────────────────────────────────────────────────────────

interface Ornek { id: string; baslik: string; metin_uzunlugu: number; eklenme: string; }

interface Profil {
    id:          string;
    ozet:        string;
    ozellikler:  string[];
    talimat:     string;
    olusturuldu: string;
}

// ── Yardımcı ────────────────────────────────────────────────────────────────

const INP: React.CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontSize: "0.875rem",
    padding: "0.55rem 0.75rem", outline: "none", fontFamily: "Georgia, serif",
};

function kbFormat(n: number) {
    if (n < 1024) return `${n} karakter`;
    return `${(n / 1024).toFixed(1)} KB`;
}

// ── Bileşen ─────────────────────────────────────────────────────────────────

export default function UslupSekmesi() {
    const { token } = useAuth();
    const { showToast, ToastContainer } = useToast();

    const [ornekler,       setOrnekler]       = useState<Ornek[]>([]);
    const [profil,         setProfil]         = useState<Profil | null>(null);
    const [yukleniyor,     setYukleniyor]     = useState(true);
    const [profilYukleniyor, setProfilYukleniyor] = useState(false);
    const [siliniyor,      setSiliniyor]      = useState<string | null>(null);

    // Metin yapıştırma formu
    const [yapistirAcik,  setYapistirAcik]  = useState(false);
    const [yBaslik,       setYBaslik]       = useState("");
    const [yMetin,        setYMetin]        = useState("");
    const [ekleniyor,     setEkleniyor]     = useState(false);
    const [formHata,      setFormHata]      = useState<string | null>(null);

    // PDF yükleme
    const dosyaRef = useRef<HTMLInputElement>(null);
    const [dosyaYukleniyor, setDosyaYukleniyor] = useState(false);

    useEffect(() => { veriYukle(); }, []);

    async function veriYukle() {
        setYukleniyor(true);
        try {
            const [ornekRes, profilRes] = await Promise.all([
                fetch(`${API_BASE}/api/uslup/ornekler`, { headers: { Authorization: `Bearer ${token}` } }),
                fetch(`${API_BASE}/api/uslup/profil`,   { headers: { Authorization: `Bearer ${token}` } }),
            ]);
            const [ornekVeri, profilVeri] = await Promise.all([ornekRes.json(), profilRes.json()]);
            setOrnekler(ornekVeri.ornekler ?? []);
            setProfil(profilVeri.profil ?? null);
        } catch { /* ignore */ }
        finally { setYukleniyor(false); }
    }

    async function metinEkle() {
        if (!yBaslik.trim() || !yMetin.trim()) { setFormHata("Başlık ve metin zorunludur."); return; }
        setEkleniyor(true); setFormHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/uslup/ornek/metin`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ baslik: yBaslik, metin: yMetin }),
            });
            if (!res.ok) throw new Error("Eklenemedi.");
            const yeni = await res.json();
            setOrnekler(o => [yeni, ...o]);
            setYBaslik(""); setYMetin(""); setYapistirAcik(false);
        } catch (e) { setFormHata(e instanceof Error ? e.message : "Hata."); }
        finally { setEkleniyor(false); }
    }

    async function pdfYukle(e: React.ChangeEvent<HTMLInputElement>) {
        const dosya = e.target.files?.[0];
        if (!dosya) return;
        setDosyaYukleniyor(true);
        try {
            const fd = new FormData();
            fd.append("dosya", dosya);
            fd.append("baslik", dosya.name.replace(/\.pdf$/i, ""));
            const res = await fetch(`${API_BASE}/api/uslup/ornek`, {
                method:  "POST",
                headers: { Authorization: `Bearer ${token}` },
                body:    fd,
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Yükleme başarısız.");
            }
            const yeni = await res.json();
            setOrnekler(o => [yeni, ...o]);
        } catch (e) { showToast(e instanceof Error ? e.message : "Hata."); }
        finally {
            setDosyaYukleniyor(false);
            if (dosyaRef.current) dosyaRef.current.value = "";
        }
    }

    async function ornekSil(id: string) {
        setSiliniyor(id);
        try {
            await fetch(`${API_BASE}/api/uslup/ornek/${id}`, {
                method: "DELETE", headers: { Authorization: `Bearer ${token}` },
            });
            setOrnekler(o => o.filter(x => x.id !== id));
        } catch { /* ignore */ }
        finally { setSiliniyor(null); }
    }

    async function profilOlustur() {
        if (profilYukleniyor || ornekler.length < 2) return;
        setProfilYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/uslup/profil/olustur`, {
                method: "POST", headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Profil oluşturulamadı.");
            }
            const veri = await res.json();
            setProfil(veri.profil);
        } catch (e) { showToast(e instanceof Error ? e.message : "Hata."); }
        finally { setProfilYukleniyor(false); }
    }

    async function profilSil() {
        await fetch(`${API_BASE}/api/uslup/profil`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        setProfil(null);
    }

    // ── Render ──────────────────────────────────────────────────────────────

    if (yukleniyor) {
        return <p style={{ fontSize: "0.82rem", color: "var(--muted)", padding: "1rem" }}>Yükleniyor…</p>;
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>

            {/* Mevcut profil */}
            {profil && (
                <div style={{
                    background: "rgba(201,168,76,0.06)", border: "1px solid rgba(201,168,76,0.35)",
                    borderRadius: "8px", padding: "0.875rem",
                }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                        <div>
                            <p style={{ fontSize: "0.75rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.3rem" }}>
                                Aktif Üslup Profili
                            </p>
                            <p style={{ fontSize: "0.85rem", color: "var(--text)", lineHeight: 1.5, marginBottom: "0.5rem" }}>
                                {profil.ozet}
                            </p>
                        </div>
                        <button
                            onClick={profilSil}
                            title="Profili sıfırla"
                            style={{ background: "transparent", border: "none", color: "#f87171", fontSize: "0.75rem", cursor: "pointer", flexShrink: 0 }}
                        >
                            Sıfırla
                        </button>
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem" }}>
                        {profil.ozellikler.map((oz, i) => (
                            <span key={i} style={{
                                fontSize: "0.72rem", padding: "0.2rem 0.55rem",
                                background: "rgba(201,168,76,0.12)", border: "1px solid rgba(201,168,76,0.3)",
                                borderRadius: "4px", color: "var(--text)", lineHeight: 1.4,
                            }}>
                                {oz}
                            </span>
                        ))}
                    </div>
                </div>
            )}

            {/* Örnek listesi + ekleme */}
            <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", overflow: "hidden" }}>

                <div style={{
                    display: "flex", justifyContent: "space-between", alignItems: "center",
                    padding: "0.65rem 0.875rem", borderBottom: "1px solid var(--border)",
                }}>
                    <span style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                        Örnek Dilekçeler ({ornekler.length})
                    </span>
                    <div style={{ display: "flex", gap: "0.4rem" }}>
                        <button
                            onClick={() => dosyaRef.current?.click()}
                            disabled={dosyaYukleniyor}
                            style={{
                                padding: "0.25rem 0.7rem", fontSize: "0.75rem", cursor: "pointer",
                                background: "transparent", border: "1px solid var(--border)", borderRadius: "4px",
                                color: "var(--muted)", opacity: dosyaYukleniyor ? 0.5 : 1,
                            }}
                        >
                            {dosyaYukleniyor ? "Yükleniyor…" : "📄 PDF Yükle"}
                        </button>
                        <input ref={dosyaRef} type="file" accept=".pdf,.txt" style={{ display: "none" }} onChange={pdfYukle} />
                        <button
                            onClick={() => { setYapistirAcik(a => !a); setFormHata(null); }}
                            style={{
                                padding: "0.25rem 0.7rem", fontSize: "0.75rem", cursor: "pointer",
                                background: yapistirAcik ? "rgba(201,168,76,0.15)" : "transparent",
                                border: `1px solid ${yapistirAcik ? "rgba(201,168,76,0.6)" : "var(--border)"}`,
                                borderRadius: "4px",
                                color: yapistirAcik ? "var(--gold)" : "var(--muted)",
                            }}
                        >
                            {yapistirAcik ? "✕ İptal" : "✏ Metin Yapıştır"}
                        </button>
                    </div>
                </div>

                {/* Metin yapıştırma formu */}
                {yapistirAcik && (
                    <div style={{ padding: "0.875rem", borderBottom: "1px solid var(--border)", background: "rgba(201,168,76,0.03)" }}>
                        <div style={{ marginBottom: "0.45rem" }}>
                            <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.2rem" }}>BAŞLIK</label>
                            <input value={yBaslik} onChange={e => setYBaslik(e.target.value)} placeholder="Örn: İş Mahkemesi Dilekçesi" style={INP} />
                        </div>
                        <div style={{ marginBottom: "0.45rem" }}>
                            <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.2rem" }}>DİLEKÇE METNİ</label>
                            <textarea
                                rows={5}
                                value={yMetin}
                                onChange={e => setYMetin(e.target.value)}
                                placeholder="Dilekçe metnini buraya yapıştırın…"
                                style={{ ...INP, resize: "vertical" }}
                            />
                        </div>
                        {formHata && <p style={{ fontSize: "0.75rem", color: "#f87171", marginBottom: "0.4rem" }}>{formHata}</p>}
                        <button
                            onClick={metinEkle}
                            disabled={ekleniyor}
                            style={{
                                padding: "0.38rem 1.1rem", background: "var(--gold)", color: "#0f1117",
                                border: "none", borderRadius: "5px", fontSize: "0.82rem",
                                fontWeight: 600, cursor: ekleniyor ? "not-allowed" : "pointer",
                                opacity: ekleniyor ? 0.6 : 1,
                            }}
                        >
                            {ekleniyor ? "Ekleniyor…" : "Ekle"}
                        </button>
                    </div>
                )}

                {/* Örnek listesi */}
                {ornekler.length === 0 ? (
                    <div style={{ padding: "2rem", textAlign: "center" }}>
                        <p style={{ fontSize: "1.5rem", marginBottom: "0.5rem" }}>🎭</p>
                        <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Henüz örnek dilekçe yüklenmedi.</p>
                        <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.2rem" }}>
                            En az 2 örnek yükleyerek büronuzun üslup profilini oluşturun.
                        </p>
                    </div>
                ) : (
                    ornekler.map((o, idx) => (
                        <div key={o.id} style={{
                            display: "flex", alignItems: "center", justifyContent: "space-between",
                            padding: "0.55rem 0.875rem",
                            borderBottom: idx < ornekler.length - 1 ? "1px solid var(--border)" : "none",
                            background: idx % 2 === 0 ? "transparent" : "rgba(255,255,255,0.02)",
                        }}>
                            <div>
                                <p style={{ fontSize: "0.82rem", color: "var(--text)" }}>{o.baslik}</p>
                                <p style={{ fontSize: "0.7rem", color: "var(--muted)", marginTop: "0.1rem" }}>
                                    {kbFormat(o.metin_uzunlugu)} · {o.eklenme.slice(0, 10)}
                                </p>
                            </div>
                            <button
                                onClick={() => ornekSil(o.id)}
                                disabled={siliniyor === o.id}
                                style={{ background: "transparent", border: "none", color: "#f87171", fontSize: "1rem", cursor: "pointer", opacity: siliniyor === o.id ? 0.4 : 1 }}
                            >×</button>
                        </div>
                    ))
                )}
            </div>

            {/* Profil oluşturma */}
            <div style={{ display: "flex", alignItems: "center", gap: "0.875rem" }}>
                <button
                    onClick={profilOlustur}
                    disabled={profilYukleniyor || ornekler.length < 2}
                    style={{
                        padding: "0.5rem 1.4rem", background: "var(--gold)", color: "#0f1117",
                        border: "none", borderRadius: "6px", fontSize: "0.875rem",
                        fontWeight: 600,
                        cursor: profilYukleniyor || ornekler.length < 2 ? "not-allowed" : "pointer",
                        opacity: profilYukleniyor || ornekler.length < 2 ? 0.5 : 1,
                    }}
                >
                    {profilYukleniyor ? "⏳ Profil çıkarılıyor… (30–60 sn)" : "🎭 Üslup Profili Oluştur"}
                </button>
                {ornekler.length < 2 && (
                    <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                        En az 2 örnek gereklidir (şu an: {ornekler.length})
                    </p>
                )}
                {ornekler.length >= 2 && !profilYukleniyor && (
                    <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                        {ornekler.length} örnekten üslup profili çıkarılacak
                        {profil ? " — mevcut profil güncellenecek" : ""}
                    </p>
                )}
            </div>
        </div>
        <ToastContainer />
    );
}
