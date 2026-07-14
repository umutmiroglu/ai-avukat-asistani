/**
 * ArabuluculukKocSekmesi.tsx — B6: Arabuluculuk Koçu
 *
 * 3 sekme:
 *   1. Hazırlık — BATNA/ZOPA form → hesapla
 *   2. Simülasyon — Teklif gir → karşı taraf tepkisi simüle et
 *   3. Strateji Raporu — Analiz özeti
 */

import React, { useState } from "react";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

const API = "https://api.jussi.tr";

// ---------------------------------------------------------------------------
// Tipler
// ---------------------------------------------------------------------------

interface BatnaAnaliz {
    batna: { deger: number; aciklama: string; risk_faktörleri: string[] };
    zopa: { musteri_min: number; karsi_maks: number; ortusme_var: boolean; ortusme_araligi: string };
    ilk_teklif: { miktar: number; gercekce: string; taktik_gerekcesi: string };
    taktikler: string[];
    karsi_taraf_analizi: { batna_tahmini: string; talep_araligi: string; baski_noktalari: string[] };
    genel_strateji: string;
    uyari: string | null;
}

interface SimuleYanit {
    tepki: "kabul" | "ret" | "karsi_teklif";
    karsi_teklif_miktar: number;
    gerekce: string;
    duygusal_ton: "sert" | "uzlasici" | "notr";
    gizli_alt_sinir: number;
    sonraki_hamle_tavsiyesi: string;
    anlasma_olasiligi: number;
}

interface TurKaydi {
    teklif: number;
    simule: SimuleYanit;
}

// ---------------------------------------------------------------------------
// Yardımcılar
// ---------------------------------------------------------------------------

function tl(n: number) {
    return n.toLocaleString("tr-TR") + " TL";
}

function tepkiRengi(tepki: string) {
    if (tepki === "kabul") return "var(--green, var(--success))";
    if (tepki === "ret") return "var(--red, var(--error-text))";
    return "var(--gold, var(--gold))";
}

function olasilikRengi(p: number) {
    if (p >= 60) return "var(--green, var(--success))";
    if (p >= 35) return "var(--gold, var(--gold))";
    return "var(--red, var(--error-text))";
}

// ---------------------------------------------------------------------------
// Ana bileşen
// ---------------------------------------------------------------------------

const ARB_KOC_ACIKLAMALAR: Record<"hazirlik" | "simulasyon" | "rapor", string> = {
    hazirlik:   "BATNA/ZOPA hesapla — müzakere aralığını ve alt sınırını belirle",
    simulasyon: "Teklif gir, karşı taraf tepkisini simüle et — tur tur müzakere pratiği",
    rapor:      "Genel strateji, taktikler ve simülasyon özeti — hazır müzakere planı",
};

export default function ArabuluculukKocSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();

    // Sekme
    const [sekme, setSekme] = useState<"hazirlik" | "simulasyon" | "rapor">("hazirlik");

    // Hazırlık formu
    const [davaOzeti, setDavaOzeti] = useState("");
    const [musteriTalep, setMusteriTalep] = useState("");
    const [musteriMin, setMusteriMin] = useState("");
    const [kazanmaOlasiligi, setKazanmaOlasiligi] = useState("50");
    const [davaMaliyeti, setDavaMaliyeti] = useState("0");
    const [karsiTarafPozisyon, setKarsiTarafPozisyon] = useState("");
    const [davaTuru, setDavaTuru] = useState("");

    // Analiz sonucu
    const [analizJobId, setAnalizJobId] = useState<string | null>(null);
    const [analiz, setAnaliz] = useState<BatnaAnaliz | null>(null);

    // Simülasyon
    const [teklifMiktar, setTeklifMiktar] = useState("");
    const [turGecmisi, setTurGecmisi] = useState<TurKaydi[]>([]);

    // Hata
    const [hata, setHata] = useState("");

    const authHeaders: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};

    // Analiz job hook
    const analizJob = useJobStatus("/api/arb-koc/durum", {
        interval: 1000,
        maxAttempts: 120,
        headers: authHeaders,
        onDone: (sonuc) => {
            try {
                const parsed = JSON.parse(sonuc);
                setAnaliz((parsed as BatnaAnaliz) || null);
            } catch {
                setHata("Analiz sonucu ayrıştırılamadı.");
            }
            setSekme("hazirlik");
        },
        onError: (msg) => { setHata(msg); },
    });

    // Simülasyon job hook
    const simuleJob = useJobStatus("/api/arb-koc/sim-durum", {
        interval: 1000,
        maxAttempts: 120,
        headers: authHeaders,
        onDone: (sonuc) => {
            try {
                const parsed = JSON.parse(sonuc);
                const simYanit = parsed as SimuleYanit;
                setTurGecmisi(prev => [...prev, { teklif: parseFloat(teklifMiktar), simule: simYanit }]);
                if (simYanit.karsi_teklif_miktar > 0) {
                    const orta = (parseFloat(teklifMiktar) + simYanit.karsi_teklif_miktar) / 2;
                    setTeklifMiktar(orta.toFixed(0));
                }
            } catch {
                setHata("Simülasyon sonucu ayrıştırılamadı.");
            }
        },
        onError: (msg) => { setHata(msg); },
    });

    const analizYukleniyor = analizJob.state.durum === "isleniyor";
    const simYukleniyor = simuleJob.state.durum === "isleniyor";

    // ---------------------------------------------------------------------------
    // BATNA analizi başlat
    // ---------------------------------------------------------------------------

    async function analizBaslat() {
        if (!davaOzeti.trim() || !musteriTalep || !musteriMin || !kazanmaOlasiligi) {
            setHata("Zorunlu alanları doldurun.");
            return;
        }
        setHata("");
        setAnaliz(null);
        analizJob.sifirla();
        setTurGecmisi([]);

        try {
            const r = await fetch(`${API}/api/arb-koc/analiz`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({
                    dava_ozeti: davaOzeti,
                    musteri_talep: parseFloat(musteriTalep),
                    musteri_min_kabul: parseFloat(musteriMin),
                    kazanma_olasiligi: parseInt(kazanmaOlasiligi),
                    dava_maliyeti: parseFloat(davaMaliyeti) || 0,
                    karsi_taraf_pozisyonu: karsiTarafPozisyon,
                    dava_turu: davaTuru,
                }),
            });
            if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || `HTTP ${r.status}`); }
            const d = await r.json();
            setAnalizJobId(d.job_id);
            if (teklifMiktar === "" && musteriTalep) {
                setTeklifMiktar(musteriTalep);
            }
            analizJob.baslat(d.job_id);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Hata");
        }
    }

    // ---------------------------------------------------------------------------
    // Simülasyon turu
    // ---------------------------------------------------------------------------

    async function simuleEt() {
        if (!teklifMiktar || !musteriTalep) {
            setHata("Teklif miktarı ve müvekkil talebi gerekli.");
            return;
        }
        setHata("");
        simuleJob.sifirla();

        const karsiTarafBatna = analiz?.batna?.deger || 0;

        try {
            const r = await fetch(`${API}/api/arb-koc/simule`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({
                    analiz_job_id: analizJobId || "",
                    teklif_miktar: parseFloat(teklifMiktar),
                    musteri_talep: parseFloat(musteriTalep),
                    karsi_taraf_tahmini_batna: karsiTarafBatna,
                    ek_baglam: karsiTarafPozisyon,
                }),
            });
            if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || `HTTP ${r.status}`); }
            const d = await r.json();
            simuleJob.baslat(d.job_id);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Hata");
        }
    }

    // ---------------------------------------------------------------------------
    // UI
    // ---------------------------------------------------------------------------

    const SEKME_LISTESI: Array<{ id: "hazirlik" | "simulasyon" | "rapor"; label: string; node: React.ReactNode }> = [
        { id: "hazirlik",   label: "Hazırlık",        node: <><Ikon name="grafik"  size={14} /> Hazırlık</>       },
        { id: "simulasyon", label: "Simülasyon",       node: <><Ikon name="kisiler" size={14} /> Simülasyon</>     },
        { id: "rapor",      label: "Strateji Raporu",  node: <><Ikon name="liste"   size={14} /> Strateji Raporu</> },
    ];

    const tabStyle = (id: string) => ({
        padding: "0.45rem 1rem",
        borderRadius: 7,
        border: sekme === id ? "1.5px solid var(--gold)" : "1px solid transparent",
        background: sekme === id ? "var(--gold-glow)" : "transparent",
        color: sekme === id ? "var(--gold)" : "var(--text-muted)",
        cursor: "pointer",
        fontSize: "0.85rem",
        fontWeight: sekme === id ? 600 : 400,
    });

    const inputStyle: React.CSSProperties = {
        display: "block", width: "100%", padding: "0.55rem 0.75rem",
        borderRadius: 8, border: "1px solid var(--border-silver)",
        background: "var(--surface)", color: "var(--text)", fontSize: "0.88rem",
    };

    const labelStyle: React.CSSProperties = {
        fontSize: "0.75rem", color: "var(--text-muted)", fontWeight: 500,
        display: "block", marginBottom: "0.35rem",
    };

    return (
        <div style={{ padding: "1.5rem", maxWidth: 820, margin: "0 auto" }}>
            {/* Başlık */}
            <h2 style={{ fontSize: "1.1rem", fontWeight: 600, color: "var(--gold)", marginBottom: "0.2rem" }}>
                <Ikon name="kisiler" size={16} /> Arabuluculuk Koçu
            </h2>
            <p style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "1.25rem" }}>
                BATNA/ZOPA hesapla, müzakere stratejisi al, karşı taraf tepkisini simüle et.
            </p>

            {/* Sekmeler */}
            <div style={{ display: "flex", gap: "0.4rem", marginBottom: "1.5rem", borderBottom: "1px solid var(--border-silver)", paddingBottom: "0.75rem" }}>
                {SEKME_LISTESI.map(s => (
                    <button key={s.id} onClick={() => { setSekme(s.id); goster(s.label, ARB_KOC_ACIKLAMALAR[s.id]); }} style={tabStyle(s.id)}>{s.node}</button>
                ))}
            </div>

            {hata && (
                <div style={{ background: "var(--error-bg)", border: "1px solid var(--red,var(--error-text))", borderRadius: 8, padding: "0.7rem 1rem", marginBottom: "1rem", color: "var(--red,var(--error-text))", fontSize: "0.85rem" }}>
                    {hata}
                </div>
            )}

            {/* ── SEKME 1: Hazırlık ── */}
            {sekme === "hazirlik" && (
                <div>
                    {!analiz ? (
                        <div>
                            {/* Form */}
                            <div style={{ marginBottom: "1rem" }}>
                                <label style={labelStyle}>DAVA ÖZETİ *</label>
                                <textarea data-tur="arbkoc-ozet" value={davaOzeti} onChange={e => setDavaOzeti(e.target.value)} rows={3}
                                    placeholder="Anlaşmazlığın tarafları, konusu ve mevcut durum..."
                                    style={{ ...inputStyle, resize: "vertical" }} />
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" }}>
                                <div>
                                    <label style={labelStyle}>MÜVEKKİL TALEBİ (TL) *</label>
                                    <input data-tur="arbkoc-talep" type="number" value={musteriTalep} onChange={e => setMusteriTalep(e.target.value)}
                                        placeholder="150000" style={inputStyle} />
                                </div>
                                <div>
                                    <label style={labelStyle}>MİN. KABUL SINIRI (TL) *</label>
                                    <input type="number" value={musteriMin} onChange={e => setMusteriMin(e.target.value)}
                                        placeholder="80000" style={inputStyle} />
                                </div>
                                <div>
                                    <label style={labelStyle}>KAZANMA OLASILIĞI (%)</label>
                                    <input type="number" value={kazanmaOlasiligi} onChange={e => setKazanmaOlasiligi(e.target.value)}
                                        min={0} max={100} placeholder="50" style={inputStyle} />
                                </div>
                                <div>
                                    <label style={labelStyle}>DAVA MALİYETİ (TL)</label>
                                    <input type="number" value={davaMaliyeti} onChange={e => setDavaMaliyeti(e.target.value)}
                                        placeholder="15000" style={inputStyle} />
                                </div>
                            </div>

                            <div style={{ marginBottom: "0.75rem" }}>
                                <label style={labelStyle}>DAVA TÜRÜ (opsiyonel)</label>
                                <input value={davaTuru} onChange={e => setDavaTuru(e.target.value)}
                                    placeholder="Kira, iş, tazminat..." style={inputStyle} />
                            </div>

                            <div style={{ marginBottom: "1.5rem" }}>
                                <label style={labelStyle}>KARŞI TARAF POZİSYONU (opsiyonel)</label>
                                <textarea value={karsiTarafPozisyon} onChange={e => setKarsiTarafPozisyon(e.target.value)} rows={2}
                                    placeholder="Karşı tarafın bilinen tutumu, teklif ettiği miktar, sert mi uzlaşmacı mı vb..."
                                    style={{ ...inputStyle, resize: "vertical" }} />
                            </div>

                            <button
                                data-tur="arbkoc-hesapla"
                                onClick={analizBaslat}
                                disabled={analizYukleniyor || !davaOzeti.trim() || !musteriTalep || !musteriMin}
                                style={{
                                    padding: "0.65rem 1.75rem", borderRadius: 8, border: "none",
                                    background: (!analizYukleniyor && davaOzeti.trim() && musteriTalep && musteriMin) ? "var(--blue)" : "var(--surface-2)",
                                    color: (!analizYukleniyor && davaOzeti.trim() && musteriTalep && musteriMin) ? "#fff" : "var(--text-muted)",
                                    fontWeight: 600, fontSize: "0.9rem", cursor: "pointer",
                                }}
                            >
                                {analizYukleniyor ? <><Ikon name="saat" size={14} /> Hesaplanıyor...</> : <><Ikon name="grafik" size={14} /> BATNA/ZOPA Hesapla</>}
                            </button>
                        </div>
                    ) : (
                        /* Analiz sonucu */
                        <div>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                                <div style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>Analiz tamamlandı</div>
                                <button onClick={() => { setAnaliz(null); setTurGecmisi([]); }}
                                    style={{ padding: "0.35rem 0.8rem", borderRadius: 6, border: "1px solid var(--border-silver)", background: "transparent", color: "var(--text-muted)", cursor: "pointer", fontSize: "0.8rem" }}>
                                    Yeni Analiz
                                </button>
                            </div>

                            {/* BATNA */}
                            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.5rem" }}>BATNA — ANLAŞMADAN VAZGEÇİLİRSE</div>
                                <div style={{ fontSize: "1.5rem", fontWeight: 700, color: "var(--gold)", marginBottom: "0.35rem" }}>
                                    {tl(analiz.batna?.deger || 0)}
                                </div>
                                <div style={{ fontSize: "0.84rem", color: "var(--text-muted)", marginBottom: "0.5rem" }}>{analiz.batna?.aciklama}</div>
                                {analiz.batna?.risk_faktörleri?.length > 0 && (
                                    <div>
                                        {analiz.batna.risk_faktörleri.map((r, i) => (
                                            <div key={i} style={{ fontSize: "0.8rem", color: "var(--text-muted)", paddingLeft: "0.5rem", borderLeft: "2px solid var(--border-gold)", marginBottom: "0.2rem" }}><Ikon name="warn" size={12} /> {r}</div>
                                        ))}
                                    </div>
                                )}
                            </div>

                            {/* ZOPA */}
                            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.5rem" }}>ZOPA — ANLAŞMA ALANI</div>
                                <div style={{ display: "flex", alignItems: "center", gap: "1rem", marginBottom: "0.5rem" }}>
                                    <div style={{ textAlign: "center" }}>
                                        <div style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>Sizin Min.</div>
                                        <div style={{ fontSize: "1rem", fontWeight: 600, color: "var(--text)" }}>{tl(analiz.zopa?.musteri_min || 0)}</div>
                                    </div>
                                    <div style={{ flex: 1, height: 6, background: "var(--bg-2)", borderRadius: 3, position: "relative" }}>
                                        <div style={{ position: "absolute", inset: 0, background: analiz.zopa?.ortusme_var ? "var(--green,var(--success))" : "var(--red,var(--error-text))", borderRadius: 3, opacity: 0.5 }} />
                                    </div>
                                    <div style={{ textAlign: "center" }}>
                                        <div style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>Karşı Maks.</div>
                                        <div style={{ fontSize: "1rem", fontWeight: 600, color: "var(--text)" }}>{tl(analiz.zopa?.karsi_maks || 0)}</div>
                                    </div>
                                </div>
                                <div style={{ fontSize: "0.83rem", color: analiz.zopa?.ortusme_var ? "var(--green,var(--success))" : "var(--red,var(--error-text))", fontWeight: 600 }}>
                                    {analiz.zopa?.ortusme_var
                                        ? <><Ikon name="check" size={13} /> Anlaşma mümkün: {analiz.zopa.ortusme_araligi}</>
                                        : <><Ikon name="x" size={13} /> Anlaşma alanı örtüşmüyor — müzakere güç olacak</>}
                                </div>
                            </div>

                            {/* İlk Teklif */}
                            <div style={{ background: "var(--gold-glow)", border: "1px solid var(--border-gold)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--gold)", marginBottom: "0.4rem" }}><Ikon name="bilgi" size={13} /> ÖNERİLEN İLK TEKLİF</div>
                                <div style={{ fontSize: "1.4rem", fontWeight: 700, color: "var(--gold)", marginBottom: "0.3rem" }}>
                                    {tl(analiz.ilk_teklif?.miktar || 0)}
                                </div>
                                <div style={{ fontSize: "0.83rem", color: "var(--text-muted)", marginBottom: "0.3rem" }}>{analiz.ilk_teklif?.gercekce}</div>
                                <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", fontStyle: "italic" }}>
                                    Taktik: {analiz.ilk_teklif?.taktik_gerekcesi}
                                </div>
                            </div>

                            <button onClick={() => { setSekme("simulasyon"); setTeklifMiktar(String(analiz.ilk_teklif?.miktar || "")); }}
                                style={{ padding: "0.55rem 1.25rem", borderRadius: 8, border: "none", background: "var(--blue)", color: "#fff", fontWeight: 600, fontSize: "0.88rem", cursor: "pointer" }}>
                                <Ikon name="kisiler" size={14} /> Simülasyona Geç <Ikon name="ok" size={14} />
                            </button>
                        </div>
                    )}
                </div>
            )}

            {/* ── SEKME 2: Simülasyon ── */}
            {sekme === "simulasyon" && (
                <div>
                    {!analiz && (
                        <div style={{ padding: "2rem", textAlign: "center", color: "var(--text-muted)", fontSize: "0.88rem" }}>
                            Önce Hazırlık sekmesinden BATNA/ZOPA analizi yapın.
                        </div>
                    )}
                    {analiz && (
                        <div>
                            {/* Bağlam özeti */}
                            <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1.25rem", flexWrap: "wrap" }}>
                                <div style={{ background: "var(--surface)", borderRadius: 8, padding: "0.6rem 0.85rem", fontSize: "0.8rem" }}>
                                    <span style={{ color: "var(--text-muted)" }}>Müvekkil Talebi: </span>
                                    <span style={{ color: "var(--text)", fontWeight: 600 }}>{tl(parseFloat(musteriTalep) || 0)}</span>
                                </div>
                                <div style={{ background: "var(--surface)", borderRadius: 8, padding: "0.6rem 0.85rem", fontSize: "0.8rem" }}>
                                    <span style={{ color: "var(--text-muted)" }}>BATNA: </span>
                                    <span style={{ color: "var(--gold)", fontWeight: 600 }}>{tl(analiz.batna?.deger || 0)}</span>
                                </div>
                                <div style={{ background: "var(--surface)", borderRadius: 8, padding: "0.6rem 0.85rem", fontSize: "0.8rem" }}>
                                    <span style={{ color: "var(--text-muted)" }}>Min. Kabul: </span>
                                    <span style={{ color: "var(--text)", fontWeight: 600 }}>{tl(parseFloat(musteriMin) || 0)}</span>
                                </div>
                            </div>

                            {/* Tur geçmişi */}
                            {turGecmisi.length > 0 && (
                                <div style={{ marginBottom: "1.25rem" }}>
                                    {turGecmisi.map((tur, i) => (
                                        <div key={i} style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderLeft: `3px solid ${tepkiRengi(tur.simule.tepki)}`, borderRadius: 8, padding: "0.85rem 1rem", marginBottom: "0.5rem" }}>
                                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
                                                <div>
                                                    <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>Tur {i + 1} — Teklifiniz: </span>
                                                    <span style={{ fontWeight: 600, color: "var(--text)" }}>{tl(tur.teklif)}</span>
                                                </div>
                                                <span style={{ fontSize: "0.82rem", fontWeight: 700, color: tepkiRengi(tur.simule.tepki), background: "var(--bg-2)", padding: "0.2rem 0.6rem", borderRadius: 6, display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
                                                    {tur.simule.tepki === "kabul" ? <><Ikon name="check" size={13} /> KABUL</> : tur.simule.tepki === "ret" ? <><Ikon name="x" size={13} /> RET</> : <><Ikon name="ok" size={13} /> KT: {tl(tur.simule.karsi_teklif_miktar)}</>}
                                                </span>
                                            </div>
                                            <div style={{ fontSize: "0.83rem", color: "var(--text-muted)", marginBottom: "0.4rem" }}>{tur.simule.gerekce}</div>
                                            <div style={{ display: "flex", gap: "0.75rem", fontSize: "0.78rem" }}>
                                                <span style={{ color: olasilikRengi(tur.simule.anlasma_olasiligi) }}>
                                                    Anlaşma: %{tur.simule.anlasma_olasiligi}
                                                </span>
                                                <span style={{ color: "var(--text-muted)" }}>Ton: {tur.simule.duygusal_ton}</span>
                                            </div>
                                            {tur.simule.sonraki_hamle_tavsiyesi && (
                                                <div style={{ marginTop: "0.5rem", background: "var(--gold-glow)", borderRadius: 6, padding: "0.45rem 0.65rem", fontSize: "0.8rem", color: "var(--gold)" }}>
                                                    <Ikon name="bilgi" size={13} /> {tur.simule.sonraki_hamle_tavsiyesi}
                                                </div>
                                            )}
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Yeni teklif */}
                            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem" }}>
                                <div style={{ fontSize: "0.78rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.6rem" }}>
                                    {turGecmisi.length === 0 ? "İLK TEKLİFİNİZİ GİRİN" : `TUR ${turGecmisi.length + 1} — YENİ TEKLİF`}
                                </div>
                                <div style={{ display: "flex", gap: "0.75rem", alignItems: "flex-end" }}>
                                    <div style={{ flex: 1 }}>
                                        <label style={labelStyle}>TEKLİF MİKTARI (TL)</label>
                                        <input type="number" value={teklifMiktar} onChange={e => setTeklifMiktar(e.target.value)}
                                            placeholder={String(analiz.ilk_teklif?.miktar || "")} style={inputStyle} />
                                    </div>
                                    <button
                                        onClick={simuleEt}
                                        disabled={simYukleniyor || !teklifMiktar}
                                        style={{
                                            padding: "0.55rem 1.25rem", borderRadius: 8, border: "none",
                                            background: (!simYukleniyor && teklifMiktar) ? "var(--blue)" : "var(--surface-2)",
                                            color: (!simYukleniyor && teklifMiktar) ? "#fff" : "var(--text-muted)",
                                            fontWeight: 600, fontSize: "0.88rem", cursor: "pointer", whiteSpace: "nowrap",
                                        }}
                                    >
                                        {simYukleniyor ? <><Ikon name="saat" size={13} />...</> : <><Ikon name="kisiler" size={14} /> Simüle Et</>}
                                    </button>
                                </div>
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* ── SEKME 3: Strateji Raporu ── */}
            {sekme === "rapor" && (
                <div>
                    {!analiz ? (
                        <div style={{ padding: "2rem", textAlign: "center", color: "var(--text-muted)", fontSize: "0.88rem" }}>
                            Önce Hazırlık sekmesinden BATNA/ZOPA analizi yapın.
                        </div>
                    ) : (
                        <div>
                            {/* Genel strateji */}
                            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.5rem" }}>GENEL STRATEJİ</div>
                                <div style={{ fontSize: "0.88rem", color: "var(--text)", lineHeight: 1.6 }}>{analiz.genel_strateji}</div>
                            </div>

                            {/* Taktikler */}
                            {analiz.taktikler?.length > 0 && (
                                <div style={{ background: "var(--gold-glow)", border: "1px solid var(--border-gold)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                    <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--gold)", marginBottom: "0.5rem" }}><Ikon name="bilgi" size={13} /> MÜZAKEREDEKİ TAKTİKLER</div>
                                    {analiz.taktikler.map((t, i) => (
                                        <div key={i} style={{ fontSize: "0.84rem", color: "var(--text)", marginBottom: "0.35rem", paddingLeft: "0.6rem", borderLeft: "2px solid var(--border-gold)" }}>
                                            {t}
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Karşı taraf analizi */}
                            {analiz.karsi_taraf_analizi && (
                                <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                    <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--red,var(--error-text))", marginBottom: "0.5rem" }}><Ikon name="bilgi" size={13} /> KARŞI TARAF ANALİZİ</div>
                                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginBottom: "0.5rem" }}>
                                        <div style={{ fontSize: "0.82rem" }}>
                                            <span style={{ color: "var(--text-muted)" }}>BATNA tahmini: </span>
                                            <span style={{ color: "var(--text)", fontWeight: 600 }}>{analiz.karsi_taraf_analizi.batna_tahmini}</span>
                                        </div>
                                        <div style={{ fontSize: "0.82rem" }}>
                                            <span style={{ color: "var(--text-muted)" }}>Talep aralığı: </span>
                                            <span style={{ color: "var(--text)", fontWeight: 600 }}>{analiz.karsi_taraf_analizi.talep_araligi}</span>
                                        </div>
                                    </div>
                                    {analiz.karsi_taraf_analizi.baski_noktalari?.length > 0 && (
                                        <div>
                                            <div style={{ fontSize: "0.73rem", color: "var(--text-muted)", marginBottom: "0.3rem" }}>Baskı noktaları:</div>
                                            {analiz.karsi_taraf_analizi.baski_noktalari.map((b, i) => (
                                                <div key={i} style={{ fontSize: "0.81rem", color: "var(--text)", paddingLeft: "0.5rem", borderLeft: "2px solid var(--error-border)", marginBottom: "0.2rem" }}>
                                                    {b}
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            )}

                            {/* Simülasyon özeti */}
                            {turGecmisi.length > 0 && (
                                <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                    <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.5rem" }}>
                                        SİMÜLASYON GEÇMİŞİ — {turGecmisi.length} tur
                                    </div>
                                    {turGecmisi.map((tur, i) => (
                                        <div key={i} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", padding: "0.3rem 0", borderBottom: i < turGecmisi.length - 1 ? "1px solid var(--border-silver)" : "none" }}>
                                            <span style={{ color: "var(--text-muted)" }}>Tur {i + 1}: {tl(tur.teklif)}</span>
                                            <span style={{ color: tepkiRengi(tur.simule.tepki), fontWeight: 600, display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                                {tur.simule.tepki === "kabul" ? <><Ikon name="check" size={13} /> Kabul</> : tur.simule.tepki === "ret" ? <><Ikon name="x" size={13} /> Ret</> : <><Ikon name="ok" size={13} /> KT: {tl(tur.simule.karsi_teklif_miktar)}</>}
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Uyarı */}
                            {analiz.uyari && (
                                <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: 8, padding: "0.75rem 1rem", fontSize: "0.84rem", color: "var(--red,var(--error-text))" }}>
                                    <Ikon name="warn" size={13} /> {analiz.uyari}
                                </div>
                            )}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
