/**
 * DavaKasasiSekmesi.tsx — B10 + B11 + B12 + B13: Dava Kasası
 */
import { useState, useEffect, useRef } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import { Ikon } from "./icons";
import BelgeSohbetPanel from "./BelgeSohbetPanel";
import RiskTablosu from "./RiskTablosu";
import ZamanCizelgesi from "./ZamanCizelgesi";
import KarsilastirmaPanel from "./KarsilastirmaPanel";
import KarsiTarafAnalizi from "./KarsiTarafAnalizi";
import SozlesmeAnalizi from "./SozlesmeAnalizi";
import TanikSorgulamaPanel from "./TanikSorgulamaPanel";

// ── Tipler ─────────────────────────────────────────────────────────────────────

interface Belge {
    id: string;
    dosya_adi: string;
    dosya_boyutu: number;
    yuklenme_tarihi: string;
}

interface Dava {
    id: string;
    ad: string;
    aciklama: string;
    olusturuldu: string;
    belge_sayisi: number;
}

interface DavaDetay extends Dava {
    belgeler: Belge[];
}

// ── Yardımcı ──────────────────────────────────────────────────────────────────

function boyutFormat(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function tarihFormat(iso: string): string {
    try {
        return new Date(iso).toLocaleDateString("tr-TR", { day: "2-digit", month: "2-digit", year: "numeric" });
    } catch {
        return iso.slice(0, 10);
    }
}

// ── Stil sabitleri ─────────────────────────────────────────────────────────────

const INP: React.CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontFamily: "Georgia, serif",
    fontSize: "0.875rem", padding: "0.6rem 0.8rem", outline: "none",
};

// ── Bileşen ────────────────────────────────────────────────────────────────────

export default function DavaKasasiSekmesi() {
    const { token } = useAuth();

    const [davalar,        setDavalar]        = useState<Dava[]>([]);
    const [aktifDava,      setAktifDava]      = useState<DavaDetay | null>(null);
    const [yukleniyor,     setYukleniyor]     = useState(false);
    const [yeniAd,         setYeniAd]         = useState("");
    const [yeniAciklama,   setYeniAciklama]   = useState("");
    const [formAcik,       setFormAcik]       = useState(false);
    const [olusturuluyor,  setOlusturuluyor]  = useState(false);
    const [dosyaYukleniyor, setDosyaYukleniyor] = useState(false);
    const [hata,           setHata]           = useState<string | null>(null);
    const [indiriliyor,    setIndiriliyor]     = useState<string | null>(null);

    // B11: indeks durumu + aktif sohbet paneli
    type IndeksDurum = "yok" | "indeksleniyor" | "hazir" | "hata";
    const [indeksDurumu,  setIndeksDurumu]   = useState<Record<string, IndeksDurum>>({});
    const [aktifSohbet,   setAktifSohbet]    = useState<string | null>(null); // belge_id

    // B12: risk analizi paneli
    const [aktifAnaliz,   setAktifAnaliz]    = useState<string | null>(null); // belge_id

    // B13: zaman çizelgesi paneli (dava seviyesi)
    const [aktifKronoloji, setAktifKronoloji] = useState<string | null>(null); // dava_id

    // B14: çapraz karşılaştırma — seçim + aktif panel
    const [karsilastirmaSecim, setKarsilastirmaSecim] = useState<string | null>(null); // belge_id (1. seçim)
    interface KarsilastirmaHedef { b1Id: string; b2Id: string }
    const [aktifKarsilastirma, setAktifKarsilastirma] = useState<KarsilastirmaHedef | null>(null);

    // B15: karşı taraf analizi paneli
    const [aktifKarsiTaraf, setAktifKarsiTaraf] = useState<string | null>(null); // belge_id

    // C20: sözleşme analizi paneli
    const [aktifSozlesme, setAktifSozlesme] = useState<string | null>(null); // belge_id

    // C24: tanık sorgulama paneli
    const [aktifSorgulama, setAktifSorgulama] = useState<string | null>(null); // belge_id

    const dosyaInputRef = useRef<HTMLInputElement>(null);

    useEffect(() => { davalariYukle(); }, []);

    // ── API fonksiyonları ──────────────────────────────────────────────────────

    async function davalariYukle() {
        setYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/kasam`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const veri = await res.json();
            setDavalar(veri.davalar ?? []);
        } finally {
            setYukleniyor(false);
        }
    }

    async function davaOlustur() {
        const ad = yeniAd.trim();
        if (!ad || olusturuluyor) return;
        setOlusturuluyor(true);
        setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/kasam`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ ad, aciklama: yeniAciklama.trim() }),
            });
            if (!res.ok) throw new Error((await res.json()).detail ?? "Hata");
            const yeni = await res.json();
            setDavalar(prev => [yeni, ...prev]);
            setYeniAd(""); setYeniAciklama(""); setFormAcik(false);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Oluşturma hatası.");
        } finally {
            setOlusturuluyor(false);
        }
    }

    async function davaSil(id: string) {
        await fetch(`${API_BASE}/api/kasam/${id}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        setDavalar(prev => prev.filter(d => d.id !== id));
        if (aktifDava?.id === id) setAktifDava(null);
    }

    async function davaAc(id: string) {
        if (aktifDava?.id === id) {
            setAktifDava(null);
            setKarsilastirmaSecim(null);
            setAktifKarsilastirma(null);
            return;
        }
        setKarsilastirmaSecim(null);
        setAktifKarsilastirma(null);
        try {
            const res = await fetch(`${API_BASE}/api/kasam/${id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            setAktifDava(await res.json());
        } catch { /* ignore */ }
    }

    async function belgeYukle(davaId: string, dosya: File) {
        setDosyaYukleniyor(true);
        setHata(null);
        try {
            const fd = new FormData();
            fd.append("dosya", dosya);
            const res = await fetch(`${API_BASE}/api/kasam/${davaId}/belge`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}` },
                body: fd,
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Yükleme hatası.");
            }
            const yeniBelge: Belge = await res.json();
            setAktifDava(prev => prev ? { ...prev, belgeler: [yeniBelge, ...prev.belgeler], belge_sayisi: prev.belge_sayisi + 1 } : prev);
            setDavalar(prev => prev.map(d => d.id === davaId ? { ...d, belge_sayisi: d.belge_sayisi + 1 } : d));
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Yükleme başarısız.");
        } finally {
            setDosyaYukleniyor(false);
            if (dosyaInputRef.current) dosyaInputRef.current.value = "";
        }
    }

    async function belgeSil(davaId: string, belgeId: string) {
        await fetch(`${API_BASE}/api/kasam/${davaId}/belge/${belgeId}`, {
            method: "DELETE", headers: { Authorization: `Bearer ${token}` },
        });
        setAktifDava(prev => prev ? { ...prev, belgeler: prev.belgeler.filter(b => b.id !== belgeId), belge_sayisi: Math.max(0, prev.belge_sayisi - 1) } : prev);
        setDavalar(prev => prev.map(d => d.id === davaId ? { ...d, belge_sayisi: Math.max(0, d.belge_sayisi - 1) } : d));
    }

    async function belgeIndir(davaId: string, belge: Belge) {
        setIndiriliyor(belge.id);
        try {
            const res = await fetch(`${API_BASE}/api/kasam/${davaId}/belge/${belge.id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) throw new Error("İndirme başarısız.");
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url; a.download = belge.dosya_adi; a.click();
            URL.revokeObjectURL(url);
        } finally {
            setIndiriliyor(null);
        }
    }

    // ── B11: İndeksleme ────────────────────────────────────────────────────────

    async function belgeIndeksle(davaId: string, belgeId: string) {
        setIndeksDurumu(prev => ({ ...prev, [belgeId]: "indeksleniyor" }));
        try {
            const res = await fetch(`${API_BASE}/api/kasam/${davaId}/belge/${belgeId}/indeksle`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) throw new Error("İndeksleme hatası.");
            setIndeksDurumu(prev => ({ ...prev, [belgeId]: "hazir" }));
        } catch {
            setIndeksDurumu(prev => ({ ...prev, [belgeId]: "hata" }));
        }
    }

    // ── Render ─────────────────────────────────────────────────────────────────

    return (
        <div style={{ maxWidth: "760px", margin: "0 auto" }}>

            {/* Başlık + Yeni Dava butonu */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.25rem" }}>
                <h2 style={{ fontSize: "1rem", fontWeight: 600, color: "var(--gold)", fontFamily: "Georgia, serif", letterSpacing: "0.05em" }}>
                    Dava Kasası
                </h2>
                <button
                    data-tur="kasam-koleksiyon"
                    onClick={() => setFormAcik(f => !f)}
                    style={{
                        padding: "0.4rem 1rem", background: formAcik ? "transparent" : "var(--blue)",
                        color: formAcik ? "var(--muted)" : "#fff",
                        border: `1px solid ${formAcik ? "var(--border)" : "var(--gold)"}`,
                        borderRadius: "6px", fontSize: "0.82rem", fontWeight: 600,
                        cursor: "pointer", fontFamily: "Georgia, serif",
                    }}
                >
                    {formAcik ? "İptal" : "+ Yeni Dava Dosyası"}
                </button>
            </div>

            {/* Yeni dava formu */}
            {formAcik && (
                <div style={{
                    background: "var(--surface)", border: "1px solid var(--border-gold)",
                    borderRadius: "8px", padding: "1.25rem", marginBottom: "1.25rem",
                }}>
                    <div style={{ marginBottom: "0.75rem" }}>
                        <label style={{ display: "block", fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: "0.35rem" }}>
                            Dava Adı
                        </label>
                        <input
                            style={INP}
                            placeholder='Örn: "Kıdem Tazminatı — Müvekkil A vs. Şirket B"'
                            value={yeniAd}
                            onChange={e => setYeniAd(e.target.value)}
                            onKeyDown={e => e.key === "Enter" && davaOlustur()}
                            autoFocus
                        />
                    </div>
                    <div style={{ marginBottom: "1rem" }}>
                        <label style={{ display: "block", fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: "0.35rem" }}>
                            Açıklama (İsteğe Bağlı)
                        </label>
                        <input
                            style={INP}
                            placeholder="Kısa açıklama…"
                            value={yeniAciklama}
                            onChange={e => setYeniAciklama(e.target.value)}
                        />
                    </div>
                    {hata && (
                        <p style={{ fontSize: "0.8rem", color: "var(--error-text)", marginBottom: "0.75rem" }}>{hata}</p>
                    )}
                    <button
                        onClick={davaOlustur}
                        disabled={!yeniAd.trim() || olusturuluyor}
                        style={{
                            padding: "0.55rem 1.25rem", background: "var(--blue)", color: "#fff",
                            border: "none", borderRadius: "6px", fontSize: "0.875rem", fontWeight: 600,
                            cursor: !yeniAd.trim() ? "not-allowed" : "pointer",
                            opacity: !yeniAd.trim() ? 0.4 : 1, fontFamily: "Georgia, serif",
                        }}
                    >
                        {olusturuluyor ? "Oluşturuluyor…" : "Dava Dosyası Oluştur"}
                    </button>
                </div>
            )}

            {/* Hata (yükleme hatası) */}
            {hata && !formAcik && (
                <div style={{ padding: "0.65rem 0.875rem", background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "6px", color: "var(--error-text)", fontSize: "0.82rem", marginBottom: "1rem" }}>
                    {hata}
                </div>
            )}

            {/* Yükleniyor */}
            {yukleniyor && (
                <p style={{ color: "var(--muted)", fontSize: "0.875rem" }}>Yükleniyor…</p>
            )}

            {/* Boş ekran */}
            {!yukleniyor && davalar.length === 0 && (
                <div style={{ textAlign: "center", padding: "4rem 0" }}>
                    <div style={{ marginBottom: "0.75rem" }}><Ikon name="klasor" size={40} /></div>
                    <p style={{ fontSize: "0.95rem", color: "var(--gold)", fontWeight: 600, marginBottom: "0.4rem" }}>Henüz dava dosyası yok</p>
                    <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                        "Yeni Dava Dosyası" ile bir dava oluşturun ve ilgili PDF belgelerini yükleyin.
                    </p>
                </div>
            )}

            {/* Dava listesi */}
            <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                {davalar.map(dava => (
                    <div key={dava.id}>
                        {/* Dava başlığı */}
                        <div
                            style={{
                                background: "var(--surface)",
                                border: `1px solid ${aktifDava?.id === dava.id ? "var(--border-gold)" : "var(--border)"}`,
                                borderRadius: aktifDava?.id === dava.id ? "8px 8px 0 0" : "8px",
                                padding: "0.875rem 1.1rem",
                                display: "flex", justifyContent: "space-between", alignItems: "center",
                                cursor: "pointer",
                            }}
                            onClick={() => davaAc(dava.id)}
                        >
                            <div style={{ flex: 1, minWidth: 0 }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                                    <span style={{ fontSize: "0.9rem", fontWeight: 600, color: "var(--text)" }}>
                                        {dava.ad}
                                    </span>
                                    <span style={{ fontSize: "0.72rem", color: "var(--muted)", whiteSpace: "nowrap" }}>
                                        {dava.belge_sayisi} belge
                                    </span>
                                </div>
                                {dava.aciklama && (
                                    <p style={{ fontSize: "0.78rem", color: "var(--muted)", marginTop: "0.2rem" }}>{dava.aciklama}</p>
                                )}
                                <p style={{ fontSize: "0.7rem", color: "var(--muted)", marginTop: "0.2rem", opacity: 0.6 }}>
                                    {tarihFormat(dava.olusturuldu)}
                                </p>
                            </div>
                            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexShrink: 0 }}>
                                <button
                                    onClick={e => {
                                        e.stopPropagation();
                                        setAktifKronoloji(aktifKronoloji === dava.id ? null : dava.id);
                                        if (aktifDava?.id !== dava.id) davaAc(dava.id);
                                    }}
                                    title="Olay kronolojisi oluştur"
                                    style={{
                                        padding: "0.2rem 0.55rem", background: aktifKronoloji === dava.id ? "var(--gold-glow)" : "transparent",
                                        border: `1px solid ${aktifKronoloji === dava.id ? "var(--border-gold)" : "var(--border)"}`,
                                        borderRadius: "4px",
                                        color: aktifKronoloji === dava.id ? "var(--gold)" : "var(--muted)",
                                        fontSize: "0.72rem", cursor: "pointer",
                                    }}
                                >
                                    <Ikon name="takvim" size={13} /> Kronoloji
                                </button>
                                <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                                    {aktifDava?.id === dava.id ? "▲" : "▼"}
                                </span>
                                <button
                                    onClick={e => { e.stopPropagation(); davaSil(dava.id); }}
                                    title="Dava dosyasını sil"
                                    style={{ background: "transparent", border: "none", color: "var(--error-text)", fontSize: "0.9rem", cursor: "pointer", padding: "0.1rem 0.3rem" }}
                                >
                                    ×
                                </button>
                            </div>
                        </div>

                        {/* Dava detayı — belgeler + yükleme */}
                        {aktifDava?.id === dava.id && (
                            <div style={{
                                background: "var(--bg)",
                                border: "1px solid var(--border-gold)",
                                borderTop: "none", borderRadius: "0 0 8px 8px",
                                padding: "1rem",
                            }}>
                                {/* B13: Zaman çizelgesi */}
                                {aktifKronoloji === dava.id && (
                                    <div style={{ marginBottom: "1rem" }}>
                                        <ZamanCizelgesi
                                            davaId={dava.id}
                                            davaAdi={dava.ad}
                                            onKapat={() => setAktifKronoloji(null)}
                                        />
                                    </div>
                                )}

                                {/* B14: Karşılaştırma paneli */}
                                {aktifKarsilastirma && (() => {
                                    const b1 = aktifDava.belgeler.find(b => b.id === aktifKarsilastirma.b1Id);
                                    const b2 = aktifDava.belgeler.find(b => b.id === aktifKarsilastirma.b2Id);
                                    if (!b1 || !b2) return null;
                                    return (
                                        <div style={{ marginBottom: "1rem" }}>
                                            <KarsilastirmaPanel
                                                davaId={dava.id}
                                                belge1Id={aktifKarsilastirma.b1Id}
                                                belge2Id={aktifKarsilastirma.b2Id}
                                                belge1Adi={b1.dosya_adi}
                                                belge2Adi={b2.dosya_adi}
                                                onKapat={() => setAktifKarsilastirma(null)}
                                            />
                                        </div>
                                    );
                                })()}

                                {/* PDF yükleme alanı */}
                                <div
                                    data-tur="kasam-belge"
                                    style={{
                                        border: "2px dashed var(--border)", borderRadius: "8px",
                                        padding: "1.25rem", textAlign: "center",
                                        marginBottom: "1rem", cursor: "pointer",
                                        transition: "border-color 0.15s",
                                    }}
                                    onClick={() => dosyaInputRef.current?.click()}
                                    onDragOver={e => { e.preventDefault(); (e.currentTarget as HTMLElement).style.borderColor = "var(--border-gold)"; }}
                                    onDragLeave={e => { (e.currentTarget as HTMLElement).style.borderColor = "var(--border)"; }}
                                    onDrop={e => {
                                        e.preventDefault();
                                        (e.currentTarget as HTMLElement).style.borderColor = "var(--border)";
                                        const dosya = e.dataTransfer.files[0];
                                        if (dosya) belgeYukle(dava.id, dosya);
                                    }}
                                >
                                    <input
                                        ref={dosyaInputRef}
                                        type="file"
                                        accept=".pdf,application/pdf"
                                        style={{ display: "none" }}
                                        onChange={e => {
                                            const dosya = e.target.files?.[0];
                                            if (dosya) belgeYukle(dava.id, dosya);
                                        }}
                                    />
                                    {dosyaYukleniyor ? (
                                        <p style={{ fontSize: "0.82rem", color: "var(--gold)" }}>Yükleniyor…</p>
                                    ) : (
                                        <>
                                            <p style={{ marginBottom: "0.3rem" }}><Ikon name="belge" size={24} /></p>
                                            <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                                                PDF'yi sürükleyip bırakın veya <span style={{ color: "var(--gold)", cursor: "pointer" }}>dosya seçin</span>
                                            </p>
                                        </>
                                    )}
                                </div>

                                {/* Belge listesi */}
                                {aktifDava.belgeler.length === 0 ? (
                                    <p style={{ fontSize: "0.8rem", color: "var(--muted)", textAlign: "center", padding: "0.5rem 0" }}>
                                        Henüz belge yüklenmedi.
                                    </p>
                                ) : (
                                    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                                        {aktifDava.belgeler.map(b => (
                                            <div key={b.id}>
                                            <div
                                                style={{
                                                    display: "flex", alignItems: "center", justifyContent: "space-between",
                                                    gap: "0.75rem", padding: "0.65rem 0.875rem",
                                                    background: "var(--surface)", border: "1px solid var(--border)",
                                                    borderRadius: (aktifSohbet === b.id || aktifAnaliz === b.id || aktifKarsiTaraf === b.id || aktifSozlesme === b.id || aktifSorgulama === b.id) ? "6px 6px 0 0" : "6px",
                                                }}
                                            >
                                                <div style={{ flex: 1, minWidth: 0 }}>
                                                    <p style={{ fontSize: "0.82rem", color: "var(--text)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                                        <Ikon name="belge" size={13} /> {b.dosya_adi}
                                                    </p>
                                                    <p style={{ fontSize: "0.7rem", color: "var(--muted)", marginTop: "0.15rem" }}>
                                                        {boyutFormat(b.dosya_boyutu)} · {tarihFormat(b.yuklenme_tarihi)}
                                                    </p>
                                                </div>
                                                <div style={{ display: "flex", gap: "0.4rem", flexShrink: 0 }}>
                                                    {/* B11: İndeksle / Soru Sor */}
                                                    {(() => {
                                                        const durum = indeksDurumu[b.id] ?? "yok";
                                                        if (durum === "indeksleniyor") return (
                                                            <span style={{ fontSize: "0.72rem", color: "var(--muted)", padding: "0.25rem 0" }}>İndeksleniyor…</span>
                                                        );
                                                        if (durum === "hazir") return (
                                                            <button
                                                                onClick={() => setAktifSohbet(aktifSohbet === b.id ? null : b.id)}
                                                                style={{
                                                                    padding: "0.25rem 0.6rem", background: aktifSohbet === b.id ? "var(--gold-glow)" : "transparent",
                                                                    border: `1px solid ${aktifSohbet === b.id ? "var(--border-gold)" : "var(--border)"}`,
                                                                    borderRadius: "4px", color: aktifSohbet === b.id ? "var(--gold)" : "var(--muted)",
                                                                    fontSize: "0.72rem", cursor: "pointer",
                                                                }}
                                                            >
                                                                {aktifSohbet === b.id ? <><Ikon name="x" size={13} /> Kapat</> : <><Ikon name="sohbet" size={13} /> Soru Sor</>}
                                                            </button>
                                                        );
                                                        return (
                                                            <button
                                                                onClick={() => belgeIndeksle(dava.id, b.id)}
                                                                title="Belgeye soru sorabilmek için indeksle"
                                                                style={{
                                                                    padding: "0.25rem 0.6rem", background: "transparent",
                                                                    border: `1px solid ${durum === "hata" ? "var(--error-text)" : "var(--border)"}`,
                                                                    borderRadius: "4px",
                                                                    color: durum === "hata" ? "var(--error-text)" : "var(--muted)",
                                                                    fontSize: "0.72rem", cursor: "pointer",
                                                                }}
                                                            >
                                                                {durum === "hata" ? <><Ikon name="warn" size={12} /> Tekrar Dene</> : "İndeksle"}
                                                            </button>
                                                        );
                                                    })()}

                                                    {/* B14: Karşılaştır */}
                                                    <button
                                                        onClick={() => {
                                                            if (karsilastirmaSecim === b.id) {
                                                                setKarsilastirmaSecim(null);
                                                            } else if (karsilastirmaSecim && karsilastirmaSecim !== b.id) {
                                                                setAktifKarsilastirma({ b1Id: karsilastirmaSecim, b2Id: b.id });
                                                                setKarsilastirmaSecim(null);
                                                            } else {
                                                                setKarsilastirmaSecim(b.id);
                                                                setAktifKarsilastirma(null);
                                                            }
                                                        }}
                                                        title={karsilastirmaSecim && karsilastirmaSecim !== b.id ? "Bu belgeyle karşılaştır" : "Karşılaştırmak için seç"}
                                                        style={{
                                                            padding: "0.25rem 0.6rem", background: karsilastirmaSecim === b.id ? "var(--warn-bg)" : "transparent",
                                                            border: `1px solid ${karsilastirmaSecim === b.id ? "var(--warn)" : karsilastirmaSecim ? "var(--border-gold)" : "var(--border)"}`,
                                                            borderRadius: "4px",
                                                            color: karsilastirmaSecim === b.id ? "var(--warn)" : karsilastirmaSecim ? "var(--gold)" : "var(--muted)",
                                                            fontSize: "0.72rem", cursor: "pointer",
                                                        }}
                                                    >
                                                        {karsilastirmaSecim === b.id ? <><Ikon name="x" size={13} /> Seçildi</> : karsilastirmaSecim ? <><Ikon name="terazi" size={13} /> Bununla</> : <Ikon name="terazi" size={13} />}
                                                    </button>

                                                    {/* B12: Analiz Et */}
                                                    <button
                                                        onClick={() => setAktifAnaliz(aktifAnaliz === b.id ? null : b.id)}
                                                        title="Risk tablosu oluştur"
                                                        style={{
                                                            padding: "0.25rem 0.6rem", background: aktifAnaliz === b.id ? "var(--gold-glow)" : "transparent",
                                                            border: `1px solid ${aktifAnaliz === b.id ? "var(--border-gold)" : "var(--border)"}`,
                                                            borderRadius: "4px",
                                                            color: aktifAnaliz === b.id ? "var(--gold)" : "var(--muted)",
                                                            fontSize: "0.72rem", cursor: "pointer",
                                                        }}
                                                    >
                                                        {aktifAnaliz === b.id ? <><Ikon name="x" size={13} /> Analiz</> : <><Ikon name="grafik" size={13} /> Analiz</>}
                                                    </button>

                                                    {/* B15: Karşı Taraf */}
                                                    <button
                                                        onClick={() => setAktifKarsiTaraf(aktifKarsiTaraf === b.id ? null : b.id)}
                                                        title="Karşı taraf dilekçesi olarak analiz et"
                                                        style={{
                                                            padding: "0.25rem 0.6rem", background: aktifKarsiTaraf === b.id ? "var(--error-bg)" : "transparent",
                                                            border: `1px solid ${aktifKarsiTaraf === b.id ? "var(--error-text)" : "var(--border)"}`,
                                                            borderRadius: "4px",
                                                            color: aktifKarsiTaraf === b.id ? "var(--error-text)" : "var(--muted)",
                                                            fontSize: "0.72rem", cursor: "pointer",
                                                        }}
                                                    >
                                                        {aktifKarsiTaraf === b.id ? <><Ikon name="x" size={13} /> Karşı</> : <><Ikon name="bilgi" size={13} /> Karşı</>}
                                                    </button>

                                                    {/* C20: Sözleşme Analizi */}
                                                    <button
                                                        onClick={() => setAktifSozlesme(aktifSozlesme === b.id ? null : b.id)}
                                                        title="Sözleşmeyi haksız maddeler açısından analiz et"
                                                        style={{
                                                            padding: "0.25rem 0.6rem", background: aktifSozlesme === b.id ? "var(--blue-glow)" : "transparent",
                                                            border: `1px solid ${aktifSozlesme === b.id ? "var(--blue)" : "var(--border)"}`,
                                                            borderRadius: "4px",
                                                            color: aktifSozlesme === b.id ? "var(--blue)" : "var(--muted)",
                                                            fontSize: "0.72rem", cursor: "pointer",
                                                        }}
                                                    >
                                                        {aktifSozlesme === b.id ? <><Ikon name="x" size={13} /> Sözleşme</> : <><Ikon name="liste" size={13} /> Sözleşme</>}
                                                    </button>

                                                    {/* C24: Tanık Sorgulama */}
                                                    <button
                                                        onClick={() => setAktifSorgulama(aktifSorgulama === b.id ? null : b.id)}
                                                        title="Tanık sorgu soruları ve itiraz yanıtları hazırla"
                                                        style={{
                                                            padding: "0.25rem 0.6rem", background: aktifSorgulama === b.id ? "var(--purple-bg)" : "transparent",
                                                            border: `1px solid ${aktifSorgulama === b.id ? "var(--purple)" : "var(--border)"}`,
                                                            borderRadius: "4px",
                                                            color: aktifSorgulama === b.id ? "var(--purple)" : "var(--muted)",
                                                            fontSize: "0.72rem", cursor: "pointer",
                                                        }}
                                                    >
                                                        {aktifSorgulama === b.id ? <><Ikon name="x" size={13} /> Sorgu</> : <><Ikon name="hedef" size={13} /> Sorgu</>}
                                                    </button>

                                                    <button
                                                        onClick={() => belgeIndir(dava.id, b)}
                                                        disabled={indiriliyor === b.id}
                                                        title="İndir"
                                                        style={{
                                                            padding: "0.25rem 0.6rem", background: "transparent",
                                                            border: "1px solid var(--border)", borderRadius: "4px",
                                                            color: "var(--muted)", fontSize: "0.75rem", cursor: "pointer",
                                                            opacity: indiriliyor === b.id ? 0.5 : 1,
                                                        }}
                                                    >
                                                        {indiriliyor === b.id ? "…" : "↓"}
                                                    </button>
                                                    <button
                                                        onClick={() => belgeSil(dava.id, b.id)}
                                                        title="Sil"
                                                        style={{
                                                            padding: "0.25rem 0.4rem", background: "transparent",
                                                            border: "1px solid transparent", borderRadius: "4px",
                                                            color: "var(--error-text)", fontSize: "0.82rem", cursor: "pointer",
                                                        }}
                                                    >
                                                        ×
                                                    </button>
                                                </div>
                                            </div>

                                            {/* B11: Sohbet paneli */}
                                            {aktifSohbet === b.id && (
                                                <div data-tur="kasam-sohbet">
                                                    <BelgeSohbetPanel
                                                        davaId={dava.id}
                                                        belge={b}
                                                        onKapat={() => setAktifSohbet(null)}
                                                    />
                                                </div>
                                            )}

                                            {/* B12: Risk tablosu */}
                                            {aktifAnaliz === b.id && (
                                                <RiskTablosu
                                                    davaId={dava.id}
                                                    belgeId={b.id}
                                                    belgeAdi={b.dosya_adi}
                                                    onKapat={() => setAktifAnaliz(null)}
                                                />
                                            )}

                                            {/* B15: Karşı taraf analizi */}
                                            {aktifKarsiTaraf === b.id && (
                                                <KarsiTarafAnalizi
                                                    davaId={dava.id}
                                                    belgeId={b.id}
                                                    belgeAdi={b.dosya_adi}
                                                    onKapat={() => setAktifKarsiTaraf(null)}
                                                />
                                            )}

                                            {/* C20: Sözleşme analizi */}
                                            {aktifSozlesme === b.id && (
                                                <SozlesmeAnalizi
                                                    davaId={dava.id}
                                                    belgeId={b.id}
                                                    belgeAdi={b.dosya_adi}
                                                    onKapat={() => setAktifSozlesme(null)}
                                                />
                                            )}

                                            {/* C24: Tanık sorgulama */}
                                            {aktifSorgulama === b.id && (
                                                <TanikSorgulamaPanel
                                                    davaId={dava.id}
                                                    belgeId={b.id}
                                                    belgeAdi={b.dosya_adi}
                                                    onKapat={() => setAktifSorgulama(null)}
                                                />
                                            )}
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
    );
}
