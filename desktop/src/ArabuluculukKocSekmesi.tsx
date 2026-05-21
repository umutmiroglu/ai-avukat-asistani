/**
 * ArabuluculukKocSekmesi.tsx — B6: Arabuluculuk Koç Modu
 *
 * 3 sekme:
 *   1. Hazırlık — BATNA/ZOPA form → hesapla
 *   2. Simülasyon — Teklif gir → karşı taraf tepkisi simüle et
 *   3. Strateji Raporu — Analiz özeti
 */

import React, { useRef, useState } from "react";
import { useAuth } from "./AuthContext";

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
    if (tepki === "kabul") return "var(--green, #4caf72)";
    if (tepki === "ret") return "var(--red, #e05252)";
    return "var(--gold, #c9a84c)";
}

function olasilikRengi(p: number) {
    if (p >= 60) return "var(--green, #4caf72)";
    if (p >= 35) return "var(--gold, #c9a84c)";
    return "var(--red, #e05252)";
}

// ---------------------------------------------------------------------------
// Polling yardımcısı
// ---------------------------------------------------------------------------

async function pollJob(
    endpointPath: string,
    authH: Record<string, string>,
    onDone: (data: Record<string, unknown>) => void,
    onError: (msg: string) => void,
) {
    let deneme = 0;
    const iv = setInterval(async () => {
        deneme++;
        try {
            const r = await fetch(`${API}${endpointPath}`, { headers: authH });
            if (!r.ok) { clearInterval(iv); onError(`HTTP ${r.status}`); return; }
            const d = await r.json();
            if (d.durum === "tamamlandi") { clearInterval(iv); onDone(d); return; }
            if (d.durum === "hata") { clearInterval(iv); onError(d.hata || "Bilinmeyen hata"); return; }
        } catch { /* devam */ }
        if (deneme >= 120) { clearInterval(iv); onError("Zaman aşımı — 120s geçti."); }
    }, 1000);
    return iv;
}

// ---------------------------------------------------------------------------
// Ana bileşen
// ---------------------------------------------------------------------------

export default function ArabuluculukKocSekmesi() {
    const { token } = useAuth();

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
    const [analizYukleniyor, setAnalizYukleniyor] = useState(false);

    // Simülasyon
    const [teklifMiktar, setTeklifMiktar] = useState("");
    const [simYukleniyor, setSimYukleniyor] = useState(false);
    const [turGecmisi, setTurGecmisi] = useState<TurKaydi[]>([]);

    // Hata
    const [hata, setHata] = useState("");

    function authH(): Record<string, string> {
        return token ? { Authorization: `Bearer ${token}` } : {};
    }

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
        setAnalizYukleniyor(true);
        setTurGecmisi([]);

        try {
            const r = await fetch(`${API}/api/arb-koc/analiz`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authH() },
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
            pollJob(
                `/api/arb-koc/durum/${d.job_id}`,
                authH(),
                (data) => {
                    setAnaliz((data.analiz as BatnaAnaliz) || null);
                    setAnalizYukleniyor(false);
                    setSekme("hazirlik"); // sonucu hazırlık sekmesinde göster
                },
                (msg) => { setHata(msg); setAnalizYukleniyor(false); },
            );
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Hata");
            setAnalizYukleniyor(false);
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
        setSimYukleniyor(true);

        const karsiTarafBatna = analiz?.batna?.deger || 0;

        try {
            const r = await fetch(`${API}/api/arb-koc/simule`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authH() },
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

            pollJob(
                `/api/arb-koc/sim-durum/${d.job_id}`,
                authH(),
                (data) => {
                    const simYanit = data.simule as SimuleYanit;
                    setTurGecmisi(prev => [...prev, { teklif: parseFloat(teklifMiktar), simule: simYanit }]);
                    setSimYukleniyor(false);
                    // Bir sonraki teklif için karşı teklifi öner
                    if (simYanit.karsi_teklif_miktar > 0) {
                        const orta = (parseFloat(teklifMiktar) + simYanit.karsi_teklif_miktar) / 2;
                        setTeklifMiktar(orta.toFixed(0));
                    }
                },
                (msg) => { setHata(msg); setSimYukleniyor(false); },
            );
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Hata");
            setSimYukleniyor(false);
        }
    }

    // ---------------------------------------------------------------------------
    // UI
    // ---------------------------------------------------------------------------

    const SEKME_LISTESI = [
        { id: "hazirlik" as const, label: "📊 Hazırlık" },
        { id: "simulasyon" as const, label: "🤝 Simülasyon" },
        { id: "rapor" as const, label: "📋 Strateji Raporu" },
    ];

    const tabStyle = (id: string) => ({
        padding: "0.45rem 1rem",
        borderRadius: 7,
        border: sekme === id ? "1.5px solid var(--gold)" : "1px solid transparent",
        background: sekme === id ? "rgba(201,168,76,0.1)" : "transparent",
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
                🤝 Arabuluculuk Koç Modu
            </h2>
            <p style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "1.25rem" }}>
                BATNA/ZOPA hesapla, müzakere stratejisi al, karşı taraf tepkisini simüle et.
            </p>

            {/* Sekmeler */}
            <div style={{ display: "flex", gap: "0.4rem", marginBottom: "1.5rem", borderBottom: "1px solid var(--border-silver)", paddingBottom: "0.75rem" }}>
                {SEKME_LISTESI.map(s => (
                    <button key={s.id} onClick={() => setSekme(s.id)} style={tabStyle(s.id)}>{s.label}</button>
                ))}
            </div>

            {hata && (
                <div style={{ background: "rgba(224,82,82,0.1)", border: "1px solid var(--red,#e05252)", borderRadius: 8, padding: "0.7rem 1rem", marginBottom: "1rem", color: "var(--red,#e05252)", fontSize: "0.85rem" }}>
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
                                <textarea value={davaOzeti} onChange={e => setDavaOzeti(e.target.value)} rows={3}
                                    placeholder="Anlaşmazlığın tarafları, konusu ve mevcut durum..."
                                    style={{ ...inputStyle, resize: "vertical" }} />
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" }}>
                                <div>
                                    <label style={labelStyle}>MÜVEKKİL TALEBİ (TL) *</label>
                                    <input type="number" value={musteriTalep} onChange={e => setMusteriTalep(e.target.value)}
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
                                onClick={analizBaslat}
                                disabled={analizYukleniyor || !davaOzeti.trim() || !musteriTalep || !musteriMin}
                                style={{
                                    padding: "0.65rem 1.75rem", borderRadius: 8, border: "none",
                                    background: (!analizYukleniyor && davaOzeti.trim() && musteriTalep && musteriMin) ? "var(--gold)" : "var(--surface-2)",
                                    color: (!analizYukleniyor && davaOzeti.trim() && musteriTalep && musteriMin) ? "#111" : "var(--text-muted)",
                                    fontWeight: 600, fontSize: "0.9rem", cursor: "pointer",
                                }}
                            >
                                {analizYukleniyor ? "⏳ Hesaplanıyor..." : "📊 BATNA/ZOPA Hesapla"}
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
                                            <div key={i} style={{ fontSize: "0.8rem", color: "var(--text-muted)", paddingLeft: "0.5rem", borderLeft: "2px solid var(--border-gold)", marginBottom: "0.2rem" }}>⚠ {r}</div>
                                        ))}
                                    </div>
                                )}
                            </div>

                            {/* ZOPA */}
                            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.5rem" }}>ZOPA — ANLAŞMA ALANI</div>
                                <div style={{ display: "flex", alignItems: "center", gap: "1rem", marginBottom: "0.5rem" }}>
                                    <div style={{ textAlign: "center" }}>
                                        <div style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>Senin Min.</div>
                                        <div style={{ fontSize: "1rem", fontWeight: 600, color: "var(--text)" }}>{tl(analiz.zopa?.musteri_min || 0)}</div>
                                    </div>
                                    <div style={{ flex: 1, height: 6, background: "var(--bg-2)", borderRadius: 3, position: "relative" }}>
                                        <div style={{ position: "absolute", inset: 0, background: analiz.zopa?.ortusme_var ? "var(--green,#4caf72)" : "var(--red,#e05252)", borderRadius: 3, opacity: 0.5 }} />
                                    </div>
                                    <div style={{ textAlign: "center" }}>
                                        <div style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>Karşı Maks.</div>
                                        <div style={{ fontSize: "1rem", fontWeight: 600, color: "var(--text)" }}>{tl(analiz.zopa?.karsi_maks || 0)}</div>
                                    </div>
                                </div>
                                <div style={{ fontSize: "0.83rem", color: analiz.zopa?.ortusme_var ? "var(--green,#4caf72)" : "var(--red,#e05252)", fontWeight: 600 }}>
                                    {analiz.zopa?.ortusme_var ? `✅ Anlaşma mümkün: ${analiz.zopa.ortusme_araligi}` : "❌ Anlaşma alanı örtüşmüyor — müzakere güç olacak"}
                                </div>
                            </div>

                            {/* İlk Teklif */}
                            <div style={{ background: "rgba(201,168,76,0.08)", border: "1px solid rgba(201,168,76,0.3)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--gold)", marginBottom: "0.4rem" }}>💡 ÖNERİLEN İLK TEKLİF</div>
                                <div style={{ fontSize: "1.4rem", fontWeight: 700, color: "var(--gold)", marginBottom: "0.3rem" }}>
                                    {tl(analiz.ilk_teklif?.miktar || 0)}
                                </div>
                                <div style={{ fontSize: "0.83rem", color: "var(--text-muted)", marginBottom: "0.3rem" }}>{analiz.ilk_teklif?.gercekce}</div>
                                <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", fontStyle: "italic" }}>
                                    Taktik: {analiz.ilk_teklif?.taktik_gerekcesi}
                                </div>
                            </div>

                            <button onClick={() => { setSekme("simulasyon"); setTeklifMiktar(String(analiz.ilk_teklif?.miktar || "")); }}
                                style={{ padding: "0.55rem 1.25rem", borderRadius: 8, border: "none", background: "var(--gold)", color: "#111", fontWeight: 600, fontSize: "0.88rem", cursor: "pointer" }}>
                                🤝 Simülasyona Geç →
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
                                                <span style={{ fontSize: "0.82rem", fontWeight: 700, color: tepkiRengi(tur.simule.tepki), background: "var(--bg-2)", padding: "0.2rem 0.6rem", borderRadius: 6 }}>
                                                    {tur.simule.tepki === "kabul" ? "✅ KABUL" : tur.simule.tepki === "ret" ? "❌ RET" : `↩ KT: ${tl(tur.simule.karsi_teklif_miktar)}`}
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
                                                <div style={{ marginTop: "0.5rem", background: "rgba(201,168,76,0.08)", borderRadius: 6, padding: "0.45rem 0.65rem", fontSize: "0.8rem", color: "var(--gold)" }}>
                                                    💡 {tur.simule.sonraki_hamle_tavsiyesi}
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
                                            background: (!simYukleniyor && teklifMiktar) ? "var(--gold)" : "var(--surface-2)",
                                            color: (!simYukleniyor && teklifMiktar) ? "#111" : "var(--text-muted)",
                                            fontWeight: 600, fontSize: "0.88rem", cursor: "pointer", whiteSpace: "nowrap",
                                        }}
                                    >
                                        {simYukleniyor ? "⏳..." : "🤝 Simüle Et"}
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
                                <div style={{ background: "rgba(201,168,76,0.07)", border: "1px solid rgba(201,168,76,0.25)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                    <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--gold)", marginBottom: "0.5rem" }}>💡 MÜZAKEREDEKİ TAKTİKLER</div>
                                    {analiz.taktikler.map((t, i) => (
                                        <div key={i} style={{ fontSize: "0.84rem", color: "var(--text)", marginBottom: "0.35rem", paddingLeft: "0.6rem", borderLeft: "2px solid var(--border-gold)" }}>
                                            {t}
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Karşı taraf analizi */}
                            {analiz.karsi_taraf_analizi && (
                                <div style={{ background: "rgba(224,82,82,0.07)", border: "1px solid rgba(224,82,82,0.25)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem" }}>
                                    <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--red,#e05252)", marginBottom: "0.5rem" }}>⚔️ KARŞI TARAF ANALİZİ</div>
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
                                                <div key={i} style={{ fontSize: "0.81rem", color: "var(--text)", paddingLeft: "0.5rem", borderLeft: "2px solid rgba(224,82,82,0.4)", marginBottom: "0.2rem" }}>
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
                                            <span style={{ color: tepkiRengi(tur.simule.tepki), fontWeight: 600 }}>
                                                {tur.simule.tepki === "kabul" ? "✅ Kabul" : tur.simule.tepki === "ret" ? "❌ Ret" : `↩ KT: ${tl(tur.simule.karsi_teklif_miktar)}`}
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Uyarı */}
                            {analiz.uyari && (
                                <div style={{ background: "rgba(224,82,82,0.08)", border: "1px solid rgba(224,82,82,0.3)", borderRadius: 8, padding: "0.75rem 1rem", fontSize: "0.84rem", color: "var(--red,#e05252)" }}>
                                    ⚠️ {analiz.uyari}
                                </div>
                            )}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
