/**
 * DavaDnaSekmesi.tsx — B4: Dava DNA Haritası
 *
 * Belgelerden otomatik olarak:
 *   - Zaman Çizelgesi (kronolojik olaylar)
 *   - Taraf Ağı (ilişki haritası)
 *   - Delil Haritası (iddia → delil → güç skoru)
 *
 * Akış:
 *   1. Kullanıcı belgeler yükler (POST /api/dava-dna/yukle)
 *   2. "DNA Çıkar" → POST /api/dava-dna/olustur → job_id
 *   3. Polling: GET /api/dava-dna/durum/{job_id}
 *   4. Sonuç: 3 sekmeli DNA görünümü + DB'ye kayıt
 *   5. Kaydedilmiş DNA'lar: GET /api/dava-dna/liste → GET /api/dava-dna/{dava_id}
 */

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

const API = "https://api.jussi.tr";

// ---------------------------------------------------------------------------
// Tipler
// ---------------------------------------------------------------------------

interface YuklenenBelge {
    belge_id: string;
    dosya_adi: string;
    etiket: string;
    karakter_sayisi: number;
}

interface TimelineOlay {
    tarih: string;
    olay: string;
    belge: string;
    taraf: "davaci" | "davali" | "tarafsiz" | string;
    celiski: boolean;
}

interface Taraf {
    id: string;
    ad: string;
    rol: string;
    aciklama: string;
    iliskiler: { hedef: string; tur: string }[];
}

interface EvidenceDelil {
    ad: string;
    guc: "zayif" | "orta" | "guclu" | string;
    aciklama: string;
}

interface EvidenceIddia {
    iddia: string;
    belgeler: EvidenceDelil[];
    genel_guc: "zayif" | "orta" | "guclu" | string;
}

interface DavaDna {
    dava_id: string;
    dava_adi: string;
    timeline: TimelineOlay[];
    parties: Taraf[];
    evidence_map: EvidenceIddia[];
}

interface KayitliDna {
    id: string;
    dava_id: string;
    dava_adi: string;
    olusturuldu: string;
    guncellendi: string;
}

type Sekme = "timeline" | "taraflar" | "deliller";

// ---------------------------------------------------------------------------
// Renk yardımcıları
// ---------------------------------------------------------------------------

const TARAF_RENK: Record<string, string> = {
    davaci:   "var(--blue, var(--blue))",
    davali:   "var(--red, var(--error-text))",
    avukat:   "var(--gold, var(--gold))",
    bilirkisi:"var(--silver)",
    tanik:    "var(--silver)",
    tarafsiz: "var(--silver)",
    diger:    "var(--silver)",
};

const GUC_RENK: Record<string, string> = {
    guclu: "var(--green, var(--success))",
    orta:  "var(--gold, var(--gold))",
    zayif: "var(--red, var(--error-text))",
};

const GUC_ETIKET: Record<string, string> = {
    guclu: "Güçlü",
    orta:  "Orta",
    zayif: "Zayıf",
};

const ROL_ETIKET: Record<string, string> = {
    davaci:   "Davacı",
    davali:   "Davalı",
    avukat:   "Avukat",
    bilirkisi:"Bilirkişi",
    tanik:    "Tanık",
    tarafsiz: "Tarafsız",
    diger:    "Diğer",
};

// ---------------------------------------------------------------------------
// Bileşen
// ---------------------------------------------------------------------------

const DNA_ACIKLAMALAR: Record<Sekme, [string, string]> = {
    timeline: ["Zaman Çizelgesi", "Belgelerden otomatik çıkarılan kronolojik olaylar ve deliller"],
    taraflar: ["Taraf Ağı",       "Rol bazlı taraf gruplaması ve aralarındaki ilişki haritası"],
    deliller: ["Delil Haritası",  "İddia → destekleyici belgeler → güç skoru görselleştirmesi"],
};

export default function DavaDnaSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();

    // Yükleme durumu
    const [belgeler, setBelgeler] = useState<YuklenenBelge[]>([]);
    const [belgeYukleniyor, setBelgeYukleniyor] = useState(false);
    const [davaId, setDavaId] = useState("");
    const [davaAdi, setDavaAdi] = useState("");

    // Analiz durumu
    const [analizediliyor, setAnalizEdiliyor] = useState(false);
    const [ilerleme, setIlerleme] = useState("");

    // Sonuç
    const [dna, setDna] = useState<DavaDna | null>(null);
    const [aktifSekme, setAktifSekme] = useState<Sekme>("timeline");

    // Kayıtlı DNA'lar
    const [kayitlilar, setKayitlilar] = useState<KayitliDna[]>([]);
    const [mod, setMod] = useState<"yeni" | "kayitli">("yeni");

    const [hata, setHata] = useState("");
    const fileRef = useRef<HTMLInputElement>(null);
    const jobIdRef = useRef<string>("");

    const authH = useCallback((): Record<string, string> => {
        const h: Record<string, string> = {};
        if (token) h["Authorization"] = `Bearer ${token}`;
        return h;
    }, [token]);

    const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/dava-dna/durum",
        { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );

    // Kayıtlı DNA'ları yükle
    const kayitliYukle = useCallback(async () => {
        try {
            const res = await fetch(`${API}/api/dava-dna/liste`, { headers: authH() });
            if (!res.ok) return;
            const data = await res.json();
            setKayitlilar(data.davalar || []);
        } catch { /* sessiz */ }
    }, [authH]);

    useEffect(() => { kayitliYukle(); }, [kayitliYukle]);

    // Job tamamlandığında ya da hata olduğunda çalışır
    useEffect(() => {
        if (jobState.durum === "tamamlandi") {
            // Durum endpoint'inden DNA verisini çek
            const jid = jobIdRef.current;
            if (!jid) return;
            fetch(`${API}/api/dava-dna/durum/${jid}`, { headers: authH() })
                .then(r => r.ok ? r.json() : Promise.reject(`HTTP ${r.status}`))
                .then(d => {
                    if (d.dna) setDna(d.dna);
                    setAnalizEdiliyor(false);
                    setIlerleme("");
                    kayitliYukle();
                })
                .catch(() => {
                    setAnalizEdiliyor(false);
                    setIlerleme("");
                    kayitliYukle();
                });
        } else if (jobState.durum === "hata") {
            setHata("Analiz başarısız: " + (jobState.hata || "Bilinmeyen hata."));
            setAnalizEdiliyor(false);
        } else if (jobState.durum === "isleniyor") {
            setIlerleme("DNA çıkarımı yapılıyor...");
        }
    }, [jobState.durum, jobState.hata, authH, kayitliYukle]);

    // Belge yükle
    const belgeYukle = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const dosyalar = Array.from(e.target.files || []);
        if (!dosyalar.length) return;
        setBelgeYukleniyor(true);
        setHata("");

        for (const dosya of dosyalar) {
            const form = new FormData();
            form.append("dosya", dosya);
            form.append("etiket", dosya.name.replace(/\.[^.]+$/, ""));
            try {
                const res = await fetch(`${API}/api/dava-dna/yukle`, {
                    method: "POST",
                    headers: authH(),
                    body: form,
                });
                if (!res.ok) throw new Error(`HTTP ${res.status}`);
                const data = await res.json();
                setBelgeler(prev => [...prev, data]);
            } catch (err: unknown) {
                setHata(`${dosya.name} yüklenemedi: ${err instanceof Error ? err.message : err}`);
            }
        }

        setBelgeYukleniyor(false);
        if (fileRef.current) fileRef.current.value = "";
    };

    const belgeSil = (belge_id: string) => {
        setBelgeler(prev => prev.filter(b => b.belge_id !== belge_id));
    };

    // DNA analizi başlat
    const analizBaslat = async () => {
        if (!belgeler.length) { setHata("En az 1 belge yükleyin."); return; }
        if (!davaId.trim()) { setHata("Dava numarası girin."); return; }

        setAnalizEdiliyor(true);
        setHata("");
        setDna(null);
        jobSifirla();
        setIlerleme("Belgeler analiz ediliyor...");

        try {
            const res = await fetch(`${API}/api/dava-dna/olustur`, {
                method: "POST",
                headers: { ...authH(), "Content-Type": "application/json" },
                body: JSON.stringify({
                    dava_id: davaId.trim(),
                    dava_adi: davaAdi.trim() || davaId.trim(),
                    belge_idler: belgeler.map(b => b.belge_id),
                }),
            });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const { job_id } = await res.json();

            jobIdRef.current = job_id;
            jobBaslat(job_id);

        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bilinmeyen hata.");
            setAnalizEdiliyor(false);
        }
    };

    // Kayıtlı DNA yükle
    const kayitliDnaAc = async (kayitli: KayitliDna) => {
        try {
            const res = await fetch(`${API}/api/dava-dna/${kayitli.dava_id}`, {
                headers: authH(),
            });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const data = await res.json();
            setDna(data);
            setMod("yeni");
            setAktifSekme("timeline");
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "DNA yüklenemedi.");
        }
    };

    const tarihFormatla = (iso: string) => {
        if (!iso) return "—";
        try {
            const d = new Date(iso);
            if (isNaN(d.getTime())) return iso;
            return d.toLocaleDateString("tr-TR", { day: "2-digit", month: "long", year: "numeric" });
        } catch { return iso; }
    };

    // ---------------------------------------------------------------------------
    // Render: DNA görünümleri
    // ---------------------------------------------------------------------------

    const renderTimeline = () => {
        if (!dna?.timeline?.length) return (
            <div style={{ color: "var(--silver)", textAlign: "center", padding: 40 }}>
                Zaman çizelgesi verisi bulunamadı.
            </div>
        );

        const sirali = [...dna.timeline].sort((a, b) =>
            (a.tarih || "").localeCompare(b.tarih || "")
        );

        return (
            <div style={{ position: "relative", paddingLeft: 32 }}>
                {/* Dikey çizgi */}
                <div style={{
                    position: "absolute",
                    left: 11,
                    top: 8,
                    bottom: 8,
                    width: 2,
                    background: "var(--border-silver)",
                }} />

                {sirali.map((olay, i) => (
                    <div key={i} style={{ display: "flex", gap: 16, marginBottom: 20, position: "relative" }}>
                        {/* Nokta */}
                        <div style={{
                            position: "absolute",
                            left: -21,
                            top: 4,
                            width: 10,
                            height: 10,
                            borderRadius: "50%",
                            background: olay.celiski
                                ? "var(--red, var(--error-text))"
                                : TARAF_RENK[olay.taraf] || "var(--silver)",
                            border: "2px solid var(--bg)",
                            flexShrink: 0,
                        }} />

                        <div style={{ flex: 1 }}>
                            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                                <span style={{
                                    fontSize: 12,
                                    fontWeight: 600,
                                    color: "var(--gold)",
                                    fontFamily: "monospace",
                                }}>
                                    {tarihFormatla(olay.tarih)}
                                </span>
                                {olay.celiski && (
                                    <span style={{
                                        fontSize: 10,
                                        padding: "1px 6px",
                                        background: "var(--error-bg)",
                                        color: "var(--red, var(--error-text))",
                                        borderRadius: 10,
                                        display: "inline-flex", alignItems: "center", gap: 3,
                                    }}>
                                        <Ikon name="warn" size={11} /> Çelişki
                                    </span>
                                )}
                                <span style={{
                                    fontSize: 10,
                                    padding: "1px 6px",
                                    background: "var(--surface-1)",
                                    color: TARAF_RENK[olay.taraf] || "var(--silver)",
                                    borderRadius: 10,
                                }}>
                                    {olay.taraf === "davaci" ? "Davacı" :
                                     olay.taraf === "davali" ? "Davalı" : "Tarafsız"}
                                </span>
                            </div>
                            <div style={{ fontSize: 13, color: "var(--text)", fontWeight: 500 }}>
                                {olay.olay}
                            </div>
                            {olay.belge && (
                                <div style={{ fontSize: 11, color: "var(--silver)", marginTop: 2, display: "flex", alignItems: "center", gap: 4 }}>
                                    <Ikon name="belge" size={11} /> {olay.belge}
                                </div>
                            )}
                        </div>
                    </div>
                ))}
            </div>
        );
    };

    const renderTaraflar = () => {
        if (!dna?.parties?.length) return (
            <div style={{ color: "var(--silver)", textAlign: "center", padding: 40 }}>
                Taraf verisi bulunamadı.
            </div>
        );

        // Grupla: rol bazlı
        const gruplar: Record<string, Taraf[]> = {};
        for (const t of dna.parties) {
            const grup = t.rol || "diger";
            if (!gruplar[grup]) gruplar[grup] = [];
            gruplar[grup].push(t);
        }

        return (
            <div>
                {Object.entries(gruplar).map(([rol, taraflar]) => (
                    <div key={rol} style={{ marginBottom: 20 }}>
                        <div style={{
                            fontSize: 11,
                            fontWeight: 700,
                            letterSpacing: 1,
                            color: TARAF_RENK[rol] || "var(--silver)",
                            textTransform: "uppercase",
                            marginBottom: 8,
                            paddingBottom: 4,
                            borderBottom: `1px solid ${TARAF_RENK[rol] || "var(--border-silver)"}`,
                        }}>
                            {ROL_ETIKET[rol] || rol}
                        </div>
                        <div style={{ display: "grid", gap: 10 }}>
                            {taraflar.map(t => (
                                <div key={t.id} style={{
                                    padding: 14,
                                    background: "var(--surface-1)",
                                    borderRadius: 8,
                                    borderLeft: `3px solid ${TARAF_RENK[t.rol] || "var(--border-silver)"}`,
                                }}>
                                    <div style={{ fontWeight: 600, color: "var(--text)", marginBottom: 4 }}>
                                        {t.ad}
                                    </div>
                                    {t.aciklama && (
                                        <div style={{ fontSize: 12, color: "var(--silver)", marginBottom: 8 }}>
                                            {t.aciklama}
                                        </div>
                                    )}
                                    {t.iliskiler?.length > 0 && (
                                        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                                            {t.iliskiler.map((il, j) => {
                                                const hedef = dna.parties.find(p => p.id === il.hedef);
                                                return (
                                                    <span key={j} style={{
                                                        fontSize: 11,
                                                        padding: "2px 8px",
                                                        background: "var(--bg)",
                                                        borderRadius: 10,
                                                        color: "var(--silver)",
                                                    }}>
                                                        {il.tur} → {hedef?.ad || il.hedef}
                                                    </span>
                                                );
                                            })}
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                ))}
            </div>
        );
    };

    const renderDeliller = () => {
        if (!dna?.evidence_map?.length) return (
            <div style={{ color: "var(--silver)", textAlign: "center", padding: 40 }}>
                Delil haritası verisi bulunamadı.
            </div>
        );

        return (
            <div style={{ display: "grid", gap: 16 }}>
                {dna.evidence_map.map((iddia, i) => (
                    <div key={i} style={{
                        padding: 16,
                        background: "var(--surface-1)",
                        borderRadius: 8,
                        borderLeft: `3px solid ${GUC_RENK[iddia.genel_guc] || "var(--border-silver)"}`,
                    }}>
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                            <div style={{ fontSize: 13, fontWeight: 600, color: "var(--text)", flex: 1 }}>
                                {iddia.iddia}
                            </div>
                            <span style={{
                                fontSize: 11,
                                padding: "2px 8px",
                                borderRadius: 10,
                                background: "var(--bg)",
                                color: GUC_RENK[iddia.genel_guc] || "var(--silver)",
                                flexShrink: 0,
                                marginLeft: 12,
                            }}>
                                {GUC_ETIKET[iddia.genel_guc] || iddia.genel_guc}
                            </span>
                        </div>

                        <div style={{ display: "grid", gap: 6 }}>
                            {(iddia.belgeler || []).map((delil, j) => (
                                <div key={j} style={{
                                    padding: 8,
                                    background: "var(--bg)",
                                    borderRadius: 6,
                                    display: "flex",
                                    alignItems: "flex-start",
                                    gap: 8,
                                }}>
                                    <span style={{
                                        fontSize: 10,
                                        padding: "2px 6px",
                                        borderRadius: 8,
                                        background: "var(--surface-1)",
                                        color: GUC_RENK[delil.guc] || "var(--silver)",
                                        flexShrink: 0,
                                        marginTop: 1,
                                    }}>
                                        {GUC_ETIKET[delil.guc] || delil.guc}
                                    </span>
                                    <div>
                                        <div style={{ fontSize: 12, fontWeight: 600, color: "var(--text)", display: "flex", alignItems: "center", gap: 4 }}>
                                            <Ikon name="belge" size={12} /> {delil.ad}
                                        </div>
                                        {delil.aciklama && (
                                            <div style={{ fontSize: 11, color: "var(--silver)", marginTop: 2 }}>
                                                {delil.aciklama}
                                            </div>
                                        )}
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                ))}
            </div>
        );
    };

    // ---------------------------------------------------------------------------
    // Ana render
    // ---------------------------------------------------------------------------

    return (
        <div style={{ display: "flex", height: "100%", gap: 0 }}>
            {/* Sol Panel — Giriş */}
            <div style={{
                width: 300,
                borderRight: "1px solid var(--border-silver)",
                display: "flex",
                flexDirection: "column",
                flexShrink: 0,
                overflowY: "auto",
            }}>
                <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--border-silver)" }}>
                    <div style={{ fontSize: 14, fontWeight: 600, color: "var(--text)", marginBottom: 2, display: "flex", alignItems: "center", gap: 6 }}>
                        <Ikon name="dna" size={15} /> Dava DNA Haritası
                    </div>
                    <div style={{ fontSize: 11, color: "var(--silver)" }}>
                        Belgelerden otomatik harita çıkar
                    </div>
                </div>

                {/* Mod seçimi */}
                <div style={{ display: "flex", borderBottom: "1px solid var(--border-silver)" }}>
                    {(["yeni", "kayitli"] as const).map(m => (
                        <button
                            key={m}
                            {...(m === "kayitli" ? { "data-tur-tetik": "dava_dna:kayitli" } : {})}
                            onClick={() => setMod(m)}
                            style={{
                                flex: 1,
                                padding: "10px 0",
                                background: mod === m ? "var(--surface-1)" : "transparent",
                                border: "none",
                                borderBottom: mod === m ? "2px solid var(--gold)" : "2px solid transparent",
                                color: mod === m ? "var(--gold)" : "var(--silver)",
                                cursor: "pointer",
                                fontSize: 12,
                                fontWeight: mod === m ? 600 : 400,
                            }}
                        >
                            {m === "yeni" ? "Yeni Analiz" : `Kayıtlı (${kayitlilar.length})`}
                        </button>
                    ))}
                </div>

                {mod === "kayitli" ? (
                    /* Kayıtlı DNA'lar */
                    <div data-tur="dava_dna-kayitli-panel" style={{ flex: 1, overflowY: "auto" }}>
                        {kayitlilar.length === 0 ? (
                            <div style={{ padding: 20, color: "var(--silver)", fontSize: 12, textAlign: "center" }}>
                                Henüz kayıtlı DNA yok.
                            </div>
                        ) : kayitlilar.map(k => (
                            <div
                                key={k.id}
                                onClick={() => kayitliDnaAc(k)}
                                style={{
                                    padding: "12px 16px",
                                    borderBottom: "1px solid var(--border-silver)",
                                    cursor: "pointer",
                                }}
                            >
                                <div style={{ fontSize: 13, fontWeight: 500, color: "var(--text)" }}>
                                    {k.dava_adi || k.dava_id}
                                </div>
                                <div style={{ fontSize: 11, color: "var(--silver)", marginTop: 2 }}>
                                    {new Date(k.guncellendi).toLocaleDateString("tr-TR")}
                                </div>
                            </div>
                        ))}
                    </div>
                ) : (
                    /* Yeni Analiz */
                    <div style={{ padding: "16px 20px", flex: 1 }}>
                        {/* Dava Bilgileri */}
                        <div style={{ marginBottom: 16 }}>
                            <label style={{ fontSize: 11, color: "var(--silver)", display: "block", marginBottom: 4 }}>
                                DAVA NO *
                            </label>
                            <input
                                data-tur="dava_dna-davaid"
                                value={davaId}
                                onChange={e => setDavaId(e.target.value)}
                                placeholder="örn. 2024/1234"
                                style={{
                                    width: "100%",
                                    padding: "8px 10px",
                                    background: "var(--surface-1)",
                                    border: "1px solid var(--border-silver)",
                                    borderRadius: 6,
                                    color: "var(--text)",
                                    fontSize: 13,
                                    boxSizing: "border-box",
                                }}
                            />
                        </div>

                        <div style={{ marginBottom: 16 }}>
                            <label style={{ fontSize: 11, color: "var(--silver)", display: "block", marginBottom: 4 }}>
                                DAVA ADI
                            </label>
                            <input
                                value={davaAdi}
                                onChange={e => setDavaAdi(e.target.value)}
                                placeholder="örn. Kira Uyuşmazlığı"
                                style={{
                                    width: "100%",
                                    padding: "8px 10px",
                                    background: "var(--surface-1)",
                                    border: "1px solid var(--border-silver)",
                                    borderRadius: 6,
                                    color: "var(--text)",
                                    fontSize: 13,
                                    boxSizing: "border-box",
                                }}
                            />
                        </div>

                        {/* Belge Yükleme */}
                        <div style={{ marginBottom: 16 }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                                <label style={{ fontSize: 11, color: "var(--silver)" }}>
                                    BELGELER ({belgeler.length})
                                </label>
                                <input
                                    ref={fileRef}
                                    type="file"
                                    accept=".pdf,.docx,.doc,.txt"
                                    multiple
                                    style={{ display: "none" }}
                                    onChange={belgeYukle}
                                />
                                <button
                                    data-tur="dava_dna-belge"
                                    onClick={() => fileRef.current?.click()}
                                    disabled={belgeYukleniyor}
                                    style={{
                                        padding: "4px 10px",
                                        background: "var(--surface-1)",
                                        border: "1px solid var(--border-silver)",
                                        borderRadius: 6,
                                        color: "var(--text)",
                                        cursor: "pointer",
                                        fontSize: 11,
                                    }}
                                >
                                    {belgeYukleniyor ? "⏳" : "+ Ekle"}
                                </button>
                            </div>

                            {belgeler.length === 0 ? (
                                <div
                                    onClick={() => fileRef.current?.click()}
                                    style={{
                                        border: "1px dashed var(--border-silver)",
                                        borderRadius: 8,
                                        padding: 16,
                                        textAlign: "center",
                                        color: "var(--silver)",
                                        cursor: "pointer",
                                        fontSize: 12,
                                    }}
                                >
                                    PDF, DOCX veya TXT yükle
                                </div>
                            ) : (
                                <div style={{ display: "grid", gap: 6 }}>
                                    {belgeler.map(b => (
                                        <div key={b.belge_id} style={{
                                            padding: 8,
                                            background: "var(--surface-1)",
                                            borderRadius: 6,
                                            display: "flex",
                                            alignItems: "center",
                                            gap: 8,
                                        }}>
                                            <span style={{ display: "inline-flex", color: "var(--silver)" }}><Ikon name="belge" size={12} /></span>
                                            <span style={{ flex: 1, fontSize: 11, color: "var(--text)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                                {b.etiket}
                                            </span>
                                            <button
                                                onClick={() => belgeSil(b.belge_id)}
                                                style={{
                                                    background: "none",
                                                    border: "none",
                                                    color: "var(--silver)",
                                                    cursor: "pointer",
                                                    fontSize: 14,
                                                    padding: 0,
                                                    flexShrink: 0,
                                                }}
                                            >×</button>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>

                        {hata && (
                            <div style={{ padding: 10, background: "var(--error-bg)", borderRadius: 6, color: "var(--red, var(--error-text))", fontSize: 12, marginBottom: 12 }}>
                                {hata}
                            </div>
                        )}

                        <button
                            data-tur="dava_dna-cikart"
                            onClick={analizBaslat}
                            disabled={analizediliyor || !belgeler.length || !davaId.trim()}
                            style={{
                                width: "100%",
                                padding: "10px 0",
                                background: analizediliyor || !belgeler.length || !davaId.trim()
                                    ? "var(--surface-1)"
                                    : "var(--gold)",
                                border: "none",
                                borderRadius: 8,
                                color: analizediliyor || !belgeler.length || !davaId.trim()
                                    ? "var(--silver)"
                                    : "var(--warn-bg)",
                                cursor: analizediliyor || !belgeler.length || !davaId.trim() ? "not-allowed" : "pointer",
                                fontSize: 13,
                                fontWeight: 600,
                            }}
                        >
                            {analizediliyor
                                ? <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="bekle" size={13} /> {ilerleme} ({jobState.sure}s)</span>
                                : <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="dna" size={13} /> DNA Haritası Çıkar</span>}
                        </button>
                    </div>
                )}
            </div>

            {/* Sağ Panel — DNA Görünümü */}
            <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
                {!dna ? (
                    <div style={{
                        flex: 1,
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        justifyContent: "center",
                        color: "var(--silver)",
                        gap: 12,
                    }}>
                        <div style={{ color: "var(--silver)" }}><Ikon name="dna" size={48} /></div>
                        <div style={{ fontSize: 15 }}>Dava DNA'sı burada görünecek</div>
                        <div style={{ fontSize: 12, maxWidth: 320, textAlign: "center", lineHeight: 1.6 }}>
                            Belgelerinizi yükleyin ve DNA Haritası Çıkar'a tıklayın.
                            Zaman çizelgesi, taraf ağı ve delil haritası otomatik oluşturulur.
                        </div>
                    </div>
                ) : (
                    <>
                        {/* Sekme Bar */}
                        <div style={{
                            display: "flex",
                            borderBottom: "1px solid var(--border-silver)",
                            padding: "0 20px",
                            flexShrink: 0,
                        }}>
                            {/* Dava adı */}
                            <div style={{
                                display: "flex",
                                alignItems: "center",
                                paddingRight: 20,
                                marginRight: 20,
                                borderRight: "1px solid var(--border-silver)",
                                fontSize: 13,
                                fontWeight: 600,
                                color: "var(--text)",
                            }}>
                                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="dna" size={14} /> {dna.dava_adi || dna.dava_id}</span>
                            </div>

                            {(["timeline", "taraflar", "deliller"] as const).map(s => {
                                const etiket = s === "timeline" ? <><Ikon name="takvim" size={12} /> Zaman Çizelgesi</> :
                                               s === "taraflar" ? <><Ikon name="kisiler" size={12} /> Taraf Ağı</> :
                                               <><Ikon name="arama" size={12} /> Delil Haritası</>;
                                const sayi = s === "timeline" ? dna.timeline.length :
                                             s === "taraflar" ? dna.parties.length :
                                             dna.evidence_map.length;
                                return (
                                    <button
                                        key={s}
                                        onClick={() => { setAktifSekme(s); goster(...DNA_ACIKLAMALAR[s]); }}
                                        style={{
                                            padding: "12px 16px",
                                            background: "transparent",
                                            border: "none",
                                            borderBottom: aktifSekme === s
                                                ? "2px solid var(--gold)"
                                                : "2px solid transparent",
                                            color: aktifSekme === s ? "var(--gold)" : "var(--silver)",
                                            cursor: "pointer",
                                            fontSize: 12,
                                            fontWeight: aktifSekme === s ? 600 : 400,
                                            display: "flex",
                                            alignItems: "center",
                                            gap: 6,
                                        }}
                                    >
                                        {etiket}
                                        <span style={{
                                            fontSize: 10,
                                            padding: "1px 6px",
                                            borderRadius: 10,
                                            background: "var(--surface-1)",
                                            color: "var(--silver)",
                                        }}>
                                            {sayi}
                                        </span>
                                    </button>
                                );
                            })}
                        </div>

                        {/* İçerik */}
                        <div style={{ flex: 1, overflowY: "auto", padding: 24 }}>
                            {aktifSekme === "timeline" && renderTimeline()}
                            {aktifSekme === "taraflar" && renderTaraflar()}
                            {aktifSekme === "deliller" && renderDeliller()}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}
