/**
 * SkillsSekmesi.tsx — A3: Skills / Beceri Sistemi
 *
 * 3 görünüm:
 *   liste   — tüm skill'ler, çalıştır / düzenle / sil
 *   form    — yeni oluştur / düzenle
 *   calistir — parametre formu + sonuç
 */

import { useState, useEffect, useCallback, useMemo } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

// ---------------------------------------------------------------------------
// Tipler
// ---------------------------------------------------------------------------

interface Skill {
    id: number;
    ad: string;
    aciklama: string;
    tip: "prompt" | "template" | "kural";
    prompt_sablonu: string;
    parametreler: string[];
    kullanim_sayisi: number;
    son_kullanim: string | null;
    olusturuldu: string;
}

type Gorunum = "liste" | "form" | "calistir";

const TIP_ETIKETI: Record<string, React.ReactNode> = {
    prompt:   <><Ikon name="ai" size={13} /> Yapay Zeka Komutu</>,
    template: <><Ikon name="belge" size={13} /> Şablon</>,
    kural:    <><Ikon name="liste" size={13} /> Kural</>,
};

const TIP_RENGI: Record<string, string> = {
    prompt:   "bg-[var(--blue-surface)] text-[var(--blue)] border-[var(--border-blue)]",
    template: "bg-[var(--warn-bg)] text-[var(--warn)] border-[var(--warn-border)]",
    kural:    "bg-[var(--surface-2)] text-[var(--text-2)] border-[var(--border)]",
};

// ---------------------------------------------------------------------------
// Bileşen
// ---------------------------------------------------------------------------

export default function SkillsSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();
    const [gorunum, setGorunum] = useState<Gorunum>("liste");
    const [skills, setSkills] = useState<Skill[]>([]);
    const [secili, setSecili] = useState<Skill | null>(null);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata] = useState<string | null>(null);

    // Form state
    const [formAd, setFormAd] = useState("");
    const [formAciklama, setFormAciklama] = useState("");
    const [formTip, setFormTip] = useState<"prompt" | "template" | "kural">("prompt");
    const [formSablon, setFormSablon] = useState("");
    const [formParametreler, setFormParametreler] = useState("");

    // Çalıştırma state
    const [calistirParams, setCalistirParams] = useState<Record<string, string>>({});
    // Şablon/kural tipi için anında dönen sonuç (hook kullanılmaz)
    const [anlikSonuc, setAnlikSonuc] = useState<{ durum: "tamamlandi" | "hata"; sonuc: string } | null>(null);

    const headers = useMemo(() => ({ Authorization: `Bearer ${token}` }), [token]);

    const {
        state: skillJobState,
        baslat: skillJobBaslat,
        sifirla: skillJobSifirla,
    } = useJobStatus("/api/skills/calistir", { headers });

    // Map hook state → local display state
    // Anlık sonuç varsa (template/kural) o öncelikli; yoksa hook state kullanılır
    const calistirDurum: "bos" | "yukleniyor" | "tamamlandi" | "hata" = anlikSonuc
        ? anlikSonuc.durum
        : skillJobState.durum === "isleniyor" ? "yukleniyor" : skillJobState.durum;
    const calistirSonuc = anlikSonuc
        ? anlikSonuc.sonuc
        : skillJobState.durum === "hata" ? skillJobState.hata : skillJobState.sonuc;

    const yukle = useCallback(async () => {
        try {
            const r = await fetch(`${API_BASE}/api/skills`, { headers });
            const d = await r.json();
            setSkills(Array.isArray(d) ? d : []);
        } catch {
            // sessizce geç
        }
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    // Hazır şablonları yükle (ilk açılışta boşsa)
    useEffect(() => {
        async function ilkYukle() {
            const r = await fetch(`${API_BASE}/api/skills`, { headers });
            const d = await r.json();
            if (Array.isArray(d) && d.length === 0) {
                await fetch(`${API_BASE}/api/skills/hazir-yukle`, { method: "POST", headers });
                yukle();
            }
        }
        ilkYukle().catch(() => {});
    }, []);

    // ---------------------------------------------------------------------------
    // Form yardımcıları
    // ---------------------------------------------------------------------------

    function formTemizle() {
        setFormAd(""); setFormAciklama(""); setFormTip("prompt");
        setFormSablon(""); setFormParametreler("");
    }

    function formDoldur(s: Skill) {
        setFormAd(s.ad); setFormAciklama(s.aciklama);
        setFormTip(s.tip); setFormSablon(s.prompt_sablonu);
        setFormParametreler(s.parametreler.join(", "));
    }

    function yeniForm() {
        setSecili(null); formTemizle(); setHata(null); setGorunum("form"); goster("Yeni Beceri", "Prompt, şablon veya kural tipinde yeni bir iş akışı becerisi tanımla");
    }

    function duzenlemeAc(s: Skill) {
        setSecili(s); formDoldur(s); setHata(null); setGorunum("form");
    }

    async function kaydet() {
        if (!formAd.trim() || !formSablon.trim()) {
            setHata("Ad ve prompt şablonu zorunludur."); return;
        }
        setYukleniyor(true); setHata(null);
        const params = formParametreler
            .split(",")
            .map((p) => p.trim())
            .filter(Boolean);
        const body = {
            ad: formAd.trim(),
            aciklama: formAciklama.trim(),
            tip: formTip,
            prompt_sablonu: formSablon.trim(),
            parametreler: params,
        };
        try {
            const url = secili
                ? `${API_BASE}/api/skills/${secili.id}`
                : `${API_BASE}/api/skills`;
            const method = secili ? "PUT" : "POST";
            const r = await fetch(url, {
                method,
                headers: { ...headers, "Content-Type": "application/json" },
                body: JSON.stringify(body),
            });
            if (!r.ok) {
                const e = await r.json();
                setHata(e.detail || "Kayıt başarısız.");
            } else {
                formTemizle(); await yukle(); setGorunum("liste");
            }
        } catch {
            setHata("Ağ hatası.");
        } finally {
            setYukleniyor(false);
        }
    }

    async function sil(s: Skill) {
        if (!confirm(`"${s.ad}" silinsin mi?`)) return;
        await fetch(`${API_BASE}/api/skills/${s.id}`, { method: "DELETE", headers });
        yukle();
    }

    // ---------------------------------------------------------------------------
    // Çalıştırma
    // ---------------------------------------------------------------------------

    function calistirmaAc(s: Skill) {
        setSecili(s);
        const init: Record<string, string> = {};
        s.parametreler.forEach((p) => (init[p] = ""));
        setCalistirParams(init);
        skillJobSifirla();
        setAnlikSonuc(null);
        setGorunum("calistir");
        goster("Beceri Çalıştır", `"${s.ad}" becerisini parametrelerle çalıştır ve sonucu gör`);
    }

    async function calistir() {
        if (!secili) return;
        skillJobSifirla();
        setAnlikSonuc(null);

        let r: Response;
        try {
            r = await fetch(`${API_BASE}/api/skills/${secili.id}/calistir`, {
                method: "POST",
                headers: { ...headers, "Content-Type": "application/json" },
                body: JSON.stringify({ parametreler: calistirParams }),
            });
        } catch {
            setAnlikSonuc({ durum: "hata", sonuc: "Ağ hatası." });
            return;
        }

        if (!r.ok) {
            const e = await r.json();
            setAnlikSonuc({ durum: "hata", sonuc: e.detail || "Hata oluştu." });
            return;
        }
        const d = await r.json();

        // Template / kural — anında sonuç
        if (d.tip !== "prompt") {
            setAnlikSonuc({ durum: "tamamlandi", sonuc: d.output || "" });
            return;
        }

        // Prompt — useJobStatus hook ile poll et
        skillJobBaslat(d.job_id);
    }

    // ---------------------------------------------------------------------------
    // Render
    // ---------------------------------------------------------------------------

    return (
        <div style={{ padding: "24px", maxWidth: "900px", margin: "0 auto" }}>
            {/* Başlık */}
            <div style={{ marginBottom: "20px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <div>
                    <h2 data-tur="skills-baslik" style={{ color: "var(--gold)", fontSize: "1.25rem", fontWeight: 600, margin: 0, display: "flex", alignItems: "center", gap: 6 }}>
                        <Ikon name="ai" size={16} /> Beceri Kütüphanesi
                    </h2>
                    <p style={{ color: "var(--silver-dim)", fontSize: "0.85rem", marginTop: 4 }}>
                        Tekrar kullandığınız iş akışlarını beceri olarak kaydedin ve tek tıkla çalıştırın.
                    </p>
                </div>
                {gorunum === "liste" && (
                    <button
                        data-tur="skills-yeni"
                        onClick={yeniForm}
                        style={{
                            background: "var(--gold-dim)", color: "var(--bg)",
                            border: "none", borderRadius: 6, padding: "8px 16px",
                            cursor: "pointer", fontWeight: 600, fontSize: "0.85rem",
                        }}
                    >
                        + Yeni Beceri
                    </button>
                )}
                {gorunum !== "liste" && (
                    <button
                        onClick={() => { setGorunum("liste"); setHata(null); }}
                        style={{
                            background: "transparent", color: "var(--silver)",
                            border: "1px solid var(--border-silver)",
                            borderRadius: 6, padding: "6px 14px", cursor: "pointer", fontSize: "0.85rem",
                        }}
                    >
                        ← Listeye Dön
                    </button>
                )}
            </div>

            {/* GÖRÜNÜM: LİSTE */}
            {gorunum === "liste" && (
                <div>
                    {skills.length === 0 ? (
                        <div style={{ color: "var(--silver-dim)", fontSize: "0.9rem", padding: "40px 0", textAlign: "center" }}>
                            Henüz beceri yok. "Yeni Beceri" ile başlayın.
                        </div>
                    ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                            {skills.map((s) => (
                                <div
                                    key={s.id}
                                    style={{
                                        background: "var(--bg-1)", border: "1px solid var(--border-silver)",
                                        borderRadius: 8, padding: "14px 16px",
                                        display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 12,
                                    }}
                                >
                                    <div style={{ flex: 1, minWidth: 0 }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                                            <span style={{ color: "var(--text)", fontWeight: 600, fontSize: "0.95rem" }}>{s.ad}</span>
                                            <span className={`border text-xs px-2 py-0.5 rounded ${TIP_RENGI[s.tip]}`}>
                                                {TIP_ETIKETI[s.tip]}
                                            </span>
                                        </div>
                                        {s.aciklama && (
                                            <p style={{ color: "var(--silver-dim)", fontSize: "0.82rem", margin: "4px 0 0" }}>
                                                {s.aciklama}
                                            </p>
                                        )}
                                        <div style={{ marginTop: 6, display: "flex", gap: 16 }}>
                                            {s.parametreler.length > 0 && (
                                                <span style={{ color: "var(--silver-dim)", fontSize: "0.78rem", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                                    <Ikon name="hedef" size={13} /> {s.parametreler.join(", ")}
                                                </span>
                                            )}
                                            <span style={{ color: "var(--silver-dim)", fontSize: "0.78rem" }}>
                                                {s.kullanim_sayisi} kez kullanıldı
                                            </span>
                                        </div>
                                    </div>
                                    <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
                                        <button
                                            onClick={() => calistirmaAc(s)}
                                            style={{
                                                background: "var(--gold-dim)", color: "var(--bg)",
                                                border: "none", borderRadius: 5, padding: "6px 12px",
                                                cursor: "pointer", fontWeight: 600, fontSize: "0.82rem",
                                            }}
                                        >
                                            ▶ Çalıştır
                                        </button>
                                        <button
                                            onClick={() => duzenlemeAc(s)}
                                            style={{
                                                background: "transparent", color: "var(--silver)",
                                                border: "1px solid var(--border-silver)",
                                                borderRadius: 5, padding: "6px 10px",
                                                cursor: "pointer", fontSize: "0.82rem",
                                            }}
                                        >
                                            <Ikon name="kalem" size={14} />
                                        </button>
                                        <button
                                            onClick={() => sil(s)}
                                            style={{
                                                background: "transparent", color: "var(--error-text)",
                                                border: "1px solid var(--error-bg)",
                                                borderRadius: 5, padding: "6px 10px",
                                                cursor: "pointer", fontSize: "0.82rem",
                                            }}
                                        >
                                            <Ikon name="cop" size={14} />
                                        </button>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            )}

            {/* GÖRÜNÜM: FORM */}
            {gorunum === "form" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                    <h3 style={{ color: "var(--gold)", margin: 0, fontSize: "1rem" }}>
                        {secili ? "Beceriyi Düzenle" : "Yeni Beceri Oluştur"}
                    </h3>

                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <label style={{ color: "var(--silver)", fontSize: "0.85rem" }}>Beceri Adı *</label>
                        <input
                            value={formAd}
                            onChange={(e) => setFormAd(e.target.value)}
                            placeholder="örn: Kira Davası İlk Analiz"
                            style={inputStil}
                        />
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <label style={{ color: "var(--silver)", fontSize: "0.85rem" }}>Açıklama</label>
                        <input
                            value={formAciklama}
                            onChange={(e) => setFormAciklama(e.target.value)}
                            placeholder="Kısa açıklama (opsiyonel)"
                            style={inputStil}
                        />
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <label style={{ color: "var(--silver)", fontSize: "0.85rem" }}>Tip *</label>
                        <select
                            value={formTip}
                            onChange={(e) => setFormTip(e.target.value as "prompt" | "template" | "kural")}
                            style={inputStil}
                        >
                            <option value="prompt">Yapay Zeka Komutu — yapay zeka analizi</option>
                            <option value="template">Şablon — Parametre ikamesi, yapay zeka yok</option>
                            <option value="kural">Kural — Sabit metin, yapay zeka yok</option>
                        </select>
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <label style={{ color: "var(--silver)", fontSize: "0.85rem" }}>
                            Prompt Şablonu *{" "}
                            <span style={{ color: "var(--silver-dim)", fontWeight: 400 }}>
                                ({"{parametre}"} ile değişken tanımlayın)
                            </span>
                        </label>
                        <textarea
                            value={formSablon}
                            onChange={(e) => setFormSablon(e.target.value)}
                            rows={8}
                            placeholder="Müvekkil: {musteri_adi}&#10;Dava: {dava_ozeti}&#10;&#10;Bu davayı Türk hukuku kapsamında analiz et..."
                            style={{ ...inputStil, resize: "vertical", fontFamily: "monospace", fontSize: "0.85rem" }}
                        />
                    </div>

                    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <label style={{ color: "var(--silver)", fontSize: "0.85rem" }}>
                            Parametreler{" "}
                            <span style={{ color: "var(--silver-dim)", fontWeight: 400 }}>
                                (virgülle ayır: musteri_adi, dava_ozeti)
                            </span>
                        </label>
                        <input
                            value={formParametreler}
                            onChange={(e) => setFormParametreler(e.target.value)}
                            placeholder="musteri_adi, dava_turu, talep_miktari"
                            style={inputStil}
                        />
                    </div>

                    {hata && (
                        <div style={{ color: "var(--error-text)", fontSize: "0.85rem", background: "var(--error-bg)", padding: "8px 12px", borderRadius: 6 }}>
                            {hata}
                        </div>
                    )}

                    <div style={{ display: "flex", gap: 10 }}>
                        <button
                            onClick={kaydet}
                            disabled={yukleniyor}
                            style={{
                                background: "var(--gold-dim)", color: "var(--bg)",
                                border: "none", borderRadius: 6, padding: "10px 20px",
                                cursor: yukleniyor ? "not-allowed" : "pointer",
                                fontWeight: 600, opacity: yukleniyor ? 0.6 : 1,
                            }}
                        >
                            {yukleniyor ? "Kaydediliyor..." : secili ? "Güncelle" : "Oluştur"}
                        </button>
                        <button
                            onClick={() => { setGorunum("liste"); setHata(null); }}
                            style={{
                                background: "transparent", color: "var(--silver)",
                                border: "1px solid var(--border-silver)",
                                borderRadius: 6, padding: "10px 16px", cursor: "pointer",
                            }}
                        >
                            İptal
                        </button>
                    </div>
                </div>
            )}

            {/* GÖRÜNÜM: ÇALIŞTIR */}
            {gorunum === "calistir" && secili && (
                <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                    <div>
                        <h3 style={{ color: "var(--gold)", margin: 0, fontSize: "1rem" }}>
                            ▶ {secili.ad}
                        </h3>
                        <div style={{ marginTop: 6 }}>
                            <span className={`border text-xs px-2 py-0.5 rounded ${TIP_RENGI[secili.tip]}`}>
                                {TIP_ETIKETI[secili.tip]}
                            </span>
                        </div>
                        {secili.aciklama && (
                            <p style={{ color: "var(--silver-dim)", fontSize: "0.85rem", marginTop: 6 }}>
                                {secili.aciklama}
                            </p>
                        )}
                    </div>

                    {/* Parametre formu */}
                    {secili.parametreler.length > 0 && (
                        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                            <p style={{ color: "var(--silver)", fontSize: "0.85rem", margin: 0 }}>Parametreler:</p>
                            {secili.parametreler.map((p) => (
                                <div key={p} style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                                    <label style={{ color: "var(--silver-dim)", fontSize: "0.82rem" }}>
                                        {"{" + p + "}"}
                                    </label>
                                    <input
                                        value={calistirParams[p] || ""}
                                        onChange={(e) => setCalistirParams((prev) => ({ ...prev, [p]: e.target.value }))}
                                        placeholder={p}
                                        style={inputStil}
                                    />
                                </div>
                            ))}
                        </div>
                    )}

                    <button
                        onClick={calistir}
                        disabled={calistirDurum === "yukleniyor"}
                        style={{
                            background: "var(--gold-dim)", color: "var(--bg)",
                            border: "none", borderRadius: 6, padding: "10px 20px",
                            cursor: calistirDurum === "yukleniyor" ? "not-allowed" : "pointer",
                            fontWeight: 700, opacity: calistirDurum === "yukleniyor" ? 0.6 : 1,
                            alignSelf: "flex-start",
                        }}
                    >
                        {calistirDurum === "yukleniyor"
                            ? secili.tip === "prompt"
                                ? <><Ikon name="bekle" size={14} /> Yapay zeka analiz yapıyor...</>
                                : <><Ikon name="bekle" size={14} /> İşleniyor...</>
                            : "▶ Çalıştır"}
                    </button>

                    {/* Sonuç */}
                    {(calistirDurum === "tamamlandi" || calistirDurum === "hata") && calistirSonuc && (
                        <div
                            style={{
                                background: calistirDurum === "hata" ? "var(--error-bg)" : "var(--bg-1)",
                                border: `1px solid ${calistirDurum === "hata" ? "var(--error-bg)" : "var(--border-gold)"}`,
                                borderRadius: 8, padding: 16,
                            }}
                        >
                            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                                <span style={{ color: "var(--gold)", fontSize: "0.85rem", fontWeight: 600, display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                    {calistirDurum === "hata" ? <><Ikon name="x" size={14} /> Hata</> : <><Ikon name="check" size={14} /> Sonuç</>}
                                </span>
                                {calistirDurum === "tamamlandi" && (
                                    <button
                                        onClick={() => navigator.clipboard.writeText(calistirSonuc)}
                                        style={{
                                            background: "transparent", color: "var(--silver-dim)",
                                            border: "none", cursor: "pointer", fontSize: "0.78rem",
                                            display: "inline-flex", alignItems: "center", gap: 4,
                                        }}
                                    >
                                        <Ikon name="kopyala" size={13} /> Kopyala
                                    </button>
                                )}
                            </div>
                            <pre
                                style={{
                                    color: "var(--text)", fontSize: "0.85rem", whiteSpace: "pre-wrap",
                                    wordBreak: "break-word", margin: 0, fontFamily: "inherit",
                                    lineHeight: 1.6,
                                }}
                            >
                                {calistirSonuc}
                            </pre>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}

const inputStil: React.CSSProperties = {
    background: "var(--bg-1)",
    border: "1px solid var(--border-silver)",
    borderRadius: 6,
    padding: "8px 12px",
    color: "var(--text)",
    fontSize: "0.9rem",
    outline: "none",
    width: "100%",
    boxSizing: "border-box",
};
