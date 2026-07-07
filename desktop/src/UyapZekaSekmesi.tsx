/**
 * UyapZekaSekmesi.tsx — B3: UYAP Zeka Katmanı
 *
 * Chrome extension'dan gelen UYAP olaylarını listeler.
 * Duruşma ve karar olayları için pipeline hazırlık raporunu gösterir.
 */

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext";
import { Ikon } from "./icons";

const API = "https://api.jussi.tr";

// ---------------------------------------------------------------------------
// Tipler
// ---------------------------------------------------------------------------

interface Aktivite {
    id: string;
    olay_tipi: string;
    dava_no: string;
    mahkeme: string;
    aciklama: string;
    pipeline_job: string;
    durum: string;
    olusturuldu: string;
}

// ---------------------------------------------------------------------------
// Sabitler
// ---------------------------------------------------------------------------

const OLAY_ETIKET: Record<string, string> = {
    yeni_dava:      "Yeni Dava",
    durusma_tarihi: "Duruşma Tarihi",
    karar:          "Karar",
    belge:          "Belge",
};

const OLAY_IKON: Record<string, string> = {
    yeni_dava:      "klasor",
    durusma_tarihi: "terazi",
    karar:          "tokmak",
    belge:          "belge",
};

const DURUM_RENK: Record<string, string> = {
    beklemede:   "var(--silver)",
    isleniyor:   "var(--gold)",
    tamamlandi:  "var(--green, var(--success))",
    hata:        "var(--red, var(--error-text))",
};

// ---------------------------------------------------------------------------
// Bileşen
// ---------------------------------------------------------------------------

export default function UyapZekaSekmesi() {
    const { token } = useAuth();

    const [aktiviteler, setAktiviteler] = useState<Aktivite[]>([]);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [secili, setSecili] = useState<Aktivite | null>(null);
    const [rapor, setRapor] = useState<string>("");
    const [raporYukleniyor, setRaporYukleniyor] = useState(false);
    const [hata, setHata] = useState("");
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    const authH = useCallback((): Record<string, string> => {
        const h: Record<string, string> = {};
        if (token) h["Authorization"] = `Bearer ${token}`;
        return h;
    }, [token]);

    // Aktiviteleri yükle
    const aktiviteleriYukle = useCallback(async () => {
        setYukleniyor(true);
        setHata("");
        try {
            const res = await fetch(`${API}/api/uyap/aktiviteler?limit=50`, {
                headers: authH(),
            });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            setAktiviteler(data.aktiviteler || []);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Aktiviteler yüklenemedi.");
        } finally {
            setYukleniyor(false);
        }
    }, [authH]);

    useEffect(() => {
        aktiviteleriYukle();
        const interval = setInterval(aktiviteleriYukle, 30000);
        return () => clearInterval(interval);
    }, [aktiviteleriYukle]);

    // Aktivite seç — raporu çek
    const aktiviteAc = useCallback(async (a: Aktivite) => {
        setSecili(a);
        setRapor("");
        setRaporYukleniyor(false);

        if (!a.pipeline_job) return;

        // Poll: pipeline sonucunu bekle
        setRaporYukleniyor(true);
        if (pollRef.current) clearInterval(pollRef.current);

        const poll = async () => {
            try {
                const res = await fetch(`${API}/api/uyap/durum/${a.pipeline_job}`, {
                    headers: authH(),
                });
                if (!res.ok) return;
                const d = await res.json();
                if (d.durum === "tamamlandi" && d.sonuc) {
                    setRapor(d.sonuc);
                    setRaporYukleniyor(false);
                    if (pollRef.current) clearInterval(pollRef.current);
                    // Aktivite listesini güncelle
                    setAktiviteler(prev =>
                        prev.map(x => x.id === a.id ? { ...x, durum: "tamamlandi" } : x)
                    );
                } else if (d.durum === "hata") {
                    setRapor("Rapor oluşturulurken hata oluştu.");
                    setRaporYukleniyor(false);
                    if (pollRef.current) clearInterval(pollRef.current);
                }
            } catch {
                // Sessizce devam
            }
        };

        await poll();
        pollRef.current = setInterval(poll, 3000);
    }, [authH]);

    useEffect(() => {
        return () => { if (pollRef.current) clearInterval(pollRef.current); };
    }, []);

    const tarihFormatla = (iso: string) => {
        try {
            return new Date(iso).toLocaleString("tr-TR", {
                day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
            });
        } catch { return iso; }
    };

    // ---------------------------------------------------------------------------
    // Render
    // ---------------------------------------------------------------------------

    return (
        <div style={{ display: "flex", height: "100%", gap: 0 }}>
            {/* Sol — Aktivite Listesi */}
            <div style={{
                width: 340,
                borderRight: "1px solid var(--border-silver)",
                display: "flex",
                flexDirection: "column",
                flexShrink: 0,
            }}>
                {/* Başlık */}
                <div style={{
                    padding: "16px 20px",
                    borderBottom: "1px solid var(--border-silver)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                }}>
                    <div data-tur="uyap_zeka-baslik">
                        <div style={{ fontSize: 15, fontWeight: 600, color: "var(--text)", display: "flex", alignItems: "center", gap: 6 }}>
                            <Ikon name="baglanti" size={15} /> UYAP Zekası
                        </div>
                        <div style={{ fontSize: 11, color: "var(--silver)", marginTop: 2 }}>
                            Chrome eklentisi otomatik tespiti
                        </div>
                    </div>
                    <button
                        data-tur="uyap_zeka-yenile"
                        onClick={aktiviteleriYukle}
                        disabled={yukleniyor}
                        style={{
                            padding: "5px 10px",
                            background: "var(--surface-1)",
                            border: "1px solid var(--border-silver)",
                            borderRadius: 6,
                            color: "var(--text)",
                            cursor: "pointer",
                            fontSize: 12,
                        }}
                    >
                        {yukleniyor ? <Ikon name="bekle" size={12} /> : "↻ Yenile"}
                    </button>
                </div>

                {/* Liste */}
                <div data-tur="uyap_zeka-liste" style={{ flex: 1, overflowY: "auto" }}>
                    {hata && (
                        <div style={{ padding: 16, color: "var(--red, var(--error-text))", fontSize: 13 }}>
                            {hata}
                        </div>
                    )}
                    {!hata && aktiviteler.length === 0 && !yukleniyor && (
                        <div style={{ padding: 24, textAlign: "center", color: "var(--silver)", fontSize: 13 }}>
                            <div style={{ marginBottom: 8 }}><Ikon name="baglanti" size={28} /></div>
                            <div>Henüz UYAP aktivitesi yok.</div>
                            <div style={{ marginTop: 6, fontSize: 12 }}>
                                Chrome eklentisini yükleyin ve UYAP'ta gezinin.
                            </div>
                        </div>
                    )}
                    {aktiviteler.map(a => (
                        <div
                            key={a.id}
                            onClick={() => aktiviteAc(a)}
                            style={{
                                padding: "12px 16px",
                                borderBottom: "1px solid var(--border-silver)",
                                cursor: "pointer",
                                background: secili?.id === a.id ? "var(--surface-1)" : "transparent",
                                transition: "background 0.15s",
                            }}
                        >
                            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                                <span style={{ fontSize: 16 }}>
                                    <Ikon name={OLAY_IKON[a.olay_tipi] ?? "liste"} size={16} />
                                </span>
                                <span style={{ fontSize: 13, fontWeight: 600, color: "var(--text)" }}>
                                    {OLAY_ETIKET[a.olay_tipi] || a.olay_tipi}
                                </span>
                                <span style={{
                                    marginLeft: "auto",
                                    fontSize: 10,
                                    padding: "2px 6px",
                                    borderRadius: 10,
                                    background: "var(--surface-1)",
                                    color: DURUM_RENK[a.durum] || "var(--silver)",
                                    border: `1px solid ${DURUM_RENK[a.durum] || "var(--border-silver)"}`,
                                }}>
                                    {a.durum === "beklemede" ? "Bekliyor" :
                                     a.durum === "isleniyor" ? "İşleniyor" :
                                     a.durum === "tamamlandi" ? "Tamamlandı" :
                                     a.durum === "hata" ? "Hata" : a.durum}
                                </span>
                            </div>
                            {a.dava_no && (
                                <div style={{ fontSize: 12, color: "var(--silver)", marginLeft: 24 }}>
                                    {a.dava_no}
                                    {a.mahkeme && ` — ${a.mahkeme}`}
                                </div>
                            )}
                            <div style={{ fontSize: 11, color: "var(--silver)", marginTop: 2, marginLeft: 24 }}>
                                {tarihFormatla(a.olusturuldu)}
                            </div>
                        </div>
                    ))}
                </div>
            </div>

            {/* Sağ — Detay Paneli */}
            <div style={{ flex: 1, padding: 24, overflowY: "auto" }}>
                {!secili ? (
                    <div style={{
                        height: "100%",
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        justifyContent: "center",
                        color: "var(--silver)",
                        gap: 12,
                    }}>
                        <Ikon name="terazi" size={48} />
                        <div style={{ fontSize: 15 }}>Bir aktivite seçin</div>
                        <div style={{ fontSize: 12, maxWidth: 300, textAlign: "center", lineHeight: 1.6 }}>
                            UYAP'ta duruşma tarihi belirleme veya karar sayfalarına gittiğinizde
                            otomatik analiz raporu hazırlanır.
                        </div>
                    </div>
                ) : (
                    <div>
                        {/* Başlık */}
                        <div style={{ marginBottom: 20 }}>
                            <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
                                <span style={{ fontSize: 24 }}>
                                    <Ikon name={OLAY_IKON[secili.olay_tipi] ?? "liste"} size={24} />
                                </span>
                                <h2 style={{ margin: 0, fontSize: 18, color: "var(--text)" }}>
                                    {OLAY_ETIKET[secili.olay_tipi] || secili.olay_tipi}
                                </h2>
                            </div>
                            {secili.dava_no && (
                                <div style={{ fontSize: 13, color: "var(--silver)" }}>
                                    <strong>Dava No:</strong> {secili.dava_no}
                                    {secili.mahkeme && <> | <strong>Mahkeme:</strong> {secili.mahkeme}</>}
                                </div>
                            )}
                            {secili.aciklama && (
                                <div style={{
                                    marginTop: 8,
                                    padding: 10,
                                    background: "var(--surface-1)",
                                    borderRadius: 6,
                                    fontSize: 13,
                                    color: "var(--text)",
                                    borderLeft: "3px solid var(--border-gold)",
                                }}>
                                    {secili.aciklama}
                                </div>
                            )}
                        </div>

                        {/* Rapor Alanı */}
                        {secili.pipeline_job ? (
                            raporYukleniyor ? (
                                <div style={{
                                    padding: 20,
                                    background: "var(--surface-1)",
                                    borderRadius: 8,
                                    textAlign: "center",
                                    color: "var(--silver)",
                                }}>
                                    <div style={{ marginBottom: 8 }}><Ikon name="bekle" size={24} /></div>
                                    <div style={{ fontSize: 14 }}>
                                        {secili.olay_tipi === "durusma_tarihi"
                                            ? "Duruşma hazırlık raporu hazırlanıyor..."
                                            : "Karar analizi yapılıyor..."}
                                    </div>
                                    <div style={{ fontSize: 12, marginTop: 4, color: "var(--silver)" }}>
                                        ~30-60 saniye
                                    </div>
                                </div>
                            ) : rapor ? (
                                <div>
                                    <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 10, color: "var(--gold)", display: "flex", alignItems: "center", gap: 6 }}>
                                        {secili.olay_tipi === "durusma_tarihi"
                                            ? <><Ikon name="terazi" size={13} /> Duruşma Hazırlık Raporu</>
                                            : <><Ikon name="tokmak" size={13} /> Karar Analizi</>}
                                    </div>
                                    <div style={{
                                        padding: 16,
                                        background: "var(--surface-1)",
                                        borderRadius: 8,
                                        fontSize: 13,
                                        lineHeight: 1.7,
                                        color: "var(--text)",
                                        whiteSpace: "pre-wrap",
                                    }}>
                                        {rapor}
                                    </div>
                                </div>
                            ) : (
                                <div style={{ fontSize: 13, color: "var(--silver)" }}>
                                    Rapor henüz hazır değil.
                                </div>
                            )
                        ) : (
                            <div style={{
                                padding: 16,
                                background: "var(--surface-1)",
                                borderRadius: 8,
                                fontSize: 13,
                                color: "var(--silver)",
                            }}>
                                Bu aktivite türü için otomatik rapor oluşturulmaz.
                                {secili.olay_tipi === "yeni_dava" && (
                                    <div style={{ marginTop: 8, color: "var(--text)", display: "flex", alignItems: "center", gap: 6 }}>
                                        <Ikon name="bilgi" size={13} /> Dava dosyası Dava Kasası'na otomatik eklendi.
                                    </div>
                                )}
                            </div>
                        )}
                    </div>
                )}
            </div>
        </div>
    );
}
