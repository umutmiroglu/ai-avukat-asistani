/**
 * CeliskiSekmesi.tsx — A2: Belgeler Arası Çelişki Tespiti
 *
 * Akış:
 *   1. Kullanıcı 2–10 belge yükler (her biri POST /api/celiski/yukle)
 *   2. "Çelişkileri Bul" → POST /api/celiski/analiz → job_id
 *   3. Polling: GET /api/celiski/durum/{job_id}  ← useJobStatus hook
 *   4. Sonuç: renk kodlu çelişki listesi (kritik/önemli/düşük)
 */

import React, { useRef, useState } from "react";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { Ikon } from "./icons";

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
    kritik: "var(--red, var(--error-text))",
    onemli: "var(--gold, var(--gold))",
    dusuk:  "var(--silver)",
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
    const [yuklemeHatasi, setYuklemeHatasi] = useState("");

    const authHeaders = (): Record<string, string> => {
        const h: Record<string, string> = {};
        if (token) h["Authorization"] = `Bearer ${token}`;
        return h;
    };

    const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/celiski/durum",
        {
            interval: 1000,
            maxAttempts: 150,
            headers: token ? { Authorization: `Bearer ${token}` } : {},
        }
    );

    const analizEdiliyor = jobState.durum === "isleniyor";

    // Parse the CeliskiAnaliz JSON from jobState.sonuc (string from hook)
    const sonuc: CeliskiAnaliz | null = (() => {
        if (jobState.durum !== "tamamlandi" || !jobState.sonuc) return null;
        try {
            return typeof jobState.sonuc === "string"
                ? JSON.parse(jobState.sonuc) as CeliskiAnaliz
                : jobState.sonuc as unknown as CeliskiAnaliz;
        } catch {
            return null;
        }
    })();

    const hata = yuklemeHatasi || (jobState.durum === "hata" ? jobState.hata : "");
    const ilerleme = jobState.adimlar.at(-1) ?? "";
    const sure = jobState.sure;

    // --- Dosya yükle ---
    const dosyaYukle = async (dosyalar: FileList | null) => {
        if (!dosyalar || dosyalar.length === 0) return;

        const mevcutSayisi = belgeler.length;
        const eklenecek = Array.from(dosyalar).slice(0, 10 - mevcutSayisi);
        if (eklenecek.length === 0) {
            setYuklemeHatasi("En fazla 10 belge yüklenebilir.");
            return;
        }

        setYukleniyor(true);
        setYuklemeHatasi("");

        for (const dosya of eklenecek) {
            const form = new FormData();
            form.append("dosya", dosya);
            form.append("etiket", dosya.name);

            try {
                const res = await fetch(`${API}/api/celiski/yukle`, {
                    method: "POST",
                    headers: authHeaders(),
                    body: form,
                });
                if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    setYuklemeHatasi(`"${dosya.name}" yüklenemedi: ${err.detail || res.status}`);
                    continue;
                }
                const data: YuklenenBelge = await res.json();
                setBelgeler(prev => [...prev, data]);
            } catch (e: unknown) {
                const msg = e instanceof Error ? e.message : String(e);
                setYuklemeHatasi(`"${dosya.name}" yüklenirken hata: ${msg}`);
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
                headers: authHeaders(),
            });
        } catch { /* silent */ }
        setBelgeler(prev => prev.filter(b => b.belge_id !== belge_id));
    };

    // --- Analiz başlat ---
    const analizBaslat = async () => {
        if (belgeler.length < 2) {
            setYuklemeHatasi("En az 2 belge yüklemelisiniz.");
            return;
        }
        setYuklemeHatasi("");
        jobSifirla();

        try {
            const res = await fetch(`${API}/api/celiski/analiz`, {
                method: "POST",
                headers: { ...authHeaders(), "Content-Type": "application/json" },
                body: JSON.stringify({ belge_idler: belgeler.map(b => b.belge_id) }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail || `HTTP ${res.status}`);
            }
            const { job_id } = await res.json();
            jobBaslat(job_id);
        } catch (e: unknown) {
            const msg = e instanceof Error ? e.message : String(e);
            setYuklemeHatasi(msg);
        }
    };

    // --- Temizle ---
    const temizle = () => {
        belgeler.forEach(b => belgeSil(b.belge_id));
        setBelgeler([]);
        setYuklemeHatasi("");
        jobSifirla();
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
            <h2 style={{ marginBottom: "0.25rem", color: "var(--gold, var(--gold))" }}>
                Çelişki Tespiti
            </h2>
            <p style={{ marginBottom: "1.5rem", color: "var(--silver)", fontSize: "0.85rem" }}>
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
                                        background: "var(--surface, var(--surface-2))",
                                        borderRadius: 7,
                                        border: "1px solid var(--border-silver)",
                                    }}
                                >
                                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                                        <span style={{
                                            background: "var(--gold, var(--gold))",
                                            color: "#fff",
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
                                        <Ikon name="cop" size={15} />
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}

                    {/* Ekle butonu */}
                    {belgeler.length < 10 && (
                        <button
                            data-tur="celiski-yukle"
                            onClick={() => fileRef.current?.click()}
                            disabled={yukleniyor}
                            style={{
                                width: "100%",
                                padding: "1.25rem",
                                border: "2px dashed var(--border-silver)",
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
                                    ? <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="belge" size={15} /> Belge ekle (PDF, DOCX, TXT)</span>
                                    : <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="belge" size={15} /> Başka belge ekle ({belgeler.length}/10)</span>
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
                                data-tur="celiski-analiz"
                                onClick={analizBaslat}
                                disabled={analizEdiliyor}
                                style={{
                                    background: analizEdiliyor ? "var(--surface-2)" : "var(--blue)",
                                    color: analizEdiliyor ? "var(--silver)" : "#fff",
                                    border: "none",
                                    borderRadius: 6,
                                    padding: "0.5rem 1.5rem",
                                    fontWeight: 600,
                                    cursor: analizEdiliyor ? "default" : "pointer",
                                }}
                            >
                                {analizEdiliyor ? "Analiz ediliyor..." : `Çelişkileri Bul (${belgeler.length} belge)`}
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
                <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-text)", borderRadius: 8, padding: "0.75rem 1rem", marginBottom: "1rem", color: "var(--error-text)" }}>
                    {hata}
                </div>
            )}

            {/* ---- Yükleniyor ---- */}
            {analizEdiliyor && (
                <div style={{ textAlign: "center", padding: "2rem", color: "var(--silver)" }}>
                    <div style={{ marginBottom: "0.5rem", color: "var(--silver)" }}><Ikon name="arama" size={32} /></div>
                    <div>{ilerleme || "Belgeler karşılaştırılıyor..."}</div>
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
                        border: `2px solid ${kritikler.length > 0 ? "var(--red, var(--error-text))" : "var(--gold, var(--gold))"}`,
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
                                    <span style={{ color: "var(--red, var(--error-text))", fontWeight: 700 }}>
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
                        <div style={{ background: "var(--error-bg)", border: "1px solid var(--red, var(--error-text))", borderRadius: 8, padding: "0.875rem 1rem", marginBottom: "1.25rem" }}>
                            <strong style={{ color: "var(--red, var(--error-text))" }}>Kritik Uyarı: </strong>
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
                            <div style={{ marginBottom: "0.5rem" }}><Ikon name="check" size={32} /></div>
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
                                        background: "var(--surface-2, var(--surface-2))",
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
                                        background: "var(--surface-2, var(--surface-2))",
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
                                        background: "var(--surface-2, var(--surface-2))",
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
