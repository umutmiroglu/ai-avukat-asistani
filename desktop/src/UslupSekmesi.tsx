/**
 * UslupSekmesi.tsx — C22 + B9: Bespoke AI / Üslup Öğrenme + Yazım DNA'sı
 *
 * 1. Örnek dilekçe yükle (PDF veya metin yapıştır)
 * 2. "Profil Oluştur" → LLM üslup profili çıkarır
 * 3. "Derin DNA Çıkar" → argüman sırası, atıf tercihi, ton vb.
 * 4. "Uyum Kontrolü" → yeni metin profile karşı 0-100 puanlanır
 * 5. Profil DilekceSekmesi'nde "Üslup" butonu ile uygulanır
 */
import { useEffect, useRef, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useToast } from "./Toast";
import { Ikon } from "./icons";

// ── Tipler ──────────────────────────────────────────────────────────────────

interface Ornek { id: string; baslik: string; metin_uzunlugu: number; eklenme: string; }

interface Profil {
    id:           string;
    ozet:         string;
    ozellikler:   string[];
    talimat:      string;
    derin_metrik: DerinMetrik | null;
    olusturuldu:  string;
}

interface DerinMetrik {
    arguman_sirasi:       string;
    atif_tercihi:         string;
    paragraf_uzunlugu:    string;
    cumle_tercihi:        string;
    kapanış_kalıpları:    string[];
    ton:                  string;
    baslık_stili:         string;
    tekrarlanan_ifadeler: string[];
    uslup_ozeti:          string;
}

interface UyumSonucu {
    skor:                 number;
    uyumlu_ozellikler:    string[];
    uyumsuz_ozellikler:   string[];
    genel_yorum:          string;
}

// ── Yardımcı ────────────────────────────────────────────────────────────────

const INP: React.CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontSize: "0.875rem",
    padding: "0.55rem 0.75rem", outline: "none", fontFamily: "Georgia, serif",
    boxSizing: "border-box",
};

function kbFormat(n: number) {
    if (n < 1024) return `${n} karakter`;
    return `${(n / 1024).toFixed(1)} KB`;
}

function skorRengi(skor: number) {
    if (skor >= 80) return "var(--success)";
    if (skor >= 60) return "var(--warn)";
    return "var(--error-text)";
}

// ── Bileşen ─────────────────────────────────────────────────────────────────

export default function UslupSekmesi() {
    const { token } = useAuth();
    const { showToast, ToastContainer } = useToast();

    const [ornekler,          setOrnekler]          = useState<Ornek[]>([]);
    const [profil,            setProfil]            = useState<Profil | null>(null);
    const [yukleniyor,        setYukleniyor]        = useState(true);
    const [profilYukleniyor,  setProfilYukleniyor]  = useState(false);
    const [siliniyor,         setSiliniyor]         = useState<string | null>(null);

    // Metin yapıştırma formu
    const [yapistirAcik,  setYapistirAcik]  = useState(false);
    const [yBaslik,       setYBaslik]       = useState("");
    const [yMetin,        setYMetin]        = useState("");
    const [ekleniyor,     setEkleniyor]     = useState(false);
    const [formHata,      setFormHata]      = useState<string | null>(null);

    // PDF yükleme
    const dosyaRef = useRef<HTMLInputElement>(null);
    const [dosyaYukleniyor, setDosyaYukleniyor] = useState(false);

    // B9 — Derin Analiz
    const [derinYukleniyor, setDerinYukleniyor] = useState(false);

    // B9 — Uyum Skoru
    const [uyumMetin,      setUyumMetin]      = useState("");
    const [uyumYukleniyor, setUyumYukleniyor] = useState(false);
    const [uyumSonucu,     setUyumSonucu]     = useState<UyumSonucu | null>(null);
    const [uyumHata,       setUyumHata]       = useState<string | null>(null);

    // Aktif alt sekme
    const [altSekme, setAltSekme] = useState<"ornekler" | "dna" | "uyum">("ornekler");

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
        } catch (e) { setFormHata(e instanceof Error ? e.message : "Bir hata oluştu."); }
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
        } catch (e) { showToast(e instanceof Error ? e.message : "Bir hata oluştu."); }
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
        } catch (e) { showToast(e instanceof Error ? e.message : "Bir hata oluştu."); }
        finally { setProfilYukleniyor(false); }
    }

    async function profilSil() {
        await fetch(`${API_BASE}/api/uslup/profil`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        setProfil(null);
    }

    async function derinAnalizCalistir() {
        if (derinYukleniyor) return;
        setDerinYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/uslup/derin-analiz`, {
                method: "POST", headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Derin analiz başarısız.");
            }
            const veri = await res.json();
            // Profil state'ini güncelle
            setProfil(p => p ? { ...p, derin_metrik: veri.derin_metrik } : p);
        } catch (e) { showToast(e instanceof Error ? e.message : "Bir hata oluştu."); }
        finally { setDerinYukleniyor(false); }
    }

    async function uyumSkoru() {
        if (!uyumMetin.trim() || uyumYukleniyor) return;
        setUyumYukleniyor(true); setUyumSonucu(null); setUyumHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/uslup/uyum-skoru`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ metin: uyumMetin }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Uyum skoru alınamadı.");
            }
            setUyumSonucu(await res.json());
        } catch (e) { setUyumHata(e instanceof Error ? e.message : "Bir hata oluştu."); }
        finally { setUyumYukleniyor(false); }
    }

    // ── Render ──────────────────────────────────────────────────────────────

    if (yukleniyor) {
        return <p style={{ fontSize: "0.82rem", color: "var(--muted)", padding: "1rem" }}>Yükleniyor…</p>;
    }

    const dm = profil?.derin_metrik;

    return (<>
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>

            {/* Aktif profil özeti */}
            {profil && (
                <div style={{
                    background: "var(--gold-glow)", border: "1px solid var(--border-gold)",
                    borderRadius: "8px", padding: "0.875rem",
                }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                        <div style={{ flex: 1 }}>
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
                            style={{ background: "transparent", border: "none", color: "var(--error-text)", fontSize: "0.75rem", cursor: "pointer", flexShrink: 0, marginLeft: "0.75rem" }}
                        >
                            Sıfırla
                        </button>
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem" }}>
                        {profil.ozellikler.map((oz, i) => (
                            <span key={i} style={{
                                fontSize: "0.72rem", padding: "0.2rem 0.55rem",
                                background: "var(--gold-glow)", border: "1px solid var(--border-gold)",
                                borderRadius: "4px", color: "var(--text)", lineHeight: 1.4,
                            }}>
                                {oz}
                            </span>
                        ))}
                    </div>
                </div>
            )}

            {/* Alt sekme navigasyonu */}
            <div style={{ display: "flex", gap: "0.25rem", borderBottom: "1px solid var(--border)", paddingBottom: "0" }}>
                {(["ornekler", "dna", "uyum"] as const).map(s => {
                    const labels = {
                        ornekler: <><Ikon name="klasor" size={14} /> Örnekler</>,
                        dna:      <><Ikon name="dna" size={14} /> Derin DNA</>,
                        uyum:     <><Ikon name="grafik" size={14} /> Uyum Kontrolü</>,
                    };
                    return (
                        <button
                            key={s}
                            {...(s !== "ornekler" ? { "data-tur-tetik": `uslup:${s}` } : {})}
                            onClick={() => setAltSekme(s)}
                            style={{
                                padding: "0.4rem 0.875rem", fontSize: "0.78rem", cursor: "pointer",
                                border: "none", borderBottom: altSekme === s ? "2px solid var(--gold)" : "2px solid transparent",
                                background: "transparent",
                                color: altSekme === s ? "var(--gold)" : "var(--muted)",
                                fontWeight: altSekme === s ? 600 : 400,
                            }}
                        >
                            {labels[s]}
                        </button>
                    );
                })}
            </div>

            {/* ── Örnekler sekmesi ─────────────────────────────────────────── */}
            {altSekme === "ornekler" && (
                <>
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
                                    data-tur="uslup-ornek-ekle"
                                    disabled={dosyaYukleniyor}
                                    style={{
                                        padding: "0.25rem 0.7rem", fontSize: "0.75rem", cursor: "pointer",
                                        background: "transparent", border: "1px solid var(--border)", borderRadius: "4px",
                                        color: "var(--muted)", opacity: dosyaYukleniyor ? 0.5 : 1,
                                    }}
                                >
                                    {dosyaYukleniyor ? "Yükleniyor…" : <><Ikon name="belge" size={13} /> PDF Yükle</>}
                                </button>
                                <input ref={dosyaRef} type="file" accept=".pdf,.txt" style={{ display: "none" }} onChange={pdfYukle} />
                                <button
                                    onClick={() => { setYapistirAcik(a => !a); setFormHata(null); }}
                                    style={{
                                        padding: "0.25rem 0.7rem", fontSize: "0.75rem", cursor: "pointer",
                                        background: yapistirAcik ? "var(--gold-glow)" : "transparent",
                                        border: `1px solid ${yapistirAcik ? "var(--border-gold)" : "var(--border)"}`,
                                        borderRadius: "4px",
                                        color: yapistirAcik ? "var(--gold)" : "var(--muted)",
                                    }}
                                >
                                    {yapistirAcik
                                        ? <><Ikon name="x" size={13} /> İptal</>
                                        : <><Ikon name="kalem" size={13} /> Metin Yapıştır</>}
                                </button>
                            </div>
                        </div>

                        {yapistirAcik && (
                            <div style={{ padding: "0.875rem", borderBottom: "1px solid var(--border)", background: "var(--gold-glow)" }}>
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
                                {formHata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)", marginBottom: "0.4rem" }}>{formHata}</p>}
                                <button
                                    onClick={metinEkle}
                                    disabled={ekleniyor}
                                    style={{
                                        padding: "0.38rem 1.1rem", background: "var(--blue)", color: "#fff",
                                        border: "none", borderRadius: "5px", fontSize: "0.82rem",
                                        fontWeight: 600, cursor: ekleniyor ? "not-allowed" : "pointer",
                                        opacity: ekleniyor ? 0.6 : 1,
                                    }}
                                >
                                    {ekleniyor ? "Ekleniyor…" : "Ekle"}
                                </button>
                            </div>
                        )}

                        {ornekler.length === 0 ? (
                            <div style={{ padding: "2rem", textAlign: "center" }}>
                                <div style={{ fontSize: "1.5rem", marginBottom: "0.5rem", display: "flex", justifyContent: "center" }}><Ikon name="ai" size={24} /></div>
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
                                    background: idx % 2 === 0 ? "transparent" : "var(--surface-2)",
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
                                        style={{ background: "transparent", border: "none", color: "var(--error-text)", fontSize: "1rem", cursor: "pointer", opacity: siliniyor === o.id ? 0.4 : 1 }}
                                    >×</button>
                                </div>
                            ))
                        )}
                    </div>

                    {/* Profil oluşturma */}
                    <div style={{ display: "flex", alignItems: "center", gap: "0.875rem" }}>
                        <button
                            data-tur="uslup-profil-olustur"
                            onClick={profilOlustur}
                            disabled={profilYukleniyor || ornekler.length < 2}
                            style={{
                                padding: "0.5rem 1.4rem", background: "var(--blue)", color: "#fff",
                                border: "none", borderRadius: "6px", fontSize: "0.875rem",
                                fontWeight: 600,
                                cursor: profilYukleniyor || ornekler.length < 2 ? "not-allowed" : "pointer",
                                opacity: profilYukleniyor || ornekler.length < 2 ? 0.5 : 1,
                            }}
                        >
                            {profilYukleniyor
                                ? <><Ikon name="bekle" size={14} /> Profil çıkarılıyor… (30–60 sn)</>
                                : <><Ikon name="ai" size={14} /> Üslup Profili Oluştur</>}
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
                </>
            )}

            {/* ── Derin DNA sekmesi ────────────────────────────────────────── */}
            {altSekme === "dna" && (
                <div data-tur="uslup-dna-panel" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                    {!profil ? (
                        <div style={{ padding: "2rem", textAlign: "center", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px" }}>
                            <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Önce üslup profili oluşturmanız gerekiyor.</p>
                        </div>
                    ) : (
                        <>
                            <div style={{ display: "flex", alignItems: "center", gap: "0.875rem" }}>
                                <button
                                    onClick={derinAnalizCalistir}
                                    disabled={derinYukleniyor || ornekler.length < 2}
                                    style={{
                                        padding: "0.5rem 1.4rem", background: "var(--blue)", color: "#fff",
                                        border: "none", borderRadius: "6px", fontSize: "0.875rem",
                                        fontWeight: 600,
                                        cursor: derinYukleniyor || ornekler.length < 2 ? "not-allowed" : "pointer",
                                        opacity: derinYukleniyor || ornekler.length < 2 ? 0.5 : 1,
                                    }}
                                >
                                    {derinYukleniyor
                                        ? <><Ikon name="bekle" size={14} /> DNA çıkarılıyor…</>
                                        : <><Ikon name="dna" size={14} /> Derin DNA Çıkar</>}
                                </button>
                                <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>
                                    {dm ? "Profil DNA'sı mevcut — yeniden çıkarmak için tıklayın" : "Henüz derin DNA çıkarılmadı"}
                                </p>
                            </div>

                            {dm && (
                                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                                    {/* Özet */}
                                    <div style={{
                                        background: "var(--gold-glow)", border: "1px solid var(--border-gold)",
                                        borderRadius: "8px", padding: "0.875rem",
                                    }}>
                                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.35rem" }}>
                                            DNA Özeti
                                        </p>
                                        <p style={{ fontSize: "0.85rem", color: "var(--text)", lineHeight: 1.6 }}>
                                            {dm.uslup_ozeti}
                                        </p>
                                    </div>

                                    {/* Metrik ızgarası */}
                                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.6rem" }}>
                                        {[
                                            { label: "Argüman Sırası",  deger: dm.arguman_sirasi },
                                            { label: "Atıf Tercihi",    deger: dm.atif_tercihi },
                                            { label: "Paragraf Uzunluğu", deger: dm.paragraf_uzunlugu },
                                            { label: "Cümle Tercihi",  deger: dm.cumle_tercihi },
                                            { label: "Ton",             deger: dm.ton },
                                            { label: "Başlık Stili",   deger: dm.baslık_stili },
                                        ].map(({ label, deger }) => (
                                            <div key={label} style={{
                                                background: "var(--surface)", border: "1px solid var(--border)",
                                                borderRadius: "6px", padding: "0.6rem 0.75rem",
                                            }}>
                                                <p style={{ fontSize: "0.67rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.2rem" }}>
                                                    {label}
                                                </p>
                                                <p style={{ fontSize: "0.82rem", color: "var(--text)" }}>{deger}</p>
                                            </div>
                                        ))}
                                    </div>

                                    {/* Kapanış kalıpları */}
                                    {dm.kapanış_kalıpları?.length > 0 && (
                                        <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem" }}>
                                            <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.4rem" }}>
                                                Kapanış Kalıpları
                                            </p>
                                            <div style={{ display: "flex", flexDirection: "column", gap: "0.3rem" }}>
                                                {dm.kapanış_kalıpları.map((k, i) => (
                                                    <div key={i} style={{ display: "flex", gap: "0.5rem", alignItems: "flex-start" }}>
                                                        <span style={{ color: "var(--gold)", fontSize: "0.75rem", flexShrink: 0, marginTop: "0.05rem" }}>›</span>
                                                        <p style={{ fontSize: "0.8rem", color: "var(--text)", lineHeight: 1.5 }}>{k}</p>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}

                                    {/* Tekrarlanan ifadeler */}
                                    {dm.tekrarlanan_ifadeler?.length > 0 && (
                                        <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem" }}>
                                            <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.4rem" }}>
                                                Sık Kullanılan İfadeler
                                            </p>
                                            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem" }}>
                                                {dm.tekrarlanan_ifadeler.map((ifade, i) => (
                                                    <span key={i} style={{
                                                        fontSize: "0.75rem", padding: "0.2rem 0.6rem",
                                                        background: "var(--blue-glow)", border: "1px solid var(--border-blue)",
                                                        borderRadius: "4px", color: "var(--text)",
                                                    }}>
                                                        {ifade}
                                                    </span>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            )}
                        </>
                    )}
                </div>
            )}

            {/* ── Uyum Kontrolü sekmesi ────────────────────────────────────── */}
            {altSekme === "uyum" && (
                <div data-tur="uslup-uyum-panel" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                    {!profil ? (
                        <div style={{ padding: "2rem", textAlign: "center", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px" }}>
                            <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Önce üslup profili oluşturmanız gerekiyor.</p>
                        </div>
                    ) : (
                        <>
                            <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.875rem" }}>
                                <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.4rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                                    Kontrol Edilecek Metin
                                </label>
                                <textarea
                                    rows={7}
                                    value={uyumMetin}
                                    onChange={e => setUyumMetin(e.target.value)}
                                    placeholder="Üslup uyumunu kontrol etmek istediğiniz dilekçe veya metin paragrafını yapıştırın… (en az 50 karakter)"
                                    style={{ ...INP, resize: "vertical", marginBottom: "0.6rem" }}
                                />
                                {uyumHata && (
                                    <p style={{ fontSize: "0.75rem", color: "var(--error-text)", marginBottom: "0.4rem" }}>{uyumHata}</p>
                                )}
                                <button
                                    onClick={uyumSkoru}
                                    disabled={uyumYukleniyor || uyumMetin.trim().length < 50}
                                    style={{
                                        padding: "0.45rem 1.25rem", background: "var(--blue)", color: "#fff",
                                        border: "none", borderRadius: "6px", fontSize: "0.85rem",
                                        fontWeight: 600,
                                        cursor: uyumYukleniyor || uyumMetin.trim().length < 50 ? "not-allowed" : "pointer",
                                        opacity: uyumYukleniyor || uyumMetin.trim().length < 50 ? 0.5 : 1,
                                    }}
                                >
                                    {uyumYukleniyor
                                        ? <><Ikon name="bekle" size={14} /> Analiz ediliyor…</>
                                        : <><Ikon name="grafik" size={14} /> Uyum Skorunu Hesapla</>}
                                </button>
                            </div>

                            {uyumSonucu && (
                                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                                    {/* Skor göstergesi */}
                                    <div style={{
                                        background: "var(--surface)", border: `1px solid color-mix(in srgb, ${skorRengi(uyumSonucu.skor)} 27%, transparent)`,
                                        borderRadius: "8px", padding: "1rem", textAlign: "center",
                                    }}>
                                        <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.4rem" }}>
                                            Üslup Uyum Skoru
                                        </p>
                                        <p style={{ fontSize: "2.5rem", fontWeight: 700, color: skorRengi(uyumSonucu.skor), lineHeight: 1 }}>
                                            {uyumSonucu.skor}
                                            <span style={{ fontSize: "1rem", fontWeight: 400, color: "var(--muted)" }}>/100</span>
                                        </p>
                                        {/* Basit bar */}
                                        <div style={{ height: "6px", background: "var(--border)", borderRadius: "3px", margin: "0.75rem auto 0.5rem", maxWidth: "200px" }}>
                                            <div style={{
                                                height: "100%", borderRadius: "3px",
                                                background: skorRengi(uyumSonucu.skor),
                                                width: `${uyumSonucu.skor}%`,
                                                transition: "width 0.4s ease",
                                            }} />
                                        </div>
                                        <p style={{ fontSize: "0.82rem", color: "var(--text)", lineHeight: 1.5, marginTop: "0.4rem" }}>
                                            {uyumSonucu.genel_yorum}
                                        </p>
                                    </div>

                                    {/* Uyumlu özellikler */}
                                    {uyumSonucu.uyumlu_ozellikler.length > 0 && (
                                        <div style={{ background: "var(--success-bg)", border: "1px solid var(--success-border)", borderRadius: "8px", padding: "0.75rem" }}>
                                            <p style={{ fontSize: "0.7rem", color: "var(--success)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.4rem", display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                                <Ikon name="check" size={13} /> Uyumlu Özellikler
                                            </p>
                                            <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                                                {uyumSonucu.uyumlu_ozellikler.map((oz, i) => (
                                                    <p key={i} style={{ fontSize: "0.8rem", color: "var(--text)", lineHeight: 1.5 }}>{oz}</p>
                                                ))}
                                            </div>
                                        </div>
                                    )}

                                    {/* Uyumsuz özellikler */}
                                    {uyumSonucu.uyumsuz_ozellikler.length > 0 && (
                                        <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "8px", padding: "0.75rem" }}>
                                            <p style={{ fontSize: "0.7rem", color: "var(--error-text)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.4rem", display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                                <Ikon name="warn" size={13} /> Uyumsuz Özellikler
                                            </p>
                                            <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
                                                {uyumSonucu.uyumsuz_ozellikler.map((oz, i) => (
                                                    <p key={i} style={{ fontSize: "0.8rem", color: "var(--text)", lineHeight: 1.5 }}>{oz}</p>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            )}
                        </>
                    )}
                </div>
            )}
        </div>
        <ToastContainer />
    </>);
}
