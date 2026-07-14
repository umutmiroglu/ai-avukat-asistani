/**
 * PolitikaSekmesi.tsx — C25: Kurumsal Politika ve Şablon Denetimi
 *
 * Büronun "kırmızı çizgilerini" yönet ve herhangi bir metni denetle.
 */
import { useEffect, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useToast } from "./Toast";
import { Ikon } from "./icons";

// ── Tipler ──────────────────────────────────────────────────────────────────

interface Politika {
    id:      string;
    baslik:  string;
    kural:   string;
    tur:     string;
    onem:    string;
    eklenme: string;
}

interface DenetimSonuc {
    politika_id: string;
    baslik:      string;
    onem:        string;
    tur:         string;
    uyum:        boolean;
    aciklama:    string;
}

// ── Sabitler ────────────────────────────────────────────────────────────────

const TUR_ETIKET: Record<string, string>  = { yasak: "Yasak",  zorunlu: "Zorunlu",  stil: "Stil", diger: "Diğer" };
const ONEM_RENK: Record<string, { renk: string; bg: string }> = {
    kritik: { renk: "var(--error-text)", bg: "var(--error-bg)" },
    uyari:  { renk: "var(--warn)", bg: "var(--warn-bg)"  },
    bilgi:  { renk: "var(--blue)", bg: "var(--blue-glow)"  },
};
const TUR_RENK: Record<string, string> = {
    yasak: "var(--error-text)", zorunlu: "var(--success)", stil: "var(--purple)", diger: "var(--muted)",
};

const INP: React.CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontSize: "0.875rem",
    padding: "0.55rem 0.75rem", outline: "none", fontFamily: "Georgia, serif",
};

// ── Bileşen ─────────────────────────────────────────────────────────────────

export default function PolitikaSekmesi() {
    const { token } = useAuth();
    const { showToast, ToastContainer } = useToast();

    const [politikalar,   setPolitikalar]   = useState<Politika[]>([]);
    const [yukleniyor,    setYukleniyor]    = useState(true);
    const [siliniyor,     setSiliniyor]     = useState<string | null>(null);

    // Ekleme formu
    const [formAcik,   setFormAcik]   = useState(false);
    const [yBaslik,    setYBaslik]    = useState("");
    const [yKural,     setYKural]     = useState("");
    const [yTur,       setYTur]       = useState("yasak");
    const [yOnem,      setYOnem]      = useState("uyari");
    const [ekleniyor,  setEkleniyor]  = useState(false);
    const [formHata,   setFormHata]   = useState<string | null>(null);

    // Denetim
    const [denetimMetni,     setDenetimMetni]     = useState("");
    const [denetimYukleniyor, setDenetimYukleniyor] = useState(false);
    const [denetimSonuclari,  setDenetimSonuclari]  = useState<DenetimSonuc[] | null>(null);
    const [denetimIhlal,      setDenetimIhlal]      = useState(0);

    // ── Büro Profil State ─────────────────────────────────────────────────────
    type BuroProfil = {
        buro_adi:         string;
        uzmanlik_dallari: string;
        yargi_bolgesi:    string;
        kirmizi_cizgiler: string;
        uslup_tercihi:    string;
    };

    const BURO_BOSH: BuroProfil = {
        buro_adi:         "",
        uzmanlik_dallari: "",
        yargi_bolgesi:    "",
        kirmizi_cizgiler: "",
        uslup_tercihi:    "",
    };

    const [buroProfil, setBuroProfil] = useState<BuroProfil>(BURO_BOSH);
    const [buroYukleniyor, setBuroYukleniyor] = useState(false);
    const [buroBasarili, setBuroBasarili] = useState(false);
    const [altSekme, setAltSekme] = useState<"politika" | "buro">("politika");

    useEffect(() => { politikaYukle(); }, []);

    async function politikaYukle() {
        setYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/politika`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const veri = await res.json();
            setPolitikalar(veri.politikalar ?? []);
        } catch { /* ignore */ }
        finally { setYukleniyor(false); }
    }

    async function politikaEkle() {
        if (!yBaslik.trim() || !yKural.trim()) {
            setFormHata("Başlık ve kural zorunludur.");
            return;
        }
        setEkleniyor(true);
        setFormHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/politika`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ baslik: yBaslik, kural: yKural, tur: yTur, onem: yOnem }),
            });
            if (!res.ok) throw new Error("Eklenemedi.");
            const yeni = await res.json();
            setPolitikalar(p => [yeni, ...p]);
            setYBaslik(""); setYKural(""); setFormAcik(false);
        } catch (e) {
            setFormHata(e instanceof Error ? e.message : "Hata oluştu.");
        } finally {
            setEkleniyor(false);
        }
    }

    async function politikaSil(id: string) {
        setSiliniyor(id);
        try {
            await fetch(`${API_BASE}/api/politika/${id}`, {
                method: "DELETE", headers: { Authorization: `Bearer ${token}` },
            });
            setPolitikalar(p => p.filter(x => x.id !== id));
            setDenetimSonuclari(null);
        } catch { /* ignore */ }
        finally { setSiliniyor(null); }
    }

    async function denetle() {
        if (!denetimMetni.trim() || denetimYukleniyor) return;
        setDenetimYukleniyor(true);
        setDenetimSonuclari(null);
        try {
            const res = await fetch(`${API_BASE}/api/politika/denetle`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ metin: denetimMetni }),
            });
            if (!res.ok) throw new Error("Denetleme başarısız.");
            const veri = await res.json();
            setDenetimSonuclari(veri.sonuclar ?? []);
            setDenetimIhlal(veri.ihlal_sayisi ?? 0);
        } catch (e) {
            showToast(e instanceof Error ? e.message : "Hata oluştu.");
        } finally {
            setDenetimYukleniyor(false);
        }
    }

    // Büro profili yükle
    useEffect(() => {
        if (!token) return;
        fetch(`${API_BASE}/api/buro/profil`, {
            headers: { Authorization: `Bearer ${token}` },
        })
            .then((r) => (r.ok ? r.json() : {}))
            .then((data) => {
                if (data && Object.keys(data).length > 0) {
                    setBuroProfil({ ...BURO_BOSH, ...data });
                }
            })
            .catch(() => {});
    }, [token]);

    async function buroProfilKaydet() {
        if (!token) return;
        setBuroYukleniyor(true);
        setBuroBasarili(false);
        try {
            const r = await fetch(`${API_BASE}/api/buro/profil`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify(buroProfil),
            });
            if (r.ok) setBuroBasarili(true);
        } finally {
            setBuroYukleniyor(false);
        }
    }

    // ── Render ──────────────────────────────────────────────────────────────

    return (<>
        <div style={{ maxWidth: "860px", margin: "0 auto", display: "flex", flexDirection: "column", gap: "1.5rem" }}>

            {/* Alt Sekme Tab Bar */}
            <div style={{ display: "flex", gap: "0.25rem", borderBottom: "1px solid var(--border)", marginBottom: "1rem" }}>
                {([["politika", "Büro Politikaları"], ["buro", "Büro Kimliği"]] as const).map(([id, label]) => (
                    <button
                        key={id}
                        onClick={() => setAltSekme(id)}
                        style={{
                            padding: "0.5rem 1rem",
                            fontSize: "0.85rem",
                            fontWeight: 600,
                            background: "transparent",
                            border: "none",
                            borderBottom: altSekme === id ? "2px solid var(--gold)" : "2px solid transparent",
                            color: altSekme === id ? "var(--gold)" : "var(--muted)",
                            cursor: "pointer",
                            transition: "color 0.15s, border-color 0.15s",
                        }}
                    >
                        {label}
                    </button>
                ))}
            </div>

            {altSekme === "politika" && (<>
            {/* Başlık */}
            <div>
                <h2 style={{ fontSize: "1.05rem", fontWeight: 600, color: "var(--text)", marginBottom: "0.25rem" }}>
                    Büro Politikaları
                </h2>
                <p style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                    Her yeni taslak bu kurallara göre otomatik denetlenebilir. Kırmızı çizgiler burada tanımlanır.
                </p>
            </div>

            {/* Politika listesi + ekleme formu */}
            <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", overflow: "hidden" }}>

                {/* Liste başlık */}
                <div style={{
                    display: "flex", justifyContent: "space-between", alignItems: "center",
                    padding: "0.65rem 0.875rem", borderBottom: "1px solid var(--border)",
                }}>
                    <span style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                        Politikalar ({politikalar.length})
                    </span>
                    <button
                        onClick={() => { setFormAcik(f => !f); setFormHata(null); }}
                        style={{
                            padding: "0.25rem 0.7rem", fontSize: "0.75rem",
                            background: formAcik ? "var(--gold-glow)" : "transparent",
                            border: `1px solid ${formAcik ? "var(--border-gold)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: formAcik ? "var(--gold)" : "var(--muted)", cursor: "pointer",
                        }}
                    >
                        {formAcik
                            ? <><Ikon name="x" size={13} /> İptal</>
                            : "+ Kural Ekle"
                        }
                    </button>
                </div>

                {/* Ekleme formu */}
                {formAcik && (
                    <div style={{ padding: "0.875rem", borderBottom: "1px solid var(--border)", background: "var(--gold-glow)" }}>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginBottom: "0.5rem" }}>
                            <div>
                                <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.25rem" }}>BAŞLIK</label>
                                <input value={yBaslik} onChange={e => setYBaslik(e.target.value)} placeholder="Örn: Tahkim yasağı" style={INP} />
                            </div>
                            <div style={{ display: "flex", gap: "0.5rem" }}>
                                <div style={{ flex: 1 }}>
                                    <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.25rem" }}>TÜR</label>
                                    <select value={yTur} onChange={e => setYTur(e.target.value)} style={{ ...INP }}>
                                        <option value="yasak">Yasak</option>
                                        <option value="zorunlu">Zorunlu</option>
                                        <option value="stil">Stil</option>
                                        <option value="diger">Diğer</option>
                                    </select>
                                </div>
                                <div style={{ flex: 1 }}>
                                    <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.25rem" }}>ÖNEM</label>
                                    <select value={yOnem} onChange={e => setYOnem(e.target.value)} style={{ ...INP }}>
                                        <option value="kritik">Kritik</option>
                                        <option value="uyari">Uyarı</option>
                                        <option value="bilgi">Bilgi</option>
                                    </select>
                                </div>
                            </div>
                        </div>
                        <div style={{ marginBottom: "0.5rem" }}>
                            <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.25rem" }}>KURAL (Açık Türkçe)</label>
                            <textarea
                                rows={2}
                                value={yKural}
                                onChange={e => setYKural(e.target.value)}
                                placeholder="Örn: Belgede ihtiyari tahkim veya tahkim şartı ifadesine yer verilmemeli"
                                style={{ ...INP, resize: "vertical" }}
                            />
                        </div>
                        {formHata && (
                            <p style={{ fontSize: "0.75rem", color: "var(--error-text)", marginBottom: "0.4rem" }}>{formHata}</p>
                        )}
                        <button
                            onClick={politikaEkle}
                            disabled={ekleniyor}
                            style={{
                                padding: "0.4rem 1.2rem", background: "var(--blue)", color: "#fff",
                                border: "none", borderRadius: "5px", fontSize: "0.82rem",
                                fontWeight: 600, cursor: ekleniyor ? "not-allowed" : "pointer",
                                opacity: ekleniyor ? 0.6 : 1,
                            }}
                        >
                            {ekleniyor ? "Ekleniyor…" : "Kaydet"}
                        </button>
                    </div>
                )}

                {/* Liste */}
                {yukleniyor ? (
                    <p style={{ padding: "1rem", fontSize: "0.82rem", color: "var(--muted)", textAlign: "center" }}>Yükleniyor…</p>
                ) : politikalar.length === 0 ? (
                    <div style={{ padding: "2rem", textAlign: "center" }}>
                        <div style={{ marginBottom: "0.5rem", display: "flex", justifyContent: "center", color: "var(--muted)" }}><Ikon name="terazi" size={24} /></div>
                        <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Henüz politika tanımlanmadı.</p>
                        <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.25rem" }}>
                            "+ Kural Ekle" ile büronuzun kırmızı çizgilerini belirleyin.
                        </p>
                    </div>
                ) : (
                    <div>
                        {politikalar.map((pol, idx) => {
                            const onemStil = ONEM_RENK[pol.onem] ?? ONEM_RENK["uyari"];
                            const turRenk  = TUR_RENK[pol.tur]   ?? "var(--muted)";
                            return (
                                <div key={pol.id} style={{
                                    display: "flex", alignItems: "flex-start", gap: "0.75rem",
                                    padding: "0.65rem 0.875rem",
                                    borderBottom: idx < politikalar.length - 1 ? "1px solid var(--border)" : "none",
                                    background: idx % 2 === 0 ? "transparent" : "var(--surface-2)",
                                }}>
                                    <div style={{ flex: 1, minWidth: 0 }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.2rem" }}>
                                            <span style={{ fontSize: "0.82rem", color: "var(--text)", fontWeight: 500 }}>{pol.baslik}</span>
                                            <span style={{
                                                fontSize: "0.65rem", padding: "0.1rem 0.4rem",
                                                border: `1px solid color-mix(in srgb, ${turRenk} 40%, transparent)`, borderRadius: "3px", color: turRenk,
                                            }}>
                                                {TUR_ETIKET[pol.tur] ?? pol.tur}
                                            </span>
                                            <span style={{
                                                fontSize: "0.65rem", padding: "0.1rem 0.4rem",
                                                border: `1px solid color-mix(in srgb, ${onemStil.renk} 40%, transparent)`, borderRadius: "3px",
                                                color: onemStil.renk, background: onemStil.bg,
                                            }}>
                                                {pol.onem}
                                            </span>
                                        </div>
                                        <p style={{ fontSize: "0.77rem", color: "var(--muted)", lineHeight: 1.45 }}>{pol.kural}</p>
                                    </div>
                                    <button
                                        onClick={() => politikaSil(pol.id)}
                                        disabled={siliniyor === pol.id}
                                        title="Politikayı sil"
                                        style={{
                                            background: "transparent", border: "none",
                                            color: "var(--error-text)", fontSize: "1rem", cursor: "pointer",
                                            opacity: siliniyor === pol.id ? 0.4 : 1, flexShrink: 0,
                                        }}
                                    >×</button>
                                </div>
                            );
                        })}
                    </div>
                )}
            </div>

            {/* Metin Denetleme */}
            <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", overflow: "hidden" }}>
                <div style={{ padding: "0.65rem 0.875rem", borderBottom: "1px solid var(--border)" }}>
                    <span style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                        Metin Denetleme
                    </span>
                </div>
                <div style={{ padding: "0.875rem" }}>
                    <textarea
                        data-tur="kontrol-metin"
                        rows={6}
                        value={denetimMetni}
                        onChange={e => setDenetimMetni(e.target.value)}
                        placeholder="Denetlenecek dilekçe veya belge metnini buraya yapıştırın…"
                        style={{ ...INP, resize: "vertical", marginBottom: "0.5rem" }}
                    />
                    <button
                        data-tur="kontrol-denetle"
                        onClick={denetle}
                        disabled={denetimYukleniyor || !denetimMetni.trim() || politikalar.length === 0}
                        style={{
                            padding: "0.45rem 1.25rem", background: "var(--blue)", color: "#fff",
                            border: "none", borderRadius: "5px", fontSize: "0.85rem",
                            fontWeight: 600,
                            cursor: denetimYukleniyor || !denetimMetni.trim() || politikalar.length === 0 ? "not-allowed" : "pointer",
                            opacity: denetimYukleniyor || !denetimMetni.trim() || politikalar.length === 0 ? 0.5 : 1,
                        }}
                    >
                        {denetimYukleniyor ? "Denetleniyor… (30–60 sn)" : "Politikalara Göre Denetle"}
                    </button>
                    {politikalar.length === 0 && (
                        <span style={{ fontSize: "0.75rem", color: "var(--muted)", marginLeft: "0.75rem" }}>
                            Önce politika ekleyin.
                        </span>
                    )}
                </div>

                {/* Denetim sonuçları */}
                {denetimSonuclari !== null && (
                    <div style={{ borderTop: "1px solid var(--border)" }}>
                        <div style={{
                            padding: "0.55rem 0.875rem",
                            background: denetimIhlal > 0 ? "var(--error-bg)" : "var(--success-bg)",
                            borderBottom: "1px solid var(--border)",
                            display: "flex", alignItems: "center", gap: "0.75rem",
                        }}>
                            <span style={{ fontSize: "0.82rem", fontWeight: 600, color: denetimIhlal > 0 ? "var(--error-text)" : "var(--success)" }}>
                                {denetimIhlal > 0 ? `${denetimIhlal} ihlal tespit edildi` : "Tüm politikalara uyumlu"}
                            </span>
                            <span style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                                {denetimSonuclari.length} politika kontrol edildi
                            </span>
                        </div>
                        {denetimSonuclari.map((s, idx) => {
                            const onemStil = ONEM_RENK[s.onem] ?? ONEM_RENK["uyari"];
                            return (
                                <div key={idx} style={{
                                    display: "flex", alignItems: "flex-start", gap: "0.65rem",
                                    padding: "0.55rem 0.875rem",
                                    borderBottom: idx < denetimSonuclari.length - 1 ? "1px solid var(--border-subtle)" : "none",
                                    background: !s.uyum ? `${onemStil.bg}` : "transparent",
                                }}>
                                    <span style={{ fontSize: "0.9rem", flexShrink: 0, marginTop: "0.05rem", display: "inline-flex", alignItems: "center" }}>
                                        {s.uyum ? <Ikon name="check" size={14} /> : <Ikon name="x" size={14} />}
                                    </span>
                                    <div style={{ flex: 1 }}>
                                        <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", marginBottom: "0.15rem" }}>
                                            <span style={{ fontSize: "0.8rem", color: s.uyum ? "var(--text)" : onemStil.renk, fontWeight: 500 }}>
                                                {s.baslik}
                                            </span>
                                            {!s.uyum && (
                                                <span style={{
                                                    fontSize: "0.65rem", padding: "0.1rem 0.4rem",
                                                    border: `1px solid color-mix(in srgb, ${onemStil.renk} 40%, transparent)`, borderRadius: "3px",
                                                    color: onemStil.renk, background: onemStil.bg,
                                                }}>
                                                    {s.onem}
                                                </span>
                                            )}
                                        </div>
                                        <p style={{ fontSize: "0.76rem", color: "var(--muted)", lineHeight: 1.4 }}>{s.aciklama}</p>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}
            </div>
            </>)}

            {/* Büro Kimliği Sekmesi */}
            {altSekme === "buro" && (
                <div className="space-y-4 max-w-lg">
                    <p className="text-xs text-[var(--text-muted)] mb-3">
                        Büro profiliniz tüm AI analizlerine otomatik olarak enjekte edilir.
                        Harvey AI'ın "Practice Profile" özelliğinin Türkçe hukuk portu.
                    </p>
                    {(
                        [
                            { key: "buro_adi" as const,         label: "Büro Adı",           rows: 1 },
                            { key: "yargi_bolgesi" as const,    label: "Yargı Bölgesi",      rows: 1 },
                            { key: "uzmanlik_dallari" as const, label: "Uzmanlık Dalları",   rows: 2 },
                            { key: "kirmizi_cizgiler" as const, label: "Kırmızı Çizgiler",   rows: 3 },
                            { key: "uslup_tercihi" as const,    label: "Üslup Tercihi",      rows: 2 },
                        ]
                    ).map(({ key, label, rows }) => (
                        <div key={key}>
                            <label className="block text-sm font-medium text-[var(--text-2)] mb-1">
                                {label}
                            </label>
                            <textarea
                                rows={rows}
                                value={buroProfil[key]}
                                onChange={(e) =>
                                    setBuroProfil((p) => ({ ...p, [key]: e.target.value }))
                                }
                                className="w-full border border-[var(--border)] rounded px-2 py-1 text-sm resize-none focus:outline-none focus:ring-1 focus:ring-[var(--blue)]"
                            />
                        </div>
                    ))}
                    <div className="flex items-center gap-3">
                        <button
                            onClick={buroProfilKaydet}
                            disabled={buroYukleniyor}
                            className="px-4 py-2 bg-[var(--blue)] text-white rounded text-sm hover:bg-[var(--blue-hover)] disabled:opacity-50 transition-colors"
                        >
                            {buroYukleniyor ? "Kaydediliyor..." : "Profili Kaydet"}
                        </button>
                        {buroBasarili && (
                            <span className="text-[var(--success)] text-sm inline-flex items-center gap-1"><Ikon name="check" size={13} /> Profil kaydedildi.</span>
                        )}
                    </div>
                </div>
            )}
        </div>
        <ToastContainer />
    </>);
}
