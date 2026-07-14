/**
 * RiskSkoruSekmesi.tsx — B5: Hukuki Risk Skoru (Sözleşme Analizi)
 *
 * Akış:
 *   1. Kullanıcı PDF/DOCX yükler veya metin yapıştırır
 *   2. POST /api/risk-skoru/analiz → job_id alır
 *   3. Polling: useJobStatus hook — GET /api/risk-skoru/durum/{job_id}
 *   4. Sonuç: Renk kodlu madde listesi + genel skor + düzeltme
 */

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { Ikon } from "./icons";

const API = "https://api.jussi.tr";

// ---------------------------------------------------------------------------
// Tip tanımları
// ---------------------------------------------------------------------------

interface RiskMadde {
    madde_no: number;
    icerik_ozet: string;
    risk_seviyesi: number;
    risk_aciklama: string;
    ilgili_kanun: string;
    yargitay_ref: string | null;
}

interface RiskAnaliz {
    genel_skor: number;
    maddeler: RiskMadde[];
    eksik_maddeler: string[];
    haksiz_sartlar: string[];
    genel_degerlendirme: string;
}

interface DurumCevap {
    analiz: RiskAnaliz | null;
    risk_skoru: number | null;
    duration_total: number;
}

// ---------------------------------------------------------------------------
// Yardımcı: Risk rengi
// ---------------------------------------------------------------------------

function riskRenk(seviye: number): string {
    if (seviye >= 8) return "var(--red, var(--error-text))";
    if (seviye >= 5) return "var(--gold, var(--gold))";
    return "var(--silver)";
}

function skorEtiket(skor: number): { label: string; color: string } {
    if (skor >= 71) return { label: "Yüksek Riskli", color: "var(--red, var(--error-text))" };
    if (skor >= 41) return { label: "Dikkat Gerektiriyor", color: "var(--gold, var(--gold))" };
    return { label: "Güvenli", color: "var(--success)" };
}

// ---------------------------------------------------------------------------
// Bileşen
// ---------------------------------------------------------------------------

export default function RiskSkoruSekmesi() {
    const { token } = useAuth();
    const fileRef = useRef<HTMLInputElement>(null);

    const [metin, setMetin] = useState("");
    const [dosyaAdi, setDosyaAdi] = useState("");
    const [dosya, setDosya] = useState<File | null>(null);
    const [sonuc, setSonuc] = useState<DurumCevap | null>(null);

    // Düzelt paneli
    const [duzeltMadde, setDuzeltMadde] = useState<RiskMadde | null>(null);
    const [duzeltSonuc, setDuzeltSonuc] = useState("");
    const [duzeltYukleniyor, setDuzeltYukleniyor] = useState(false);

    const authHeaders: Record<string, string> = token
        ? { Authorization: `Bearer ${token}` }
        : {};

    const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/risk-skoru/durum",
        {
            interval: 1000,
            maxAttempts: 120,
            headers: authHeaders,
            onDone: (sonucStr) => {
                try {
                    const analiz: RiskAnaliz = JSON.parse(sonucStr);
                    const risk_skoru = analiz.genel_skor ?? null;
                    setSonuc({ analiz, risk_skoru, duration_total: jobState.sure });
                } catch {
                    // JSON parse başarısız — analiz yok
                }
            },
        }
    );

    // duration_total'ı hook'un sure değeriyle senkronize tut
    useEffect(() => {
        if (jobState.durum === "tamamlandi" && sonuc) {
            setSonuc(prev => prev ? { ...prev, duration_total: jobState.sure } : prev);
        }
    }, [jobState.sure, jobState.durum]);

    const yukleniyor = jobState.durum === "isleniyor";
    const hata = jobState.hata;

    const ilerlemeMetni = yukleniyor
        ? "Sözleşme maddeleri inceleniyor..."
        : "";

    const authH = (): Record<string, string> => authHeaders;

    // --- Dosya seç ---
    const dosyaSec = (e: React.ChangeEvent<HTMLInputElement>) => {
        const f = e.target.files?.[0];
        if (!f) return;
        setDosya(f);
        setDosyaAdi(f.name);
        setMetin("");
        setSonuc(null);
        jobSifirla();
    };

    const bırakıldı = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        const f = e.dataTransfer.files[0];
        if (!f) return;
        setDosya(f);
        setDosyaAdi(f.name);
        setMetin("");
        setSonuc(null);
        jobSifirla();
    }, [jobSifirla]);

    // --- Analiz başlat ---
    const [submitHata, setSubmitHata] = useState("");
    const analizBaslat = async () => {
        if (!metin.trim() && !dosya) {
            setSubmitHata("Lütfen sözleşme metni girin veya dosya yükleyin.");
            return;
        }
        setSubmitHata("");
        setSonuc(null);
        jobSifirla();

        const formData = new FormData();
        if (dosya) {
            formData.append("dosya", dosya);
        } else {
            formData.append("metin", metin);
        }

        try {
            const res = await fetch(`${API}/api/risk-skoru/analiz`, {
                method: "POST",
                headers: authH(),
                body: formData,
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail || `HTTP ${res.status}`);
            }
            const { job_id } = await res.json();
            jobBaslat(job_id);
        } catch (e: unknown) {
            const msg = e instanceof Error ? e.message : String(e);
            setSubmitHata(msg);
        }
    };

    // --- Düzeltilmiş taslak ---
    const duzeltIstek = async (madde: RiskMadde) => {
        setDuzeltMadde(madde);
        setDuzeltSonuc("");
        setDuzeltYukleniyor(true);
        try {
            const res = await fetch(`${API}/api/risk-skoru/duzelt`, {
                method: "POST",
                headers: { ...authH(), "Content-Type": "application/json" },
                body: JSON.stringify({
                    madde_icerik: madde.icerik_ozet,
                    risk_aciklama: madde.risk_aciklama,
                    ilgili_kanun: madde.ilgili_kanun,
                }),
            });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            setDuzeltSonuc(data.duzeltilmis_madde || "");
        } catch (e: unknown) {
            const msg = e instanceof Error ? e.message : String(e);
            setDuzeltSonuc(`Hata: ${msg}`);
        } finally {
            setDuzeltYukleniyor(false);
        }
    };

    // --- Temizle ---
    const temizle = () => {
        setMetin("");
        setDosya(null);
        setDosyaAdi("");
        setSonuc(null);
        setSubmitHata("");
        setDuzeltMadde(null);
        setDuzeltSonuc("");
        jobSifirla();
        if (fileRef.current) fileRef.current.value = "";
    };

    // ---------------------------------------------------------------------------
    // Render
    // ---------------------------------------------------------------------------

    return (
        <div style={{ padding: "1.5rem", maxWidth: 900, margin: "0 auto" }}>
            <h2 style={{ marginBottom: "0.25rem", color: "var(--gold, var(--gold))" }}>
                Sözleşme Risk Analizi
            </h2>
            <p style={{ marginBottom: "1.5rem", color: "var(--silver)", fontSize: "0.85rem" }}>
                TBK / TTK / TKHK'ya göre madde bazlı risk taraması
            </p>

            {/* ---- Upload / Metin Girişi ---- */}
            {!sonuc && (
                <div style={{ marginBottom: "1.5rem" }}>
                    {/* Sürükle bırak alan */}
                    <div
                        onDragOver={e => e.preventDefault()}
                        onDrop={bırakıldı}
                        onClick={() => !dosyaAdi && fileRef.current?.click()}
                        style={{
                            border: "2px dashed var(--border-silver)",
                            borderRadius: 10,
                            padding: "2rem",
                            textAlign: "center",
                            cursor: dosyaAdi ? "default" : "pointer",
                            marginBottom: "1rem",
                            background: "var(--surface, var(--surface-2))",
                            position: "relative",
                        }}
                    >
                        {dosyaAdi ? (
                            <div>
                                <span style={{ color: "var(--gold)", fontWeight: 600 }}>
                                    {dosyaAdi}
                                </span>
                                <button
                                    onClick={e => { e.stopPropagation(); setDosya(null); setDosyaAdi(""); if (fileRef.current) fileRef.current.value = ""; }}
                                    style={{ marginLeft: "0.75rem", background: "none", border: "none", color: "var(--silver)", cursor: "pointer", display: "inline-flex", alignItems: "center" }}
                                >
                                    <Ikon name="x" size={15} />
                                </button>
                            </div>
                        ) : (
                            <>
                                <div style={{ marginBottom: "0.5rem", display: "flex", justifyContent: "center", color: "var(--silver)" }}><Ikon name="belge" size={32} /></div>
                                <div style={{ color: "var(--text)", marginBottom: "0.25rem" }}>
                                    PDF veya DOCX dosyasını sürükleyip bırakın
                                </div>
                                <div style={{ color: "var(--silver)", fontSize: "0.8rem" }}>
                                    veya tıklayarak dosya seçin
                                </div>
                            </>
                        )}
                        <input
                            ref={fileRef}
                            type="file"
                            accept=".pdf,.docx,.doc,.txt"
                            onChange={dosyaSec}
                            style={{ display: "none" }}
                        />
                    </div>

                    <div style={{ textAlign: "center", color: "var(--silver)", margin: "0.5rem 0", fontSize: "0.8rem" }}>
                        — veya metin yapıştır —
                    </div>

                    <textarea
                        data-tur="risk-metin"
                        value={metin}
                        onChange={e => { setMetin(e.target.value); setDosya(null); setDosyaAdi(""); }}
                        placeholder="Sözleşme metnini buraya yapıştırın..."
                        rows={8}
                        style={{
                            width: "100%",
                            boxSizing: "border-box",
                            padding: "0.75rem",
                            borderRadius: 8,
                            border: "1px solid var(--border-silver)",
                            background: "var(--surface)",
                            color: "var(--text)",
                            fontFamily: "inherit",
                            fontSize: "0.85rem",
                            resize: "vertical",
                        }}
                    />
                    <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.75rem" }}>
                        {(metin || dosyaAdi) && (
                            <button
                                onClick={temizle}
                                style={{ background: "none", border: "1px solid var(--border-silver)", borderRadius: 6, padding: "0.5rem 1rem", color: "var(--silver)", cursor: "pointer" }}
                            >
                                Temizle
                            </button>
                        )}
                        <button
                            data-tur="risk-analiz"
                            onClick={analizBaslat}
                            disabled={yukleniyor || (!metin.trim() && !dosya)}
                            style={{
                                background: yukleniyor ? "var(--surface-2)" : "var(--gold, var(--gold))",
                                color: yukleniyor ? "var(--silver)" : "#fff",
                                border: "none",
                                borderRadius: 6,
                                padding: "0.5rem 1.5rem",
                                fontWeight: 600,
                                cursor: yukleniyor ? "default" : "pointer",
                            }}
                        >
                            {yukleniyor ? "Analiz ediliyor..." : "Analiz Başlat"}
                        </button>
                    </div>
                </div>
            )}

            {/* ---- Hata ---- */}
            {(submitHata || hata) && (
                <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-text)", borderRadius: 8, padding: "0.75rem 1rem", marginBottom: "1rem", color: "var(--error-text)" }}>
                    {submitHata || hata}
                </div>
            )}

            {/* ---- Yükleniyor ---- */}
            {yukleniyor && (
                <div style={{ textAlign: "center", padding: "2rem", color: "var(--silver)" }}>
                    <div>{ilerlemeMetni}</div>
                    <div style={{ marginTop: "0.5rem", fontSize: "0.8rem" }}>Yapay zeka sözleşme maddelerini inceliyor, rapor hazırlanıyor...</div>
                </div>
            )}

            {/* ---- Sonuç ---- */}
            {sonuc?.analiz && (
                <div>
                    {/* Skor kartı */}
                    {(() => {
                        const skor = sonuc.risk_skoru ?? 0;
                        const etiket = skorEtiket(skor);
                        return (
                            <div style={{
                                background: "var(--surface)",
                                borderRadius: 12,
                                padding: "1.5rem",
                                marginBottom: "1.5rem",
                                border: `2px solid ${etiket.color}`,
                                display: "flex",
                                alignItems: "center",
                                justifyContent: "space-between",
                                flexWrap: "wrap",
                                gap: "1rem",
                            }}>
                                <div>
                                    <div style={{ fontSize: "0.8rem", color: "var(--silver)", marginBottom: "0.25rem" }}>
                                        RİSK SKORU
                                    </div>
                                    <div style={{ fontSize: "3rem", fontWeight: 700, color: etiket.color, lineHeight: 1 }}>
                                        {skor}
                                        <span style={{ fontSize: "1.2rem", color: "var(--silver)" }}>/100</span>
                                    </div>
                                    <div style={{ marginTop: "0.25rem", color: etiket.color, fontWeight: 600 }}>
                                        {etiket.label}
                                    </div>
                                </div>
                                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem", fontSize: "0.85rem" }}>
                                    <div>
                                        <span style={{ color: "var(--silver)" }}>Toplam madde: </span>
                                        <strong>{sonuc.analiz.maddeler.length}</strong>
                                    </div>
                                    <div>
                                        <span style={{ color: "var(--silver)" }}>Eksik madde: </span>
                                        <strong style={{ color: "var(--gold)" }}>{sonuc.analiz.eksik_maddeler.length}</strong>
                                    </div>
                                    <div>
                                        <span style={{ color: "var(--silver)" }}>Haksız şart: </span>
                                        <strong style={{ color: "var(--red, var(--error-text))" }}>{sonuc.analiz.haksiz_sartlar.length}</strong>
                                    </div>
                                    {sonuc.duration_total > 0 && (
                                        <div>
                                            <span style={{ color: "var(--silver)" }}>Süre: </span>
                                            {sonuc.duration_total.toFixed(1)}s
                                        </div>
                                    )}
                                </div>
                                <button
                                    onClick={temizle}
                                    style={{ background: "none", border: "1px solid var(--border-silver)", borderRadius: 6, padding: "0.4rem 1rem", color: "var(--silver)", cursor: "pointer", fontSize: "0.8rem" }}
                                >
                                    Yeni Analiz
                                </button>
                            </div>
                        );
                    })()}

                    {/* Genel değerlendirme */}
                    {sonuc.analiz.genel_degerlendirme && (
                        <div style={{ background: "var(--surface)", borderRadius: 8, padding: "1rem", marginBottom: "1.5rem", border: "1px solid var(--border-silver)" }}>
                            <div style={{ fontWeight: 600, marginBottom: "0.5rem", color: "var(--gold)" }}>
                                Genel Değerlendirme
                            </div>
                            <div style={{ color: "var(--text)", lineHeight: 1.7, fontSize: "0.9rem" }}>
                                {sonuc.analiz.genel_degerlendirme}
                            </div>
                        </div>
                    )}

                    {/* Maddeler */}
                    {sonuc.analiz.maddeler.length > 0 && (
                        <div style={{ marginBottom: "1.5rem" }}>
                            <div style={{ fontWeight: 600, marginBottom: "0.75rem", color: "var(--text)" }}>
                                Madde Bazlı Analiz ({sonuc.analiz.maddeler.length} madde)
                            </div>
                            {sonuc.analiz.maddeler
                                .sort((a, b) => b.risk_seviyesi - a.risk_seviyesi)
                                .map((madde) => (
                                    <div
                                        key={madde.madde_no}
                                        style={{
                                            background: "var(--surface)",
                                            borderRadius: 8,
                                            padding: "1rem",
                                            marginBottom: "0.75rem",
                                            borderLeft: `4px solid ${riskRenk(madde.risk_seviyesi)}`,
                                            border: `1px solid var(--border-silver)`,
                                            borderLeftWidth: 4,
                                            borderLeftColor: riskRenk(madde.risk_seviyesi),
                                        }}
                                    >
                                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.5rem" }}>
                                            <div>
                                                <span style={{ color: riskRenk(madde.risk_seviyesi), fontWeight: 700 }}>
                                                    Madde {madde.madde_no}
                                                </span>
                                                {madde.ilgili_kanun && (
                                                    <span style={{ marginLeft: "0.5rem", fontSize: "0.75rem", color: "var(--silver)", background: "var(--surface-2, var(--surface-2))", borderRadius: 4, padding: "0.1rem 0.4rem" }}>
                                                        {madde.ilgili_kanun}
                                                    </span>
                                                )}
                                            </div>
                                            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                                <span style={{
                                                    background: riskRenk(madde.risk_seviyesi),
                                                    color: "#fff",
                                                    borderRadius: 4,
                                                    padding: "0.1rem 0.5rem",
                                                    fontSize: "0.75rem",
                                                    fontWeight: 700,
                                                }}>
                                                    {madde.risk_seviyesi}/10
                                                </span>
                                                <button
                                                    onClick={() => duzeltIstek(madde)}
                                                    title="Düzeltilmiş taslak üret"
                                                    style={{ background: "none", border: "1px solid var(--border-silver)", borderRadius: 4, padding: "0.1rem 0.5rem", cursor: "pointer", fontSize: "0.75rem", color: "var(--silver)" }}
                                                >
                                                    Düzelt
                                                </button>
                                            </div>
                                        </div>
                                        <div style={{ color: "var(--text)", fontSize: "0.85rem", marginBottom: "0.35rem" }}>
                                            {madde.icerik_ozet}
                                        </div>
                                        <div style={{ color: "var(--silver)", fontSize: "0.8rem", fontStyle: "italic" }}>
                                            {madde.risk_aciklama}
                                        </div>
                                        {madde.yargitay_ref && (
                                            <div style={{ marginTop: "0.35rem", fontSize: "0.75rem", color: "var(--gold)" }}>
                                                Yargıtay: {madde.yargitay_ref}
                                            </div>
                                        )}
                                    </div>
                                ))}
                        </div>
                    )}

                    {/* Eksik maddeler */}
                    {sonuc.analiz.eksik_maddeler.length > 0 && (
                        <div style={{ marginBottom: "1.5rem" }}>
                            <div style={{ fontWeight: 600, marginBottom: "0.5rem", color: "var(--gold)" }}>
                                Eksik Olması Gereken Maddeler
                            </div>
                            <ul style={{ margin: 0, paddingLeft: "1.25rem" }}>
                                {sonuc.analiz.eksik_maddeler.map((m, i) => (
                                    <li key={i} style={{ color: "var(--text)", fontSize: "0.85rem", marginBottom: "0.25rem" }}>
                                        {m}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}

                    {/* Haksız şartlar */}
                    {sonuc.analiz.haksiz_sartlar.length > 0 && (
                        <div style={{ marginBottom: "1.5rem" }}>
                            <div style={{ fontWeight: 600, marginBottom: "0.5rem", color: "var(--red, var(--error-text))" }}>
                                Haksız Şartlar (TKHK md.5)
                            </div>
                            <ul style={{ margin: 0, paddingLeft: "1.25rem" }}>
                                {sonuc.analiz.haksiz_sartlar.map((s, i) => (
                                    <li key={i} style={{ color: "var(--text)", fontSize: "0.85rem", marginBottom: "0.25rem" }}>
                                        {s}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}
                </div>
            )}

            {/* ---- Düzelt Paneli ---- */}
            {duzeltMadde && (
                <div style={{
                    position: "fixed",
                    top: 0, left: 0, right: 0, bottom: 0,
                    background: "rgba(0,0,0,0.7)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    zIndex: 1000,
                }}>
                    <div style={{
                        background: "var(--bg-1, var(--surface-2))",
                        borderRadius: 12,
                        padding: "1.5rem",
                        width: "min(600px, 90vw)",
                        maxHeight: "80vh",
                        overflowY: "auto",
                        border: "1px solid var(--border-gold, var(--gold))",
                    }}>
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "1rem" }}>
                            <strong style={{ color: "var(--gold)" }}>
                                Madde {duzeltMadde.madde_no} — Düzeltilmiş Taslak
                            </strong>
                            <button
                                onClick={() => { setDuzeltMadde(null); setDuzeltSonuc(""); }}
                                style={{ background: "none", border: "none", color: "var(--silver)", cursor: "pointer", display: "inline-flex", alignItems: "center" }}
                            >
                                <Ikon name="x" size={16} />
                            </button>
                        </div>

                        <div style={{ marginBottom: "1rem" }}>
                            <div style={{ fontSize: "0.8rem", color: "var(--silver)", marginBottom: "0.25rem" }}>Orijinal:</div>
                            <div style={{ background: "var(--surface)", padding: "0.75rem", borderRadius: 6, fontSize: "0.85rem", color: "var(--text)" }}>
                                {duzeltMadde.icerik_ozet}
                            </div>
                        </div>

                        {duzeltYukleniyor ? (
                            <div style={{ textAlign: "center", padding: "2rem", color: "var(--silver)" }}>
                                Düzeltilmiş taslak üretiliyor...
                            </div>
                        ) : duzeltSonuc ? (
                            <div>
                                <div style={{ fontSize: "0.8rem", color: "var(--silver)", marginBottom: "0.25rem" }}>
                                    TBK Uyumlu Versiyon:
                                </div>
                                <div style={{ background: "var(--surface)", padding: "0.75rem", borderRadius: 6, fontSize: "0.85rem", color: "var(--text)", lineHeight: 1.7, whiteSpace: "pre-wrap" }}>
                                    {duzeltSonuc}
                                </div>
                                <button
                                    onClick={() => navigator.clipboard.writeText(duzeltSonuc)}
                                    style={{ marginTop: "0.75rem", background: "var(--blue)", color: "#fff", border: "none", borderRadius: 6, padding: "0.4rem 1rem", cursor: "pointer", fontWeight: 600, fontSize: "0.85rem" }}
                                >
                                    Kopyala
                                </button>
                            </div>
                        ) : null}
                    </div>
                </div>
            )}
        </div>
    );
}
