/**
 * EkonomiSekmesi.tsx — Grup D
 *
 * D26: Hukuki hesaplama araçları (yasal faiz, kıdem/ihbar, dava harcı, vekalet)
 * D27: Zamanaşımı hesaplama + .ics takvim export
 * D29/D33: Hukuki metin çevirisi (TR ↔ EN)
 */
import { useEffect, useState } from "react";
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

const LBL: React.CSSProperties = {
    display: "block", fontSize: "0.7rem", color: "var(--muted)",
    marginBottom: "0.2rem", textTransform: "uppercase", letterSpacing: "0.05em",
};

const BTN: React.CSSProperties = {
    padding: "0.45rem 1.2rem", background: "var(--blue)", color: "#fff",
    border: "none", borderRadius: "5px", fontSize: "0.82rem",
    fontWeight: 600, cursor: "pointer", fontFamily: "Georgia, serif",
};

const CARD: React.CSSProperties = {
    background: "var(--surface)", border: "1px solid var(--border)",
    borderRadius: "8px", padding: "1rem",
};

function SonucSatir({ label, deger, vurgu }: { label: string; deger: string; vurgu?: boolean }) {
    return (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.3rem 0" }}>
            <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>{label}</span>
            <span style={{ fontSize: vurgu ? "0.95rem" : "0.82rem", color: vurgu ? "var(--gold)" : "var(--text)", fontWeight: vurgu ? 600 : 400 }}>{deger}</span>
        </div>
    );
}

function ayir(n: number) { return n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }

// ── D26: Faiz Hesaplama ────────────────────────────────────────────────────────

function FaizHesaplayici() {
    const { token } = useAuth();
    const [anapara,   setAnapara]   = useState("");
    const [baslangic, setBaslangic] = useState("");
    const [bitis,     setBitis]     = useState("");
    const [tur,       setTur]       = useState("yasal");
    const [sonuc,     setSonuc]     = useState<Record<string, unknown> | null>(null);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,      setHata]      = useState<string | null>(null);

    async function hesapla() {
        if (!anapara || !baslangic || !bitis) return;
        setYukleniyor(true); setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/ekonomi/faiz`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ anapara: parseFloat(anapara), baslangic, bitis, faiz_turu: tur }),
            });
            if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error((e as { detail?: string }).detail ?? "Bir hata oluştu."); }
            setSonuc(await res.json());
        } catch (e) { setHata(e instanceof Error ? e.message : "Bağlantı hatası."); }
        finally { setYukleniyor(false); }
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: "0.5rem" }}>
                <div><label style={LBL}>ANAPARA (TRY)</label><input type="number" value={anapara} onChange={e => setAnapara(e.target.value)} placeholder="50000" style={INP} /></div>
                <div><label style={LBL}>BAŞLANGIÇ</label><input type="date" value={baslangic} onChange={e => setBaslangic(e.target.value)} style={INP} /></div>
                <div><label style={LBL}>BİTİŞ</label><input type="date" value={bitis} onChange={e => setBitis(e.target.value)} style={INP} /></div>
                <div>
                    <label style={LBL}>FAİZ TÜRÜ</label>
                    <select data-tur="ekonomi-tur" value={tur} onChange={e => setTur(e.target.value)} style={{ ...INP, height: "2.3rem" }}>
                        <option value="yasal">Yasal (%9)</option>
                        <option value="ticari">Ticari (~%13.75)</option>
                        <option value="gecikme">Gecikme (~%13.75)</option>
                    </select>
                </div>
            </div>
            {hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>{hata}</p>}
            <button data-tur="ekonomi-hesapla" onClick={hesapla} disabled={yukleniyor || !anapara || !baslangic || !bitis} style={{ ...BTN, opacity: yukleniyor || !anapara ? 0.5 : 1, cursor: yukleniyor || !anapara ? "not-allowed" : "pointer", width: "fit-content" }}>
                {yukleniyor ? "Hesaplanıyor…" : "Hesapla"}
            </button>
            {sonuc && (
                <div style={{ borderTop: "1px solid var(--border)", paddingTop: "0.75rem" }}>
                    <SonucSatir label="Anapara" deger={`${ayir(sonuc.anapara as number)} TRY`} />
                    <SonucSatir label={`Faiz (${sonuc.gun_sayisi} gün, %${sonuc.yillik_oran_yuzde})`} deger={`${ayir(sonuc.faiz as number)} TRY`} />
                    <SonucSatir label="Toplam" deger={`${ayir(sonuc.toplam as number)} TRY`} vurgu />
                    <p style={{ fontSize: "0.68rem", color: "var(--muted)", marginTop: "0.4rem", lineHeight: 1.4 }}>{sonuc.not as string}</p>
                </div>
            )}
        </div>
    );
}

// ── D26: Kıdem / İhbar Hesaplama ──────────────────────────────────────────────

function KidemHesaplayici() {
    const { token } = useAuth();
    const [ucret,  setUcret]  = useState("");
    const [bas,    setBas]    = useState("");
    const [bit,    setBit]    = useState("");
    const [tur,    setTur]    = useState("her_ikisi");
    const [sonuc,  setSonuc]  = useState<Record<string, unknown> | null>(null);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,   setHata]   = useState<string | null>(null);

    async function hesapla() {
        if (!ucret || !bas || !bit) return;
        setYukleniyor(true); setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/ekonomi/kidem`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ aylik_ucret: parseFloat(ucret), calisma_baslangic: bas, calisma_bitis: bit, hesap_turu: tur }),
            });
            if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error((e as { detail?: string }).detail ?? "Bir hata oluştu."); }
            setSonuc(await res.json());
        } catch (e) { setHata(e instanceof Error ? e.message : "Bağlantı hatası."); }
        finally { setYukleniyor(false); }
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: "0.5rem" }}>
                <div><label style={LBL}>AYLIK BRÜT ÜCRET</label><input type="number" value={ucret} onChange={e => setUcret(e.target.value)} placeholder="25000" style={INP} /></div>
                <div><label style={LBL}>İŞE BAŞLAMA</label><input type="date" value={bas} onChange={e => setBas(e.target.value)} style={INP} /></div>
                <div><label style={LBL}>ÇIKIŞ TARİHİ</label><input type="date" value={bit} onChange={e => setBit(e.target.value)} style={INP} /></div>
                <div>
                    <label style={LBL}>HESAP TÜRÜ</label>
                    <select value={tur} onChange={e => setTur(e.target.value)} style={{ ...INP, height: "2.3rem" }}>
                        <option value="kidem">Yalnızca Kıdem</option>
                        <option value="ihbar">Yalnızca İhbar</option>
                        <option value="her_ikisi">Kıdem + İhbar</option>
                    </select>
                </div>
            </div>
            {hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>{hata}</p>}
            <button onClick={hesapla} disabled={yukleniyor || !ucret || !bas || !bit} style={{ ...BTN, opacity: yukleniyor || !ucret ? 0.5 : 1, cursor: yukleniyor || !ucret ? "not-allowed" : "pointer", width: "fit-content" }}>
                {yukleniyor ? "Hesaplanıyor…" : "Hesapla"}
            </button>
            {sonuc && (
                <div style={{ borderTop: "1px solid var(--border)", paddingTop: "0.75rem" }}>
                    <SonucSatir label="Çalışma süresi" deger={`${sonuc.calisma_suresi_gun as number} gün`} />
                    {"kidem_tazminati" in sonuc && <SonucSatir label={`Kıdem tazminatı (${sonuc.kapsanan_yil as number} yıl${sonuc.tavan_uygulanmis ? " — tavan uygulandı" : ""})`} deger={`${ayir(sonuc.kidem_tazminati as number)} TRY`} />}
                    {"ihbar_tazminati" in sonuc && <SonucSatir label={`İhbar tazminatı (${sonuc.ihbar_suresi_hafta as number} hafta)`} deger={`${ayir(sonuc.ihbar_tazminati as number)} TRY`} />}
                    {"toplam" in sonuc && <SonucSatir label="Toplam" deger={`${ayir(sonuc.toplam as number)} TRY`} vurgu />}
                    <p style={{ fontSize: "0.68rem", color: "var(--muted)", marginTop: "0.4rem", lineHeight: 1.4 }}>{sonuc.not as string}</p>
                </div>
            )}
        </div>
    );
}

// ── D26: Dava Harcı + Vekalet ─────────────────────────────────────────────────

function HarcVekaletHesaplayici() {
    const { token } = useAuth();
    const [deger,  setDeger]  = useState("");
    const [mah,    setMah]    = useState("genel");
    const [sonuc,  setSonuc]  = useState<{ harc: Record<string, unknown>; vekalet: Record<string, unknown> } | null>(null);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,   setHata]   = useState<string | null>(null);

    async function hesapla() {
        if (!deger) return;
        setYukleniyor(true); setHata(null);
        try {
            const [hRes, vRes] = await Promise.all([
                fetch(`${API_BASE}/api/ekonomi/dava-harci`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                    body: JSON.stringify({ dava_degeri: parseFloat(deger), mahkeme_turu: mah }),
                }),
                fetch(`${API_BASE}/api/ekonomi/vekalet`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                    body: JSON.stringify({ dava_degeri: parseFloat(deger) }),
                }),
            ]);
            if (!hRes.ok || !vRes.ok) throw new Error("Hesaplama hatası.");
            const [harc, vekalet] = await Promise.all([hRes.json(), vRes.json()]);
            setSonuc({ harc, vekalet });
        } catch (e) { setHata(e instanceof Error ? e.message : "Bağlantı hatası."); }
        finally { setYukleniyor(false); }
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
                <div><label style={LBL}>DAVA DEĞERİ (TRY)</label><input type="number" value={deger} onChange={e => setDeger(e.target.value)} placeholder="100000" style={INP} /></div>
                <div>
                    <label style={LBL}>MAHKEME TÜRÜ</label>
                    <select value={mah} onChange={e => setMah(e.target.value)} style={{ ...INP, height: "2.3rem" }}>
                        <option value="genel">Genel / Asliye Hukuk</option>
                        <option value="is">İş Mahkemesi</option>
                        <option value="aile">Aile Mahkemesi</option>
                        <option value="tuketici">Tüketici Mahkemesi</option>
                    </select>
                </div>
            </div>
            {hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>{hata}</p>}
            <button onClick={hesapla} disabled={yukleniyor || !deger} style={{ ...BTN, opacity: yukleniyor || !deger ? 0.5 : 1, cursor: yukleniyor || !deger ? "not-allowed" : "pointer", width: "fit-content" }}>
                {yukleniyor ? "Hesaplanıyor…" : "Hesapla"}
            </button>
            {sonuc && (
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", borderTop: "1px solid var(--border)", paddingTop: "0.75rem" }}>
                    <div>
                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.4rem" }}>Dava Harcı</p>
                        <SonucSatir label="Peşin harç (açılışta)" deger={`${ayir(sonuc.harc.pesin_harc as number)} TRY`} vurgu />
                        <SonucSatir label="Başvuru harcı" deger={`${ayir(sonuc.harc.basvuru_harci as number)} TRY`} />
                        <SonucSatir label="Açılış toplamı" deger={`${ayir(sonuc.harc.toplam_acilis as number)} TRY`} />
                        <SonucSatir label="Karar harcı" deger={`${ayir(sonuc.harc.karar_harci as number)} TRY`} />
                    </div>
                    <div>
                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.4rem" }}>Vekalet Ücreti (AAÜT)</p>
                        <SonucSatir label={`Net (%${sonuc.vekalet.uygulanan_oran_yuzde})`} deger={`${ayir(sonuc.vekalet.vekalet_ucreti_net as number)} TRY`} />
                        <SonucSatir label="KDV (%20)" deger={`${ayir(sonuc.vekalet.kdv as number)} TRY`} />
                        <SonucSatir label="KDV dahil" deger={`${ayir(sonuc.vekalet.vekalet_ucreti_kdv_dahil as number)} TRY`} vurgu />
                    </div>
                    <p style={{ fontSize: "0.68rem", color: "var(--muted)", gridColumn: "1 / -1", lineHeight: 1.4 }}>{sonuc.harc.not as string}</p>
                </div>
            )}
        </div>
    );
}

// ── D27: Zamanaşımı ────────────────────────────────────────────────────────────

interface ZamanAsimiTur { key: string; ad: string; }
interface ZamanAsimiSonuc {
    dava_turu_ad: string; dayanak: string; sure: number; birim: string;
    olay_tarihi: string; son_basvuru_tarihi: string; kalan_gun: number;
    gecmis_mi: boolean; uyari: string;
}

function ZamanAsimiHesaplayici() {
    const { token } = useAuth();
    const [turler,      setTurler]      = useState<ZamanAsimiTur[]>([]);
    const [seciliTur,   setSeciliTur]   = useState("genel");
    const [oyTarihi,    setOyTarihi]    = useState("");
    const [sonuc,       setSonuc]       = useState<ZamanAsimiSonuc | null>(null);
    const [yukleniyor,  setYukleniyor]  = useState(false);
    const [hata,        setHata]        = useState<string | null>(null);

    useEffect(() => {
        fetch(`${API_BASE}/api/ekonomi/zamanasimi/liste`, { headers: { Authorization: `Bearer ${token}` } })
            .then(r => r.json())
            .then(d => setTurler(d.turler ?? []))
            .catch(() => {});
    }, [token]);

    async function hesapla() {
        if (!oyTarihi) return;
        setYukleniyor(true); setHata(null);
        try {
            const res = await fetch(`${API_BASE}/api/ekonomi/zamanasimi`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ dava_turu: seciliTur, olay_tarihi: oyTarihi }),
            });
            if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error((e as { detail?: string }).detail ?? "Bir hata oluştu."); }
            setSonuc(await res.json());
        } catch (e) { setHata(e instanceof Error ? e.message : "Bağlantı hatası."); }
        finally { setYukleniyor(false); }
    }

    function icsIndir() {
        if (!sonuc) return;
        const q = new URLSearchParams({ ad: sonuc.dava_turu_ad, son_tarih: sonuc.son_basvuru_tarihi, dayanak: sonuc.dayanak });
        const url = `${API_BASE}/api/ekonomi/zamanasimi/ics?${q}&token=${token}`;
        const a = document.createElement("a"); a.href = url; a.download = "zamanasimi.ics"; a.click();
    }

    const kalan = sonuc?.kalan_gun ?? 0;
    const urgentColor = kalan < 0 ? "var(--error-text)" : kalan < 30 ? "var(--warn)" : kalan < 90 ? "var(--warn)" : "var(--success)";

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: "0.5rem" }}>
                <div>
                    <label style={LBL}>DAVA TÜRÜ</label>
                    <select value={seciliTur} onChange={e => setSeciliTur(e.target.value)} style={{ ...INP, height: "2.3rem" }}>
                        {turler.map(t => <option key={t.key} value={t.key}>{t.ad}</option>)}
                    </select>
                </div>
                <div><label style={LBL}>OLAY / ÖĞRENME TARİHİ</label><input type="date" value={oyTarihi} onChange={e => setOyTarihi(e.target.value)} style={INP} /></div>
            </div>
            {hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>{hata}</p>}
            <button onClick={hesapla} disabled={yukleniyor || !oyTarihi} style={{ ...BTN, opacity: yukleniyor || !oyTarihi ? 0.5 : 1, cursor: yukleniyor || !oyTarihi ? "not-allowed" : "pointer", width: "fit-content" }}>
                {yukleniyor ? "Hesaplanıyor…" : "Hesapla"}
            </button>
            {sonuc && (
                <div style={{ borderTop: "1px solid var(--border)", paddingTop: "0.75rem" }}>
                    <SonucSatir label="Dava türü" deger={sonuc.dava_turu_ad} />
                    <SonucSatir label="Dayanak" deger={sonuc.dayanak} />
                    <SonucSatir label="Süre" deger={`${sonuc.sure} ${sonuc.birim === "yil" ? "yıl" : "gün"}`} />
                    <SonucSatir label="Olay tarihi" deger={sonuc.olay_tarihi} />
                    <SonucSatir label="Son başvuru tarihi" deger={sonuc.son_basvuru_tarihi} vurgu />
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0.4rem 0" }}>
                        <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Kalan süre</span>
                        <span style={{ fontSize: "0.95rem", fontWeight: 700, color: urgentColor }}>
                            {sonuc.gecmis_mi ? `${Math.abs(kalan)} gün GEÇMŞ` : `${kalan} gün`}
                        </span>
                    </div>
                    <p style={{ fontSize: "0.72rem", color: sonuc.gecmis_mi ? "var(--error-text)" : "var(--muted)", lineHeight: 1.4, marginTop: "0.3rem" }}>{sonuc.uyari}</p>
                    <button onClick={icsIndir} style={{ ...BTN, marginTop: "0.5rem", background: "transparent", border: "1px solid var(--gold)", color: "var(--gold)", display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                        <Ikon name="takvim" size={15} /> Takvime Ekle (.ics)
                    </button>
                </div>
            )}
        </div>
    );
}

// ── D29/D33: Tercüme ──────────────────────────────────────────────────────────

function TercumeArayi() {
    const { token } = useAuth();
    const [metin,      setMetin]      = useState("");
    const [hedefDil,   setHedefDil]   = useState<"EN" | "TR">("EN");
    const [ceviri,     setCeviri]     = useState<string | null>(null);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,       setHata]       = useState<string | null>(null);
    const [kopyalandi, setKopyalandi] = useState(false);

    async function tercumeEt() {
        if (!metin.trim()) return;
        setYukleniyor(true); setHata(null); setCeviri(null);
        try {
            const res = await fetch(`${API_BASE}/api/tercume`, {
                method: "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ metin, hedef_dil: hedefDil }),
            });
            if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error((e as { detail?: string }).detail ?? "Bir hata oluştu."); }
            const d = await res.json();
            setCeviri(d.ceviri);
        } catch (e) { setHata(e instanceof Error ? e.message : "Bağlantı hatası."); }
        finally { setYukleniyor(false); }
    }

    function kopyala() {
        if (!ceviri) return;
        navigator.clipboard.writeText(ceviri);
        setKopyalandi(true);
        setTimeout(() => setKopyalandi(false), 2000);
    }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <span style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                    {hedefDil === "EN" ? "Türkçe → İngilizce" : "İngilizce → Türkçe"}
                </span>
                <button
                    onClick={() => setHedefDil(d => d === "EN" ? "TR" : "EN")}
                    style={{ padding: "0.25rem 0.65rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: "var(--gold)", fontSize: "0.75rem", cursor: "pointer" }}
                >
                    ⇄ Dili Değiştir
                </button>
            </div>
            <div>
                <label style={LBL}>METİN</label>
                <textarea
                    rows={8}
                    value={metin}
                    onChange={e => setMetin(e.target.value)}
                    placeholder="Çevrilecek hukuki metni buraya yapıştırın…"
                    style={{ ...INP, resize: "vertical" }}
                />
            </div>
            {hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)" }}>{hata}</p>}
            <button onClick={tercumeEt} disabled={yukleniyor || !metin.trim()} style={{ ...BTN, opacity: yukleniyor || !metin.trim() ? 0.5 : 1, cursor: yukleniyor || !metin.trim() ? "not-allowed" : "pointer", width: "fit-content" }}>
                {yukleniyor ? <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}><Ikon name="bekle" size={13} /> Çevriliyor… (30–60 sn)</span> : "Çevir"}
            </button>
            {ceviri && (
                <div style={{ ...CARD, position: "relative" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
                        <span style={{ fontSize: "0.72rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em" }}>
                            {hedefDil === "EN" ? "İngilizce Çeviri" : "Türkçe Çeviri"}
                        </span>
                        <button onClick={kopyala} style={{ padding: "0.2rem 0.6rem", background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: kopyalandi ? "var(--success)" : "var(--muted)", fontSize: "0.72rem", cursor: "pointer", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                            {kopyalandi ? <><Ikon name="check" size={13} /> Kopyalandı</> : <><Ikon name="kopyala" size={13} /> Kopyala</>}
                        </button>
                    </div>
                    <p style={{ fontSize: "0.85rem", color: "var(--text)", lineHeight: 1.7, whiteSpace: "pre-wrap" }}>{ceviri}</p>
                </div>
            )}
        </div>
    );
}

// ── Dava Ekonomisi: Adalet Maliyeti Raporu ────────────────────────────────────

interface AdaletHesap {
    talep: number; sure_yil: number; yasal_faiz: number;
    nominal_deger: number; reel_deger: number;
    alim_gucu_kaybi_yuzde: number; avg_enflasyon: number;
    alternatifler: { isim: string; cagr: number; gelecek_deger: number }[];
    en_iyi_alternatif: { isim: string; cagr: number; gelecek_deger: number } | null;
}

interface PaylasilanRapor {
    link_id: string; muvekkil: string; olusturma: string;
    gecerlilik_gun: number; goruntulenme: number; aktif: number;
}

function AdaletMaliyetiRaporu() {
    const { token } = useAuth();
    const [talep,      setTalep]      = useState("");
    const [sureYil,    setSureYil]    = useState("");
    const [yasalFaiz,  setYasalFaiz]  = useState("9");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,       setHata]       = useState<string | null>(null);
    const [rapor,      setRapor]      = useState<string | null>(null);
    const [hesap,      setHesap]      = useState<AdaletHesap | null>(null);
    // Paylaşım
    const [muvekkil,   setMuvekkil]   = useState("");
    const [paylasYukleniyor, setPaylasYukleniyor] = useState(false);
    const [paylasLink, setPaylasLink]  = useState<string | null>(null);
    const [linkKopyalandi, setLinkKopyalandi] = useState(false);
    // Geçmiş
    const [raporListesi, setRaporListesi] = useState<PaylasilanRapor[]>([]);
    const [listeYukleniyor, setListeYukleniyor] = useState(false);

    const h: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};

    async function raporHesapla() {
        if (!talep || !sureYil) return;
        setYukleniyor(true); setHata(null); setRapor(null); setHesap(null); setPaylasLink(null);
        try {
            const res = await fetch(`${API_BASE}/api/dava-ekonomisi/rapor`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...h },
                body: JSON.stringify({ talep: parseFloat(talep), sure_yil: parseFloat(sureYil), yasal_faiz: parseFloat(yasalFaiz) }),
            });
            if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail ?? `Hata ${res.status}`);
            const data = await res.json();
            setRapor(data.rapor);
            setHesap(data.hesaplamalar);
        } catch (e: any) { setHata(e.message); }
        finally { setYukleniyor(false); }
    }

    async function raporPaylas() {
        if (!rapor || !hesap) return;
        setPaylasYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/dava-ekonomisi/paylas`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...h },
                body: JSON.stringify({ rapor_metni: rapor, hesaplamalar: hesap, muvekkil: muvekkil.trim(), gecerlilik_gun: 30 }),
            });
            if (!res.ok) throw new Error("Paylaşım başarısız");
            const data = await res.json();
            setPaylasLink(`${API_BASE}${data.link}`);
            await listeYukle();
        } catch (e: any) { setHata(e.message); }
        finally { setPaylasYukleniyor(false); }
    }

    async function listeYukle() {
        setListeYukleniyor(true);
        try {
            const res = await fetch(`${API_BASE}/api/dava-ekonomisi/raporlar`, { headers: h });
            if (res.ok) setRaporListesi((await res.json()).raporlar ?? []);
        } catch { /* sessizce */ }
        finally { setListeYukleniyor(false); }
    }

    async function devreDisi(link_id: string) {
        await fetch(`${API_BASE}/api/dava-ekonomisi/devre-disi`, {
            method: "POST",
            headers: { "Content-Type": "application/json", ...h },
            body: JSON.stringify({ link_id }),
        });
        await listeYukle();
    }

    async function kopyala(link: string) {
        await navigator.clipboard.writeText(link);
        setLinkKopyalandi(true);
        setTimeout(() => setLinkKopyalandi(false), 1800);
    }

    function fmt(v: number) { return `₺${v.toLocaleString("tr-TR", { minimumFractionDigits: 2 })}`; }

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            {/* Form */}
            <div style={CARD}>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" }}>
                    <div>
                        <label style={LBL}>Talep (₺)</label>
                        <input type="number" value={talep} onChange={e => setTalep(e.target.value)} placeholder="100000" style={INP} />
                    </div>
                    <div>
                        <label style={LBL}>Dava Süresi (yıl)</label>
                        <input type="number" value={sureYil} onChange={e => setSureYil(e.target.value)} placeholder="2.5" style={INP} />
                    </div>
                    <div>
                        <label style={LBL}>Yasal Faiz (%)</label>
                        <input type="number" value={yasalFaiz} onChange={e => setYasalFaiz(e.target.value)} style={INP} />
                    </div>
                </div>
                <button onClick={raporHesapla} disabled={yukleniyor || !talep || !sureYil}
                    style={{ ...BTN, opacity: yukleniyor || !talep ? 0.5 : 1 }}>
                    {yukleniyor ? "Hesaplanıyor…" : "Adalet Maliyeti Raporu Oluştur"}
                </button>
                {hata && <p style={{ fontSize: "0.75rem", color: "var(--error-text)", marginTop: "0.5rem" }}>{hata}</p>}
            </div>

            {/* Sonuç */}
            {hesap && rapor && (
                <>
                    {/* Temel metrikler */}
                    <div style={CARD}>
                        <p style={{ fontSize: "0.72rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>Hesaplama Sonuçları</p>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.4rem" }}>
                            {[
                                ["Nominal Değer (faizli)", fmt(hesap.nominal_deger), true],
                                ["Reel Değer (enflasyon düş.)", fmt(hesap.reel_deger), false],
                                ["Alım Gücü Kaybı", `%${hesap.alim_gucu_kaybi_yuzde.toFixed(1)}`, false],
                                ["Ort. Enflasyon Tahmini", `%${hesap.avg_enflasyon}`, false],
                            ].map(([l, v, vurgu]) => (
                                <div key={String(l)} style={{ ...CARD, background: "var(--bg)", padding: "0.6rem 0.75rem" }}>
                                    <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginBottom: "0.2rem" }}>{l}</div>
                                    <div style={{ fontSize: vurgu ? "1rem" : "0.88rem", fontWeight: 600, color: vurgu ? "var(--gold)" : "var(--text)" }}>{v}</div>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Rapor metni */}
                    <div style={CARD}>
                        <p style={{ fontSize: "0.72rem", color: "var(--gold)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.75rem" }}>Analist Raporu</p>
                        <p style={{ fontSize: "0.85rem", lineHeight: 1.8, color: "var(--text)", whiteSpace: "pre-wrap" }}>{rapor}</p>
                    </div>

                    {/* Müvekkile gönder */}
                    <div style={{ ...CARD, borderColor: "var(--border-gold)" }}>
                        <p style={{ fontSize: "0.82rem", fontWeight: 600, color: "var(--text)", marginBottom: "0.6rem" }}>Müvekkile Gönder</p>
                        <div style={{ display: "flex", gap: "0.5rem", alignItems: "flex-end", flexWrap: "wrap" }}>
                            <div style={{ flex: 1, minWidth: 160 }}>
                                <label style={LBL}>Müvekkil Adı (opsiyonel)</label>
                                <input value={muvekkil} onChange={e => setMuvekkil(e.target.value)}
                                    placeholder="Mehmet Yılmaz" style={INP} />
                            </div>
                            <button onClick={raporPaylas} disabled={paylasYukleniyor}
                                style={{ ...BTN, opacity: paylasYukleniyor ? 0.5 : 1, whiteSpace: "nowrap" }}>
                                {paylasYukleniyor ? "Oluşturuluyor…" : "Link Oluştur"}
                            </button>
                        </div>

                        {paylasLink && (
                            <div style={{ marginTop: "0.75rem", display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                                <div style={{ fontSize: "0.78rem", fontFamily: "monospace", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: 6, padding: "0.5rem 0.75rem", wordBreak: "break-all", color: "var(--text)" }}>
                                    {paylasLink}
                                </div>
                                <div style={{ display: "flex", gap: "0.5rem" }}>
                                    <button onClick={() => kopyala(paylasLink)}
                                        style={{ ...BTN, background: "transparent", border: "1px solid var(--border)", color: linkKopyalandi ? "var(--success)" : "var(--muted)", fontSize: "0.78rem", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                        {linkKopyalandi ? <><Ikon name="check" size={13} /> Kopyalandı</> : <><Ikon name="kopyala" size={13} /> Bağlantıyı Kopyala</>}
                                    </button>
                                    <button onClick={() => window.open(paylasLink, "_blank")}
                                        style={{ ...BTN, background: "transparent", border: "1px solid var(--border)", color: "var(--muted)", fontSize: "0.78rem" }}>
                                        Önizle
                                    </button>
                                </div>
                                <p style={{ fontSize: "0.72rem", color: "var(--muted)" }}>30 gün geçerli. Müvekkil bağlantıyı açınca otomatik kaydedilir.</p>
                            </div>
                        )}
                    </div>
                </>
            )}

            {/* Geçmiş paylaşılan raporlar */}
            <div style={CARD}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
                    <p style={{ fontSize: "0.82rem", fontWeight: 600, color: "var(--text)" }}>Paylaşılan Raporlar</p>
                    <button onClick={listeYukle} disabled={listeYukleniyor}
                        style={{ fontSize: "0.72rem", padding: "0.25rem 0.6rem", background: "transparent", border: "1px solid var(--border)", borderRadius: 4, color: "var(--muted)", cursor: "pointer" }}>
                        {listeYukleniyor ? "…" : "Yenile"}
                    </button>
                </div>
                {raporListesi.length === 0 ? (
                    <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>Henüz paylaşılan rapor yok.</p>
                ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                        {raporListesi.map(r => (
                            <div key={r.link_id} style={{ display: "flex", alignItems: "center", gap: "0.75rem", padding: "0.5rem 0.75rem", background: "var(--bg)", border: "1px solid var(--border)", borderRadius: 6 }}>
                                <span style={{ width: 8, height: 8, borderRadius: "50%", background: r.aktif ? "var(--blue)" : "var(--muted)", flexShrink: 0 }} />
                                <div style={{ flex: 1 }}>
                                    <div style={{ fontSize: "0.83rem", color: "var(--text)", fontWeight: 500 }}>{r.muvekkil || "İsimsiz"}</div>
                                    <div style={{ fontSize: "0.72rem", color: "var(--muted)" }}>{r.olusturma.slice(0,10)} · {r.goruntulenme} görüntülenme · {r.gecerlilik_gun} gün</div>
                                </div>
                                <button onClick={() => kopyala(`${API_BASE}/rapor/${r.link_id}`)}
                                    style={{ fontSize: "0.72rem", padding: "0.25rem 0.6rem", background: "transparent", border: "1px solid var(--border)", borderRadius: 4, color: "var(--muted)", cursor: "pointer" }}>
                                    Kopyala
                                </button>
                                {r.aktif === 1 && (
                                    <button onClick={() => devreDisi(r.link_id)}
                                        style={{ fontSize: "0.72rem", padding: "0.25rem 0.6rem", background: "transparent", border: "1px solid var(--error-border)", borderRadius: 4, color: "var(--error-text)", cursor: "pointer" }}>
                                        Kapat
                                    </button>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

// ── Ana Bileşen ────────────────────────────────────────────────────────────────

type EkonomiSekme = "hesaplama" | "zamanasimi" | "tercume" | "davaekonomisi";

const ARAÇLAR: { id: EkonomiSekme; label: string }[] = [
    { id: "hesaplama",    label: "Hesaplama Araçları" },
    { id: "zamanasimi",   label: "Zamanaşımı"         },
    { id: "tercume",      label: "Çeviri"             },
    { id: "davaekonomisi", label: "Dava Ekonomisi"    },
];

type HesaplamaSekme = "faiz" | "kidem" | "harc";

const HESAPLAMA_TURLERI: { id: HesaplamaSekme; label: string }[] = [
    { id: "faiz",  label: "Yasal Faiz"        },
    { id: "kidem", label: "Kıdem / İhbar"     },
    { id: "harc",  label: "Dava Harcı & AAÜT" },
];

const EKONOMI_ACIKLAMALAR: Record<EkonomiSekme, string> = {
    hesaplama:    "Yasal faiz, kıdem/ihbar tazminatı, dava harcı ve AAÜT vekalet ücreti hesapla",
    zamanasimi:   "Dava türüne göre zamanaşımı süresini hesapla, .ics takvim dosyası indir",
    tercume:      "Hukuki metinleri Türkçe ↔ İngilizce arasında çevir, Word olarak kaydet",
    davaekonomisi:"Dava maliyeti, beklenen getiri ve risk/ödül oranı raporu — müvekkile gönder",
};

export default function EkonomiSekmesi() {
    const { goster } = useModulBanner();
    const [sekme,         setSekme]         = useState<EkonomiSekme>("hesaplama");
    const [hesaplamaSekme, setHesaplamaSekme] = useState<HesaplamaSekme>("faiz");

    const TAB = (id: EkonomiSekme, label: string) => (
        <button
            key={id}
            {...(id !== "hesaplama" ? { "data-tur-tetik": `ekonomi:${id}` } : {})}
            onClick={() => { setSekme(id); goster(label, EKONOMI_ACIKLAMALAR[id]); }}
            style={{
                padding: "0.6rem 1.25rem", background: "transparent", border: "none",
                borderBottom: sekme === id ? "2px solid var(--gold)" : "2px solid transparent",
                color: sekme === id ? "var(--gold)" : "var(--muted)",
                fontSize: "0.875rem", fontWeight: sekme === id ? 600 : 400,
                cursor: "pointer", fontFamily: "Georgia, serif",
            }}
        >{label}</button>
    );

    const INNER_TAB = (id: HesaplamaSekme, label: string) => (
        <button
            key={id}
            onClick={() => setHesaplamaSekme(id)}
            style={{
                padding: "0.3rem 0.85rem", background: hesaplamaSekme === id ? "var(--gold-glow)" : "transparent",
                border: `1px solid ${hesaplamaSekme === id ? "var(--border-gold)" : "var(--border)"}`,
                borderRadius: "5px", color: hesaplamaSekme === id ? "var(--gold)" : "var(--muted)",
                fontSize: "0.78rem", cursor: "pointer",
            }}
        >{label}</button>
    );

    return (
        <div style={{ maxWidth: "900px", margin: "0 auto" }}>
            {/* Üst sekmeler */}
            <div style={{ display: "flex", borderBottom: "1px solid var(--border)", marginBottom: "1.5rem" }}>
                {ARAÇLAR.map(({ id, label }) => TAB(id, label))}
            </div>

            {sekme === "hesaplama" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
                    <div style={{ display: "flex", gap: "0.4rem" }}>
                        {HESAPLAMA_TURLERI.map(({ id, label }) => INNER_TAB(id, label))}
                    </div>
                    <div style={CARD}>
                        {hesaplamaSekme === "faiz"  && <FaizHesaplayici />}
                        {hesaplamaSekme === "kidem" && <KidemHesaplayici />}
                        {hesaplamaSekme === "harc"  && <HarcVekaletHesaplayici />}
                    </div>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", lineHeight: 1.5, display: "flex", alignItems: "flex-start", gap: "0.35rem" }}>
                        <Ikon name="terazi" size={13} /> Tüm hesaplamalar yaklaşık değerler içermektedir. Resmi dava öncesi güncel tarife ve oranları doğrulayın.
                    </p>
                </div>
            )}

            {sekme === "zamanasimi" && (
                <div style={CARD} data-tur="ekonomi-zaman-panel"><ZamanAsimiHesaplayici /></div>
            )}

            {sekme === "tercume" && (
                <div data-tur="ekonomi-tercume-panel"><TercumeArayi /></div>
            )}

            {sekme === "davaekonomisi" && (
                <div data-tur="ekonomi-davaekonomisi-panel"><AdaletMaliyetiRaporu /></div>
            )}
        </div>
    );
}
