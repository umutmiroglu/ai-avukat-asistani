/**
 * IctihatSekmesi.tsx — Grup A (A1–A6) + B9 (Koleksiyonlar + Not)
 */
import { ReactNode, useState, CSSProperties, useEffect, useRef } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

// ── Tipler ─────────────────────────────────────────────────────────────────────

type GecerlilikDurum = "onandi" | "bozuldu" | "kismi_bozma" | "bilinmiyor";

interface GecerlilikSonuc {
    yukleniyor: boolean;
    durum:      GecerlilikDurum | null;
    aciklama:   string;
    kaynak:     { esas_no: string; karar_no: string; daire: string; karar_tarihi: string; ozet: string; orijinal_link: string } | null;
}

const GECERLILIK_BADGE: Record<GecerlilikDurum, { label: ReactNode; renk: string; bg: string }> = {
    onandi:      { label: <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}><Ikon name="check" size={13} /> Onandı</span>, renk: "var(--success)", bg: "var(--success-bg)"  },
    bozuldu:     { label: <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}><Ikon name="x" size={13} /> Bozuldu</span>, renk: "var(--error-text)", bg: "var(--error-bg)" },
    kismi_bozma: { label: "~ Kısmen Bozuldu",   renk: "var(--warn)", bg: "var(--warn-bg)"  },
    bilinmiyor:  { label: "— Kontrol Edilemedi", renk: "var(--muted)", bg: "transparent"      },
};

interface MaddeRef  { kanun: string; madde_no: number }
interface MaddeBilgi { kanun: string; ad: string; madde_no: number; metin: string | null; kaynak_url: string | null }

type Mod          = "metin" | "numara";
type MahkemeTuru  = "yargitay" | "danistay" | "aym";
type Gorunum      = "arama" | "koleksiyonlar" | "toplu";

interface Karar {
    esas_no: string; karar_no: string; daire: string;
    karar_tarihi: string; ozet: string; orijinal_link: string;
    maddeler: MaddeRef[];
}

interface Koleksiyon {
    id: string; ad: string; olusturuldu: string; karar_sayisi: number;
}

interface KoleksiyonKarar {
    id: string; esas_no: string; karar_no: string; daire: string;
    tarih: string; ozet: string; link: string; not_metni: string; eklendi: string;
}

interface KoleksiyonDetay extends Koleksiyon { kararlar: KoleksiyonKarar[] }

// ── Sabitler ───────────────────────────────────────────────────────────────────

const MAHKEMELER: { id: MahkemeTuru; label: string; aktif: boolean }[] = [
    { id: "yargitay", label: "Yargıtay", aktif: true  },
    { id: "danistay", label: "Danıştay", aktif: false },
    { id: "aym",      label: "AYM",      aktif: false },
];

const DAIRELER = [
    "", "Hukuk Genel Kurulu",
    ...Array.from({ length: 23 }, (_, i) => `${i + 1}. Hukuk Dairesi`),
    "Ceza Genel Kurulu",
    ...Array.from({ length: 23 }, (_, i) => `${i + 1}. Ceza Dairesi`),
];

const ATIF_FORMATLARI: { id: string; label: string; format: (k: Karar) => string }[] = [
    {
        id: "standart", label: "Standart",
        format: (k) => `Yargıtay ${k.daire}, T: ${k.karar_tarihi}, E: ${k.esas_no}, K: ${k.karar_no}`,
    },
    {
        id: "dipnot", label: "Dipnot",
        format: (k) => {
            const kisa = k.daire.replace("Hukuk Dairesi", "HD").replace("Ceza Dairesi", "CD").replace("Genel Kurulu", "GK");
            return `(Yarg. ${kisa}, ${k.karar_tarihi}, ${k.esas_no.split("/")[1] ?? k.esas_no}-${k.karar_no.split("/")[1] ?? k.karar_no})`;
        },
    },
    {
        id: "tam", label: "Tam",
        format: (k) => `Yargıtay ${k.daire}, Karar Tarihi: ${k.karar_tarihi}, Esas No: ${k.esas_no}, Karar No: ${k.karar_no}`,
    },
];

function tarihCevir(iso: string): string {
    if (!iso) return "";
    const [y, m, d] = iso.split("-");
    return `${d}.${m}.${y}`;
}

const INP: CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontFamily: "inherit",
    fontSize: "0.875rem", padding: "0.6rem 0.8rem", outline: "none",
};

const LABEL: CSSProperties = {
    display: "block", fontSize: "0.7rem", letterSpacing: "0.08em",
    color: "var(--gold)", textTransform: "uppercase", marginBottom: "0.35rem",
};

const FIELD: CSSProperties = { marginBottom: "0.85rem" };

// ── Bileşen ────────────────────────────────────────────────────────────────────

const ICTIHAT_ACIKLAMALAR: Record<Gorunum, string> = {
    arama:        "Esas/karar no, mahkeme, daire ve tarih filtreleriyle içtihat ara",
    koleksiyonlar:"Kaydettiğin kararları klasörle, notla ve koleksiyonlar halinde yönet",
    toplu:        "Birden fazla karar numarasını aynı anda sorgula, CSV olarak dışa aktar",
};

export default function IctihatSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();

    // Arama state
    const [gorunum,       setGorunum]       = useState<Gorunum>("arama");
    const [mod,           setMod]           = useState<Mod>("metin");
    const [mahkeme,       setMahkeme]       = useState<MahkemeTuru>("yargitay");
    const [sorgu,         setSorgu]         = useState("");
    const [esasNo,        setEsasNo]        = useState("");
    const [kararNo,       setKararNo]       = useState("");
    const [daire,         setDaire]         = useState("");
    const [tarihBaslangic, setTarihBaslangic] = useState("");
    const [tarihBitis,    setTarihBitis]    = useState("");
    const [yukleniyor,    setYukleniyor]    = useState(false);
    const [kararlar,      setKararlar]      = useState<Karar[]>([]);
    const [hata,          setHata]          = useState<string | null>(null);
    const [kopyalanan,    setKopyalanan]    = useState<string | null>(null);
    const [atifPopover,   setAtifPopover]   = useState<string | null>(null);
    const [aktifMadde,    setAktifMadde]    = useState<MaddeBilgi | null>(null);
    const [maddeYukl,     setMaddeYukl]     = useState(false);
    const [gecerlilik,    setGecerlilik]    = useState<Record<string, GecerlilikSonuc>>({});

    // B9: Koleksiyonlar state
    const [koleksiyonlar,   setKoleksiyonlar]   = useState<Koleksiyon[]>([]);
    const [aktifKoleksiyon, setAktifKoleksiyon] = useState<KoleksiyonDetay | null>(null);
    const [kolekYukl,       setKolekYukl]       = useState(false);
    const [kaydetPopover,   setKaydetPopover]    = useState<string | null>(null); // karar_no
    const [yeniKolAdi,      setYeniKolAdi]       = useState("");
    const [kolekOlusturuluyor, setKolekOlusturuluyor] = useState(false);
    const [notlar,          setNotlar]          = useState<Record<string, string>>({}); // karar_id → yerel not
    const [notKaydediliyor, setNotKaydediliyor] = useState<string | null>(null);
    const yeniKolInputRef = useRef<HTMLInputElement>(null);

    useEffect(() => {
        if (gorunum === "koleksiyonlar") koleksiyonlariYukle();
    }, [gorunum]);

    // ── Arama ──────────────────────────────────────────────────────────────────

    async function ara() {
        if (mod === "metin" && !sorgu.trim()) return;
        if (mod === "numara" && !esasNo.trim() && !kararNo.trim()) return;
        setYukleniyor(true); setHata(null); setKararlar([]);
        try {
            const body: Record<string, unknown> = {
                sorgu: mod === "metin" ? sorgu.trim() : "",
                daire: mahkeme === "yargitay" && daire ? daire : undefined,
                tarih_baslangic: tarihBaslangic ? tarihCevir(tarihBaslangic) : undefined,
                tarih_bitis:     tarihBitis     ? tarihCevir(tarihBitis)     : undefined,
                sayfa_boyutu: 10,
            };
            if (mod === "numara") {
                if (esasNo.trim()) body.esas_no = esasNo.trim();
                if (kararNo.trim()) body.karar_no = kararNo.trim();
            }
            const res = await fetch(`${API_BASE}/api/ictihat/ara`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify(body),
            });
            const veri = await res.json();
            if (!res.ok) throw new Error(veri.detail || "Sunucu hatası");
            if (!veri.ok) throw new Error(veri.hata || "Sonuç bulunamadı");
            setKararlar(veri.kararlar || []);
            if ((veri.kararlar || []).length === 0) setHata("Bu sorgu için sonuç bulunamadı.");
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bilinmeyen hata");
        } finally {
            setYukleniyor(false);
        }
    }

    // ── Atıf kopyala ───────────────────────────────────────────────────────────

    function atifKopyala(k: Karar, formatId: string) {
        const fmt = ATIF_FORMATLARI.find(f => f.id === formatId) ?? ATIF_FORMATLARI[0];
        navigator.clipboard.writeText(fmt.format(k));
        const key = `${k.karar_no}/${formatId}`;
        setKopyalanan(key); setAtifPopover(null);
        setTimeout(() => setKopyalanan(null), 2000);
    }

    // ── Geçerlilik kontrolü ────────────────────────────────────────────────────

    async function gecerlilikKontrol(k: Karar) {
        const key = k.karar_no;
        if (gecerlilik[key]?.yukleniyor) return;
        setGecerlilik(prev => ({ ...prev, [key]: { yukleniyor: true, durum: null, aciklama: "", kaynak: null } }));
        try {
            const res = await fetch(`${API_BASE}/api/ictihat/gecerlilik`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ esas_no: k.esas_no, karar_no: k.karar_no, daire: k.daire }),
            });
            const veri = await res.json();
            setGecerlilik(prev => ({ ...prev, [key]: { yukleniyor: false, durum: veri.durum, aciklama: veri.aciklama, kaynak: veri.kaynak } }));
        } catch {
            setGecerlilik(prev => ({ ...prev, [key]: { yukleniyor: false, durum: "bilinmiyor", aciklama: "Bağlantı hatası.", kaynak: null } }));
        }
    }

    // ── Madde modal ────────────────────────────────────────────────────────────

    async function maddeAc(ref: MaddeRef) {
        setMaddeYukl(true); setAktifMadde(null);
        try {
            const res = await fetch(`${API_BASE}/api/mevzuat/madde?kanun=${encodeURIComponent(ref.kanun)}&madde=${ref.madde_no}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            setAktifMadde(await res.json());
        } catch {
            setAktifMadde({ kanun: ref.kanun, ad: ref.kanun, madde_no: ref.madde_no, metin: null, kaynak_url: null });
        } finally {
            setMaddeYukl(false);
        }
    }

    // ── B9: Koleksiyon fonksiyonları ───────────────────────────────────────────

    async function koleksiyonlariYukle() {
        setKolekYukl(true);
        try {
            const res = await fetch(`${API_BASE}/api/koleksiyonlar`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const veri = await res.json();
            setKoleksiyonlar(veri.koleksiyonlar ?? []);
        } finally {
            setKolekYukl(false);
        }
    }

    async function koleksiyonOlustur() {
        const ad = yeniKolAdi.trim();
        if (!ad || kolekOlusturuluyor) return;
        setKolekOlusturuluyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/koleksiyonlar`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ ad }),
            });
            const yeni = await res.json();
            setKoleksiyonlar(prev => [yeni, ...prev]);
            setYeniKolAdi("");
        } finally {
            setKolekOlusturuluyor(false);
        }
    }

    async function koleksiyonSil(id: string) {
        await fetch(`${API_BASE}/api/koleksiyonlar/${id}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        setKoleksiyonlar(prev => prev.filter(k => k.id !== id));
        if (aktifKoleksiyon?.id === id) setAktifKoleksiyon(null);
    }

    async function aktifKolAc(id: string) {
        if (aktifKoleksiyon?.id === id) { setAktifKoleksiyon(null); return; }
        try {
            const res = await fetch(`${API_BASE}/api/koleksiyonlar/${id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const veri = await res.json();
            setAktifKoleksiyon(veri);
            const notMap: Record<string, string> = {};
            for (const k of veri.kararlar ?? []) notMap[k.id] = k.not_metni;
            setNotlar(notMap);
        } catch { /* ignore */ }
    }

    async function kararKaydet(k: Karar, koleksiyonId: string) {
        try {
            await fetch(`${API_BASE}/api/koleksiyonlar/${koleksiyonId}/karar`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({
                    esas_no: k.esas_no, karar_no: k.karar_no, daire: k.daire,
                    tarih: k.karar_tarihi, ozet: k.ozet, link: k.orijinal_link,
                }),
            });
            setKoleksiyonlar(prev => prev.map(kol =>
                kol.id === koleksiyonId ? { ...kol, karar_sayisi: kol.karar_sayisi + 1 } : kol
            ));
        } finally {
            setKaydetPopover(null);
        }
    }

    async function kararSil(koleksiyonId: string, kararId: string) {
        await fetch(`${API_BASE}/api/koleksiyonlar/${koleksiyonId}/karar/${kararId}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        setAktifKoleksiyon(prev => prev ? { ...prev, kararlar: prev.kararlar.filter(k => k.id !== kararId) } : prev);
        setKoleksiyonlar(prev => prev.map(kol =>
            kol.id === koleksiyonId ? { ...kol, karar_sayisi: Math.max(0, kol.karar_sayisi - 1) } : kol
        ));
    }

    async function notKaydet(koleksiyonId: string, kararId: string) {
        setNotKaydediliyor(kararId);
        try {
            await fetch(`${API_BASE}/api/koleksiyonlar/${koleksiyonId}/karar/${kararId}/not`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ not_metni: notlar[kararId] ?? "" }),
            });
        } finally {
            setNotKaydediliyor(null);
        }
    }

    // ── Klavye ─────────────────────────────────────────────────────────────────

    function handleKeyDown(e: React.KeyboardEvent) { if (e.key === "Enter") ara(); }

    // ── Render ─────────────────────────────────────────────────────────────────

    return (
        <div style={{ maxWidth: "760px", margin: "0 auto" }}>

            {/* Üst başlık + görünüm toggle */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.25rem" }}>
                <h2 style={{ fontSize: "1rem", fontWeight: 600, color: "var(--gold)", fontFamily: "Georgia, serif", letterSpacing: "0.05em" }}>
                    İçtihat Arama
                </h2>
                <div style={{ display: "flex", gap: "0.4rem" }}>
                    {(["arama", "koleksiyonlar", "toplu"] as Gorunum[]).map(g => (
                        <button
                            key={g}
                            {...(g !== "arama" ? { "data-tur-tetik": `ictihat:${g}` } : {})}
                            onClick={() => { setGorunum(g); goster(g === "arama" ? "Arama" : g === "koleksiyonlar" ? "Koleksiyonlarım" : "Toplu Sorgu", ICTIHAT_ACIKLAMALAR[g]); }}
                            style={{
                                padding: "0.3rem 0.8rem",
                                background: "transparent",
                                border: `1px solid ${gorunum === g ? "var(--gold)" : "var(--border)"}`,
                                borderRadius: "5px",
                                color: gorunum === g ? "var(--gold)" : "var(--muted)",
                                fontSize: "0.78rem", cursor: "pointer", fontFamily: "Georgia, serif",
                            }}
                        >
                            {g === "arama" ? "Arama" : g === "koleksiyonlar" ? `Koleksiyonlarım${koleksiyonlar.length ? ` (${koleksiyonlar.length})` : ""}` : "Toplu Sorgu"}
                        </button>
                    ))}
                </div>
            </div>

            {/* ── Koleksiyonlar Görünümü ───────────────────────────────────── */}
            {gorunum === "koleksiyonlar" && (
                <div data-tur="ictihat-koleksiyon-panel">
                    {/* Yeni koleksiyon oluştur */}
                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1.25rem" }}>
                        <input
                            ref={yeniKolInputRef}
                            style={{ ...INP, flex: 1 }}
                            placeholder='Koleksiyon adı, örn: "İşçi Alacağı Davaları"'
                            value={yeniKolAdi}
                            onChange={e => setYeniKolAdi(e.target.value)}
                            onKeyDown={e => e.key === "Enter" && koleksiyonOlustur()}
                        />
                        <button
                            onClick={koleksiyonOlustur}
                            disabled={!yeniKolAdi.trim() || kolekOlusturuluyor}
                            style={{
                                padding: "0.6rem 1.1rem", background: "var(--blue)", color: "#fff",
                                border: "none", borderRadius: "6px", fontSize: "0.82rem", fontWeight: 600,
                                cursor: !yeniKolAdi.trim() ? "not-allowed" : "pointer",
                                opacity: !yeniKolAdi.trim() ? 0.4 : 1, whiteSpace: "nowrap",
                            }}
                        >
                            + Yeni Koleksiyon
                        </button>
                    </div>

                    {kolekYukl && <p style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Yükleniyor…</p>}

                    {!kolekYukl && koleksiyonlar.length === 0 && (
                        <div style={{ textAlign: "center", padding: "3rem 0", color: "var(--muted)" }}>
                            <p style={{ marginBottom: "0.75rem", color: "var(--muted)" }}><Ikon name="klasor" size={24} /></p>
                            <p style={{ fontSize: "0.875rem" }}>Henüz koleksiyon yok.</p>
                            <p style={{ fontSize: "0.8rem", marginTop: "0.4rem" }}>Arama sonuçlarından kararları koleksiyonlarınıza kaydedin.</p>
                        </div>
                    )}

                    <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                        {koleksiyonlar.map(kol => (
                            <div key={kol.id}>
                                {/* Koleksiyon başlığı */}
                                <div style={{
                                    background: "var(--surface)", border: `1px solid ${aktifKoleksiyon?.id === kol.id ? "var(--border-gold)" : "var(--border)"}`,
                                    borderRadius: aktifKoleksiyon?.id === kol.id ? "8px 8px 0 0" : "8px",
                                    padding: "0.875rem 1.1rem",
                                    display: "flex", justifyContent: "space-between", alignItems: "center",
                                    cursor: "pointer",
                                }}
                                    onClick={() => aktifKolAc(kol.id)}
                                >
                                    <div>
                                        <span style={{ fontSize: "0.9rem", fontWeight: 600, color: "var(--text)" }}>{kol.ad}</span>
                                        <span style={{ marginLeft: "0.75rem", fontSize: "0.75rem", color: "var(--muted)" }}>
                                            {kol.karar_sayisi} karar
                                        </span>
                                    </div>
                                    <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                                        <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                                            {aktifKoleksiyon?.id === kol.id ? "▲" : "▼"}
                                        </span>
                                        <button
                                            onClick={e => { e.stopPropagation(); koleksiyonSil(kol.id); }}
                                            title="Koleksiyonu sil"
                                            style={{
                                                background: "transparent", border: "none",
                                                color: "var(--error-text)", fontSize: "0.85rem", cursor: "pointer", padding: "0.1rem 0.3rem",
                                            }}
                                        >
                                            ×
                                        </button>
                                    </div>
                                </div>

                                {/* Koleksiyon detayı */}
                                {aktifKoleksiyon?.id === kol.id && (
                                    <div style={{
                                        background: "var(--bg)", border: "1px solid var(--border-gold)",
                                        borderTop: "none", borderRadius: "0 0 8px 8px",
                                        padding: "0.75rem 1rem",
                                    }}>
                                        {aktifKoleksiyon.kararlar.length === 0 ? (
                                            <p style={{ fontSize: "0.8rem", color: "var(--muted)", padding: "0.5rem 0" }}>Bu koleksiyonda henüz karar yok.</p>
                                        ) : (
                                            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                                                {aktifKoleksiyon.kararlar.map(kk => (
                                                    <div key={kk.id} style={{
                                                        background: "var(--surface)", border: "1px solid var(--border)",
                                                        borderRadius: "6px", padding: "0.875rem 1rem",
                                                    }}>
                                                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.35rem" }}>
                                                            <div>
                                                                <span style={{ fontSize: "0.82rem", fontWeight: 600, color: "var(--text)" }}>Yargıtay {kk.daire}</span>
                                                                <span style={{ marginLeft: "0.5rem", fontSize: "0.75rem", color: "var(--muted)" }}>{kk.tarih}</span>
                                                            </div>
                                                            <button
                                                                onClick={() => kararSil(kol.id, kk.id)}
                                                                title="Koleksiyondan çıkar"
                                                                style={{ background: "transparent", border: "none", color: "var(--error-text)", cursor: "pointer", fontSize: "0.85rem", padding: "0 0.2rem" }}
                                                            >
                                                                ×
                                                            </button>
                                                        </div>
                                                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.4rem" }}>
                                                            E. {kk.esas_no} / K. {kk.karar_no}
                                                        </p>
                                                        {kk.ozet && (
                                                            <p style={{ fontSize: "0.8rem", color: "var(--text)", opacity: 0.8, lineHeight: 1.5, marginBottom: "0.5rem" }}>
                                                                {kk.ozet.length > 180 ? kk.ozet.slice(0, 180) + "…" : kk.ozet}
                                                            </p>
                                                        )}
                                                        {/* Not alanı */}
                                                        <textarea
                                                            rows={2}
                                                            placeholder="Notunuzu buraya yazın…"
                                                            value={notlar[kk.id] ?? kk.not_metni}
                                                            onChange={e => setNotlar(prev => ({ ...prev, [kk.id]: e.target.value }))}
                                                            style={{
                                                                ...INP, resize: "vertical", marginBottom: "0.4rem",
                                                                fontSize: "0.8rem", fontFamily: "Georgia, serif",
                                                            }}
                                                        />
                                                        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                                                            <button
                                                                onClick={() => notKaydet(kol.id, kk.id)}
                                                                disabled={notKaydediliyor === kk.id}
                                                                style={{
                                                                    padding: "0.25rem 0.7rem", background: "transparent",
                                                                    border: "1px solid var(--gold)", borderRadius: "4px",
                                                                    color: "var(--gold)", fontSize: "0.72rem", cursor: "pointer",
                                                                    opacity: notKaydediliyor === kk.id ? 0.6 : 1,
                                                                }}
                                                            >
                                                                {notKaydediliyor === kk.id ? "Kaydediliyor…" : "Notu Kaydet"}
                                                            </button>
                                                            {kk.link && (
                                                                <a href={kk.link} target="_blank" rel="noreferrer"
                                                                    style={{ fontSize: "0.72rem", color: "var(--muted)", textDecoration: "none" }}>
                                                                    Kaynağa Git ↗
                                                                </a>
                                                            )}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </div>
                                )}
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* ── Arama Görünümü ───────────────────────────────────────────── */}
            {gorunum === "arama" && (
                <>
                    {/* Mahkeme türü */}
                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
                        {MAHKEMELER.map(({ id, label, aktif }) => (
                            <button
                                key={id}
                                onClick={() => aktif ? setMahkeme(id) : undefined}
                                title={aktif ? undefined : "Yakında"}
                                style={{
                                    padding: "0.35rem 0.9rem", background: "transparent",
                                    border: `1px solid ${mahkeme === id && aktif ? "var(--gold)" : "var(--border)"}`,
                                    borderRadius: "5px",
                                    color: mahkeme === id && aktif ? "var(--gold)" : "var(--muted)",
                                    fontSize: "0.8rem", cursor: aktif ? "pointer" : "not-allowed",
                                    fontFamily: "Georgia, serif", opacity: aktif ? 1 : 0.4,
                                }}
                            >
                                {label}{!aktif && <span style={{ fontSize: "0.65rem", marginLeft: "0.35rem" }}>·</span>}
                            </button>
                        ))}
                    </div>

                    {/* Arama modu */}
                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1.25rem" }}>
                        {(["metin", "numara"] as Mod[]).map(m => (
                            <button
                                key={m}
                                onClick={() => { setMod(m); setKararlar([]); setHata(null); }}
                                style={{
                                    padding: "0.35rem 0.9rem", background: "transparent",
                                    border: `1px solid ${mod === m ? "var(--gold)" : "var(--border)"}`,
                                    borderRadius: "5px",
                                    color: mod === m ? "var(--gold)" : "var(--muted)",
                                    fontSize: "0.8rem", cursor: "pointer", fontFamily: "Georgia, serif",
                                }}
                            >
                                {m === "metin" ? "Metin ile Ara" : "Numara ile Ara"}
                            </button>
                        ))}
                    </div>

                    {/* Form */}
                    <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1.25rem", marginBottom: "1.5rem" }}>
                        {mod === "metin" ? (
                            <div style={FIELD}>
                                <label style={LABEL}>Arama</label>
                                <input data-tur="ictihat-ara" style={INP} value={sorgu} onChange={e => setSorgu(e.target.value)} onKeyDown={handleKeyDown} placeholder='Örn: "kıdem tazminatı zamanaşımı"' />
                            </div>
                        ) : (
                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                                <div style={FIELD}>
                                    <label style={LABEL}>Esas No</label>
                                    <input style={INP} value={esasNo} onChange={e => setEsasNo(e.target.value)} onKeyDown={handleKeyDown} placeholder="2024/12345" />
                                </div>
                                <div style={FIELD}>
                                    <label style={LABEL}>Karar No</label>
                                    <input style={INP} value={kararNo} onChange={e => setKararNo(e.target.value)} onKeyDown={handleKeyDown} placeholder="2024/6789" />
                                </div>
                            </div>
                        )}

                        {mahkeme === "yargitay" && (
                            <div style={FIELD}>
                                <label style={LABEL}>Daire</label>
                                <select style={{ ...INP, appearance: "none" } as CSSProperties} value={daire} onChange={e => setDaire(e.target.value)}>
                                    {DAIRELER.map(d => <option key={d} value={d}>{d === "" ? "Tüm Daireler" : d}</option>)}
                                </select>
                            </div>
                        )}

                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                            <div style={FIELD}>
                                <label style={LABEL}>Başlangıç Tarihi</label>
                                <input type="date" style={INP} value={tarihBaslangic} onChange={e => setTarihBaslangic(e.target.value)} />
                            </div>
                            <div style={FIELD}>
                                <label style={LABEL}>Bitiş Tarihi</label>
                                <input type="date" style={INP} value={tarihBitis} onChange={e => setTarihBitis(e.target.value)} />
                            </div>
                        </div>

                        <button
                            onClick={ara}
                            disabled={yukleniyor}
                            style={{
                                padding: "0.6rem 1.5rem",
                                background: yukleniyor ? "var(--border)" : "var(--blue)",
                                border: "none", borderRadius: "6px", color: "#fff",
                                fontSize: "0.875rem", fontWeight: 700, fontFamily: "Georgia, serif",
                                cursor: yukleniyor ? "not-allowed" : "pointer", letterSpacing: "0.04em",
                            }}
                        >
                            {yukleniyor ? "Aranıyor…" : "Ara →"}
                        </button>
                    </div>

                    {/* Hata */}
                    {hata && (
                        <div style={{ padding: "0.75rem 1rem", background: "var(--error-bg)", border: "1px solid var(--error-bg)", borderRadius: "6px", color: "var(--error-text)", fontSize: "0.85rem", marginBottom: "1rem" }}>
                            {hata}
                        </div>
                    )}

                    {/* Sonuçlar */}
                    {kararlar.length > 0 && (
                        <div>
                            <p style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.75rem" }}>{kararlar.length} karar bulundu</p>
                            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                                {kararlar.map((k, i) => (
                                    <div key={i} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "1rem 1.25rem" }}>
                                        {/* Başlık */}
                                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem", marginBottom: "0.5rem" }}>
                                            <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text)" }}>Yargıtay {k.daire}</span>
                                            <span style={{ fontSize: "0.75rem", color: "var(--muted)", whiteSpace: "nowrap" }}>{k.karar_tarihi}</span>
                                        </div>

                                        {/* Esas/Karar No + Geçerlilik */}
                                        <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", marginBottom: "0.5rem", flexWrap: "wrap" }}>
                                            <p style={{ fontSize: "0.8rem", color: "var(--muted)", margin: 0 }}>E. {k.esas_no} &nbsp;/&nbsp; K. {k.karar_no}</p>
                                            {(() => {
                                                const g = gecerlilik[k.karar_no];
                                                if (!g) return (
                                                    <button onClick={() => gecerlilikKontrol(k)} style={{ padding: "0.15rem 0.55rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: "var(--muted)", fontSize: "0.68rem", cursor: "pointer" }}>
                                                        Geçerlilik Kontrolü
                                                    </button>
                                                );
                                                if (g.yukleniyor) return <span style={{ fontSize: "0.68rem", color: "var(--muted)" }}>Kontrol ediliyor…</span>;
                                                const badge = g.durum ? GECERLILIK_BADGE[g.durum] : null;
                                                return badge ? (
                                                    <span title={g.kaynak ? `${g.kaynak.daire} — E. ${g.kaynak.esas_no}` : g.aciklama}
                                                        style={{ padding: "0.15rem 0.55rem", background: badge.bg, border: `1px solid ${badge.renk}`, borderRadius: "4px", color: badge.renk, fontSize: "0.68rem", cursor: g.kaynak ? "pointer" : "default" }}
                                                        onClick={() => g.kaynak && window.open(g.kaynak.orijinal_link, "_blank")}>
                                                        {badge.label}
                                                    </span>
                                                ) : null;
                                            })()}
                                        </div>

                                        {/* Özet */}
                                        {k.ozet && <p style={{ fontSize: "0.82rem", color: "var(--text)", lineHeight: 1.6, marginBottom: "0.75rem", opacity: 0.85 }}>{k.ozet}</p>}

                                        {/* Mevzuat köprüleri (A3) */}
                                        {k.maddeler?.length > 0 && (
                                            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
                                                {k.maddeler.map((m, mi) => (
                                                    <button key={mi} onClick={() => maddeAc(m)} title={`${m.kanun} m.${m.madde_no}`}
                                                        style={{ padding: "0.2rem 0.55rem", background: "var(--gold-glow)", border: "1px solid var(--border-gold)", borderRadius: "4px", color: "var(--gold)", fontSize: "0.72rem", cursor: "pointer", fontFamily: "inherit" }}>
                                                        {m.kanun} m.{m.madde_no}
                                                    </button>
                                                ))}
                                            </div>
                                        )}

                                        {/* Butonlar */}
                                        <div style={{ position: "relative", display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                                            {/* Atıf kopyala */}
                                            <button
                                                onClick={() => setAtifPopover(atifPopover === k.karar_no ? null : k.karar_no)}
                                                style={{ padding: "0.3rem 0.75rem", background: "transparent", border: `1px solid ${atifPopover === k.karar_no ? "var(--gold)" : "var(--border)"}`, borderRadius: "4px", color: atifPopover === k.karar_no ? "var(--gold)" : "var(--muted)", fontSize: "0.75rem", cursor: "pointer" }}>
                                                Atıf Kopyala ▾
                                            </button>

                                            {/* B9: Kaydet */}
                                            <button
                                                onClick={() => { setKaydetPopover(kaydetPopover === k.karar_no ? null : k.karar_no); if (kaydetPopover !== k.karar_no) koleksiyonlariYukle(); }}
                                                style={{ padding: "0.3rem 0.75rem", background: "transparent", border: `1px solid ${kaydetPopover === k.karar_no ? "var(--border-gold)" : "var(--border)"}`, borderRadius: "4px", color: kaydetPopover === k.karar_no ? "var(--gold)" : "var(--muted)", fontSize: "0.75rem", cursor: "pointer" }}>
                                                Kaydet ▾
                                            </button>

                                            {k.orijinal_link && (
                                                <a href={k.orijinal_link} target="_blank" rel="noreferrer"
                                                    style={{ padding: "0.3rem 0.75rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: "var(--muted)", fontSize: "0.75rem", textDecoration: "none" }}>
                                                    Kaynağa Git ↗
                                                </a>
                                            )}

                                            {/* Atıf popover */}
                                            {atifPopover === k.karar_no && (
                                                <div style={{ position: "absolute", top: "calc(100% + 6px)", left: 0, background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.5rem", zIndex: 100, minWidth: "340px", boxShadow: "0 4px 20px rgba(0,0,0,0.4)" }}>
                                                    {ATIF_FORMATLARI.map(fmt => {
                                                        const key = `${k.karar_no}/${fmt.id}`;
                                                        const kopyalandi = kopyalanan === key;
                                                        return (
                                                            <div key={fmt.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.75rem", padding: "0.5rem 0.6rem", borderRadius: "5px", background: kopyalandi ? "var(--gold-glow)" : "transparent" }}>
                                                                <div style={{ flex: 1, minWidth: 0 }}>
                                                                    <p style={{ fontSize: "0.68rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase", marginBottom: "0.2rem" }}>{fmt.label}</p>
                                                                    <p style={{ fontSize: "0.76rem", color: "var(--muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{fmt.format(k)}</p>
                                                                </div>
                                                                <button onClick={() => atifKopyala(k, fmt.id)} style={{ padding: "0.25rem 0.6rem", background: "transparent", border: `1px solid ${kopyalandi ? "var(--gold)" : "var(--border)"}`, borderRadius: "4px", color: kopyalandi ? "var(--gold)" : "var(--muted)", fontSize: "0.72rem", cursor: "pointer", whiteSpace: "nowrap", flexShrink: 0 }}>
                                                                    {kopyalandi ? <Ikon name="check" size={13} /> : "Kopyala"}
                                                                </button>
                                                            </div>
                                                        );
                                                    })}
                                                </div>
                                            )}

                                            {/* B9: Kaydet popover */}
                                            {kaydetPopover === k.karar_no && (
                                                <div style={{ position: "absolute", top: "calc(100% + 6px)", left: "80px", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem", zIndex: 100, minWidth: "280px", boxShadow: "0 4px 20px rgba(0,0,0,0.4)" }}>
                                                    <p style={{ fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase", marginBottom: "0.6rem" }}>Koleksiyona Kaydet</p>
                                                    {koleksiyonlar.length === 0 ? (
                                                        <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginBottom: "0.5rem" }}>Koleksiyon yok — önce oluşturun.</p>
                                                    ) : (
                                                        <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem", marginBottom: "0.6rem" }}>
                                                            {koleksiyonlar.map(kol => (
                                                                <button key={kol.id} onClick={() => kararKaydet(k, kol.id)}
                                                                    style={{ padding: "0.4rem 0.6rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "5px", color: "var(--text)", fontSize: "0.8rem", cursor: "pointer", textAlign: "left" }}
                                                                    onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--border-gold)")}
                                                                    onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}>
                                                                    {kol.ad} <span style={{ color: "var(--muted)", fontSize: "0.72rem" }}>({kol.karar_sayisi})</span>
                                                                </button>
                                                            ))}
                                                        </div>
                                                    )}
                                                    <div style={{ display: "flex", gap: "0.4rem" }}>
                                                        <input
                                                            style={{ ...INP, flex: 1, fontSize: "0.78rem", padding: "0.35rem 0.5rem" }}
                                                            placeholder="Yeni koleksiyon adı"
                                                            value={yeniKolAdi}
                                                            onChange={e => setYeniKolAdi(e.target.value)}
                                                            onKeyDown={e => e.key === "Enter" && koleksiyonOlustur()}
                                                        />
                                                        <button onClick={koleksiyonOlustur} disabled={!yeniKolAdi.trim()}
                                                            style={{ padding: "0.35rem 0.6rem", background: "var(--blue)", color: "#fff", border: "none", borderRadius: "5px", fontSize: "0.75rem", fontWeight: 600, cursor: !yeniKolAdi.trim() ? "not-allowed" : "pointer", opacity: !yeniKolAdi.trim() ? 0.4 : 1 }}>
                                                            +
                                                        </button>
                                                    </div>
                                                </div>
                                            )}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </>
            )}

            {/* ── E38: Toplu Sorgu Görünümü ────────────────────────────────── */}
            {gorunum === "toplu" && (
                <TopluSorguPanel token={token ?? ""} apiBase={API_BASE} />
            )}

            {/* Overlay'ler — popover kapatma */}
            {(atifPopover || kaydetPopover) && (
                <div onClick={() => { setAtifPopover(null); setKaydetPopover(null); }} style={{ position: "fixed", inset: 0, zIndex: 99 }} />
            )}

            {/* Madde Modal (A3) */}
            {(maddeYukl || aktifMadde) && (
                <div onClick={() => setAktifMadde(null)} style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.65)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000, padding: "1rem" }}>
                    <div onClick={e => e.stopPropagation()} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "10px", padding: "1.5rem", maxWidth: "560px", width: "100%", maxHeight: "70vh", overflowY: "auto" }}>
                        {maddeYukl ? (
                            <p style={{ color: "var(--muted)", fontSize: "0.875rem" }}>Yükleniyor…</p>
                        ) : aktifMadde && (
                            <>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                                    <div>
                                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: "0.25rem" }}>{aktifMadde.ad}</p>
                                        <p style={{ fontSize: "1rem", fontWeight: 700, color: "var(--text)" }}>Madde {aktifMadde.madde_no}</p>
                                    </div>
                                    <button onClick={() => setAktifMadde(null)} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.2rem", cursor: "pointer" }}>×</button>
                                </div>
                                {aktifMadde.metin ? (
                                    <pre style={{ fontSize: "0.82rem", lineHeight: 1.7, color: "var(--text)", whiteSpace: "pre-wrap", fontFamily: "inherit", marginBottom: "1rem", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "6px", padding: "0.75rem" }}>
                                        {aktifMadde.metin}
                                    </pre>
                                ) : (
                                    <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1rem" }}>Bu kanun henüz yerel veritabanında indeksli değil.</p>
                                )}
                                {aktifMadde.kaynak_url && (
                                    <a href={aktifMadde.kaynak_url} target="_blank" rel="noreferrer" style={{ display: "inline-block", padding: "0.4rem 1rem", border: "1px solid var(--gold)", borderRadius: "5px", color: "var(--gold)", fontSize: "0.8rem", textDecoration: "none" }}>
                                        Mevzuat.gov.tr'de Görüntüle ↗
                                    </a>
                                )}
                            </>
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}

// ── E38: Toplu Sorgu Paneli ────────────────────────────────────────────────────

interface TopluSorguSatir {
    esas_no: string;
    karar_no: string;
    daire: string;
    karar_tarihi: string;
    ozet: string;
    orijinal_link: string;
    hata: string;
}

interface TopluSorguDurum {
    durum: "isleniyor" | "tamamlandi" | "hata" | null;
    toplam: number;
    tamamlanan: number;
    sonuclar: TopluSorguSatir[];
    jobId: string | null;
    adimlar: string[];
}

function TopluSorguPanel({ token, apiBase }: { token: string; apiBase: string }) {
    const [girdi, setGirdi] = useState("");
    const [daire, setDaire] = useState("");
    const [yukl, setYukl] = useState(false);
    const [durum, setDurum] = useState<TopluSorguDurum>({
        durum: null, toplam: 0, tamamlanan: 0, sonuclar: [], jobId: null, adimlar: [],
    });
    const esRef = useRef<EventSource | null>(null);

    const esaslariAyristir = (metin: string): string[] => {
        return metin
            .split(/[\n,;]+/)
            .map(s => s.trim())
            .filter(s => /^\d{4}\/\d+$/.test(s));
    };

    const gecerliSayi = esaslariAyristir(girdi).length;

    const sorguyuBaslat = async () => {
        const esas_numaralari = esaslariAyristir(girdi);
        if (esas_numaralari.length === 0) return;

        setYukl(true);
        setDurum({ durum: "isleniyor", toplam: esas_numaralari.length, tamamlanan: 0, sonuclar: [], jobId: null, adimlar: [] });
        esRef.current?.close();

        try {
            const res = await fetch(`${apiBase}/api/ictihat/toplu`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ esas_numaralari, daire: daire || null }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({ detail: "Bilinmeyen hata" }));
                setDurum(d => ({ ...d, durum: "hata", adimlar: [...d.adimlar, `Hata: ${err.detail}`] }));
                setYukl(false);
                return;
            }
            const data = await res.json();
            const jobId: string = data.job_id;
            setDurum(d => ({ ...d, jobId }));

            const es = new EventSource(`${apiBase}/api/ictihat/toplu/${jobId}/events?token=${token}`);
            esRef.current = es;

            es.addEventListener("adim", (e) => {
                setDurum(d => ({ ...d, adimlar: [...d.adimlar, e.data] }));
                // tamamlanan sayısını adım mesajından çıkar: "[3/10] ..."
                const m = e.data.match(/^\[(\d+)\/(\d+)\]/);
                if (m) {
                    setDurum(d => ({ ...d, tamamlanan: parseInt(m[1]), toplam: parseInt(m[2]) }));
                }
            });

            es.addEventListener("bitti", async () => {
                es.close();
                esRef.current = null;
                const r2 = await fetch(`${apiBase}/api/ictihat/toplu/${jobId}`, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                const sonuc = await r2.json();
                setDurum(d => ({ ...d, durum: "tamamlandi", sonuclar: sonuc.sonuclar ?? [], tamamlanan: sonuc.tamamlanan, toplam: sonuc.toplam }));
                setYukl(false);
            });

            es.addEventListener("hata", (e) => {
                es.close();
                esRef.current = null;
                setDurum(d => ({ ...d, durum: "hata", adimlar: [...d.adimlar, `SSE hatası: ${e.data}`] }));
                setYukl(false);
            });

            es.onerror = () => {
                es.close();
                esRef.current = null;
                setDurum(d => {
                    if (d.durum === "isleniyor") return { ...d, durum: "hata", adimlar: [...d.adimlar, "Bağlantı kesildi."] };
                    return d;
                });
                setYukl(false);
            };
        } catch (e) {
            setDurum(d => ({ ...d, durum: "hata", adimlar: [...d.adimlar, String(e)] }));
            setYukl(false);
        }
    };

    const csvIndir = () => {
        if (!durum.jobId) return;
        const a = document.createElement("a");
        a.href = `${apiBase}/api/ictihat/toplu/${durum.jobId}/csv`;
        a.setAttribute("download", "");
        // Bearer token query param üzerinden geçilir (indirme için)
        a.href += `?token=${token}`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    };

    const ilerlemePct = durum.toplam > 0 ? Math.round((durum.tamamlanan / durum.toplam) * 100) : 0;

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            {/* Giriş */}
            <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "10px", padding: "1.25rem" }}>
                <p style={{ fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: "0.75rem" }}>
                    Toplu Esas Numarası Sorgulama
                </p>
                <p style={{ fontSize: "0.8rem", color: "var(--muted)", marginBottom: "0.75rem" }}>
                    Her satıra bir esas numarası girin (YYYY/NNNN formatı). Virgül veya noktalı virgülle de ayırabilirsiniz. En fazla 50 sorgu.
                </p>
                <textarea
                    style={{ ...{ width: "100%", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "6px", color: "var(--text)", fontFamily: "monospace", fontSize: "0.85rem", padding: "0.75rem", resize: "vertical", minHeight: "120px", boxSizing: "border-box" } }}
                    data-tur="ictihat-toplu-liste"
                    placeholder={"2024/1234\n2023/5678\n2025/999"}
                    value={girdi}
                    onChange={e => setGirdi(e.target.value)}
                    disabled={yukl}
                />
                <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", marginTop: "0.75rem", flexWrap: "wrap" }}>
                    <select
                        value={daire}
                        onChange={e => setDaire(e.target.value)}
                        disabled={yukl}
                        style={{ background: "var(--bg)", border: "1px solid var(--border)", borderRadius: "5px", color: daire ? "var(--text)" : "var(--muted)", fontSize: "0.8rem", padding: "0.35rem 0.5rem" }}
                    >
                        <option value="">Tüm Daireler</option>
                        {DAIRELER.filter(Boolean).map(d => <option key={d} value={d}>{d}</option>)}
                    </select>
                    <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                        {gecerliSayi > 0 ? `${gecerliSayi} geçerli esas no` : "Henüz geçerli no yok"}
                    </span>
                    <button
                        data-tur="ictihat-toplu-baslat"
                        onClick={sorguyuBaslat}
                        disabled={yukl || gecerliSayi === 0}
                        style={{ padding: "0.45rem 1.2rem", background: yukl || gecerliSayi === 0 ? "transparent" : "var(--blue)", color: yukl || gecerliSayi === 0 ? "var(--muted)" : "#fff", border: `1px solid ${yukl || gecerliSayi === 0 ? "var(--border)" : "var(--blue)"}`, borderRadius: "5px", fontSize: "0.8rem", fontWeight: 600, cursor: yukl || gecerliSayi === 0 ? "not-allowed" : "pointer" }}
                    >
                        {yukl ? "Sorgulanıyor…" : "Toplu Sorgula"}
                    </button>
                </div>
            </div>

            {/* İlerleme */}
            {durum.durum === "isleniyor" && (
                <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "10px", padding: "1rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.5rem" }}>
                        <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>İlerleme</span>
                        <span style={{ fontSize: "0.78rem", color: "var(--gold)" }}>{durum.tamamlanan}/{durum.toplam}</span>
                    </div>
                    <div style={{ height: "6px", background: "var(--bg)", borderRadius: "3px", overflow: "hidden" }}>
                        <div style={{ height: "100%", width: `${ilerlemePct}%`, background: "var(--blue)", borderRadius: "3px", transition: "width 0.4s" }} />
                    </div>
                    {durum.adimlar.length > 0 && (
                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", marginTop: "0.5rem" }}>
                            {durum.adimlar[durum.adimlar.length - 1]}
                        </p>
                    )}
                </div>
            )}

            {/* Hata */}
            {durum.durum === "hata" && (
                <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "8px", padding: "0.75rem 1rem" }}>
                    <p style={{ fontSize: "0.82rem", color: "var(--error-text)" }}>Sorgu sırasında hata oluştu.</p>
                    {durum.adimlar.length > 0 && <p style={{ fontSize: "0.75rem", color: "var(--muted)", marginTop: "0.25rem" }}>{durum.adimlar[durum.adimlar.length - 1]}</p>}
                </div>
            )}

            {/* Sonuçlar */}
            {durum.durum === "tamamlandi" && durum.sonuclar.length > 0 && (
                <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "10px", padding: "1.25rem" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase" }}>
                            Sonuçlar — {durum.sonuclar.filter(s => !s.hata).length}/{durum.sonuclar.length} Bulundu
                        </p>
                        <button
                            onClick={csvIndir}
                            style={{ padding: "0.3rem 0.8rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "5px", color: "var(--muted)", fontSize: "0.75rem", cursor: "pointer" }}
                            onMouseEnter={e => { e.currentTarget.style.borderColor = "var(--border-gold)"; e.currentTarget.style.color = "var(--gold)"; }}
                            onMouseLeave={e => { e.currentTarget.style.borderColor = "var(--border)"; e.currentTarget.style.color = "var(--muted)"; }}
                        >
                            CSV İndir
                        </button>
                    </div>
                    <div style={{ overflowX: "auto" }}>
                        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.78rem" }}>
                            <thead>
                                <tr style={{ borderBottom: "1px solid var(--border)" }}>
                                    {["Esas No", "Daire", "Karar Tarihi", "Özet", ""].map(h => (
                                        <th key={h} style={{ padding: "0.5rem 0.75rem", textAlign: "left", color: "var(--muted)", fontWeight: 500, whiteSpace: "nowrap" }}>{h}</th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {durum.sonuclar.map((s, i) => (
                                    <tr key={i} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                                        <td style={{ padding: "0.5rem 0.75rem", color: s.hata ? "var(--error-text)" : "var(--text)", fontFamily: "monospace", whiteSpace: "nowrap" }}>
                                            {s.esas_no}
                                        </td>
                                        <td style={{ padding: "0.5rem 0.75rem", color: "var(--text)", whiteSpace: "nowrap" }}>
                                            {s.hata ? <span style={{ color: "var(--error-text)", fontSize: "0.72rem" }}>— Bulunamadı</span> : s.daire}
                                        </td>
                                        <td style={{ padding: "0.5rem 0.75rem", color: "var(--muted)", whiteSpace: "nowrap" }}>
                                            {s.karar_tarihi || "—"}
                                        </td>
                                        <td style={{ padding: "0.5rem 0.75rem", color: "var(--text)", maxWidth: "320px" }}>
                                            {s.hata
                                                ? <span style={{ color: "var(--error-text)", fontSize: "0.72rem" }}>{s.hata}</span>
                                                : <span style={{ display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>{s.ozet}</span>
                                            }
                                        </td>
                                        <td style={{ padding: "0.5rem 0.75rem", whiteSpace: "nowrap" }}>
                                            {s.orijinal_link && (
                                                <a href={s.orijinal_link} target="_blank" rel="noreferrer"
                                                    style={{ color: "var(--gold)", fontSize: "0.72rem", textDecoration: "none" }}>
                                                    Kaynak ↗
                                                </a>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}
        </div>
    );
}
