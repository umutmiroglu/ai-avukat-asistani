/**
 * FinansSekmesi.tsx — E39: Büro Finans & Ön Muhasebe
 *
 * Alt sekmeler: Rapor | Müvekkiller | Gelirler | Giderler
 */
import { useEffect, useState, useCallback } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

// ── Ortak stiller ──────────────────────────────────────────────────────────────

const INP: React.CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontSize: "0.875rem",
    padding: "0.55rem 0.75rem", outline: "none", fontFamily: "Georgia, serif",
    boxSizing: "border-box",
};
const SEL: React.CSSProperties = { ...INP, cursor: "pointer" };
const LBL: React.CSSProperties = {
    display: "block", fontSize: "0.7rem", color: "var(--muted)",
    marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.05em",
};
const BTN: React.CSSProperties = {
    padding: "0.45rem 1.2rem", background: "var(--blue)", color: "#fff",
    border: "none", borderRadius: "5px", fontSize: "0.82rem",
    fontWeight: 600, cursor: "pointer", fontFamily: "Georgia, serif",
};
const BTN_SM: React.CSSProperties = {
    ...BTN, padding: "0.3rem 0.75rem", fontSize: "0.75rem",
};
const BTN_GHOST: React.CSSProperties = {
    ...BTN_SM, background: "transparent", color: "var(--muted)",
    border: "1px solid var(--border)",
};
const CARD: React.CSSProperties = {
    background: "var(--surface)", border: "1px solid var(--border)",
    borderRadius: "8px", padding: "1rem",
};
function para(n: number) {
    return n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " ₺";
}
function tarihFmt(iso: string) {
    if (!iso) return "—";
    return iso.slice(0, 10).split("-").reverse().join(".");
}

const DURUM_RENK: Record<string, string> = {
    beklemede: "var(--warn)",
    kismi: "var(--blue)",
    tahsil_edildi: "var(--success)",
    iptal: "var(--error-text)",
};
const DURUM_AD: Record<string, string> = {
    beklemede: "Beklemede",
    kismi: "Kısmi",
    tahsil_edildi: "Tahsil Edildi",
    iptal: "İptal",
};

const GIDER_TURLERI: Record<string, string> = {
    mahkeme_harci: "Mahkeme Harcı",
    tebligat: "Tebligat",
    bilirkisi: "Bilirkişi",
    fotokopi: "Fotokopi",
    posta: "Posta / Kargo",
    tercume: "Tercüme",
    yol_konaklama: "Yol & Konaklama",
    diger: "Diğer",
};

// ── Rapor sekme ───────────────────────────────────────────────────────────────

type Rapor = {
    muvekkil_sayisi: number;
    toplam_dava: number;
    toplam_ucret: number;
    tahsil_edilen: number;
    bekleyen_alacak: number;
    tahsilat_orani: number;
    toplam_gider: number;
    net_kar: number;
    aylik_gelir: { ay: string; ucret: number; tahsilat: number }[];
    aylik_gider: { ay: string; tutar: number }[];
};

function KartStat({ label, deger, renk }: { label: string; deger: string; renk?: string }) {
    return (
        <div style={{ ...CARD, textAlign: "center" }}>
            <div style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.4rem" }}>{label}</div>
            <div style={{ fontSize: "1.25rem", fontWeight: 700, color: renk || "var(--gold)", fontFamily: "Georgia, serif" }}>{deger}</div>
        </div>
    );
}

function RaporSekmesi() {
    const { token } = useAuth();
    const [rapor, setRapor] = useState<Rapor | null>(null);
    const [yukleniyor, setYukleniyor] = useState(true);

    const yukle = useCallback(async () => {
        setYukleniyor(true);
        try {
            const r = await fetch(`${API_BASE}/api/finans/rapor`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (r.ok) setRapor(await r.json());
        } finally {
            setYukleniyor(false);
        }
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    if (yukleniyor) return <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Yükleniyor…</div>;
    if (!rapor) return <div style={{ color: "var(--error-text)", fontSize: "0.85rem" }}>Rapor alınamadı.</div>;

    const aylar = [...new Set([
        ...rapor.aylik_gelir.map(r => r.ay),
        ...rapor.aylik_gider.map(r => r.ay),
    ])].sort().reverse().slice(0, 6);

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "0.75rem" }}>
                <KartStat label="Müvekkil" deger={String(rapor.muvekkil_sayisi)} />
                <KartStat label="Toplam Dava" deger={String(rapor.toplam_dava)} />
                <KartStat label="Tahsilat Oranı" deger={`%${rapor.tahsilat_orani}`} renk="var(--success)" />
                <KartStat label="Net Kâr" deger={para(rapor.net_kar)} renk={rapor.net_kar >= 0 ? "var(--success)" : "var(--error-text)"} />
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "0.75rem" }}>
                <KartStat label="Toplam Ücret" deger={para(rapor.toplam_ucret)} renk="var(--text)" />
                <KartStat label="Tahsil Edilen" deger={para(rapor.tahsil_edilen)} renk="var(--success)" />
                <KartStat label="Bekleyen Alacak" deger={para(rapor.bekleyen_alacak)} renk="var(--warn)" />
            </div>
            <KartStat label="Toplam Gider" deger={para(rapor.toplam_gider)} renk="var(--error-text)" />

            {aylar.length > 0 && (
                <div style={CARD}>
                    <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.75rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>Aylık Özet</div>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.82rem" }}>
                        <thead>
                            <tr style={{ color: "var(--muted)", textAlign: "left" }}>
                                <th style={{ padding: "0.3rem 0.5rem", fontWeight: 500 }}>Ay</th>
                                <th style={{ padding: "0.3rem 0.5rem", fontWeight: 500, textAlign: "right" }}>Ücret</th>
                                <th style={{ padding: "0.3rem 0.5rem", fontWeight: 500, textAlign: "right" }}>Tahsilat</th>
                                <th style={{ padding: "0.3rem 0.5rem", fontWeight: 500, textAlign: "right" }}>Gider</th>
                            </tr>
                        </thead>
                        <tbody>
                            {aylar.map(ay => {
                                const g = rapor.aylik_gelir.find(r => r.ay === ay);
                                const gid = rapor.aylik_gider.find(r => r.ay === ay);
                                const [yil, m] = ay.split("-");
                                const ayAdi = new Date(parseInt(yil), parseInt(m) - 1, 1)
                                    .toLocaleString("tr-TR", { month: "long", year: "numeric" });
                                return (
                                    <tr key={ay} style={{ borderTop: "1px solid var(--border)" }}>
                                        <td style={{ padding: "0.4rem 0.5rem", color: "var(--text)" }}>{ayAdi}</td>
                                        <td style={{ padding: "0.4rem 0.5rem", textAlign: "right", color: "var(--text)" }}>{para(g?.ucret ?? 0)}</td>
                                        <td style={{ padding: "0.4rem 0.5rem", textAlign: "right", color: "var(--success)" }}>{para(g?.tahsilat ?? 0)}</td>
                                        <td style={{ padding: "0.4rem 0.5rem", textAlign: "right", color: "var(--error-text)" }}>{para(gid?.tutar ?? 0)}</td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
}

// ── Müvekkiller sekme ─────────────────────────────────────────────────────────

type Muvekkil = {
    id: string;
    ad_soyad: string;
    telefon: string;
    email: string;
    notlar: string;
    dava_sayisi: number;
    toplam_ucret: number;
    tahsil_edilen: number;
};

function MuvekkillerSekmesi() {
    const { token } = useAuth();
    const [liste, setListe] = useState<Muvekkil[]>([]);
    const [form, setForm] = useState({ ad_soyad: "", telefon: "", email: "", notlar: "" });
    const [duzenle, setDuzenle] = useState<Muvekkil | null>(null);
    const [hata, setHata] = useState<string | null>(null);

    const yukle = useCallback(async () => {
        const r = await fetch(`${API_BASE}/api/finans/muvekkiller`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (r.ok) setListe(await r.json());
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    async function kaydet() {
        if (!form.ad_soyad.trim()) { setHata("Ad Soyad zorunlu."); return; }
        setHata(null);
        const url = duzenle
            ? `${API_BASE}/api/finans/muvekkiller/${duzenle.id}`
            : `${API_BASE}/api/finans/muvekkiller`;
        const method = duzenle ? "PUT" : "POST";
        const r = await fetch(url, {
            method, headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
            body: JSON.stringify(form),
        });
        if (r.ok) { setForm({ ad_soyad: "", telefon: "", email: "", notlar: "" }); setDuzenle(null); yukle(); }
        else setHata("Kayıt başarısız.");
    }

    function baslaDuzenle(m: Muvekkil) {
        setDuzenle(m);
        setForm({ ad_soyad: m.ad_soyad, telefon: m.telefon, email: m.email, notlar: m.notlar });
    }
    function iptal() { setDuzenle(null); setForm({ ad_soyad: "", telefon: "", email: "", notlar: "" }); }

    async function sil(id: string) {
        if (!confirm("Bu müvekkili silmek istediğinizden emin misiniz?")) return;
        await fetch(`${API_BASE}/api/finans/muvekkiller/${id}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        yukle();
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
            <div style={CARD}>
                <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.75rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                    {duzenle ? "Müvekkil Düzenle" : "Yeni Müvekkil"}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
                    <div>
                        <label style={LBL}>Ad Soyad *</label>
                        <input style={INP} value={form.ad_soyad}
                            onChange={e => setForm(p => ({ ...p, ad_soyad: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Telefon</label>
                        <input style={INP} value={form.telefon}
                            onChange={e => setForm(p => ({ ...p, telefon: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>E-posta</label>
                        <input style={INP} value={form.email}
                            onChange={e => setForm(p => ({ ...p, email: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Notlar</label>
                        <input style={INP} value={form.notlar}
                            onChange={e => setForm(p => ({ ...p, notlar: e.target.value }))} />
                    </div>
                </div>
                {hata && <div style={{ color: "var(--error-text)", fontSize: "0.8rem", marginTop: "0.5rem" }}>{hata}</div>}
                <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.75rem" }}>
                    <button style={BTN} onClick={kaydet}>{duzenle ? "Güncelle" : "Ekle"}</button>
                    {duzenle && <button style={BTN_GHOST} onClick={iptal}>İptal</button>}
                </div>
            </div>

            {liste.length === 0 ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Henüz müvekkil yok.</div>
            ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                    {liste.map(m => (
                        <div key={m.id} style={{ ...CARD, display: "flex", alignItems: "center", gap: "1rem" }}>
                            <div style={{ flex: 1 }}>
                                <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>{m.ad_soyad}</div>
                                <div style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.15rem" }}>
                                    {m.telefon && <span>{m.telefon} · </span>}
                                    {m.email && <span>{m.email} · </span>}
                                    <span>{m.dava_sayisi} dava</span>
                                </div>
                            </div>
                            <div style={{ textAlign: "right", minWidth: "120px" }}>
                                <div style={{ fontSize: "0.8rem", color: "var(--success)" }}>{para(m.tahsil_edilen)}</div>
                                <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>/ {para(m.toplam_ucret)}</div>
                            </div>
                            <div style={{ display: "flex", gap: "0.4rem" }}>
                                <button style={BTN_GHOST} onClick={() => baslaDuzenle(m)}>Düzenle</button>
                                <button style={{ ...BTN_GHOST, color: "var(--error-text)", borderColor: "var(--error-text)" }} onClick={() => sil(m.id)}>Sil</button>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

// ── Gelirler sekme ────────────────────────────────────────────────────────────

type Gelir = {
    id: string;
    muvekkil_id: string | null;
    muvekkil_adi: string | null;
    dava_adi: string;
    dava_turu: string;
    toplam_ucret: number;
    tahsil_edilen: number;
    durum: string;
    notlar: string;
    olusturuldu: string;
};

function GelirlerSekmesi({ muvekkiller }: { muvekkiller: Muvekkil[] }) {
    const { token } = useAuth();
    const [liste, setListe] = useState<Gelir[]>([]);
    const [form, setForm] = useState({
        dava_adi: "", toplam_ucret: "", muvekkil_id: "",
        dava_turu: "", tahsil_edilen: "0", durum: "beklemede", notlar: "",
    });
    const [duzenle, setDuzenle] = useState<Gelir | null>(null);
    const [hata, setHata] = useState<string | null>(null);

    const yukle = useCallback(async () => {
        const r = await fetch(`${API_BASE}/api/finans/gelirler`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (r.ok) setListe(await r.json());
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    async function kaydet() {
        if (!form.dava_adi.trim() || !form.toplam_ucret) { setHata("Dava Adı ve Toplam Ücret zorunlu."); return; }
        setHata(null);
        const payload = {
            dava_adi: form.dava_adi,
            toplam_ucret: parseFloat(form.toplam_ucret) || 0,
            muvekkil_id: form.muvekkil_id,
            dava_turu: form.dava_turu,
            tahsil_edilen: parseFloat(form.tahsil_edilen) || 0,
            durum: form.durum,
            notlar: form.notlar,
        };
        const url = duzenle ? `${API_BASE}/api/finans/gelirler/${duzenle.id}` : `${API_BASE}/api/finans/gelirler`;
        const r = await fetch(url, {
            method: duzenle ? "PUT" : "POST",
            headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        if (r.ok) {
            setForm({ dava_adi: "", toplam_ucret: "", muvekkil_id: "", dava_turu: "", tahsil_edilen: "0", durum: "beklemede", notlar: "" });
            setDuzenle(null); yukle();
        } else setHata("Kayıt başarısız.");
    }

    function baslaDuzenle(g: Gelir) {
        setDuzenle(g);
        setForm({
            dava_adi: g.dava_adi, toplam_ucret: String(g.toplam_ucret),
            muvekkil_id: g.muvekkil_id || "", dava_turu: g.dava_turu,
            tahsil_edilen: String(g.tahsil_edilen), durum: g.durum, notlar: g.notlar,
        });
    }
    function iptal() {
        setDuzenle(null);
        setForm({ dava_adi: "", toplam_ucret: "", muvekkil_id: "", dava_turu: "", tahsil_edilen: "0", durum: "beklemede", notlar: "" });
    }

    async function sil(id: string) {
        if (!confirm("Bu gelir kaydını silmek istiyor musunuz?")) return;
        await fetch(`${API_BASE}/api/finans/gelirler/${id}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        yukle();
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
            <div style={CARD}>
                <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.75rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                    {duzenle ? "Gelir Düzenle" : "Yeni Gelir / Vekalet Ücreti"}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
                    <div style={{ gridColumn: "1 / -1" }}>
                        <label style={LBL}>Dava Adı *</label>
                        <input style={INP} value={form.dava_adi}
                            onChange={e => setForm(p => ({ ...p, dava_adi: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Müvekkil</label>
                        <select style={SEL} value={form.muvekkil_id}
                            onChange={e => setForm(p => ({ ...p, muvekkil_id: e.target.value }))}>
                            <option value="">— Seçiniz —</option>
                            {muvekkiller.map(m => <option key={m.id} value={m.id}>{m.ad_soyad}</option>)}
                        </select>
                    </div>
                    <div>
                        <label style={LBL}>Dava Türü</label>
                        <input style={INP} placeholder="ör. İş, Tüketici, Aile…" value={form.dava_turu}
                            onChange={e => setForm(p => ({ ...p, dava_turu: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Toplam Ücret (₺) *</label>
                        <input style={INP} type="number" min="0" step="100" value={form.toplam_ucret}
                            onChange={e => setForm(p => ({ ...p, toplam_ucret: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Tahsil Edilen (₺)</label>
                        <input style={INP} type="number" min="0" step="100" value={form.tahsil_edilen}
                            onChange={e => setForm(p => ({ ...p, tahsil_edilen: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Durum</label>
                        <select style={SEL} value={form.durum}
                            onChange={e => setForm(p => ({ ...p, durum: e.target.value }))}>
                            {Object.entries(DURUM_AD).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                        </select>
                    </div>
                    <div>
                        <label style={LBL}>Notlar</label>
                        <input style={INP} value={form.notlar}
                            onChange={e => setForm(p => ({ ...p, notlar: e.target.value }))} />
                    </div>
                </div>
                {hata && <div style={{ color: "var(--error-text)", fontSize: "0.8rem", marginTop: "0.5rem" }}>{hata}</div>}
                <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.75rem" }}>
                    <button style={BTN} onClick={kaydet}>{duzenle ? "Güncelle" : "Ekle"}</button>
                    {duzenle && <button style={BTN_GHOST} onClick={iptal}>İptal</button>}
                </div>
            </div>

            {liste.length === 0 ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Henüz gelir kaydı yok.</div>
            ) : (
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.82rem" }}>
                    <thead>
                        <tr style={{ color: "var(--muted)", textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Dava</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Müvekkil</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500, textAlign: "right" }}>Ücret</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500, textAlign: "right" }}>Tahsilat</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Durum</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Tarih</th>
                            <th></th>
                        </tr>
                    </thead>
                    <tbody>
                        {liste.map(g => (
                            <tr key={g.id} style={{ borderBottom: "1px solid var(--border)" }}>
                                <td style={{ padding: "0.4rem 0.5rem" }}>
                                    <div>{g.dava_adi}</div>
                                    {g.dava_turu && <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>{g.dava_turu}</div>}
                                </td>
                                <td style={{ padding: "0.4rem 0.5rem", color: "var(--muted)" }}>{g.muvekkil_adi || "—"}</td>
                                <td style={{ padding: "0.4rem 0.5rem", textAlign: "right" }}>{para(g.toplam_ucret)}</td>
                                <td style={{ padding: "0.4rem 0.5rem", textAlign: "right", color: "var(--success)" }}>{para(g.tahsil_edilen)}</td>
                                <td style={{ padding: "0.4rem 0.5rem" }}>
                                    <span style={{
                                        background: `color-mix(in srgb, ${DURUM_RENK[g.durum]} 13%, transparent)`,
                                        color: DURUM_RENK[g.durum],
                                        padding: "0.15rem 0.5rem", borderRadius: "4px", fontSize: "0.72rem",
                                    }}>{DURUM_AD[g.durum] || g.durum}</span>
                                </td>
                                <td style={{ padding: "0.4rem 0.5rem", color: "var(--muted)", fontSize: "0.78rem" }}>{tarihFmt(g.olusturuldu)}</td>
                                <td style={{ padding: "0.4rem 0.5rem" }}>
                                    <div style={{ display: "flex", gap: "0.3rem" }}>
                                        <button style={BTN_GHOST} onClick={() => baslaDuzenle(g)}>Düzenle</button>
                                        <button style={{ ...BTN_GHOST, color: "var(--error-text)", borderColor: "var(--error-text)" }} onClick={() => sil(g.id)}>Sil</button>
                                    </div>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}
        </div>
    );
}

// ── Giderler sekme ────────────────────────────────────────────────────────────

type Gider = {
    id: string;
    muvekkil_id: string | null;
    muvekkil_adi: string | null;
    tur: string;
    aciklama: string;
    tutar: number;
    tarih: string;
    fatura_var: number;
    olusturuldu: string;
};

function GiderlerSekmesi({ muvekkiller }: { muvekkiller: Muvekkil[] }) {
    const { token } = useAuth();
    const [liste, setListe] = useState<Gider[]>([]);
    const [form, setForm] = useState({
        tur: "mahkeme_harci", tutar: "", tarih: new Date().toISOString().slice(0, 10),
        muvekkil_id: "", aciklama: "", fatura_var: false,
    });
    const [duzenle, setDuzenle] = useState<Gider | null>(null);
    const [hata, setHata] = useState<string | null>(null);

    const yukle = useCallback(async () => {
        const r = await fetch(`${API_BASE}/api/finans/giderler`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (r.ok) setListe(await r.json());
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    async function kaydet() {
        if (!form.tutar || !form.tarih) { setHata("Tutar ve tarih zorunlu."); return; }
        setHata(null);
        const payload = {
            tur: form.tur, tutar: parseFloat(form.tutar) || 0,
            tarih: form.tarih, muvekkil_id: form.muvekkil_id,
            aciklama: form.aciklama, fatura_var: form.fatura_var,
        };
        const url = duzenle ? `${API_BASE}/api/finans/giderler/${duzenle.id}` : `${API_BASE}/api/finans/giderler`;
        const r = await fetch(url, {
            method: duzenle ? "PUT" : "POST",
            headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        if (r.ok) {
            setForm({ tur: "mahkeme_harci", tutar: "", tarih: new Date().toISOString().slice(0, 10), muvekkil_id: "", aciklama: "", fatura_var: false });
            setDuzenle(null); yukle();
        } else setHata("Kayıt başarısız.");
    }

    function baslaDuzenle(g: Gider) {
        setDuzenle(g);
        setForm({
            tur: g.tur, tutar: String(g.tutar), tarih: g.tarih,
            muvekkil_id: g.muvekkil_id || "", aciklama: g.aciklama,
            fatura_var: Boolean(g.fatura_var),
        });
    }
    function iptal() {
        setDuzenle(null);
        setForm({ tur: "mahkeme_harci", tutar: "", tarih: new Date().toISOString().slice(0, 10), muvekkil_id: "", aciklama: "", fatura_var: false });
    }

    async function sil(id: string) {
        if (!confirm("Bu gider kaydını silmek istiyor musunuz?")) return;
        await fetch(`${API_BASE}/api/finans/giderler/${id}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        yukle();
    }

    const toplam = liste.reduce((s, g) => s + g.tutar, 0);

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
            <div style={CARD}>
                <div style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.75rem", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                    {duzenle ? "Gider Düzenle" : "Yeni Gider"}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
                    <div>
                        <label style={LBL}>Gider Türü *</label>
                        <select style={SEL} value={form.tur}
                            onChange={e => setForm(p => ({ ...p, tur: e.target.value }))}>
                            {Object.entries(GIDER_TURLERI).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                        </select>
                    </div>
                    <div>
                        <label style={LBL}>Tutar (₺) *</label>
                        <input style={INP} type="number" min="0" step="10" value={form.tutar}
                            onChange={e => setForm(p => ({ ...p, tutar: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Tarih *</label>
                        <input style={INP} type="date" value={form.tarih}
                            onChange={e => setForm(p => ({ ...p, tarih: e.target.value }))} />
                    </div>
                    <div>
                        <label style={LBL}>Müvekkil</label>
                        <select style={SEL} value={form.muvekkil_id}
                            onChange={e => setForm(p => ({ ...p, muvekkil_id: e.target.value }))}>
                            <option value="">— Seçiniz —</option>
                            {muvekkiller.map(m => <option key={m.id} value={m.id}>{m.ad_soyad}</option>)}
                        </select>
                    </div>
                    <div style={{ gridColumn: "1 / -1" }}>
                        <label style={LBL}>Açıklama</label>
                        <input style={INP} value={form.aciklama}
                            onChange={e => setForm(p => ({ ...p, aciklama: e.target.value }))} />
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                        <input type="checkbox" id="fatura_var" checked={form.fatura_var}
                            onChange={e => setForm(p => ({ ...p, fatura_var: e.target.checked }))} />
                        <label htmlFor="fatura_var" style={{ fontSize: "0.82rem", color: "var(--text)", cursor: "pointer" }}>
                            Fatura/Makbuz mevcut
                        </label>
                    </div>
                </div>
                {hata && <div style={{ color: "var(--error-text)", fontSize: "0.8rem", marginTop: "0.5rem" }}>{hata}</div>}
                <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.75rem" }}>
                    <button style={BTN} onClick={kaydet}>{duzenle ? "Güncelle" : "Ekle"}</button>
                    {duzenle && <button style={BTN_GHOST} onClick={iptal}>İptal</button>}
                </div>
            </div>

            {liste.length > 0 && (
                <div style={{ display: "flex", justifyContent: "flex-end", fontSize: "0.85rem", color: "var(--muted)" }}>
                    Toplam gider: <strong style={{ color: "var(--error-text)", marginLeft: "0.4rem" }}>{para(toplam)}</strong>
                </div>
            )}

            {liste.length === 0 ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Henüz gider kaydı yok.</div>
            ) : (
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.82rem" }}>
                    <thead>
                        <tr style={{ color: "var(--muted)", textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Tür</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Açıklama</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Müvekkil</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500, textAlign: "right" }}>Tutar</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Tarih</th>
                            <th style={{ padding: "0.4rem 0.5rem", fontWeight: 500 }}>Fatura</th>
                            <th></th>
                        </tr>
                    </thead>
                    <tbody>
                        {liste.map(g => (
                            <tr key={g.id} style={{ borderBottom: "1px solid var(--border)" }}>
                                <td style={{ padding: "0.4rem 0.5rem" }}>{GIDER_TURLERI[g.tur] || g.tur}</td>
                                <td style={{ padding: "0.4rem 0.5rem", color: "var(--muted)" }}>{g.aciklama || "—"}</td>
                                <td style={{ padding: "0.4rem 0.5rem", color: "var(--muted)" }}>{g.muvekkil_adi || "—"}</td>
                                <td style={{ padding: "0.4rem 0.5rem", textAlign: "right", color: "var(--error-text)" }}>{para(g.tutar)}</td>
                                <td style={{ padding: "0.4rem 0.5rem", color: "var(--muted)" }}>{tarihFmt(g.tarih)}</td>
                                <td style={{ padding: "0.4rem 0.5rem" }}>
                                    {g.fatura_var
                                        ? <span style={{ color: "var(--success)", fontSize: "0.72rem", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}><Ikon name="check" size={13} /> Var</span>
                                        : <span style={{ color: "var(--muted)", fontSize: "0.72rem" }}>—</span>}
                                </td>
                                <td style={{ padding: "0.4rem 0.5rem" }}>
                                    <div style={{ display: "flex", gap: "0.3rem" }}>
                                        <button style={BTN_GHOST} onClick={() => baslaDuzenle(g)}>Düzenle</button>
                                        <button style={{ ...BTN_GHOST, color: "var(--error-text)", borderColor: "var(--error-text)" }} onClick={() => sil(g.id)}>Sil</button>
                                    </div>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}
        </div>
    );
}

// ── Ana bileşen ───────────────────────────────────────────────────────────────

type FinansAlt = "rapor" | "muvekkiller" | "gelirler" | "giderler";

const FINANS_ACIKLAMALAR: Record<FinansAlt, string> = {
    rapor:       "Büro geneli gelir/gider özeti, aylık trendler ve finansal metrikler",
    muvekkiller: "Müvekkil listesini yönet — ekle, düzenle, dava ücretlerini takip et",
    gelirler:    "Tahsil edilen ve bekleyen dava ücretlerini kaydet ve takip et",
    giderler:    "Mahkeme harcı, bilirkişi, tebligat ve diğer büro giderlerini yönet",
};

export default function FinansSekmesi() {
    const { goster } = useModulBanner();
    const [alt, setAlt] = useState<FinansAlt>("rapor");
    const { token } = useAuth();
    const [muvekkiller, setMuvekkiller] = useState<Muvekkil[]>([]);

    useEffect(() => {
        fetch(`${API_BASE}/api/finans/muvekkiller`, { headers: { Authorization: `Bearer ${token}` } })
            .then(r => r.ok ? r.json() : [])
            .then(setMuvekkiller);
    }, [token, alt]);

    const TAB = (id: FinansAlt, label: string, dataTur?: string, ikon?: string) => (
        <button
            {...(dataTur ? { "data-tur": dataTur } : {})}
            {...(id !== "rapor" ? { "data-tur-tetik": `finans:${id}` } : {})}
            onClick={() => { setAlt(id); goster(label, FINANS_ACIKLAMALAR[id]); }}
            style={{
                padding: "0.55rem 1.1rem", background: "transparent", border: "none",
                borderBottom: alt === id ? "2px solid var(--gold)" : "2px solid transparent",
                color: alt === id ? "var(--gold)" : "var(--muted)",
                fontSize: "0.85rem", fontWeight: alt === id ? 600 : 400,
                cursor: "pointer", fontFamily: "Georgia, serif",
                display: "inline-flex", alignItems: "center", gap: "0.3rem",
            }}
        >
            {ikon && <Ikon name={ikon} size={13} />}
            {label}
        </button>
    );

    return (
        <div>
            <div style={{ display: "flex", borderBottom: "1px solid var(--border)", marginBottom: "1.25rem" }}>
                {TAB("rapor",       "Rapor",       "finans-rapor",    "grafik")}
                {TAB("muvekkiller", "Müvekkiller", "finans-muvekkil", "kisi")}
                {TAB("gelirler",    "Gelirler",    undefined,         "para")}
                {TAB("giderler",    "Giderler",    undefined,         "liste")}
            </div>
            {alt === "rapor"      && <RaporSekmesi />}
            {alt === "muvekkiller" && <div data-tur="finans-muvekkiller-panel"><MuvekkillerSekmesi /></div>}
            {alt === "gelirler"   && <div data-tur="finans-gelirler-panel"><GelirlerSekmesi muvekkiller={muvekkiller} /></div>}
            {alt === "giderler"   && <div data-tur="finans-giderler-panel"><GiderlerSekmesi muvekkiller={muvekkiller} /></div>}
        </div>
    );
}
