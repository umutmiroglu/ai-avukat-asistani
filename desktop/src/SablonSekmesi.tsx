/**
 * SablonSekmesi.tsx — C18+C19: Parametrik Belge & Form Tabanlı Dilekçe Üretimi
 *
 * Şablon seç → forma doldur → LLM üretir → düzenle / kopyala / indir.
 */
import { useState } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import LegalTextRenderer from "./LegalTextRenderer";
import { Ikon } from "./icons";

// ── Şablon tanımları ───────────────────────────────────────────────────────────

interface Alan { key: string; label: string; zorunlu: boolean; rows?: number; placeholder?: string }
interface Sablon { tur: string; baslik: string; aciklama: string; ikon: string; alanlar: Alan[] }

const SABLONLAR: Sablon[] = [
    {
        tur: "ihtarname", baslik: "İhtarname", ikon: "mektup",
        aciklama: "Borç, sözleşme ihlali veya herhangi bir konuda noter kanalıyla ihtar",
        alanlar: [
            { key: "gonderici",   label: "Gönderen Taraf",      zorunlu: true,  placeholder: "Ad Soyad / Şirket Adı" },
            { key: "alici",       label: "Alıcı Taraf",         zorunlu: true,  placeholder: "Ad Soyad / Şirket Adı" },
            { key: "konu",        label: "İhtarın Konusu",      zorunlu: true,  placeholder: "Ödenmemiş kira bedeli / sözleşme ihlali…" },
            { key: "olay",        label: "Olayın Özeti",        zorunlu: true,  rows: 4, placeholder: "Yaşanan olay ve hukuki dayanağı…" },
            { key: "talep",       label: "Talep ve Süre",       zorunlu: true,  placeholder: "7 gün içinde ödeme yapılması talep edilmektedir." },
            { key: "tarih",       label: "Tarih",               zorunlu: false, placeholder: "16.05.2026" },
        ],
    },
    {
        tur: "kira_sozlesmesi", baslik: "Kira Sözleşmesi", ikon: "ev",
        aciklama: "TBK m.299 vd. uyumlu konut veya iş yeri kira sözleşmesi",
        alanlar: [
            { key: "kiraci",      label: "Kiracı",              zorunlu: true,  placeholder: "Ad Soyad / Şirket" },
            { key: "kiralayan",   label: "Kiralayan (Ev Sahibi)", zorunlu: true, placeholder: "Ad Soyad / Şirket" },
            { key: "adres",       label: "Kira Konusu Adres",   zorunlu: true,  placeholder: "Tam adres" },
            { key: "kira_bedeli", label: "Aylık Kira Bedeli",   zorunlu: true,  placeholder: "5.000 TRY" },
            { key: "baslangic",   label: "Başlangıç Tarihi",    zorunlu: true,  placeholder: "01.06.2026" },
            { key: "sure",        label: "Sözleşme Süresi",     zorunlu: true,  placeholder: "1 yıl" },
            { key: "depozito",    label: "Depozito",            zorunlu: false, placeholder: "10.000 TRY (2 aylık kira)" },
            { key: "ozel",        label: "Özel Koşullar",       zorunlu: false, rows: 3, placeholder: "Evcil hayvan, tadilat, ortak gider vb." },
        ],
    },
    {
        tur: "hizmet_sozlesmesi", baslik: "Hizmet Sözleşmesi", ikon: "elsikisma",
        aciklama: "Serbest meslek / danışmanlık / proje bazlı hizmet sözleşmesi",
        alanlar: [
            { key: "hizmet_alan", label: "Hizmet Alan Taraf",   zorunlu: true,  placeholder: "Ad Soyad / Şirket" },
            { key: "hizmet_veren",label: "Hizmet Veren Taraf",  zorunlu: true,  placeholder: "Ad Soyad / Şirket" },
            { key: "kapsam",      label: "Hizmet Kapsamı",      zorunlu: true,  rows: 3, placeholder: "Yapılacak işin detaylı tanımı" },
            { key: "ucret",       label: "Ücret",               zorunlu: true,  placeholder: "15.000 TRY / ay" },
            { key: "sure",        label: "Sözleşme Süresi",     zorunlu: true,  placeholder: "6 ay / belirsiz" },
            { key: "odeme",       label: "Ödeme Koşulları",     zorunlu: false, placeholder: "Her ayın 1'inde" },
            { key: "gizlilik",    label: "Gizlilik Hükmü",      zorunlu: false, placeholder: "Evet / Hayır / Detay" },
        ],
    },
    {
        tur: "gizlilik_sozlesmesi", baslik: "Gizlilik (NDA)", ikon: "kilit",
        aciklama: "Karşılıklı veya tek taraflı gizlilik sözleşmesi",
        alanlar: [
            { key: "taraf1",      label: "1. Taraf",            zorunlu: true,  placeholder: "Ad Soyad / Şirket" },
            { key: "taraf2",      label: "2. Taraf",            zorunlu: true,  placeholder: "Ad Soyad / Şirket" },
            { key: "konu",        label: "Gizli Bilginin Konusu", zorunlu: true, rows: 2, placeholder: "İş planı, kaynak kod, müşteri listesi…" },
            { key: "sure",        label: "Gizlilik Süresi",     zorunlu: true,  placeholder: "3 yıl" },
            { key: "yon",         label: "Yön",                 zorunlu: false, placeholder: "Karşılıklı / Tek taraflı (taraf1 → taraf2)" },
            { key: "yaptirim",    label: "İhlal Yaptırımı",     zorunlu: false, placeholder: "Cezai şart miktarı / tazminat" },
        ],
    },
    {
        tur: "is_sozlesmesi", baslik: "İş Sözleşmesi", ikon: "canta",
        aciklama: "4857 sayılı İş Kanunu uyumlu belirsiz veya belirli süreli iş sözleşmesi",
        alanlar: [
            { key: "isci",        label: "İşçi",                zorunlu: true,  placeholder: "Ad Soyad, TC No" },
            { key: "isveren",     label: "İşveren",             zorunlu: true,  placeholder: "Şirket adı, vergi no" },
            { key: "gorev",       label: "Görev / Unvan",       zorunlu: true,  placeholder: "Yazılım Geliştirici" },
            { key: "ucret",       label: "Aylık Ücret",         zorunlu: true,  placeholder: "25.000 TRY brüt" },
            { key: "baslangic",   label: "İşe Başlama Tarihi",  zorunlu: true,  placeholder: "01.06.2026" },
            { key: "sure",        label: "Süre",                zorunlu: false, placeholder: "Belirsiz süreli / 1 yıl belirli süreli" },
            { key: "calisma",     label: "Çalışma Saatleri",    zorunlu: false, placeholder: "Haftalık 45 saat, Pzt–Cuma 09:00–18:00" },
        ],
    },
    {
        tur: "tazminat_dilekce", baslik: "Tazminat Dilekçesi", ikon: "terazi",
        aciklama: "Maddi/manevi tazminat talebiyle mahkemeye sunulacak dilekçe taslağı",
        alanlar: [
            { key: "davaci",      label: "Davacı",              zorunlu: true,  placeholder: "Ad Soyad, adres" },
            { key: "davali",      label: "Davalı",              zorunlu: true,  placeholder: "Ad Soyad / Şirket, adres" },
            { key: "mahkeme",     label: "Yetkili Mahkeme",     zorunlu: false, placeholder: "Ankara X. Asliye Hukuk Mahkemesi" },
            { key: "olay",        label: "Olayın Özeti",        zorunlu: true,  rows: 4, placeholder: "Zarar doğuran olay ve hukuki gerekçe" },
            { key: "zarar",       label: "Talep Edilen Tazminat", zorunlu: true, placeholder: "50.000 TRY maddi + 25.000 TRY manevi" },
            { key: "deliller",    label: "Deliller",            zorunlu: false, rows: 2, placeholder: "Fatura, tanık, bilirkişi, fotoğraf…" },
        ],
    },
    {
        tur: "genel_dilekce", baslik: "Genel Dilekçe", ikon: "belge",
        aciklama: "Herhangi bir makama / kuruma sunulacak serbest biçimli dilekçe",
        alanlar: [
            { key: "hitap",       label: "Hitap",               zorunlu: true,  placeholder: "Sayın Valiliğe / Müdürlüğe…" },
            { key: "dilekce_sahibi", label: "Dilekçe Sahibi",  zorunlu: true,  placeholder: "Ad Soyad, adres, telefon" },
            { key: "konu",        label: "Konu",                zorunlu: true,  placeholder: "Başvurunun konusu" },
            { key: "aciklama",    label: "Açıklama",            zorunlu: true,  rows: 5, placeholder: "Talep edilen işlem ve gerekçesi" },
            { key: "tarih",       label: "Tarih",               zorunlu: false, placeholder: "16.05.2026" },
        ],
    },
];

// ── Stiller ───────────────────────────────────────────────────────────────────

const INP: React.CSSProperties = {
    width: "100%", background: "var(--surface)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontFamily: "Georgia, serif",
    fontSize: "0.875rem", padding: "0.6rem 0.8rem", outline: "none", resize: "vertical",
};

// ── Bileşen ────────────────────────────────────────────────────────────────────

export default function SablonSekmesi() {
    const { token } = useAuth();

    const [aktifSablon, setAktifSablon] = useState<Sablon | null>(null);
    const [alanlar,     setAlanlar]     = useState<Record<string, string>>({});
    const [uretiliyor,  setUretiliyor]  = useState(false);
    const [sonuc,       setSonuc]       = useState<string | null>(null);
    const [hata,        setHata]        = useState<string | null>(null);
    const [editMod,     setEditMod]     = useState(false);
    const [duzenleme,   setDuzenleme]   = useState("");
    const [kopyalandi,  setKopyalandi]  = useState(false);

    function sablon_sec(s: Sablon) {
        setAktifSablon(s);
        setAlanlar({});
        setSonuc(null);
        setHata(null);
        setEditMod(false);
    }

    function geri() {
        setAktifSablon(null);
        setSonuc(null);
        setHata(null);
        setEditMod(false);
    }

    function gosterilen(): string {
        return editMod ? duzenleme : (sonuc ?? "");
    }

    async function kopyala() {
        try {
            await navigator.clipboard.writeText(gosterilen());
            setKopyalandi(true);
            setTimeout(() => setKopyalandi(false), 1800);
        } catch { /* ignore */ }
    }

    async function uret() {
        if (!aktifSablon || uretiliyor) return;
        // Zorunlu alan kontrolü
        const eksik = aktifSablon.alanlar.filter(a => a.zorunlu && !alanlar[a.key]?.trim());
        if (eksik.length > 0) {
            setHata(`Zorunlu alanlar: ${eksik.map(a => a.label).join(", ")}`);
            return;
        }
        setUretiliyor(true);
        setHata(null);
        setSonuc(null);
        try {
            const res = await fetch(`${API_BASE}/api/sablon/uret`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ sablon_turu: aktifSablon.tur, alanlar }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Üretim hatası.");
            }
            const { metin } = await res.json();
            setSonuc(metin);
            setDuzenleme(metin);
            setEditMod(false);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setUretiliyor(false);
        }
    }

    // ── Şablon seçim ekranı ──────────────────────────────────────────────────

    if (!aktifSablon) {
        return (
            <div style={{ maxWidth: "800px", margin: "0 auto" }}>
                <h2 style={{ fontSize: "1rem", fontWeight: 600, color: "var(--gold)", fontFamily: "Georgia, serif", letterSpacing: "0.05em", marginBottom: "0.4rem" }}>
                    Şablon & Belge Üreticisi
                </h2>
                <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1.5rem" }}>
                    Şablon seçin, formu doldurun — Jussi belgeyi saniyeler içinde üretir.
                </p>
                <div data-tur="sablon-sec" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: "0.875rem" }}>
                    {SABLONLAR.map(s => (
                        <div
                            key={s.tur}
                            onClick={() => sablon_sec(s)}
                            style={{
                                background: "var(--surface)", border: "1px solid var(--border)",
                                borderRadius: "8px", padding: "1.1rem 1.25rem",
                                cursor: "pointer", transition: "border-color 0.15s, background 0.15s",
                            }}
                            onMouseEnter={e => { (e.currentTarget as HTMLElement).style.borderColor = "var(--border-gold)"; (e.currentTarget as HTMLElement).style.background = "var(--gold-glow)"; }}
                            onMouseLeave={e => { (e.currentTarget as HTMLElement).style.borderColor = "var(--border)"; (e.currentTarget as HTMLElement).style.background = "var(--surface)"; }}
                        >
                            <div style={{ marginBottom: "0.5rem", color: "var(--gold)" }}><Ikon name={s.ikon} size={26} /></div>
                            <p style={{ fontSize: "0.9rem", fontWeight: 600, color: "var(--text)", marginBottom: "0.3rem" }}>{s.baslik}</p>
                            <p style={{ fontSize: "0.75rem", color: "var(--muted)", lineHeight: 1.45 }}>{s.aciklama}</p>
                        </div>
                    ))}
                </div>
            </div>
        );
    }

    // ── Form ekranı ──────────────────────────────────────────────────────────

    if (!sonuc) {
        return (
            <div data-tur="sablon-form" style={{ maxWidth: "680px", margin: "0 auto" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.5rem" }}>
                    <button
                        onClick={geri}
                        style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.1rem", cursor: "pointer", padding: 0, lineHeight: 1 }}
                        title="Şablon seçimine dön"
                    >
                        ←
                    </button>
                    <span style={{ color: "var(--gold)", display: "inline-flex" }}><Ikon name={aktifSablon.ikon} size={21} /></span>
                    <h2 style={{ fontSize: "1rem", fontWeight: 600, color: "var(--gold)", fontFamily: "Georgia, serif" }}>
                        {aktifSablon.baslik}
                    </h2>
                </div>

                {aktifSablon.alanlar.map(a => (
                    <div key={a.key} style={{ marginBottom: "0.875rem" }}>
                        <label style={{ display: "block", fontSize: "0.7rem", color: a.zorunlu ? "var(--gold)" : "var(--muted)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: "0.3rem" }}>
                            {a.label}{a.zorunlu && <span style={{ color: "var(--error-text)", marginLeft: "0.25rem" }}>*</span>}
                        </label>
                        <textarea
                            rows={a.rows ?? 1}
                            style={{ ...INP, height: a.rows ? undefined : "2.4rem", minHeight: a.rows ? "60px" : undefined }}
                            placeholder={a.placeholder ?? ""}
                            value={alanlar[a.key] ?? ""}
                            onChange={e => setAlanlar(prev => ({ ...prev, [a.key]: e.target.value }))}
                        />
                    </div>
                ))}

                {hata && (
                    <p style={{ fontSize: "0.8rem", color: "var(--error-text)", marginBottom: "0.75rem" }}>{hata}</p>
                )}

                <button
                    onClick={uret}
                    disabled={uretiliyor}
                    style={{
                        padding: "0.65rem 1.5rem", background: "var(--blue)", color: "#fff",
                        border: "none", borderRadius: "6px", fontSize: "0.875rem", fontWeight: 700,
                        cursor: uretiliyor ? "not-allowed" : "pointer",
                        opacity: uretiliyor ? 0.7 : 1, fontFamily: "Georgia, serif",
                    }}
                >
                    {uretiliyor ? "Üretiliyor… (30–60 sn)" : <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}><Ikon name={aktifSablon.ikon} size={15} /> Belge Oluştur</span>}
                </button>
            </div>
        );
    }

    // ── Sonuç ekranı ─────────────────────────────────────────────────────────

    return (
        <div style={{ maxWidth: "860px", margin: "0 auto" }}>
            {/* Başlık bar */}
            <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1rem" }}>
                <button
                    onClick={geri}
                    style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.1rem", cursor: "pointer", padding: 0 }}
                >
                    ←
                </button>
                <span style={{ color: "var(--gold)", display: "inline-flex" }}><Ikon name={aktifSablon.ikon} size={18} /></span>
                <span style={{ fontSize: "0.95rem", fontWeight: 600, color: "var(--text)", fontFamily: "Georgia, serif", flex: 1 }}>
                    {aktifSablon.baslik}
                </span>
                <button onClick={kopyala} style={{ padding: "0.3rem 0.7rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: kopyalandi ? "var(--success)" : "var(--muted)", fontSize: "0.75rem", cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
                    {kopyalandi ? <><Ikon name="check" size={13} /> Kopyalandı</> : <><Ikon name="liste" size={13} /> Kopyala</>}
                </button>
                <button
                    onClick={() => { setEditMod(m => !m); if (!editMod) setDuzenleme(sonuc); }}
                    style={{ padding: "0.3rem 0.7rem", background: editMod ? "var(--gold-glow)" : "transparent", border: `1px solid ${editMod ? "var(--border-gold)" : "var(--border)"}`, borderRadius: "4px", color: editMod ? "var(--gold)" : "var(--muted)", fontSize: "0.75rem", cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "0.3rem" }}
                >
                    {editMod ? <><Ikon name="goz" size={13} /> Önizle</> : <><Ikon name="kalem" size={13} /> Düzenle</>}
                </button>
                <button
                    onClick={() => { setSonuc(null); setEditMod(false); }}
                    style={{ padding: "0.3rem 0.7rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: "var(--muted)", fontSize: "0.75rem", cursor: "pointer" }}
                >
                    Formu Değiştir
                </button>
            </div>

            {/* İçerik */}
            <div style={{
                background: "var(--surface)",
                border: `1px solid ${editMod ? "var(--border-gold)" : "var(--border)"}`,
                borderRadius: "8px",
                padding: editMod ? 0 : "1.5rem",
                minHeight: "380px",
            }}>
                {editMod ? (
                    <textarea
                        value={duzenleme}
                        onChange={e => setDuzenleme(e.target.value)}
                        style={{ width: "100%", minHeight: "460px", padding: "1.5rem", background: "transparent", border: "none", color: "var(--text)", fontFamily: "Georgia, serif", fontSize: "0.875rem", lineHeight: 1.7, resize: "vertical", outline: "none", boxSizing: "border-box" }}
                        spellCheck={false}
                        autoFocus
                    />
                ) : (
                    <LegalTextRenderer text={gosterilen()} />
                )}
            </div>

            {/* Disclaimer */}
            <p style={{
                marginTop: "0.75rem",
                fontSize: "0.72rem",
                color: "var(--muted)",
                lineHeight: 1.5,
                borderTop: "1px solid var(--border)",
                paddingTop: "0.6rem",
            }}>
                <Ikon name="warn" size={13} /> Bu taslak hukuki tavsiye niteliği taşımamaktadır. Mahkemeye sunulmadan önce bir avukat tarafından incelenmesi zorunludur.
            </p>
        </div>
    );
}
