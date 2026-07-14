/**
 * DilekceSekmesi.tsx — 6 alan form + SSE ilerleme + 4 sekme sonuç + PDF/Word indirme.
 *
 * Akış:
 *   Form gönder → POST /api/dava (Bearer token)
 *   → SSE /api/dava/{id}/events?token=... (adim / bitti eventi)
 *   → Sonuç polling fallback (SSE kesilirse)
 *   → GET /api/dava/{id} → bolumler
 *   → PDF / Word: fetch + blob + <a download>
 */
import { useState, useRef, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import LegalTextRenderer from "./LegalTextRenderer";
import AiYenidenYazMenu from "./AiYenidenYazMenu";
import { useToast } from "./Toast";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";
import KonseyTartismasi, { KonseyMesaji } from "./KonseyTartismasi";

// ── Sabitler ─────────────────────────────────────────────────────────────────

const ALANLAR = [
    { key: "davaci",                   label: "Davacı Bilgisi",           rows: 2 },
    { key: "davali",                   label: "Davalı Bilgisi",           rows: 2 },
    { key: "olay_ozeti",               label: "Olay Özeti",               rows: 5 },
    { key: "talep",                    label: "Talep",                    rows: 3 },
    { key: "deliller",                 label: "Deliller",                 rows: 3 },
    { key: "karsi_taraf_argumanlari",  label: "Karşı Taraf Argümanları",  rows: 3 },
] as const;

type Alan = (typeof ALANLAR)[number]["key"];

const SONUC_SEKMELER: { key: keyof Bolumler; label: string }[] = [
    { key: "analiz",          label: "Hukuki Analiz"   },
    { key: "dilekce",         label: "Dilekçe Taslağı" },
    { key: "strateji",        label: "Strateji"         },
    { key: "emsal",           label: "Emsal Kararlar"   },
    { key: "sonraki_adimlar", label: "Sonraki Adımlar" },
];

// ── Tipler ───────────────────────────────────────────────────────────────────

interface Bolumler {
    analiz:      string;
    dilekce:     string;
    strateji:    string;
    emsal:       string;
    avukat_notu?: string;      // BÖLÜM 0 — kaynak durumu + doğrulama işaretleri (Python üretir)
    sonraki_adimlar?: string;  // BÖLÜM 5 — karar ağacı: avukat seçer, AI seçmez (Python üretir)
    risk_tieri?: { tier: string; yuzde: number } | null;
}

type Durum = "bos" | "isleniyor" | "tamamlandi" | "hata";

// C23
interface AntiHakimItiraz { nokta: string; aciklama: string; oneri: string; }
interface AntiHakimSonuc  { itirazlar: AntiHakimItiraz[]; ozet: string; }
interface HmkUnsur        { unsur: string; durum: string; aciklama: string; hmk_maddesi: string; }
interface HmkSonuc        { unsurlar: HmkUnsur[]; ozet: { yesil: number; sari: number; kirmizi: number }; }
// C25
interface PolitikaSonuc   { politika_id: string; baslik: string; onem: string; tur: string; uyum: boolean; aciklama: string; }
interface PolitikaDenetim { sonuclar: PolitikaSonuc[]; politika_sayisi: number; ihlal_sayisi: number; }
// C22
interface UslupSonuc      { yeni_metin: string; profil_ozet: string; }
// Katman 3 — atıf kapsam denetimi
interface AtifSatir   { atif: string; onerme: string; sonuc: string; aciklama: string; }
interface AtifDenetim {
    toplam: number; kontrol_edilen: number; destekleyen: number; kismen: number;
    desteklemeyen: number; kaynak_bulunamayan: number; kapsam: string; sonuclar: AtifSatir[];
}
type ModularTur = "anti-hakim" | "hmk" | "politika" | "uslup" | "atif";

// ── Risk Badge — Harvey tarzı GREEN/YELLOW/RED risk göstergesi ─────────────

function RiskBadge({ risk }: { risk?: { tier: string; yuzde: number } | null }) {
    if (!risk?.tier) return null;
    const renk: Record<string, string> = {
        GREEN:  "bg-[var(--success-bg)] text-[var(--success)] border border-[var(--success-border)]",
        YELLOW: "bg-[var(--warn-bg)] text-[var(--warn)] border border-[var(--warn-border)]",
        RED:    "bg-[var(--error-bg)] text-[var(--error-text)] border border-[var(--error-border)]",
    };
    const etiket: Record<string, string> = {
        GREEN:  "Güçlü Dava",
        YELLOW: "Orta Riskli",
        RED:    "Zayıf Dava",
    };
    const stil = renk[risk.tier] ?? "bg-[var(--surface-2)] text-[var(--text-2)] border border-[var(--border)]";
    return (
        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold ${stil}`}>
            {etiket[risk.tier] ?? risk.tier} — %{risk.yuzde} kazanma ihtimali
        </span>
    );
}

// ── Yardımcı stiller ─────────────────────────────────────────────────────────

const inputStyle: React.CSSProperties = {
    width:        "100%",
    padding:      "0.65rem 0.875rem",
    background:   "var(--surface)",
    border:       "1px solid var(--border)",
    borderRadius: "6px",
    color:        "var(--text)",
    fontSize:     "0.9rem",
    fontFamily:   "Georgia, serif",
    resize:       "vertical",
    outline:      "none",
};

const labelStyle: React.CSSProperties = {
    display:       "block",
    fontSize:      "0.75rem",
    color:         "var(--muted)",
    marginBottom:  "0.35rem",
    textTransform: "uppercase",
    letterSpacing: "0.04em",
};

// ── Bileşen ───────────────────────────────────────────────────────────────────

const DILEKCE_ACIKLAMALAR: Record<string, string> = {
    analiz:   "Risk tieri, güçlü/zayıf yönler ve hukuki değerlendirme",
    dilekce:  "Yapay zeka tarafından üretilen dilekçe taslağı — düzenleyin, kopyalayın veya indirin",
    strateji: "Dava yönetimi, delil stratejisi ve alternatif çözüm önerileri",
    emsal:    "Harvey atıf haritası ile ilgili Yargıtay kararları ve içtihat",
    sonraki_adimlar: "Dosya sonrası seçenekler — arabuluculuk, simülasyon, ikinci görüş",
};

export default function DilekceSekmesi() {
    const { token } = useAuth();
    const { showToast, ToastContainer } = useToast();
    const { goster } = useModulBanner();

    const [form, setForm] = useState<Record<Alan, string>>({
        davaci: "", davali: "", olay_ozeti: "",
        talep: "", deliller: "", karsi_taraf_argumanlari: "",
    });
    const [hukukDali, setHukukDali] = useState("otomatik");  // D31
    const [durum,      setDurum]      = useState<Durum>("bos");
    const [ilerleme,   setIlerleme]   = useState("");
    const [hata,       setHata]       = useState<string | null>(null);
    const [jobId,      setJobId]      = useState<string | null>(null);
    const [bolumler,   setBolumler]   = useState<Bolumler | null>(null);
    const [konsey,     setKonsey]     = useState<KonseyMesaji[]>([]);
    const [yazan,      setYazan]      = useState<string | null>(null);
    const [aktifSonuc, setAktifSonuc] = useState<keyof Bolumler | "konsey">("analiz");
    const [indiriliyor, setIndiriliyor] = useState<"pdf" | "docx" | "udf" | null>(null);
    const [kutlama,     setKutlama]     = useState(false);

    // C16: Dilekçe Stüdyosu — editör state
    const [editMod,      setEditMod]      = useState(false);
    const [duzenlemeler, setDuzenlemeler] = useState<Partial<Bolumler>>({});
    const [kopyalandi,   setKopyalandi]   = useState(false);

    // C23: Modüler ajan akışları
    const [modularAktif,      setModularAktif]      = useState<ModularTur | null>(null);
    const [modularYukleniyor, setModularYukleniyor] = useState(false);
    const [antiHakimSonuc,    setAntiHakimSonuc]    = useState<AntiHakimSonuc | null>(null);
    const [hmkSonuc,          setHmkSonuc]          = useState<HmkSonuc | null>(null);
    const [atifSonuc,         setAtifSonuc]         = useState<AtifDenetim | null>(null);
    const [politikaSonuc,     setPolitikaSonuc]     = useState<PolitikaDenetim | null>(null);

    // C21: AI yeniden yaz — context menu
    const [aiMenu, setAiMenu] = useState<{
        x: number; y: number;
        selStart: number; selEnd: number;
    } | null>(null);
    const textareaRef = useRef<HTMLTextAreaElement>(null);

    const esRef   = useRef<EventSource | null>(null);
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    function temizleRef() {
        esRef.current?.close();
        esRef.current = null;
        if (pollRef.current) {
            clearInterval(pollRef.current);
            pollRef.current = null;
        }
    }

    useEffect(() => () => temizleRef(), []);

    useEffect(() => {
        if (durum !== "tamamlandi") return;
        setKutlama(true);
        const t = setTimeout(() => setKutlama(false), 2200);
        return () => clearTimeout(t);
    }, [durum]);

    // ── Dava gönder ──────────────────────────────────────────────────────────

    async function gonder() {
        if (!token) return;
        temizleRef();
        setDurum("isleniyor");
        setHata(null);
        setIlerleme("Dava gönderiliyor…");
        setBolumler(null);
        setKonsey([]);
        setYazan(null);

        try {
            const res = await fetch(`${API_BASE}/api/dava`, {
                method:  "POST",
                headers: {
                    "Content-Type":  "application/json",
                    "Authorization": `Bearer ${token}`,
                },
                body: JSON.stringify({ ...form, hukuk_dali: hukukDali }),
            });

            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { hata?: string }).hata ?? "Dava başlatılamadı.");
            }

            const { job_id } = (await res.json()) as { job_id: string };
            setJobId(job_id);
            setIlerleme("Konsey toplanıyor…");
            baslaSse(job_id);

        } catch (err) {
            setDurum("hata");
            setHata(err instanceof Error ? err.message : "Bağlantı hatası.");
        }
    }

    // ── SSE ──────────────────────────────────────────────────────────────────

    function baslaSse(job_id: string) {
        const url = `${API_BASE}/api/dava/${job_id}/events?token=${encodeURIComponent(token!)}`;
        const es   = new EventSource(url);
        esRef.current = es;

        es.addEventListener("adim", (e) => {
            setIlerleme((e as MessageEvent).data);
        });

        es.addEventListener("konsey", (e) => {
            try {
                const m = JSON.parse((e as MessageEvent).data) as KonseyMesaji;
                setKonsey(prev => [...prev, m]);
                setYazan(null);
            } catch { /* yut */ }
        });

        es.addEventListener("bitti", async (e) => {
            es.close();
            esRef.current = null;
            const data = (e as MessageEvent).data;
            if (data === "tamamlandi") {
                await yukleBolumler(job_id);
            } else {
                setDurum("hata");
                setHata(await hataDetayGetir(job_id) ?? "Analiz beklenmedik şekilde sonlandı: " + data);
            }
        });

        es.addEventListener("hata", (e) => {
            es.close();
            esRef.current = null;
            setDurum("hata");
            setHata((e as MessageEvent).data || "SSE bağlantı hatası.");
        });

        es.onerror = () => {
            // SSE kesilirse polling'e geç
            es.close();
            esRef.current = null;
            baslaPollling(job_id);
        };
    }

    // ── Polling (SSE fallback) ────────────────────────────────────────────────

    function baslaPollling(job_id: string) {
        pollRef.current = setInterval(async () => {
            try {
                const res = await fetch(`${API_BASE}/api/dava/${job_id}`, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                const data = await res.json();
                if (data.durum === "tamamlandi") {
                    clearInterval(pollRef.current!);
                    pollRef.current = null;
                    // yukleBolumler bölümleri VE konsey transkriptini birlikte çeker
                    // (polling yolunda da konsey sekmesi dolu gelsin)
                    await yukleBolumler(job_id);
                } else if (data.durum === "hata") {
                    clearInterval(pollRef.current!);
                    pollRef.current = null;
                    setDurum("hata");
                    setHata(data.hata || "Analiz sırasında bir hata oluştu. Lütfen tekrar deneyin.");
                }
            } catch {
                // Geçici ağ hatası — polling devam etsin
            }
        }, 5000);
    }

    // İş hata ile bittiyse backend'in yazdığı gerçek nedeni getir (örn. geçersiz girdi)
    async function hataDetayGetir(job_id: string): Promise<string | null> {
        try {
            const res = await fetch(`${API_BASE}/api/dava/${job_id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const data = await res.json();
            return data.hata || null;
        } catch {
            return null;
        }
    }

    // ── Sonuç yükle ──────────────────────────────────────────────────────────

    async function yukleBolumler(job_id: string) {
        try {
            const res = await fetch(`${API_BASE}/api/dava/${job_id}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const data = await res.json();
            setBolumler((data.bolumler ?? {}) as Bolumler);
            setDurum("tamamlandi");
            try {
                const kr = await fetch(`${API_BASE}/api/dava/${job_id}/konsey`, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                if (kr.ok) setKonsey(await kr.json());
            } catch { /* yut — canlı akış zaten var */ }
        } catch {
            setDurum("hata");
            setHata("Sonuç yüklenemedi.");
        }
    }

    // ── İndirme ──────────────────────────────────────────────────────────────

    async function indir(tip: "pdf" | "docx" | "udf") {
        if (!jobId || !token || indiriliyor) return;
        setIndiriliyor(tip);
        try {
            const res = await fetch(`${API_BASE}/api/dava/${jobId}/${tip}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (!res.ok) throw new Error("İndirme başarısız.");
            const blob    = await res.blob();
            const blobUrl = URL.createObjectURL(blob);
            const a       = document.createElement("a");
            a.href        = blobUrl;
            a.download    = `jussi-hukuki-dosya.${tip}`;
            a.click();
            URL.revokeObjectURL(blobUrl);
        } catch (err) {
            showToast(err instanceof Error ? err.message : "İndirme başarısız.");
        } finally {
            setIndiriliyor(null);
        }
    }

    // ── Sıfırla ──────────────────────────────────────────────────────────────

    function yeniDava() {
        temizleRef();
        setDurum("bos");
        setJobId(null);
        setBolumler(null);
        setIlerleme("");
        setHata(null);
        setDuzenlemeler({});
        setEditMod(false);
    }

    // C16: aktif sekmenin gösterilecek metni (düzenlenmiş varsa o, yoksa orijinal)
    function aktifMetin(): string {
        if (aktifSonuc === "konsey") return "";
        const key = aktifSonuc as "analiz" | "dilekce" | "strateji" | "emsal";
        return duzenlemeler[key] ?? bolumler?.[key] ?? "";
    }

    async function kopyala() {
        try {
            await navigator.clipboard.writeText(aktifMetin());
            setKopyalandi(true);
            setTimeout(() => setKopyalandi(false), 1800);
        } catch { /* ignore */ }
    }

    // C21: Textarea sağ tık — AI context menu
    function handleContextMenu(e: React.MouseEvent<HTMLTextAreaElement>) {
        e.preventDefault();
        const ta = textareaRef.current;
        if (!ta) return;
        const selStart = ta.selectionStart ?? 0;
        const selEnd   = ta.selectionEnd   ?? 0;
        setAiMenu({ x: e.clientX, y: e.clientY, selStart, selEnd });
    }

    function aiUygula(yeniMetin: string) {
        if (!aiMenu) return;
        if (aktifSonuc === "konsey") { setAiMenu(null); return; }  // konsey sekmesi düzenlenemez
        const mevcutMetin = aktifMetin();
        const updated = mevcutMetin.slice(0, aiMenu.selStart) + yeniMetin + mevcutMetin.slice(aiMenu.selEnd);
        setDuzenlemeler(prev => ({ ...prev, [aktifSonuc as keyof Bolumler]: updated }));
        setAiMenu(null);
        // İmleci yeni metnin sonuna götür
        setTimeout(() => {
            const ta = textareaRef.current;
            if (!ta) return;
            const pos = aiMenu.selStart + yeniMetin.length;
            ta.setSelectionRange(pos, pos);
            ta.focus();
        }, 0);
    }

    // C23: Modüler ajan akışları
    async function modularCalistir(tur: ModularTur) {
        if (modularYukleniyor) return;
        if (modularAktif === tur) { setModularAktif(null); return; }
        const metin = aktifMetin();
        if (!metin.trim()) return;
        setModularAktif(tur);
        setModularYukleniyor(true);
        try {
            const endpoint = tur === "anti-hakim"
                ? "/api/modular/anti-hakim"
                : tur === "hmk"
                ? "/api/modular/hmk-kontrol"
                : tur === "atif"
                ? "/api/modular/atif-kontrol"
                : tur === "politika"
                ? "/api/politika/denetle"
                : "/api/uslup/uygula";
            const res = await fetch(`${API_BASE}${endpoint}`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body:    JSON.stringify({ metin }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Analiz başarısız.");
            }
            const veri = await res.json();
            if (tur === "anti-hakim")  setAntiHakimSonuc(veri as AntiHakimSonuc);
            else if (tur === "hmk")    setHmkSonuc(veri as HmkSonuc);
            else if (tur === "atif")   setAtifSonuc(veri as AtifDenetim);
            else if (tur === "politika") setPolitikaSonuc(veri as PolitikaDenetim);
            else {
                // Üslup: sonucu doğrudan aktif bölüme yaz (C21 mantığı)
                const { yeni_metin } = veri as UslupSonuc;
                setDuzenlemeler(prev => ({ ...prev, [aktifSonuc as keyof Bolumler]: yeni_metin }));
                setModularAktif(null);  // panele gerek yok
            }
        } catch (e) {
            showToast(e instanceof Error ? e.message : "Hata oluştu.");
            setModularAktif(null);
        } finally {
            setModularYukleniyor(false);
        }
    }

    // ── Render: Form ─────────────────────────────────────────────────────────

    if (durum === "bos" || durum === "hata") {
        return (
            <div style={{ maxWidth: "760px", margin: "0 auto" }}>
                <h2 style={{ color: "var(--text)", fontSize: "1.1rem", fontWeight: 600, marginBottom: "1.5rem" }}>
                    Dava Bilgilerini Girin
                </h2>

                {ALANLAR.map(({ key, label, rows }) => (
                    <div
                        key={key}
                        style={{ marginBottom: "1rem" }}
                        data-tur={key === "davaci" ? "davaci" : key === "olay_ozeti" ? "olay" : undefined}
                    >
                        <label style={labelStyle}>{label}</label>
                        <textarea
                            rows={rows}
                            value={form[key]}
                            onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
                            style={inputStyle}
                        />
                    </div>
                ))}

                {/* D31: Hukuk Dalı */}
                <div style={{ marginBottom: "1rem" }}>
                    <label style={labelStyle}>HUKUK DALI (opsiyonel)</label>
                    <select
                        value={hukukDali}
                        onChange={e => setHukukDali(e.target.value)}
                        style={{ ...inputStyle, height: "2.55rem", resize: "none" }}
                    >
                        <option value="otomatik">Otomatik Tespit</option>
                        <option value="Tüketici Hukuku">Tüketici Hukuku</option>
                        <option value="İş Hukuku">İş Hukuku</option>
                        <option value="Aile Hukuku">Aile Hukuku</option>
                        <option value="Ticaret Hukuku">Ticaret Hukuku</option>
                        <option value="İcra ve İflas Hukuku">İcra ve İflas Hukuku</option>
                        <option value="Ceza Hukuku">Ceza Hukuku</option>
                        <option value="İdare Hukuku">İdare Hukuku</option>
                        <option value="Gayrimenkul Hukuku">Gayrimenkul Hukuku</option>
                        <option value="Sigorta Hukuku">Sigorta Hukuku</option>
                    </select>
                </div>

                {hata && (
                    <div style={{
                        padding:      "0.65rem 0.875rem",
                        background:   "var(--error-bg)",
                        border:       "1px solid var(--error-border)",
                        borderRadius: "6px",
                        color:        "var(--error-text)",
                        fontSize:     "0.85rem",
                        marginBottom: "1rem",
                    }}>
                        {hata}
                    </div>
                )}

                <button
                    data-tur="gonder"
                    onClick={gonder}
                    disabled={!form.davaci.trim() || !form.olay_ozeti.trim()}
                    style={{
                        padding:      "0.75rem 2rem",
                        background:   "var(--blue)",
                        color:        "#fff",
                        border:       "none",
                        borderRadius: "6px",
                        fontSize:     "0.95rem",
                        fontWeight:   600,
                        cursor:       "pointer",
                        fontFamily:   "Georgia, serif",
                        opacity:      !form.davaci.trim() || !form.olay_ozeti.trim() ? 0.4 : 1,
                        transition:   "opacity 0.15s",
                    }}
                >
                    Davayı Gönder
                </button>
            </div>
        );
    }

    // ── Render: Yükleniyor ───────────────────────────────────────────────────

    if (durum === "isleniyor") {
        return (
            <div style={{
                display:        "flex",
                flexDirection:  "column",
                alignItems:     "center",
                justifyContent: "center",
                height:         "60vh",
                gap:            "1.5rem",
            }}>
                
                <p style={{ color: "var(--gold)", fontSize: "0.95rem", fontWeight: 500 }}>
                    {ilerleme}
                </p>
                <p style={{ color: "var(--muted)", fontSize: "0.8rem" }}>
                    Bu işlem 5–10 dakika sürebilir
                </p>
                {konsey.length > 0 && (
                    <div style={{ marginTop: "1rem", maxHeight: 420, overflowY: "auto",
                                  background: "var(--bg-1)", border: "1px solid var(--border-silver)",
                                  borderRadius: 10, padding: "8px 10px", alignSelf: "stretch" }}>
                        <KonseyTartismasi mesajlar={konsey} canli yazan={yazan} />
                    </div>
                )}
            </div>
        );
    }

    // ── Render: Tamamlandı ───────────────────────────────────────────────────

    if (kutlama) return (
        <div style={{
            display: "flex", flexDirection: "column",
            alignItems: "center", justifyContent: "center",
            height: "60vh", gap: "1rem",
        }}>
                        <p style={{ color: "var(--gold)", fontSize: "1rem", fontWeight: 600 }}>
                Hukuki dosyanız hazır!
            </p>
        </div>
    );

    return (<>
        <div style={{ maxWidth: "900px", margin: "0 auto" }}>
            {/* İnceleyen Avukat Notu — kaynak durumu ve doğrulama işaretleri */}
            {bolumler?.avukat_notu && (
                <div style={{
                    border: "1px solid var(--border-gold)",
                    borderLeft: "3px solid var(--gold)",
                    borderRadius: "8px",
                    padding: "0.85rem 1.1rem",
                    marginBottom: "1.1rem",
                    background: "var(--surface)",
                    fontSize: "0.78rem",
                    lineHeight: 1.7,
                }}>
                    <div style={{ color: "var(--gold)", fontWeight: 600, marginBottom: "0.4rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
                        <Ikon name="warn" size={13} /> İnceleyen Avukat Notu
                    </div>
                    {bolumler.avukat_notu.split("\n")
                        .filter(s => s.trim().startsWith("-"))
                        .map((s, i) => (
                            <div key={i} style={{ color: "var(--text)" }}>
                                {s.replace(/\*\*/g, "").replace(/^\s*-\s*/, "• ")}
                            </div>
                        ))}
                </div>
            )}

            {/* Sonuç sekme başlıkları + stüdyo araçları */}
            <div style={{
                display:      "flex",
                alignItems:   "center",
                gap:          "0.25rem",
                borderBottom: "1px solid var(--border)",
                marginBottom: "1.25rem",
            }}>
                {SONUC_SEKMELER.map(({ key, label }) => (
                    <button
                        key={key}
                        onClick={() => { setAktifSonuc(key); setEditMod(false); goster(label, DILEKCE_ACIKLAMALAR[key] ?? ""); }}
                        style={{
                            padding:      "0.6rem 1.25rem",
                            background:   "transparent",
                            border:       "none",
                            borderBottom: aktifSonuc === key
                                ? "2px solid var(--gold)"
                                : "2px solid transparent",
                            color:      aktifSonuc === key ? "var(--gold)" : "var(--muted)",
                            fontSize:   "0.875rem",
                            fontWeight: aktifSonuc === key ? 600 : 400,
                            cursor:     "pointer",
                            fontFamily: "Georgia, serif",
                        }}
                    >
                        {label}
                        {duzenlemeler[key] && (
                            <span style={{ marginLeft: "0.3rem", fontSize: "0.65rem", color: "var(--warn)" }} title="Düzenlenmiş">●</span>
                        )}
                    </button>
                ))}

                <button
                    onClick={() => { setAktifSonuc("konsey"); setEditMod(false); goster("Konsey Tartışması", "AI konseyinin argümanları"); }}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "transparent",
                        border:       "none",
                        borderBottom: aktifSonuc === "konsey"
                            ? "2px solid var(--gold)"
                            : "2px solid transparent",
                        color:      aktifSonuc === "konsey" ? "var(--gold)" : "var(--muted)",
                        fontSize:   "0.875rem",
                        fontWeight: aktifSonuc === "konsey" ? 600 : 400,
                        cursor:     "pointer",
                        fontFamily: "Georgia, serif",
                    }}
                >
                    Konsey Tartışması
                </button>

                {/* C16: Stüdyo araçları — sağa it (konsey sekmesinde gizle) */}
                {aktifSonuc !== "konsey" && <div style={{ marginLeft: "auto", display: "flex", gap: "0.4rem", alignItems: "center", paddingBottom: "2px" }}>
                    <button
                        onClick={kopyala}
                        title="Aktif bölümü panoya kopyala"
                        style={{
                            padding: "0.3rem 0.7rem", background: "transparent",
                            border: "1px solid var(--border)", borderRadius: "4px",
                            color: kopyalandi ? "var(--success)" : "var(--muted)", fontSize: "0.75rem", cursor: "pointer",
                        }}
                    >
                        {kopyalandi ? <><Ikon name="check" size={13} /> Kopyalandı</> : <><Ikon name="liste" size={13} /> Kopyala</>}
                    </button>
                    <button
                        onClick={() => setEditMod(m => !m)}
                        title={editMod ? "Önizlemeye dön" : "Metni düzenle"}
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: editMod ? "var(--gold-glow)" : "transparent",
                            border: `1px solid ${editMod ? "var(--border-gold)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: editMod ? "var(--gold)" : "var(--muted)",
                            fontSize: "0.75rem", cursor: "pointer",
                        }}
                    >
                        {editMod ? <><Ikon name="goz" size={13} /> Önizle</> : <><Ikon name="kalem" size={13} /> Düzenle</>}
                    </button>

                    {/* C23: Modüler ajan butonları */}
                    <button
                        onClick={() => modularCalistir("anti-hakim")}
                        disabled={modularYukleniyor}
                        title="Aktif bölümü Anti-Hakim ile eleştir"
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: modularAktif === "anti-hakim" ? "var(--error-bg)" : "transparent",
                            border: `1px solid ${modularAktif === "anti-hakim" ? "var(--error-text)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: modularAktif === "anti-hakim" ? "var(--error-text)" : "var(--muted)",
                            fontSize: "0.75rem", cursor: modularYukleniyor ? "not-allowed" : "pointer",
                            opacity: modularYukleniyor && modularAktif !== "anti-hakim" ? 0.45 : 1,
                        }}
                    >
                        {modularYukleniyor && modularAktif === "anti-hakim" ? <Ikon name="saat" size={13} /> : <Ikon name="warn" size={13} />} Anti-Hakim
                    </button>
                    <button
                        onClick={() => modularCalistir("hmk")}
                        disabled={modularYukleniyor}
                        title="Dilekçeyi HMK md.119 prosedürel denetimden geçir"
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: modularAktif === "hmk" ? "var(--blue-glow)" : "transparent",
                            border: `1px solid ${modularAktif === "hmk" ? "var(--blue)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: modularAktif === "hmk" ? "var(--blue)" : "var(--muted)",
                            fontSize: "0.75rem", cursor: modularYukleniyor ? "not-allowed" : "pointer",
                            opacity: modularYukleniyor && modularAktif !== "hmk" ? 0.45 : 1,
                        }}
                    >
                        {modularYukleniyor && modularAktif === "hmk" ? <Ikon name="saat" size={13} /> : <Ikon name="terazi" size={13} />} HMK
                    </button>
                    <button
                        onClick={() => modularCalistir("atif")}
                        disabled={modularYukleniyor}
                        title="Atıf kapsam denetimi — her kanun atıfını mevzuat kaynağına karşı sınar"
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: modularAktif === "atif" ? "var(--surface-2, var(--surface))" : "transparent",
                            border: `1px solid ${modularAktif === "atif" ? "var(--border-gold)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: modularAktif === "atif" ? "var(--gold)" : "var(--muted)",
                            fontSize: "0.75rem", cursor: modularYukleniyor ? "not-allowed" : "pointer",
                            opacity: modularYukleniyor && modularAktif !== "atif" ? 0.45 : 1,
                        }}
                    >
                        {modularYukleniyor && modularAktif === "atif" ? <Ikon name="saat" size={13} /> : <Ikon name="bilgi" size={13} />} Atıf
                    </button>
                    <button
                        onClick={() => modularCalistir("politika")}
                        disabled={modularYukleniyor}
                        title="Büro politikalarına göre denetle"
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: modularAktif === "politika" ? "var(--gold-glow)" : "transparent",
                            border: `1px solid ${modularAktif === "politika" ? "var(--border-gold)" : "var(--border)"}`,
                            borderRadius: "4px",
                            color: modularAktif === "politika" ? "var(--gold)" : "var(--muted)",
                            fontSize: "0.75rem", cursor: modularYukleniyor ? "not-allowed" : "pointer",
                            opacity: modularYukleniyor && modularAktif !== "politika" ? 0.45 : 1,
                        }}
                    >
                        {modularYukleniyor && modularAktif === "politika" ? <Ikon name="saat" size={13} /> : <Ikon name="bilgi" size={13} />} Politika
                    </button>
                    <button
                        onClick={() => modularCalistir("uslup")}
                        disabled={modularYukleniyor}
                        title="Aktif bölümü büro üslup profiline dönüştür"
                        style={{
                            padding: "0.3rem 0.7rem",
                            background: "transparent",
                            border: "1px solid var(--border)",
                            borderRadius: "4px",
                            color: "var(--muted)",
                            fontSize: "0.75rem", cursor: modularYukleniyor ? "not-allowed" : "pointer",
                            opacity: modularYukleniyor && modularAktif !== "uslup" ? 0.45 : 1,
                        }}
                    >
                        {modularYukleniyor && modularAktif === "uslup" ? <Ikon name="saat" size={13} /> : <Ikon name="kalem" size={13} />} Üslup
                    </button>
                </div>}
            </div>

            {/* Risk Badge — analiz sekmesinde kazanma ihtimali */}
            {aktifSonuc === "analiz" && bolumler?.risk_tieri && (
                <div style={{ marginBottom: "0.75rem" }}>
                    <RiskBadge risk={bolumler.risk_tieri} />
                </div>
            )}

            {/* Sonuç içerik — önizleme veya editör ya da konsey tartışması */}
            <div style={{
                background:   "var(--surface)",
                border:       `1px solid ${editMod && aktifSonuc !== "konsey" ? "var(--border-gold)" : "var(--border)"}`,
                borderRadius: "8px",
                padding:      editMod && aktifSonuc !== "konsey" ? "0" : "1.5rem",
                minHeight:    "320px",
                color:        "var(--text)",
            }}>
                {aktifSonuc === "konsey" ? (
                    <div style={{ maxHeight: 520, overflowY: "auto" }}>
                        <KonseyTartismasi mesajlar={konsey} canli={false} />
                    </div>
                ) : editMod ? (
                    <textarea
                        ref={textareaRef}
                        value={aktifMetin()}
                        onChange={e => setDuzenlemeler(prev => ({ ...prev, [aktifSonuc as keyof Bolumler]: e.target.value }))}
                        onContextMenu={handleContextMenu}
                        style={{
                            width: "100%", minHeight: "420px",
                            padding: "1.5rem",
                            background: "transparent", border: "none",
                            color: "var(--text)", fontFamily: "Georgia, serif",
                            fontSize: "0.875rem", lineHeight: 1.7,
                            resize: "vertical", outline: "none",
                            boxSizing: "border-box",
                        }}
                        spellCheck={false}
                        autoFocus
                    />
                ) : (
                    aktifMetin()
                        ? <LegalTextRenderer text={aktifMetin()} />
                        : <span style={{ color: "var(--muted)", fontSize: "0.875rem" }}>(İçerik yüklenemedi)</span>
                )}
            </div>
            {editMod && aktifSonuc !== "konsey" && (
                <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.4rem", textAlign: "right" }}>
                    Düzenlemeler yerel olarak saklanır — PDF/Word export orijinal AI çıktısını indirir.
                    {" "}Metin seçip sağ tıklayarak AI ile yeniden yazabilirsiniz.
                </p>
            )}

            {/* C23: Anti-Hakim sonuç paneli */}
            {modularAktif === "anti-hakim" && antiHakimSonuc && !modularYukleniyor && (
                <div style={{
                    marginTop:    "0.75rem",
                    background:   "var(--surface)",
                    border:       "1px solid var(--error-border)",
                    borderRadius: "8px",
                    overflow:     "hidden",
                }}>
                    <div style={{
                        display: "flex", justifyContent: "space-between", alignItems: "center",
                        padding: "0.55rem 0.875rem",
                        background: "var(--error-bg)",
                        borderBottom: "1px solid var(--border)",
                    }}>
                        <span style={{ fontSize: "0.78rem", color: "var(--error-text)", letterSpacing: "0.05em", textTransform: "uppercase" }}>
                            Anti-Hakim İncelemesi
                        </span>
                        <button onClick={() => setModularAktif(null)} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1rem", cursor: "pointer" }}>×</button>
                    </div>
                    {antiHakimSonuc.ozet && (
                        <p style={{ fontSize: "0.8rem", color: "var(--muted)", padding: "0.6rem 0.875rem 0", lineHeight: 1.5 }}>
                            {antiHakimSonuc.ozet}
                        </p>
                    )}
                    <div style={{ padding: "0.5rem 0.875rem 0.875rem", display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                        {antiHakimSonuc.itirazlar.map((item, idx) => (
                            <div key={idx} style={{
                                background: "var(--error-bg)", border: "1px solid var(--error-border)",
                                borderRadius: "6px", padding: "0.6rem 0.75rem",
                            }}>
                                <p style={{ fontSize: "0.82rem", color: "var(--error-text)", fontWeight: 600, marginBottom: "0.3rem" }}>
                                    {idx + 1}. {item.nokta}
                                </p>
                                <p style={{ fontSize: "0.79rem", color: "var(--text)", lineHeight: 1.5, marginBottom: "0.3rem" }}>
                                    {item.aciklama}
                                </p>
                                <p style={{ fontSize: "0.77rem", color: "var(--success)", lineHeight: 1.45 }}>
                                    Öneri: {item.oneri}
                                </p>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* C23: HMK Kontrol sonuç paneli */}
            {modularAktif === "hmk" && hmkSonuc && !modularYukleniyor && (
                <div style={{
                    marginTop:    "0.75rem",
                    background:   "var(--surface)",
                    border:       "1px solid var(--border-blue)",
                    borderRadius: "8px",
                    overflow:     "hidden",
                }}>
                    <div style={{
                        display: "flex", justifyContent: "space-between", alignItems: "center",
                        padding: "0.55rem 0.875rem",
                        background: "var(--blue-surface)",
                        borderBottom: "1px solid var(--border)",
                    }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                            <span style={{ fontSize: "0.78rem", color: "var(--blue)", letterSpacing: "0.05em", textTransform: "uppercase" }}>
                                HMK md.119 Prosedür Kontrolü
                            </span>
                            {[
                                { label: `${hmkSonuc.ozet.yesil} yeterli`,  color: "var(--success)" },
                                { label: `${hmkSonuc.ozet.sari} eksik`,      color: "var(--warn)" },
                                { label: `${hmkSonuc.ozet.kirmizi} hatalı`,  color: "var(--error-text)" },
                            ].map(({ label, color }) => (
                                <span key={label} style={{ fontSize: "0.7rem", color, padding: "0.1rem 0.4rem", border: `1px solid color-mix(in srgb, ${color} 40%, transparent)`, borderRadius: "4px" }}>
                                    {label}
                                </span>
                            ))}
                        </div>
                        <button onClick={() => setModularAktif(null)} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1rem", cursor: "pointer" }}>×</button>
                    </div>
                    <div style={{ padding: "0.5rem 0" }}>
                        {hmkSonuc.unsurlar.map((u, idx) => {
                            const renk = u.durum === "YEŞİL" ? "var(--success)" : u.durum === "SARI" ? "var(--warn)" : "var(--error-text)";
                            const sembol = u.durum === "YEŞİL" ? <Ikon name="check" size={14} /> : u.durum === "SARI" ? <Ikon name="warn" size={14} /> : <Ikon name="x" size={14} />;
                            return (
                                <div key={idx} style={{
                                    display: "flex", alignItems: "flex-start", gap: "0.6rem",
                                    padding: "0.45rem 0.875rem",
                                    borderBottom: idx < hmkSonuc.unsurlar.length - 1 ? "1px solid var(--border-subtle)" : "none",
                                }}>
                                    <span style={{ width: "1.2rem", color: renk, fontWeight: 700, fontSize: "0.85rem", flexShrink: 0 }}>{sembol}</span>
                                    <div style={{ flex: 1 }}>
                                        <p style={{ fontSize: "0.8rem", color: "var(--text)", fontWeight: 500 }}>{u.unsur}</p>
                                        <p style={{ fontSize: "0.73rem", color: "var(--muted)", lineHeight: 1.4 }}>
                                            {u.aciklama} <span style={{ color: "var(--blue)", marginLeft: "0.3rem" }}>[{u.hmk_maddesi}]</span>
                                        </p>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}

            {/* Katman 3: Atıf kapsam denetimi paneli */}
            {modularAktif === "atif" && atifSonuc && !modularYukleniyor && (
                <div style={{
                    marginTop: "0.75rem", background: "var(--surface)",
                    border: "1px solid var(--border)", borderRadius: "8px", overflow: "hidden",
                }}>
                    <div style={{
                        display: "flex", justifyContent: "space-between", alignItems: "center",
                        padding: "0.55rem 0.875rem",
                        background: "var(--blue-surface)",
                        borderBottom: "1px solid var(--border)",
                    }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
                            <span style={{ fontSize: "0.78rem", color: "var(--blue)", letterSpacing: "0.05em", textTransform: "uppercase" }}>
                                Atıf Kapsam Denetimi
                            </span>
                            {[
                                { label: `${atifSonuc.destekleyen} destekli`,          color: "var(--success)",    goster: true },
                                { label: `${atifSonuc.kismen} kısmen`,                 color: "var(--warn)",       goster: atifSonuc.kismen > 0 },
                                { label: `${atifSonuc.desteklemeyen} desteklemiyor`,   color: "var(--error-text)", goster: atifSonuc.desteklemeyen > 0 },
                                { label: `${atifSonuc.kaynak_bulunamayan} denetlenemedi`, color: "var(--muted)",   goster: atifSonuc.kaynak_bulunamayan > 0 },
                            ].filter(c => c.goster).map(({ label, color }) => (
                                <span key={label} style={{ fontSize: "0.7rem", color, padding: "0.1rem 0.4rem", border: `1px solid color-mix(in srgb, ${color} 40%, transparent)`, borderRadius: "4px" }}>
                                    {label}
                                </span>
                            ))}
                        </div>
                        <button onClick={() => setModularAktif(null)} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1rem", cursor: "pointer" }}>×</button>
                    </div>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", padding: "0.5rem 0.875rem 0", lineHeight: 1.5 }}>
                        {atifSonuc.kapsam}
                    </p>
                    <div style={{ padding: "0.5rem 0" }}>
                        {atifSonuc.sonuclar.map((s, idx) => {
                            const renk = s.sonuc === "DESTEKLIYOR" ? "var(--success)"
                                : s.sonuc === "KISMEN" ? "var(--warn)"
                                : s.sonuc === "DESTEKLEMIYOR" ? "var(--error-text)"
                                : "var(--muted)";
                            const sembol = s.sonuc === "DESTEKLIYOR" ? <Ikon name="check" size={14} />
                                : s.sonuc === "KAYNAK_BULUNAMADI" ? <Ikon name="bilgi" size={14} />
                                : <Ikon name="warn" size={14} />;
                            return (
                                <div key={idx} style={{
                                    display: "flex", alignItems: "flex-start", gap: "0.6rem",
                                    padding: "0.45rem 0.875rem",
                                    borderBottom: idx < atifSonuc.sonuclar.length - 1 ? "1px solid var(--border-subtle)" : "none",
                                }}>
                                    <span style={{ width: "1.2rem", color: renk, flexShrink: 0 }}>{sembol}</span>
                                    <div style={{ flex: 1 }}>
                                        <p style={{ fontSize: "0.8rem", color: "var(--text)", fontWeight: 500 }}>
                                            {s.atif} <span style={{ color: renk, fontWeight: 400, fontSize: "0.72rem" }}>· {s.sonuc.replace(/_/g, " ")}</span>
                                        </p>
                                        <p style={{ fontSize: "0.73rem", color: "var(--muted)", lineHeight: 1.4 }}>
                                            {s.aciklama}
                                        </p>
                                    </div>
                                </div>
                            );
                        })}
                        {atifSonuc.sonuclar.length === 0 && (
                            <p style={{ fontSize: "0.78rem", color: "var(--muted)", padding: "0.45rem 0.875rem" }}>
                                Metinde kanun atıfı bulunamadı.
                            </p>
                        )}
                    </div>
                </div>
            )}

            {/* C25: Politika denetim paneli */}
            {modularAktif === "politika" && politikaSonuc && !modularYukleniyor && (
                <div style={{
                    marginTop: "0.75rem", background: "var(--surface)",
                    border: "1px solid var(--border-gold)", borderRadius: "8px", overflow: "hidden",
                }}>
                    <div style={{
                        display: "flex", justifyContent: "space-between", alignItems: "center",
                        padding: "0.55rem 0.875rem",
                        background: "var(--gold-glow)", borderBottom: "1px solid var(--border)",
                    }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                            <span style={{ fontSize: "0.78rem", color: "var(--gold)", letterSpacing: "0.05em", textTransform: "uppercase" }}>
                                Büro Politika Denetimi
                            </span>
                            {politikaSonuc.politika_sayisi === 0 ? (
                                <span style={{ fontSize: "0.72rem", color: "var(--muted)" }}>Politika tanımlanmamış</span>
                            ) : (
                                <span style={{
                                    fontSize: "0.7rem", padding: "0.1rem 0.45rem",
                                    border: `1px solid color-mix(in srgb, ${politikaSonuc.ihlal_sayisi > 0 ? "var(--error-text)" : "var(--success)"} 40%, transparent)`,
                                    borderRadius: "4px",
                                    color: politikaSonuc.ihlal_sayisi > 0 ? "var(--error-text)" : "var(--success)",
                                }}>
                                    {politikaSonuc.ihlal_sayisi > 0
                                        ? `${politikaSonuc.ihlal_sayisi} ihlal`
                                        : "Uyumlu"}
                                </span>
                            )}
                        </div>
                        <button onClick={() => setModularAktif(null)} style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1rem", cursor: "pointer" }}>×</button>
                    </div>
                    {politikaSonuc.politika_sayisi === 0 ? (
                        <p style={{ padding: "0.875rem", fontSize: "0.82rem", color: "var(--muted)" }}>
                            Henüz politika tanımlanmadı. "Kontrol" sekmesinden büro kurallarınızı ekleyin.
                        </p>
                    ) : (
                        <div style={{ padding: "0.5rem 0" }}>
                            {politikaSonuc.sonuclar.map((s, idx) => (
                                <div key={idx} style={{
                                    display: "flex", alignItems: "flex-start", gap: "0.6rem",
                                    padding: "0.45rem 0.875rem",
                                    borderBottom: idx < politikaSonuc.sonuclar.length - 1 ? "1px solid var(--border-subtle)" : "none",
                                    background: !s.uyum ? (s.onem === "kritik" ? "var(--error-bg)" : "var(--warn-bg)") : "transparent",
                                }}>
                                    <span style={{ fontSize: "0.85rem", flexShrink: 0, color: s.uyum ? "var(--success)" : (s.onem === "kritik" ? "var(--error-text)" : "var(--warn)") }}>
                                        {s.uyum ? <Ikon name="check" size={14} /> : <Ikon name="x" size={14} />}
                                    </span>
                                    <div style={{ flex: 1 }}>
                                        <p style={{ fontSize: "0.8rem", color: "var(--text)", fontWeight: 500 }}>{s.baslik}</p>
                                        <p style={{ fontSize: "0.73rem", color: "var(--muted)", lineHeight: 1.4 }}>{s.aciklama}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            )}

            {/* C23: Yükleniyor durumu */}
            {modularYukleniyor && (
                <div style={{
                    marginTop: "0.75rem", padding: "1.25rem",
                    background: "var(--surface)", border: "1px solid var(--border)",
                    borderRadius: "8px", display: "flex", alignItems: "center", gap: "0.75rem",
                }}>
                    <div style={{
                        width: "20px", height: "20px", flexShrink: 0,
                        border: "2px solid var(--border)",
                        borderTop: `2px solid ${modularAktif === "anti-hakim" ? "var(--error-text)" : modularAktif === "hmk" ? "var(--blue)" : "var(--gold)"}`,
                        borderRadius: "50%", animation: "jussi-spin 0.9s linear infinite",
                    }} />
                    <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                        {modularAktif === "anti-hakim"
                            ? "Anti-Hakim metni inceliyor… (30–60 sn)"
                            : modularAktif === "hmk"
                            ? "HMK prosedür kontrolü yapılıyor… (30–60 sn)"
                            : modularAktif === "politika"
                            ? "Büro politikalarına göre denetleniyor… (30–60 sn)"
                            : "Metin büro üslubuna dönüştürülüyor… (30–60 sn)"}
                    </p>
                </div>
            )}

            {/* C21: AI yeniden yaz context menu */}
            {aiMenu && (
                <AiYenidenYazMenu
                    x={aiMenu.x}
                    y={aiMenu.y}
                    secilenMetin={aktifMetin().slice(aiMenu.selStart, aiMenu.selEnd)}
                    onUygula={aiUygula}
                    onKapat={() => setAiMenu(null)}
                />
            )}

            {/* İndirme ve yeni dava */}
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1.25rem", flexWrap: "wrap" }}>
                <button
                    onClick={() => indir("pdf")}
                    disabled={!!indiriliyor}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "var(--error-bg)",
                        color:        "var(--error-text)",
                        border:       "1px solid var(--error-border)",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        fontWeight:   500,
                        cursor:       indiriliyor ? "not-allowed" : "pointer",
                        opacity:      indiriliyor === "pdf" ? 0.6 : 1,
                    }}
                >
                    {indiriliyor === "pdf" ? "İndiriliyor…" : "PDF İndir"}
                </button>
                <button
                    onClick={() => indir("docx")}
                    disabled={!!indiriliyor}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "var(--blue-surface)",
                        color:        "var(--blue)",
                        border:       "1px solid var(--border-blue)",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        fontWeight:   500,
                        cursor:       indiriliyor ? "not-allowed" : "pointer",
                        opacity:      indiriliyor === "docx" ? 0.6 : 1,
                    }}
                >
                    {indiriliyor === "docx" ? "İndiriliyor…" : "Word İndir"}
                </button>
                <button
                    onClick={() => indir("udf")}
                    disabled={!!indiriliyor}
                    title="UYAP UDF (XML) formatında indir"
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "var(--success-bg)",
                        color:        "var(--success)",
                        border:       "1px solid var(--success-border)",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        fontWeight:   500,
                        cursor:       indiriliyor ? "not-allowed" : "pointer",
                        opacity:      indiriliyor === "udf" ? 0.6 : 1,
                    }}
                >
                    {indiriliyor === "udf" ? "İndiriliyor…" : "UYAP (.udf)"}
                </button>
                <button
                    onClick={yeniDava}
                    style={{
                        padding:      "0.6rem 1.25rem",
                        background:   "transparent",
                        color:        "var(--muted)",
                        border:       "1px solid var(--border)",
                        borderRadius: "6px",
                        fontSize:     "0.85rem",
                        cursor:       "pointer",
                    }}
                    onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
                    onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
                >
                    Yeni Dava
                </button>
            </div>

            {/* Disclaimer */}
            <p style={{
                marginTop: "1rem",
                fontSize: "0.72rem",
                color: "var(--muted)",
                lineHeight: 1.5,
                borderTop: "1px solid var(--border)",
                paddingTop: "0.75rem",
            }}>
                <Ikon name="warn" size={12} /> Bu taslak hukuki tavsiye niteliği taşımamaktadır. Mahkemeye sunulmadan önce bir avukat tarafından incelenmesi zorunludur.
            </p>
        </div>
        <ToastContainer />
    </>);
}
