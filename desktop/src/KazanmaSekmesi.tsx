/**
 * KazanmaSekmesi.tsx — A1: Kazanma Olasılığı Analizi
 *
 * 1. Dava özeti + dava türü + delil durumu gir
 * 2. Pipeline başlat (ARQ + R1→Sonnet)
 * 3. Skor dairesi + güven aralığı + kritik faktörler + içtihat listesi
 * 4. Dava bitince gerçek sonucu gir → model doğruluğu takibi
 */
import { useEffect, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

// ── Tipler ──────────────────────────────────────────────────────────────────

interface KritikFaktor {
    faktor: string;
    etki: "pozitif" | "negatif";
    agirlik: number;
}

interface IctihatRef {
    karar_no:  string;
    mahkeme:   string;
    benzerlik: number;
    ozet:      string;
}

interface KazanmaAnaliz {
    kazanma_olasiligi:    number;
    guven_araligi_alt:    number;
    guven_araligi_ust:    number;
    kritik_faktorler:     KritikFaktor[];
    risk_faktorleri:      string[];
    ictihat_referanslari: IctihatRef[];
    strateji_onerisi:     string;
    genel_degerlendirme:  string;
}

interface TahminKayit {
    id:                   string;
    dava_ozeti:           string;
    dava_turu:            string;
    kazanma_olasiligi:    number;
    guven_araligi_alt:    number;
    guven_araligi_ust:    number;
    gercek_sonuc:         string;
    tahmin_dogru:         number | null;
    tarih:                string;
}

// ── Yardımcı ────────────────────────────────────────────────────────────────

const INP: React.CSSProperties = {
    width: "100%", background: "var(--bg)", border: "1px solid var(--border)",
    borderRadius: "6px", color: "var(--text)", fontSize: "0.875rem",
    padding: "0.55rem 0.75rem", outline: "none", boxSizing: "border-box",
};

function skorRengi(skor: number): string {
    if (skor >= 70) return "var(--success)";
    if (skor >= 50) return "var(--warn)";
    return "var(--error-text)";
}

function skorEtiket(skor: number): string {
    if (skor >= 70) return "Lehine";
    if (skor >= 50) return "Belirsiz";
    return "Aleyhine";
}

function SkorDairesi({ skor, alt, ust }: { skor: number; alt: number; ust: number }) {
    const renk   = skorRengi(skor);
    const etiket = skorEtiket(skor);
    const r = 52;
    const cevre = 2 * Math.PI * r;
    const dolu  = (skor / 100) * cevre;

    return (
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "0.4rem" }}>
            <div style={{ position: "relative", width: 130, height: 130 }}>
                <svg width={130} height={130} style={{ transform: "rotate(-90deg)" }}>
                    <circle cx={65} cy={65} r={r} fill="none" stroke="var(--border)" strokeWidth={10} />
                    <circle
                        cx={65} cy={65} r={r} fill="none"
                        stroke={renk} strokeWidth={10}
                        strokeDasharray={`${dolu} ${cevre - dolu}`}
                        strokeLinecap="round"
                        style={{ transition: "stroke-dasharray 0.6s ease" }}
                    />
                </svg>
                <div style={{
                    position: "absolute", inset: 0,
                    display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
                }}>
                    <span style={{ fontSize: "1.9rem", fontWeight: 700, color: renk, lineHeight: 1 }}>
                        {skor}%
                    </span>
                    <span style={{ fontSize: "0.7rem", color: "var(--muted)", marginTop: "0.1rem" }}>
                        {etiket}
                    </span>
                </div>
            </div>
            <p style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                Güven aralığı: %{alt} – %{ust}
            </p>
        </div>
    );
}

// ── Ana Bileşen ──────────────────────────────────────────────────────────────

const KAZANMA_ACIKLAMALAR: Record<"analiz" | "gecmis", string> = {
    analiz: "Dava bilgilerini gir, kazanma olasılığını ve belirleyici faktörleri yapay zeka ile analiz et",
    gecmis: "Geçmiş tahminleri ve model doğruluk istatistiklerini incele, gerçek sonuçları kaydet",
};

export default function KazanmaSekmesi() {
    const { goster } = useModulBanner();
    const { token } = useAuth();

    // Form
    const [davaOzeti, setDavaOzeti] = useState("");
    const [davaTuru,  setDavaTuru]  = useState("");
    const [deliller,  setDeliller]  = useState("");
    const [ekBilgi,   setEkBilgi]   = useState("");

    // Pipeline
    const [yukleniyor,  setYukleniyor]  = useState(false);
    const [analiz,      setAnaliz]      = useState<KazanmaAnaliz | null>(null);
    const [kaydedildi,  setKaydedildi]  = useState(false);

    const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/kazanma/sonuc",
        { interval: 2000, headers: { Authorization: `Bearer ${token}` } }
    );

    // Geçmiş
    const [gecmis,      setGecmis]      = useState<TahminKayit[]>([]);
    const [dogruluk,    setDogruluk]    = useState<{ toplam: number; dogru: number; oran: number | null } | null>(null);
    const [aktifSekme,  setAktifSekme]  = useState<"analiz" | "gecmis">("analiz");

    // Gerçek sonuç
    const [seciliTahmin,   setSeciliTahmin]   = useState<string | null>(null);
    const [gercekSonuc,    setGercekSonuc]    = useState("kazandi");
    const [sonucYukleniyor, setSonucYukleniyor] = useState(false);

    useEffect(() => {
        if (aktifSekme === "gecmis") gecmisYukle();
    }, [aktifSekme]);

    // jobState değiştiğinde analiz ve hata güncelle
    useEffect(() => {
        if (jobState.durum === "tamamlandi" && jobState.sonuc) {
            try {
                setAnaliz(JSON.parse(jobState.sonuc) as KazanmaAnaliz);
            } catch { /* parse hatası — ham sonuç gösterilemez */ }
            setYukleniyor(false);
        } else if (jobState.durum === "hata") {
            setYukleniyor(false);
        }
    }, [jobState.durum, jobState.sonuc]);

    async function analizBaslat() {
        if (!davaOzeti.trim() || yukleniyor) return;
        setYukleniyor(true); setAnaliz(null); setKaydedildi(false);
        jobSifirla();
        try {
            const res = await fetch(`${API_BASE}/api/kazanma/analiz`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ dava_ozeti: davaOzeti, dava_turu: davaTuru, deliller, ek_bilgi: ekBilgi }),
            });
            if (!res.ok) throw new Error((await res.json()).detail ?? "Başlatılamadı.");
            const { job_id } = await res.json();
            jobBaslat(job_id);
        } catch (e) {
            jobSifirla();
            setYukleniyor(false);
        }
    }

    async function analizKaydet() {
        if (!analiz || kaydedildi) return;
        await fetch(`${API_BASE}/api/kazanma/kaydet`, {
            method:  "POST",
            headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
            body:    JSON.stringify({ dava_ozeti: davaOzeti, dava_turu: davaTuru, analiz }),
        });
        setKaydedildi(true);
        gecmisYukle();
    }

    async function gecmisYukle() {
        const [gRes, dRes] = await Promise.all([
            fetch(`${API_BASE}/api/kazanma/gecmis`,   { headers: { Authorization: `Bearer ${token}` } }),
            fetch(`${API_BASE}/api/kazanma/dogruluk`, { headers: { Authorization: `Bearer ${token}` } }),
        ]);
        setGecmis(await gRes.json());
        setDogruluk(await dRes.json());
    }

    async function gercekSonucGonder(tahminId: string) {
        setSonucYukleniyor(true);
        try {
            await fetch(`${API_BASE}/api/kazanma/${tahminId}/gercek-sonuc`, {
                method:  "PATCH",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ gercek_sonuc: gercekSonuc }),
            });
            setSeciliTahmin(null);
            gecmisYukle();
        } finally { setSonucYukleniyor(false); }
    }

    // ── Render ──────────────────────────────────────────────────────────────

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>

            {/* Sekme navigasyonu */}
            <div style={{ display: "flex", gap: "0.25rem", borderBottom: "1px solid var(--border)" }}>
                {(["analiz", "gecmis"] as const).map(s => (
                    <button
                        key={s}
                        {...(s === "gecmis" ? { "data-tur-tetik": "kazanma:gecmis" } : {})}
                        onClick={() => { setAktifSekme(s); goster(s === "analiz" ? "Kazanma Analizi" : "Geçmiş Tahminler", KAZANMA_ACIKLAMALAR[s]); }}
                        style={{
                            padding: "0.4rem 0.875rem", fontSize: "0.78rem", cursor: "pointer",
                            border: "none", borderBottom: aktifSekme === s ? "2px solid var(--gold)" : "2px solid transparent",
                            background: "transparent",
                            color: aktifSekme === s ? "var(--gold)" : "var(--muted)",
                            fontWeight: aktifSekme === s ? 600 : 400,
                        }}
                    >
                        {s === "analiz"
                            ? <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="hedef" size={14} /> Analiz</span>
                            : <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="liste" size={14} /> Geçmiş</span>}
                    </button>
                ))}
            </div>

            {/* ── Analiz Sekmesi ─────────────────────────────────────────── */}
            {aktifSekme === "analiz" && (
                <>
                    {/* Form */}
                    <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.875rem", display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                        <div>
                            <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                                Dava Özeti *
                            </label>
                            <textarea
                                data-tur="kazanma-ozet"
                                rows={4}
                                value={davaOzeti}
                                onChange={e => setDavaOzeti(e.target.value)}
                                placeholder="Taraflar, olay, talep, hukuki dayanak… (en az 30 karakter)"
                                style={{ ...INP, resize: "vertical" }}
                            />
                        </div>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.6rem" }}>
                            <div>
                                <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                                    Dava Türü
                                </label>
                                <input data-tur="kazanma-tur" value={davaTuru} onChange={e => setDavaTuru(e.target.value)} placeholder="Kira / İş / Ticaret / Tazminat…" style={INP} />
                            </div>
                            <div>
                                <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                                    Ek Bilgi
                                </label>
                                <input value={ekBilgi} onChange={e => setEkBilgi(e.target.value)} placeholder="Mahkeme, aşama, tarih…" style={INP} />
                            </div>
                        </div>
                        <div>
                            <label style={{ fontSize: "0.7rem", color: "var(--muted)", display: "block", marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                                Delil Durumu
                            </label>
                            <textarea
                                data-tur="kazanma-delil"
                                rows={2}
                                value={deliller}
                                onChange={e => setDeliller(e.target.value)}
                                placeholder="Sözleşme, fatura, tanık, yazışmalar…"
                                style={{ ...INP, resize: "vertical" }}
                            />
                        </div>
                        {jobState.hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>{jobState.hata}</p>}
                        <button
                            data-tur="kazanma-baslat"
                            onClick={analizBaslat}
                            disabled={yukleniyor || davaOzeti.trim().length < 30}
                            style={{
                                alignSelf: "flex-start", padding: "0.5rem 1.4rem",
                                background: "var(--blue)", color: "#fff",
                                border: "none", borderRadius: "6px", fontSize: "0.875rem", fontWeight: 600,
                                cursor: yukleniyor || davaOzeti.trim().length < 30 ? "not-allowed" : "pointer",
                                opacity: yukleniyor || davaOzeti.trim().length < 30 ? 0.5 : 1,
                            }}
                        >
                            {yukleniyor
                                ? <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="bekle" size={14} /> Analiz yapılıyor…</span>
                                : <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="hedef" size={14} /> Kazanma Analizi Yap</span>}
                        </button>
                    </div>

                    {/* İlerleme */}
                    {yukleniyor && jobState.adimlar.length > 0 && (
                        <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem" }}>
                            {jobState.adimlar.map((a, i) => (
                                <p key={i} style={{ fontSize: "0.78rem", color: "var(--muted)", lineHeight: 1.6, display: "flex", alignItems: "center", gap: "0.3rem" }}>
                                    {i === jobState.adimlar.length - 1
                                        ? <span>▶</span>
                                        : <Ikon name="check" size={13} />}
                                    {a}
                                </p>
                            ))}
                        </div>
                    )}

                    {/* Sonuç */}
                    {analiz && (
                        <div style={{ display: "flex", flexDirection: "column", gap: "0.875rem" }}>

                            {/* Skor + güven + genel değerlendirme */}
                            <div style={{
                                background: "var(--surface)", border: `1px solid color-mix(in srgb, ${skorRengi(analiz.kazanma_olasiligi)} 27%, transparent)`,
                                borderRadius: "8px", padding: "1rem",
                                display: "flex", gap: "1.5rem", alignItems: "flex-start",
                            }}>
                                <SkorDairesi
                                    skor={analiz.kazanma_olasiligi}
                                    alt={analiz.guven_araligi_alt}
                                    ust={analiz.guven_araligi_ust}
                                />
                                <div style={{ flex: 1 }}>
                                    <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.3rem" }}>
                                        Genel Değerlendirme
                                    </p>
                                    <p style={{ fontSize: "0.85rem", color: "var(--text)", lineHeight: 1.6, marginBottom: "0.75rem" }}>
                                        {analiz.genel_degerlendirme}
                                    </p>
                                    <div style={{ padding: "0.6rem 0.75rem", background: "var(--gold-glow)", border: "1px solid var(--border-gold)", borderRadius: "6px" }}>
                                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
                                            Strateji Önerisi
                                        </p>
                                        <p style={{ fontSize: "0.82rem", color: "var(--text)", lineHeight: 1.5 }}>
                                            {analiz.strateji_onerisi}
                                        </p>
                                    </div>
                                </div>
                            </div>

                            {/* Kritik faktörler */}
                            {analiz.kritik_faktorler.length > 0 && (
                                <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem" }}>
                                    <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.5rem" }}>
                                        Kritik Faktörler
                                    </p>
                                    <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                                        {analiz.kritik_faktorler.map((f, i) => (
                                            <div key={i} style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
                                                <span style={{ fontSize: "0.8rem", flexShrink: 0 }}>
                                                    {f.etki === "pozitif" ? <Ikon name="check" size={14} /> : <Ikon name="warn" size={14} />}
                                                </span>
                                                <div style={{ flex: 1 }}>
                                                    <p style={{ fontSize: "0.82rem", color: "var(--text)" }}>{f.faktor}</p>
                                                </div>
                                                {/* Ağırlık barı */}
                                                <div style={{ width: 60, height: 4, background: "var(--border)", borderRadius: 2, flexShrink: 0 }}>
                                                    <div style={{
                                                        height: "100%", borderRadius: 2,
                                                        width: `${(f.agirlik / 10) * 100}%`,
                                                        background: f.etki === "pozitif" ? "var(--success)" : "var(--error-text)",
                                                    }} />
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Risk faktörleri */}
                            {analiz.risk_faktorleri.length > 0 && (
                                <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: "8px", padding: "0.75rem" }}>
                                    <p style={{ fontSize: "0.7rem", color: "var(--error-text)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.4rem", display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                        <Ikon name="warn" size={13} /> Risk Faktörleri
                                    </p>
                                    {analiz.risk_faktorleri.map((r, i) => (
                                        <p key={i} style={{ fontSize: "0.8rem", color: "var(--text)", lineHeight: 1.6 }}>• {r}</p>
                                    ))}
                                </div>
                            )}

                            {/* İçtihat referansları */}
                            {analiz.ictihat_referanslari.length > 0 && (
                                <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem" }}>
                                    <p style={{ fontSize: "0.7rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.04em", marginBottom: "0.5rem", display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                        <Ikon name="kitap" size={13} /> İçtihat Referansları
                                    </p>
                                    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                                        {analiz.ictihat_referanslari.map((ic, i) => (
                                            <div key={i} style={{ padding: "0.5rem 0.65rem", background: "var(--surface-2)", borderRadius: "5px", border: "1px solid var(--border)" }}>
                                                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.2rem" }}>
                                                    <span style={{ fontSize: "0.78rem", color: "var(--gold)", fontWeight: 600 }}>
                                                        {ic.mahkeme} — {ic.karar_no}
                                                    </span>
                                                    <span style={{ fontSize: "0.72rem", color: "var(--muted)" }}>
                                                        %{ic.benzerlik} benzer
                                                    </span>
                                                </div>
                                                <p style={{ fontSize: "0.78rem", color: "var(--text)", lineHeight: 1.5 }}>{ic.ozet}</p>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Kaydet butonu */}
                            <div style={{ display: "flex", gap: "0.75rem" }}>
                                <button
                                    onClick={analizKaydet}
                                    disabled={kaydedildi}
                                    style={{
                                        padding: "0.4rem 1rem", fontSize: "0.8rem",
                                        background: kaydedildi ? "transparent" : "var(--gold-glow)",
                                        border: "1px solid var(--border-gold)", borderRadius: "5px",
                                        color: kaydedildi ? "var(--muted)" : "var(--gold)",
                                        cursor: kaydedildi ? "default" : "pointer",
                                    }}
                                >
                                    {kaydedildi
                                        ? <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="check" size={13} /> Geçmişe Kaydedildi</span>
                                        : <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="kaydet" size={13} /> Geçmişe Kaydet</span>}
                                </button>
                            </div>
                        </div>
                    )}
                </>
            )}

            {/* ── Geçmiş Sekmesi ─────────────────────────────────────────── */}
            {aktifSekme === "gecmis" && (
                <div data-tur="kazanma-gecmis-panel" style={{ display: "flex", flexDirection: "column", gap: "0.875rem" }}>

                    {/* Doğruluk istatistiği */}
                    {dogruluk && dogruluk.toplam > 0 && (
                        <div style={{
                            background: "var(--gold-glow)", border: "1px solid var(--border-gold)",
                            borderRadius: "8px", padding: "0.75rem",
                            display: "flex", gap: "1.5rem", alignItems: "center",
                        }}>
                            <div style={{ textAlign: "center" }}>
                                <p style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--gold)" }}>
                                    %{dogruluk.oran ?? "—"}
                                </p>
                                <p style={{ fontSize: "0.7rem", color: "var(--muted)" }}>Tahmin Doğruluğu</p>
                            </div>
                            <p style={{ fontSize: "0.82rem", color: "var(--text)", lineHeight: 1.5 }}>
                                Son {dogruluk.toplam} sonuçlanan davada {dogruluk.dogru} doğru tahmin.
                            </p>
                        </div>
                    )}

                    {gecmis.length === 0 ? (
                        <div style={{ padding: "2rem", textAlign: "center", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px" }}>
                            <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Henüz kayıtlı tahmin yok.</p>
                        </div>
                    ) : (
                        gecmis.map(t => (
                            <div key={t.id} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem" }}>
                                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.4rem" }}>
                                    <div style={{ display: "flex", gap: "0.6rem", alignItems: "center" }}>
                                        <span style={{ fontSize: "1.2rem", fontWeight: 700, color: skorRengi(t.kazanma_olasiligi) }}>
                                            %{t.kazanma_olasiligi}
                                        </span>
                                        {t.dava_turu && (
                                            <span style={{ fontSize: "0.72rem", padding: "0.15rem 0.5rem", background: "var(--surface-hover)", borderRadius: "4px", color: "var(--muted)" }}>
                                                {t.dava_turu}
                                            </span>
                                        )}
                                    </div>
                                    <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                                        {t.gercek_sonuc !== "bekliyor" && (
                                            <span style={{
                                                fontSize: "0.72rem", padding: "0.15rem 0.5rem", borderRadius: "4px",
                                                background: t.gercek_sonuc === "kazandi" ? "var(--success-bg)" : "var(--error-bg)",
                                                color: t.gercek_sonuc === "kazandi" ? "var(--success)" : "var(--error-text)",
                                                display: "inline-flex", alignItems: "center", gap: "0.25rem",
                                            }}>
                                                {t.gercek_sonuc}{t.tahmin_dogru === 1 ? <> <Ikon name="check" size={11} /></> : t.tahmin_dogru === 0 ? <> <Ikon name="x" size={11} /></> : null}
                                            </span>
                                        )}
                                        {t.gercek_sonuc === "bekliyor" && (
                                            <button
                                                onClick={() => setSeciliTahmin(seciliTahmin === t.id ? null : t.id)}
                                                style={{
                                                    fontSize: "0.72rem", padding: "0.15rem 0.5rem",
                                                    background: "transparent", border: "1px solid var(--border)",
                                                    borderRadius: "4px", color: "var(--muted)", cursor: "pointer",
                                                }}
                                            >
                                                Sonucu Gir
                                            </button>
                                        )}
                                    </div>
                                </div>
                                <p style={{ fontSize: "0.8rem", color: "var(--text)", lineHeight: 1.5, marginBottom: "0.2rem" }}>
                                    {t.dava_ozeti}
                                </p>
                                <p style={{ fontSize: "0.68rem", color: "var(--muted)" }}>{t.tarih.slice(0, 10)}</p>

                                {seciliTahmin === t.id && (
                                    <div style={{ marginTop: "0.6rem", display: "flex", gap: "0.5rem", alignItems: "center" }}>
                                        <select
                                            value={gercekSonuc}
                                            onChange={e => setGercekSonuc(e.target.value)}
                                            style={{ ...INP, width: "auto", padding: "0.3rem 0.5rem" }}
                                        >
                                            <option value="kazandi">Kazandı</option>
                                            <option value="kaybetti">Kaybetti</option>
                                            <option value="uzlasma">Uzlaşma</option>
                                        </select>
                                        <button
                                            onClick={() => gercekSonucGonder(t.id)}
                                            disabled={sonucYukleniyor}
                                            style={{
                                                padding: "0.3rem 0.8rem", fontSize: "0.78rem",
                                                background: "var(--blue)", color: "#fff",
                                                border: "none", borderRadius: "5px", fontWeight: 600,
                                                cursor: sonucYukleniyor ? "not-allowed" : "pointer",
                                                opacity: sonucYukleniyor ? 0.5 : 1,
                                            }}
                                        >
                                            Kaydet
                                        </button>
                                    </div>
                                )}
                            </div>
                        ))
                    )}
                </div>
            )}
        </div>
    );
}
