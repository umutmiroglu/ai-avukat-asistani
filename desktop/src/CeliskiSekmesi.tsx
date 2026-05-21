/**
 * CeliskiSekmesi.tsx — A2: Belgeler Arası Çelişki Tespiti
 *
 * Akış:
 *   1. Kullanıcı 2–10 belge yükler (her biri POST /api/celiski/yukle)
 *   2. "Çelişkileri Bul" → POST /api/celiski/analiz → job_id
 *   3. Polling: GET /api/celiski/durum/{job_id}
 *   4. Sonuç: renk kodlu çelişki listesi (kritik/önemli/düşük)
 */

import React, { useRef, useState } from "react";
import { useAuth } from "./AuthContext";

const API = "https://api.jussi.tr";

// ---------------------------------------------------------------------------
// Tip tanımları
// ---------------------------------------------------------------------------

interface YuklenenBelge {
    belge_id: string;
    dosya_adi: string;
    etiket: string;
    karakter_sayisi: number;
}

interface Celiski {
    celiski_turu: "tarih" | "miktar" | "ifade" | "hukuki" | "imza" | string;
    belge_a: string;
    belge_b: string;
    konu: string;
    belge_a_ifade: string;
    belge_b_ifade: string;
    daha_guvenilir: string;
    hukuki_onemi: "kritik" | "onemli" | "dusuk" | string;
}

interface CeliskiAnaliz {
    celiski_sayisi: number;
    celiskiler: Celiski[];
    genel_degerlendirme: string;
    kritik_uyari: string | null;
}

// ---------------------------------------------------------------------------
// Yardımcılar
// ---------------------------------------------------------------------------

const ONEMI_RENK: Record<string, string> = {
    kritik: "var(--red, #e05252)",
    onemli: "var(--gold, #c9a84c)",
    dusuk:  "var(--silver, #7a9db5)",
};

const TUR_ETIKET: Record<string, string> = {
    tarih:  "Tarih",
    miktar: "Miktar",
    ifade:  "İfade",
    hukuki: "Hukuki",
    imza:   "İmza/Yetki",
};

// ---------------------------------------------------------------------------
// Bileşen
// ---------------------------------------------------------------------------

export default function CeliskiSekmesi() {
    const { token } = useAuth();
    const fileRef = useRef<HTMLInputElement>(null);

    const [belgeler, setBelgeler] = useState<YuklenenBelge[]>([]);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [analizediliyor, setAnalizEdiliyor] = useState(false);
    const [ilerleme, setIlerleme] = useState("");
    const [sonuc, setSonuc] = useState<CeliskiAnaliz | null>(null);
    const [hata, setHata] = useState("");
    const [sure, setSure] = useState(0);

    const authH = (): Record<string, string> => {
        const h: Record<string, string> = {};
        if (token) h["Authorization"] = `Bearer ${token}`;
        return h;
    };

    // --- Dosya yükle ---
    const dosyaYukle = async (dosyalar: FileList | null) => {
        if (!dosyalar || dosyalar.length === 0) return;

        const mevcutSayisi = belgeler.length;
        const eklenecek = Array.from(dosyalar).slice(0, 10 - mevcutSayisi);
        if (eklenecek.length === 0) {
            setHata("En fazla 10 belge yüklenebilir.");
            return;
        }

        setYukleniyor(true);
        setHata("");

        for (const dosya of eklenecek) {
            const form = new FormData();
            form.append("dosya", dosya);
            form.append("etiket", dosya.name);

            try {
                const res = await fetch(`${API}/api/celiski/yukle`, {
                    method: "POST",
                    headers: authH(),
                    body: form,
                });
                if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    setHata(`"${dosya.name}" yüklenemedi: ${err.detail || res.status}`);
                    continue;
                }
                const data: YuklenenBelge = await res.json();
                setBelgeler(prev => [...prev, data]);
            } catch (e: unknown) {
                const msg = e instanceof Error ? e.message : String(e);
                setHata(`"${dosya.name}" yüklenirken hata: ${msg}`);
            }
        }

        setYukleniyor(false);
        if (fileRef.current) fileRef.current.value = "";
    };

    // --- Belge sil ---
    const belgeSil = async (belge_id: string) => {
        try {
            await fetch(`${API}/api/celiski/belge/${belge_id}`, {
                method: "DELETE",
                headers: authH(),
            });
        } catch { /* silent */ }
        setBelgeler(prev => prev.filter(b => b.belge_id !== belge_id));
    };

    // --- Polling ---
    const pollDurum = async (jobId: string) => {
        const MAX = 150; // 2.5 dk
        for (let i = 0; i < MAX; i++) {
            await new Promise(r => setTimeout(r, 1000));
            try {
                const res = await fetch(`${API}/api/celiski/durum/${jobId}`, {
                    headers: authH(),
                });
                if (!res.ok) continue;
                const data = await res.json();

                if (data.durum === "tamamlandi") {
                    setSonuc(data.analiz);
                    setSure(data.duration_total ?? 0);
                    setAnalizEdiliyor(false);
                    setIlerleme("");
                    return;
                }
                if (data.durum === "hata") {
                    setHata(data.hata || "Analiz başarısız.");
                    setAnalizEdiliyor(false);
                    return;
                }
                if (i % 5 === 0) {
                    setIlerleme(`Belgeler karşılaştırılıyor... (~${120 - i}s)`);
                }
            } catch { /* geçici hata — tekrar dene */ }
        }
        setHata("Zaman aşımı. Lütfen tekrar deneyin.");
        setAnalizEdiliyor(false);
    };

    // --- Analiz başlat ---
    const analizBaslat = async () => {
        if (belgeler.length < 2) {
            setHata("En az 2 belge yüklemelisiniz.");
            return;
        }
        setAnalizEdiliyor(true);
        setHata("");
        setSonuc(null);
        setIlerleme("Analiz başlatılıyor...");

        try {
            const res = await fetch(`${API}/api/celiski/analiz`, {
                method: "POST",
                headers: { ...authH(), "Content-Type": "application/json" },
                body: JSON.stringify({ belge_idler: belgeler.map(b => b.belge_id) }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail || `HTTP ${res.status}`);
            }
            const { job_id } = await res.json();
            setIlerleme("Belgeler okunuyor, çelişkiler taranıyor...");
            await pollDurum(job_id);
        } catch (e: unknown) {
            const msg = e instanceof Error ? e.message : String(e);
            setHata(msg);
            setAnalizEdiliyor(false);
        }
    };

    // --- Temizle ---
    const temizle = () => {
        belgeler.forEach(b => belgeSil(b.belge_id));
        setBelgeler([]);
        setSonuc(null);
        setHata("");
        setIlerleme("");
        setSure(0);
    };

    // ---------------------------------------------------------------------------
    // Render
    // ---------------------------------------------------------------------------

    const celiskiler = sonuc?.celiskiler ?? [];
    const kritikler  = celiskiler.filter(c => c.hukuki_onemi === "kritik");
    const onemli     = celiskiler.filter(c => c.hukuki_onemi === "onemli");
    const dusuk      = celiskiler.filter(c => c.hukuki_onemi === "dusuk");

    return (
        <div style={{ padding: "1.5rem", maxWidth: 900, margin: "0 auto" }}>
            <h2 style={{ marginBottom: "0.25rem", color: "var(--gold, #c9a84c)" }}>
                Çelişki Tespiti
            </h2>
            <p style={{ marginBottom: "1.5rem", color: "var(--silver, #7a9db5)", fontSize: "0.85rem" }}>
                Dilekçe, sözleşme, tanık ifadesi ve mahkeme kararları arasındaki çelişkileri tespit et
            </p>

            {/* ---- Belge Yükleme ---- */}
            {!sonuc && (
                <div style={{ marginBottom: "1.5rem" }}>
                    {/* Yüklü belgeler listesi */}
                    {belgeler.length > 0 && (
                        <div style={{ marginBottom: "1rem" }}>
                            {belgeler.map((b, i) => (
                                <div
                                    key={b.belge_id}
                                    style={{
                                        display: "flex",
                                        alignItems: "center",
                                        justifyContent: "space-between",
                                        padding: "0.6rem 0.875rem",
                                        marginBottom: "0.4rem",
                                        background: "var(--surface, #0d1b24)",
                                        borderRadius: 7,
                                        border: "1px solid var(--border-silver, #3a4d5c)",
                                    }}
                                >
                                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                                        <span style={{
                                            background: "var(--gold, #c9a84c)",
                                            color: "#0d1820",
                                            borderRadius: 4,
                                            padding: "0.1rem 0.45rem",
                                            fontSize: "0.75rem",
                                            fontWeight: 700,
                                        }}>
                                            {i + 1}
                                        </span>
                                        <div>
                                            <div style={{ fontSize: "0.875rem", color: "var(--text)" }}>
                                                {b.etiket}
                                            </div>
                                            <div style={{ fontSize: "0.75rem", color: "var(--silver)" }}>
                                                {b.karakter_sayisi.toLocaleString("tr-TR")} karakter
                                            </div>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => belgeSil(b.belge_id)}
                                        style={{ background: "none", border: "none", color: "var(--silver)", cursor: "pointer", fontSize: "1rem", padding: "0.25rem" }}
                                        title="Belgeyi kaldır"
                                    >
                                        ✕
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}

                    {/* Ekle butonu */}
                    {belgeler.length < 10 && (
                        <button
                            onClick={() => fileRef.current?.click()}
                            disabled={yukleniyor}
                            style={{
                                width: "100%",
                                padding: "1.25rem",
                                border: "2px dashed var(--border-silver, #3a4d5c)",
                                borderRadius: 10,
                                background: "var(--surface)",
                                color: "var(--silver)",
                                cursor: yukleniyor ? "default" : "pointer",
                                fontSize: "0.9rem",
                                marginBottom: "0.75rem",
                            }}
                        >
                            {yukleniyor
                                ? "Yükleniyor..."
                                : belgeler.length === 0
                                    ? "📄 Belge ekle (PDF, DOCX, TXT)"
                                    : `📄 Başka belge ekle (${belgeler.length}/10)`
                            }
                        </button>
                    )}

                    <input
                        ref={fileRef}
                        type="file"
                        accept=".pdf,.docx,.doc,.txt"
                        multiple
                        onChange={e => dosyaYukle(e.target.files)}
                        style={{ display: "none" }}
                    />

                    {belgeler.length >= 2 && (
                        <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem" }}>
                            <button
                                onClick={temizle}
                                style={{ background: "none", border: "1px solid var(--border-silver)", borderRadius: 6, padding: "0.5rem 1rem", color: "var(--silver)", cursor: "pointer" }}
                            >
                                Temizle
                            </button>
                            <button
                                onClick={analizBaslat}
                                disabled={analizediliyor}
                                style={{
                                    background: analizediliyor ? "var(--surface-2)" : "var(--gold)",
                                    color: analizediliyor ? "var(--silver)" : "#0d1820",
                                    border: "none",
                                    borderRadius: 6,
                                    padding: "0.5rem 1.5rem",
                                    fontWeight: 600,
                                    cursor: analizediliyor ? "default" : "pointer",
                                }}
                            >
                                {analizediliyor ? "Analiz ediliyor..." : `Çelişkileri Bul (${belgeler.length} belge)`}
                            </button>
                        </div>
                    )}

                    {belgeler.length === 1 && (
                        <div style={{ color: "var(--silver)", fontSize: "0.8rem", textAlign: "center", marginTop: "0.5rem" }}>
                            En az 1 belge daha ekleyin
                        </div>
                    )}
                </div>
            )}

            {/* ---- Hata ---- */}
            {hata && (
                <div style={{ background: "#2a1515", border: "1px solid #e05252", borderRadius: 8, padding: "0.75rem 1rem", marginBottom: "1rem", color: "#e05252" }}>
                    {hata}
                </div>
            )}

            {/* ---- Yükleniyor ---- */}
            {analizediliyor && (
                <div style={{ textAlign: "center", padding: "2rem", color: "var(--silver)" }}>
                    <div style={{ fontSize: "2rem", marginBottom: "0.5rem" }}>🔍</div>
                    <div>{ilerleme}</div>
                    <div style={{ marginTop: "0.5rem", fontSize: "0.8rem" }}>
                        DeepSeek R1 belgeleri karşılaştırıyor, Claude Sonnet raporu hazırlıyor...
                    </div>
                </div>
            )}

            {/* ---- Sonuç ---- */}
            {sonuc && (
                <div>
                    {/* Özet kart */}
                    <div style={{
                        background: "var(--surface)",
                        borderRadius: 12,
                        padding: "1.25rem 1.5rem",
                        marginBottom: "1.5rem",
                        border: `2px solid ${kritikler.length > 0 ? "var(--red, #e05252)" : "var(--gold, #c9a84c)"}`,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        flexWrap: "wrap",
                        gap: "1rem",
                    }}>
                        <div>
                            <div style={{ fontSize: "0.8rem", color: "var(--silver)", marginBottom: "0.25rem" }}>
                                TOPLAM ÇELİŞKİ
                            </div>
                            <div style={{ fontSize: "2.5rem", fontWeight: 700, color: "var(--text)", lineHeight: 1 }}>
                                {sonuc.celiski_sayisi ?? celiskiler.length}
                            </div>
                        </div>
                        <div style={{ display: "flex", gap: "1.5rem", fontSize: "0.85rem" }}>
                            {kritikler.length > 0 && (
                                <div>
                                    <span style={{ color: "var(--red, #e05252)", fontWeight: 700 }}>
                                        {kritikler.length}
                                    </span>
                                    <span style={{ color: "var(--silver)", marginLeft: "0.3rem" }}>kritik</span>
                                </div>
                            )}
                            {onemli.length > 0 && (
                                <div>
                                    <span style={{ color: "var(--gold)", fontWeight: 700 }}>
                                        {onemli.length}
                                    </span>
                                    <span style={{ color: "var(--silver)", marginLeft: "0.3rem" }}>önemli</span>
                                </div>
                            )}
                            {dusuk.length > 0 && (
                                <div>
                                    <span style={{ color: "var(--silver)", fontWeight: 700 }}>
                                        {dusuk.length}
                                    </span>
                                    <span style={{ color: "var(--silver)", marginLeft: "0.3rem" }}>düşük</span>
                                </div>
                            )}
                            {sure > 0 && (
                                <div style={{ color: "var(--silver)" }}>
                                    {sure.toFixed(1)}s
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

                    {/* Kritik uyarı */}
                    {sonuc.kritik_uyari && (
                        <div style={{ background: "#2a1515", border: "1px solid var(--red, #e05252)", borderRadius: 8, padding: "0.875rem 1rem", marginBottom: "1.25rem" }}>
                            <strong style={{ color: "var(--red, #e05252)" }}>Kritik Uyarı: </strong>
                            <span style={{ color: "var(--text)", fontSize: "0.9rem" }}>{sonuc.kritik_uyari}</span>
                        </div>
                    )}

                    {/* Genel değerlendirme */}
                    {sonuc.genel_degerlendirme && (
                        <div style={{ background: "var(--surface)", borderRadius: 8, padding: "1rem", marginBottom: "1.5rem", border: "1px solid var(--border-silver)" }}>
                            <div style={{ fontWeight: 600, marginBottom: "0.4rem", color: "var(--gold)" }}>
                                Genel Değerlendirme
                            </div>
                            <div style={{ color: "var(--text)", fontSize: "0.9rem", lineHeight: 1.7 }}>
                                {sonuc.genel_degerlendirme}
                            </div>
                        </div>
                    )}

                    {/* Hiç çelişki yoksa */}
                    {celiskiler.length === 0 && (
                        <div style={{ textAlign: "center", padding: "2rem", color: "var(--silver)" }}>
                            <div style={{ fontSize: "2rem", marginBottom: "0.5rem" }}>✅</div>
                            <div>Belgeler arasında çelişki tespit edilmedi.</div>
                        </div>
                    )}

                    {/* Çelişki listesi — kritikten başla */}
                    {[...kritikler, ...onemli, ...dusuk].map((c, i) => (
                        <div
                            key={i}
                            style={{
                                background: "var(--surface)",
                                borderRadius: 8,
                                padding: "1rem",
                                marginBottom: "0.875rem",
                                borderLeft: `4px solid ${ONEMI_RENK[c.hukuki_onemi] ?? "var(--silver)"}`,
                                border: "1px solid var(--border-silver)",
                                borderLeftWidth: 4,
                                borderLeftColor: ONEMI_RENK[c.hukuki_onemi] ?? "var(--silver)",
                            }}
                        >
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.6rem" }}>
                                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                                    <span style={{
                                        background: ONEMI_RENK[c.hukuki_onemi] ?? "var(--silver)",
                                        color: "#fff",
                                        borderRadius: 4,
                                        padding: "0.1rem 0.5rem",
                                        fontSize: "0.7rem",
                                        fontWeight: 700,
                                        textTransform: "uppercase",
                                    }}>
                                        {c.hukuki_onemi}
                                    </span>
                                    <span style={{
                                        background: "var(--surface-2, #162530)",
                                        borderRadius: 4,
                                        padding: "0.1rem 0.45rem",
                                        fontSize: "0.7rem",
                                        color: "var(--silver)",
                                    }}>
                                        {TUR_ETIKET[c.celiski_turu] ?? c.celiski_turu}
                                    </span>
                                </div>
                            </div>

                            <div style={{ fontWeight: 600, color: "var(--text)", marginBottom: "0.6rem", fontSize: "0.9rem" }}>
                                {c.konu}
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "0.5rem" }}>
                                <div>
                                    <div style={{ fontSize: "0.7rem", color: "var(--silver)", marginBottom: "0.2rem" }}>
                                        {c.belge_a}
                                    </div>
                                    <div style={{
                                        background: "var(--surface-2, #162530)",
                                        borderRadius: 5,
                                        padding: "0.5rem",
                                        fontSize: "0.82rem",
                                        color: "var(--text)",
                                        fontStyle: "italic",
                                    }}>
                                        "{c.belge_a_ifade}"
                                    </div>
                                </div>
                                <div>
                                    <div style={{ fontSize: "0.7rem", color: "var(--silver)", marginBottom: "0.2rem" }}>
                                        {c.belge_b}
                                    </div>
                                    <div style={{
                                        background: "var(--surface-2, #162530)",
                                        borderRadius: 5,
                                        padding: "0.5rem",
                                        fontSize: "0.82rem",
                                        color: "var(--text)",
                                        fontStyle: "italic",
                                    }}>
                                        "{c.belge_b_ifade}"
                                    </div>
                                </div>
                            </div>

                            {c.daha_guvenilir && (
                                <div style={{ fontSize: "0.8rem", color: "var(--silver)", borderTop: "1px solid var(--border-silver)", paddingTop: "0.5rem" }}>
                                    <strong style={{ color: "var(--gold)" }}>Daha güvenilir:</strong>{" "}
                                    {c.daha_guvenilir}
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
