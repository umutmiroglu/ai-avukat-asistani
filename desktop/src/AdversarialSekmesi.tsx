/**
 * AdversarialSekmesi.tsx — B2: Adversarial Dava Simülatörü
 *
 * Akış:
 *   1. Kurulum: dava özeti + argümanlar + mod seç
 *   2. Simülasyon başlat → job_id + session_id
 *   3. Polling: GET /api/adversarial/durum/{job_id}
 *   4. Sonuç: itirazlar listesi + hazırlık skoru + güçlü/zayıf yönler
 *   5. Yeni argüman ekle (çok turlu) → session üzerinden devam
 */

import React, { useState } from "react";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { Ikon } from "./icons";

const API = "https://api.jussi.tr";

// ---------------------------------------------------------------------------
// Tip tanımları
// ---------------------------------------------------------------------------

type Mod = "karsi_taraf" | "hakim" | "savci";

interface Itiraz {
    konu: string;
    hukuki_dayanak: string;
    guc_skoru: number;
    zayif_nokta: string;
    karsi_arguman: string;
}

interface AdversarialAnaliz {
    itirazlar: Itiraz[];
    hazirlik_skoru: number;
    kritik_zayifliklar: string[];
    guclu_yonler: string[];
    guclendirme_onerileri: string[];
    genel_degerlendirme: string;
}

// ---------------------------------------------------------------------------
// Yardımcılar
// ---------------------------------------------------------------------------

function gucRengi(skor: number): string {
    if (skor >= 8) return "var(--red, var(--error-text))";
    if (skor >= 5) return "var(--gold, var(--gold))";
    return "var(--silver)";
}

function hazirlikRengi(skor: number): string {
    if (skor >= 70) return "var(--green, var(--success))";
    if (skor >= 40) return "var(--gold, var(--gold))";
    return "var(--red, var(--error-text))";
}

const MOD_ETIKETLERI: Record<Mod, { label: string; aciklama: string }> = {
    karsi_taraf: { label: "Karşı Taraf", aciklama: "Rakip avukat gibi en güçlü itirazları üret" },
    hakim:       { label: "Hakim",       aciklama: "Tarafsız değerlendirme — argüman güçlü mü?" },
    savci:       { label: "Savcı",       aciklama: "Ceza davası — suçlama perspektifinden analiz" },
};

// ---------------------------------------------------------------------------
// Ana bileşen
// ---------------------------------------------------------------------------

export default function AdversarialSekmesi() {
    const { token } = useAuth();

    // Kurulum formu
    const [davaOzeti, setDavaOzeti] = useState("");
    const [argumanlar, setArgumanlar] = useState("");
    const [davaTuru, setDavaTuru] = useState("");
    const [mod, setMod] = useState<Mod>("karsi_taraf");

    // Simülasyon durumu
    const [sessionId, setSessionId] = useState<string | null>(null);
    const [analiz, setAnaliz] = useState<AdversarialAnaliz | null>(null);
    const [formHata, setFormHata] = useState("");

    // Yeni argüman (çok turlu)
    const [yeniArguman, setYeniArguman] = useState("");
    const [turNo, setTurNo] = useState(1);
    const [turYukleniyor, setTurYukleniyor] = useState(false);

    // Genişletilmiş itiraz
    const [acikItiraz, setAcikItiraz] = useState<number | null>(null);

    const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};

    const { state, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/adversarial/durum",
        {
            headers: authHeaders,
            onDone: (sonuc) => {
                setTurYukleniyor(false);
                try {
                    const parsed = JSON.parse(sonuc);
                    if (parsed && parsed.analiz) {
                        setAnaliz(parsed.analiz);
                    } else if (parsed && parsed.itirazlar !== undefined) {
                        setAnaliz(parsed as AdversarialAnaliz);
                    }
                } catch {
                    // sonuc düz string ise analiz parse edilemiyor — hata olarak göster
                }
            },
            onError: () => {
                setTurYukleniyor(false);
            },
        }
    );

    const yukleniyor = state.durum === "isleniyor" && !turYukleniyor;
    const bekliyor = state.durum === "isleniyor" || turYukleniyor;

    async function simulasyonBaslat() {
        if (!davaOzeti.trim() || !argumanlar.trim()) {
            setFormHata("Dava özeti ve argümanlar zorunludur.");
            return;
        }
        setFormHata("");
        setAnaliz(null);
        setTurNo(1);
        jobSifirla();

        try {
            const r = await fetch(`${API}/api/adversarial/baslat`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({
                    dava_ozeti: davaOzeti,
                    argumanlar,
                    mod,
                    dava_turu: davaTuru,
                }),
            });
            if (!r.ok) {
                const e = await r.json().catch(() => ({}));
                throw new Error(e.detail || `HTTP ${r.status}`);
            }
            const d = await r.json();
            setSessionId(d.session_id);
            jobBaslat(d.job_id);
        } catch (e: unknown) {
            setFormHata(e instanceof Error ? e.message : "Başlatma hatası");
        }
    }

    async function yeniArgumanGonder() {
        if (!yeniArguman.trim() || !sessionId) return;
        setTurYukleniyor(true);
        setFormHata("");
        setAnaliz(null);
        jobSifirla();

        try {
            const r = await fetch(`${API}/api/adversarial/yeni-arguman`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({ session_id: sessionId, yeni_arguman: yeniArguman }),
            });
            if (!r.ok) {
                const e = await r.json().catch(() => ({}));
                throw new Error(e.detail || `HTTP ${r.status}`);
            }
            const d = await r.json();
            setTurNo(d.tur_no);
            setYeniArguman("");
            jobBaslat(d.job_id);
        } catch (e: unknown) {
            setFormHata(e instanceof Error ? e.message : "Hata");
            setTurYukleniyor(false);
        }
    }

    function sifirla() {
        jobSifirla();
        setSessionId(null);
        setAnaliz(null);
        setFormHata("");
        setTurYukleniyor(false);
        setYeniArguman("");
        setTurNo(1);
        setAcikItiraz(null);
    }

    const hata = state.hata || formHata;

    // ---------------------------------------------------------------------------
    // Render — Kurulum
    // ---------------------------------------------------------------------------

    if (!analiz && !bekliyor) {
        return (
            <div style={{ padding: "1.5rem", maxWidth: 780, margin: "0 auto" }}>
                <h2 style={{ fontSize: "1.15rem", fontWeight: 600, marginBottom: "0.25rem", color: "var(--gold)", display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    <Ikon name="tokmak" size={16} /> Adversarial Dava Simülatörü
                </h2>
                <p style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "1.5rem" }}>
                    Karşı tarafın en güçlü itirazlarını öngör. Duruşma öncesi hazırlığını test et.
                </p>

                {hata && (
                    <div style={{ background: "var(--error-bg)", border: "1px solid var(--red,var(--error-text))", borderRadius: 8, padding: "0.75rem 1rem", marginBottom: "1rem", color: "var(--red,var(--error-text))", fontSize: "0.85rem" }}>
                        {hata}
                    </div>
                )}

                {/* Mod seçimi */}
                <div style={{ marginBottom: "1.25rem" }}>
                    <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginBottom: "0.5rem", fontWeight: 500 }}>SİMÜLASYON MODU</div>
                    <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                        {(Object.entries(MOD_ETIKETLERI) as [Mod, { label: string; aciklama: string }][]).map(([key, { label, aciklama }]) => (
                            <button
                                key={key}
                                onClick={() => setMod(key)}
                                style={{
                                    padding: "0.5rem 1rem",
                                    borderRadius: 8,
                                    border: mod === key ? "1.5px solid var(--gold)" : "1px solid var(--border-silver)",
                                    background: mod === key ? "var(--gold-glow)" : "transparent",
                                    color: mod === key ? "var(--gold)" : "var(--text-muted)",
                                    cursor: "pointer",
                                    fontSize: "0.85rem",
                                    fontWeight: mod === key ? 600 : 400,
                                    textAlign: "left",
                                }}
                                title={aciklama}
                            >
                                {label}
                            </button>
                        ))}
                    </div>
                    <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: "0.35rem" }}>
                        {MOD_ETIKETLERI[mod].aciklama}
                    </div>
                </div>

                {/* Dava türü */}
                <div style={{ marginBottom: "1rem" }}>
                    <label style={{ fontSize: "0.78rem", color: "var(--text-muted)", fontWeight: 500 }}>
                        DAVA TÜRÜ <span style={{ fontWeight: 400 }}>(opsiyonel)</span>
                    </label>
                    <input
                        value={davaTuru}
                        onChange={e => setDavaTuru(e.target.value)}
                        placeholder="Kira, iş davası, tazminat, ticari uyuşmazlık..."
                        style={{ display: "block", width: "100%", marginTop: "0.4rem", padding: "0.55rem 0.75rem", borderRadius: 8, border: "1px solid var(--border-silver)", background: "var(--surface)", color: "var(--text)", fontSize: "0.88rem" }}
                    />
                </div>

                {/* Dava özeti */}
                <div style={{ marginBottom: "1rem" }}>
                    <label style={{ fontSize: "0.78rem", color: "var(--text-muted)", fontWeight: 500 }}>
                        DAVA ÖZETİ <span style={{ color: "var(--red,var(--error-text))" }}>*</span>
                    </label>
                    <textarea
                        data-tur="adversarial-ozet"
                        value={davaOzeti}
                        onChange={e => setDavaOzeti(e.target.value)}
                        rows={4}
                        placeholder="Davanın tarafları, konusu, arka planı ve mevcut hukuki durum..."
                        style={{ display: "block", width: "100%", marginTop: "0.4rem", padding: "0.6rem 0.75rem", borderRadius: 8, border: "1px solid var(--border-silver)", background: "var(--surface)", color: "var(--text)", fontSize: "0.88rem", resize: "vertical" }}
                    />
                </div>

                {/* Avukatın argümanları */}
                <div style={{ marginBottom: "1.5rem" }}>
                    <label style={{ fontSize: "0.78rem", color: "var(--text-muted)", fontWeight: 500 }}>
                        AVUKATIN ARGÜMANLARI <span style={{ color: "var(--red,var(--error-text))" }}>*</span>
                    </label>
                    <textarea
                        data-tur="adversarial-argumanlar"
                        value={argumanlar}
                        onChange={e => setArgumanlar(e.target.value)}
                        rows={5}
                        placeholder="Savunmayı/davayı dayandırdığınız hukuki argümanlar, kanun maddeleri, emsal kararlar..."
                        style={{ display: "block", width: "100%", marginTop: "0.4rem", padding: "0.6rem 0.75rem", borderRadius: 8, border: "1px solid var(--border-silver)", background: "var(--surface)", color: "var(--text)", fontSize: "0.88rem", resize: "vertical" }}
                    />
                </div>

                <button
                    data-tur="adversarial-baslat"
                    onClick={simulasyonBaslat}
                    disabled={!davaOzeti.trim() || !argumanlar.trim()}
                    style={{
                        padding: "0.65rem 1.75rem",
                        borderRadius: 8,
                        border: "none",
                        background: davaOzeti.trim() && argumanlar.trim() ? "var(--blue)" : "var(--surface-2)",
                        color: davaOzeti.trim() && argumanlar.trim() ? "#fff" : "var(--text-muted)",
                        fontWeight: 600,
                        fontSize: "0.9rem",
                        cursor: davaOzeti.trim() && argumanlar.trim() ? "pointer" : "not-allowed",
                        display: "inline-flex", alignItems: "center", gap: "0.35rem",
                    }}
                >
                    <Ikon name="tokmak" size={15} /> Simülasyonu Başlat
                </button>
            </div>
        );
    }

    // ---------------------------------------------------------------------------
    // Render — Yükleniyor
    // ---------------------------------------------------------------------------

    if (bekliyor) {
        return (
            <div style={{ padding: "3rem", textAlign: "center" }}>
                <div style={{ marginBottom: "1rem", color: "var(--gold)" }}><Ikon name="tokmak" size={32} /></div>
                <div style={{ fontSize: "1rem", color: "var(--gold)", fontWeight: 600, marginBottom: "0.5rem" }}>
                    {turYukleniyor ? `Tur ${turNo} analiz ediliyor...` : "Adversarial analiz çalışıyor..."}
                </div>
                <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                    {MOD_ETIKETLERI[mod].label} modu — karşı argümanlar üretiliyor
                </div>
            </div>
        );
    }

    // ---------------------------------------------------------------------------
    // Render — Sonuçlar
    // ---------------------------------------------------------------------------

    if (!analiz) return null;

    const itirazlar = analiz.itirazlar || [];
    const sıraliItirazlar = [...itirazlar].sort((a, b) => b.guc_skoru - a.guc_skoru);

    return (
        <div style={{ padding: "1.5rem", maxWidth: 820, margin: "0 auto" }}>
            {/* Başlık + Sıfırla */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.25rem" }}>
                <h2 style={{ fontSize: "1.1rem", fontWeight: 600, color: "var(--gold)", display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    <Ikon name="tokmak" size={16} /> {MOD_ETIKETLERI[mod].label} Analizi
                    {turNo > 1 && <span style={{ fontSize: "0.8rem", fontWeight: 400, color: "var(--text-muted)", marginLeft: "0.5rem" }}>• Tur {turNo}</span>}
                </h2>
                <button
                    onClick={sifirla}
                    style={{ padding: "0.4rem 0.9rem", borderRadius: 6, border: "1px solid var(--border-silver)", background: "transparent", color: "var(--text-muted)", cursor: "pointer", fontSize: "0.82rem" }}
                >
                    Yeni Simülasyon
                </button>
            </div>

            {hata && (
                <div style={{ background: "var(--error-bg)", border: "1px solid var(--red,var(--error-text))", borderRadius: 8, padding: "0.75rem 1rem", marginBottom: "1rem", color: "var(--red,var(--error-text))", fontSize: "0.85rem" }}>
                    {hata}
                </div>
            )}

            {/* Hazırlık skoru */}
            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "1rem", display: "flex", alignItems: "center", gap: "1.5rem" }}>
                <div style={{ textAlign: "center", minWidth: 80 }}>
                    <div style={{ fontSize: "2rem", fontWeight: 700, color: hazirlikRengi(analiz.hazirlik_skoru) }}>
                        {analiz.hazirlik_skoru}
                    </div>
                    <div style={{ fontSize: "0.72rem", color: "var(--text-muted)", marginTop: "0.1rem" }}>/ 100</div>
                    <div style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>Hazırlık Skoru</div>
                </div>
                <div style={{ flex: 1 }}>
                    <div style={{ background: "var(--bg-2)", borderRadius: 4, height: 8, overflow: "hidden", marginBottom: "0.5rem" }}>
                        <div style={{ width: `${analiz.hazirlik_skoru}%`, height: "100%", background: hazirlikRengi(analiz.hazirlik_skoru), borderRadius: 4, transition: "width 0.4s ease" }} />
                    </div>
                    <p style={{ fontSize: "0.84rem", color: "var(--text-muted)", margin: 0, lineHeight: 1.5 }}>
                        {analiz.genel_degerlendirme}
                    </p>
                </div>
            </div>

            {/* Güçlü yönler + Kritik zayıflıklar */}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "1rem" }}>
                {analiz.guclu_yonler?.length > 0 && (
                    <div style={{ background: "var(--success-bg)", border: "1px solid var(--success-border)", borderRadius: 8, padding: "0.85rem" }}>
                        <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--green,var(--success))", marginBottom: "0.5rem", display: "flex", alignItems: "center", gap: "0.35rem" }}><Ikon name="check" size={13} /> GÜÇLÜ YÖNLER</div>
                        {analiz.guclu_yonler.map((g, i) => (
                            <div key={i} style={{ fontSize: "0.82rem", color: "var(--text)", marginBottom: "0.3rem", paddingLeft: "0.5rem", borderLeft: "2px solid var(--success-border)" }}>
                                {g}
                            </div>
                        ))}
                    </div>
                )}
                {analiz.kritik_zayifliklar?.length > 0 && (
                    <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-border)", borderRadius: 8, padding: "0.85rem" }}>
                        <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--red,var(--error-text))", marginBottom: "0.5rem", display: "flex", alignItems: "center", gap: "0.35rem" }}><Ikon name="warn" size={13} /> KRİTİK ZAYIFLIKLAR</div>
                        {analiz.kritik_zayifliklar.map((z, i) => (
                            <div key={i} style={{ fontSize: "0.82rem", color: "var(--text)", marginBottom: "0.3rem", paddingLeft: "0.5rem", borderLeft: "2px solid var(--error-border)" }}>
                                {z}
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* İtirazlar listesi */}
            <div style={{ marginBottom: "1rem" }}>
                <div style={{ fontSize: "0.8rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.6rem" }}>
                    {itirazlar.length} İTİRAZ TESPİT EDİLDİ — güç skoruna göre sıralı
                </div>
                {sıraliItirazlar.map((it, idx) => (
                    <div
                        key={idx}
                        style={{
                            background: "var(--surface)",
                            border: "1px solid var(--border-silver)",
                            borderLeft: `3px solid ${gucRengi(it.guc_skoru)}`,
                            borderRadius: 8,
                            padding: "0.85rem 1rem",
                            marginBottom: "0.5rem",
                            cursor: "pointer",
                        }}
                        onClick={() => setAcikItiraz(acikItiraz === idx ? null : idx)}
                    >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                            <div style={{ flex: 1 }}>
                                <div style={{ fontSize: "0.88rem", fontWeight: 600, color: "var(--text)", marginBottom: "0.2rem" }}>
                                    {it.konu}
                                </div>
                                <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                                    {it.hukuki_dayanak}
                                </div>
                            </div>
                            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginLeft: "0.75rem" }}>
                                <div style={{ fontSize: "0.78rem", fontWeight: 700, color: gucRengi(it.guc_skoru), background: "var(--bg-2)", padding: "0.2rem 0.5rem", borderRadius: 4 }}>
                                    {it.guc_skoru}/10
                                </div>
                                <span style={{ color: "var(--text-muted)", fontSize: "0.8rem" }}>
                                    {acikItiraz === idx ? "▲" : "▼"}
                                </span>
                            </div>
                        </div>

                        {acikItiraz === idx && (
                            <div style={{ marginTop: "0.85rem", paddingTop: "0.85rem", borderTop: "1px solid var(--border-silver)" }}>
                                <div style={{ marginBottom: "0.65rem" }}>
                                    <div style={{ fontSize: "0.73rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.3rem" }}>KARŞI ARGÜMAN</div>
                                    <div style={{ fontSize: "0.85rem", color: "var(--text)", lineHeight: 1.6 }}>{it.karsi_arguman}</div>
                                </div>
                                <div style={{ background: "var(--error-bg)", borderRadius: 6, padding: "0.6rem 0.75rem" }}>
                                    <div style={{ fontSize: "0.73rem", fontWeight: 600, color: "var(--red,var(--error-text))", marginBottom: "0.25rem" }}>SENİN ZAYIF NOKTAN</div>
                                    <div style={{ fontSize: "0.83rem", color: "var(--text)", lineHeight: 1.5 }}>{it.zayif_nokta}</div>
                                </div>
                            </div>
                        )}
                    </div>
                ))}
            </div>

            {/* Güçlendirme önerileri */}
            {analiz.guclendirme_onerileri?.length > 0 && (
                <div style={{ background: "var(--gold-glow)", border: "1px solid var(--border-gold)", borderRadius: 8, padding: "0.85rem 1rem", marginBottom: "1rem" }}>
                    <div style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--gold)", marginBottom: "0.5rem", display: "flex", alignItems: "center", gap: "0.35rem" }}><Ikon name="bilgi" size={13} /> GÜÇLENDİRME ÖNERİLERİ</div>
                    {analiz.guclendirme_onerileri.map((o, i) => (
                        <div key={i} style={{ fontSize: "0.83rem", color: "var(--text)", marginBottom: "0.35rem", paddingLeft: "0.6rem", borderLeft: "2px solid var(--border-gold)" }}>
                            {o}
                        </div>
                    ))}
                </div>
            )}

            {/* Yeni tur — argüman ekle */}
            <div style={{ background: "var(--surface)", border: "1px solid var(--border-silver)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "1rem" }}>
                <div style={{ fontSize: "0.8rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.6rem", display: "flex", alignItems: "center", gap: "0.35rem" }}>
                    <Ikon name="ekle" size={14} /> YENİ ARGÜMAN EKLE — Tur {turNo + 1}
                </div>
                <textarea
                    value={yeniArguman}
                    onChange={e => setYeniArguman(e.target.value)}
                    rows={3}
                    placeholder="Önceki itirazları yanıtlayan yeni argümanlar veya ek hukuki dayanak ekleyin..."
                    style={{ display: "block", width: "100%", marginBottom: "0.75rem", padding: "0.55rem 0.75rem", borderRadius: 8, border: "1px solid var(--border-silver)", background: "var(--bg)", color: "var(--text)", fontSize: "0.85rem", resize: "vertical" }}
                />
                <button
                    onClick={yeniArgumanGonder}
                    disabled={!yeniArguman.trim() || turYukleniyor}
                    style={{
                        padding: "0.5rem 1.2rem",
                        borderRadius: 7,
                        border: "none",
                        background: yeniArguman.trim() ? "var(--blue)" : "var(--surface-2)",
                        color: yeniArguman.trim() ? "#fff" : "var(--text-muted)",
                        fontWeight: 600,
                        fontSize: "0.85rem",
                        cursor: yeniArguman.trim() ? "pointer" : "not-allowed",
                        display: "inline-flex", alignItems: "center", gap: "0.35rem",
                    }}
                >
                    <Ikon name="tokmak" size={15} /> Yeniden Analiz Et
                </button>
            </div>
        </div>
    );
}
