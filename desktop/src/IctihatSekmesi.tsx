/**
 * IctihatSekmesi.tsx — Grup A: A1 + A2 + A3 + A4
 */
import { useState, CSSProperties } from "react";
import { useAuth } from "./AuthContext";

const API_BASE = "https://api.jussi.tr";

type GecerlilikDurum = "onandi" | "bozuldu" | "kismi_bozma" | "bilinmiyor";

interface GecerlilikSonuc {
    yukleniyor: boolean;
    durum:      GecerlilikDurum | null;
    aciklama:   string;
    kaynak:     { esas_no: string; karar_no: string; daire: string; karar_tarihi: string; ozet: string; orijinal_link: string } | null;
}

const GECERLILIK_BADGE: Record<GecerlilikDurum, { label: string; renk: string; bg: string }> = {
    onandi:      { label: "✓ Onandı",         renk: "#4ade80", bg: "rgba(74,222,128,0.1)"  },
    bozuldu:     { label: "✗ Bozuldu",         renk: "#f87171", bg: "rgba(248,113,113,0.1)" },
    kismi_bozma: { label: "~ Kısmen Bozuldu", renk: "#fb923c", bg: "rgba(251,146,60,0.1)"  },
    bilinmiyor:  { label: "— Kontrol Edilemedi", renk: "var(--muted)", bg: "transparent"   },
};

interface MaddeRef {
    kanun: string;
    madde_no: number;
}

interface MaddeBilgi {
    kanun: string;
    ad: string;
    madde_no: number;
    metin: string | null;
    kaynak_url: string | null;
}

type Mod = "metin" | "numara";
type MahkemeTuru = "yargitay" | "danistay" | "aym";

const MAHKEMELER: { id: MahkemeTuru; label: string; aktif: boolean }[] = [
    { id: "yargitay", label: "Yargıtay",  aktif: true  },
    { id: "danistay", label: "Danıştay",  aktif: false },
    { id: "aym",      label: "AYM",       aktif: false },
];

const DAIRELER = [
    "", "Hukuk Genel Kurulu",
    ...Array.from({ length: 23 }, (_, i) => `${i + 1}. Hukuk Dairesi`),
    "Ceza Genel Kurulu",
    ...Array.from({ length: 23 }, (_, i) => `${i + 1}. Ceza Dairesi`),
];

/** HTML date input (YYYY-MM-DD) → API formatı (DD.MM.YYYY) */
function tarihCevir(iso: string): string {
    if (!iso) return "";
    const [y, m, d] = iso.split("-");
    return `${d}.${m}.${y}`;
}

interface Karar {
    esas_no: string;
    karar_no: string;
    daire: string;
    karar_tarihi: string;
    ozet: string;
    orijinal_link: string;
    maddeler: MaddeRef[];
}

/** Standart hukuki atıf formatları */
const ATIF_FORMATLARI: { id: string; label: string; format: (k: Karar) => string }[] = [
    {
        id: "standart",
        label: "Standart",
        format: (k) =>
            `Yargıtay ${k.daire}, T: ${k.karar_tarihi}, E: ${k.esas_no}, K: ${k.karar_no}`,
    },
    {
        id: "dipnot",
        label: "Dipnot",
        format: (k) => {
            const kisa = k.daire
                .replace("Hukuk Dairesi", "HD")
                .replace("Ceza Dairesi", "CD")
                .replace("Genel Kurulu", "GK");
            const esasSira  = k.esas_no.split("/")[1]  ?? k.esas_no;
            const kararSira = k.karar_no.split("/")[1] ?? k.karar_no;
            return `(Yarg. ${kisa}, ${k.karar_tarihi}, ${esasSira}-${kararSira})`;
        },
    },
    {
        id: "tam",
        label: "Tam",
        format: (k) =>
            `Yargıtay ${k.daire}, Karar Tarihi: ${k.karar_tarihi}, Esas No: ${k.esas_no}, Karar No: ${k.karar_no}`,
    },
];

const INP: CSSProperties = {
    width: "100%",
    background: "var(--bg)",
    border: "1px solid var(--border)",
    borderRadius: "6px",
    color: "var(--text)",
    fontFamily: "inherit",
    fontSize: "0.875rem",
    padding: "0.6rem 0.8rem",
    outline: "none",
};

const LABEL: CSSProperties = {
    display: "block",
    fontSize: "0.7rem",
    letterSpacing: "0.08em",
    color: "var(--gold)",
    textTransform: "uppercase",
    marginBottom: "0.35rem",
};

const FIELD: CSSProperties = { marginBottom: "0.85rem" };

export default function IctihatSekmesi() {
    const { token } = useAuth();

    const [mod, setMod] = useState<Mod>("metin");
    const [mahkeme, setMahkeme] = useState<MahkemeTuru>("yargitay");
    const [sorgu, setSorgu] = useState("");
    const [esasNo, setEsasNo] = useState("");
    const [kararNo, setKararNo] = useState("");
    const [daire, setDaire] = useState("");
    const [tarihBaslangic, setTarihBaslangic] = useState("");
    const [tarihBitis, setTarihBitis] = useState("");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [kararlar, setKararlar] = useState<Karar[]>([]);
    const [hata, setHata] = useState<string | null>(null);
    const [kopyalanan, setKopyalanan] = useState<string | null>(null);   // "kararNo/formatId"
    const [atifPopover, setAtifPopover] = useState<string | null>(null); // açık popover'ın karar_no'su
    const [aktifMadde, setAktifMadde] = useState<MaddeBilgi | null>(null);
    const [maddeYukleniyor, setMaddeYukleniyor] = useState(false);
    const [gecerlilik, setGecerlilik] = useState<Record<string, GecerlilikSonuc>>({});

    async function ara() {
        if (mod === "metin" && !sorgu.trim()) return;
        if (mod === "numara" && !esasNo.trim() && !kararNo.trim()) return;

        setYukleniyor(true);
        setHata(null);
        setKararlar([]);

        try {
            const body: Record<string, unknown> = {
                sorgu: mod === "metin" ? sorgu.trim() : "",
                daire: (mahkeme === "yargitay" && daire) ? daire : undefined,
                tarih_baslangic: tarihBaslangic ? tarihCevir(tarihBaslangic) : undefined,
                tarih_bitis:     tarihBitis     ? tarihCevir(tarihBitis)     : undefined,
                sayfa_boyutu: 10,
            };
            if (mod === "numara") {
                if (esasNo.trim()) body.esas_no = esasNo.trim();
                if (kararNo.trim()) body.karar_no = kararNo.trim();
            }

            const res = await fetch(`${API_BASE}/api/ictihat/ara`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify(body),
            });

            const veri = await res.json();
            if (!res.ok) throw new Error(veri.detail || "Sunucu hatası");
            if (!veri.ok) throw new Error(veri.hata || "Sonuç bulunamadı");
            setKararlar(veri.kararlar || []);
            if ((veri.kararlar || []).length === 0) setHata("Bu sorgu için sonuç bulunamadı.");
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bilinmeyen hata");
        } finally {
            setYukleniyor(false);
        }
    }

    function atifKopyala(k: Karar, formatId: string) {
        const fmt = ATIF_FORMATLARI.find(f => f.id === formatId) ?? ATIF_FORMATLARI[0];
        navigator.clipboard.writeText(fmt.format(k));
        const key = `${k.karar_no}/${formatId}`;
        setKopyalanan(key);
        setAtifPopover(null);
        setTimeout(() => setKopyalanan(null), 2000);
    }

    async function gecerlilikKontrol(k: Karar) {
        const key = k.karar_no;
        if (gecerlilik[key]?.yukleniyor) return;
        setGecerlilik(prev => ({ ...prev, [key]: { yukleniyor: true, durum: null, aciklama: "", kaynak: null } }));
        try {
            const res = await fetch(`${API_BASE}/api/ictihat/gecerlilik`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ esas_no: k.esas_no, karar_no: k.karar_no, daire: k.daire }),
            });
            const veri = await res.json();
            setGecerlilik(prev => ({ ...prev, [key]: { yukleniyor: false, durum: veri.durum, aciklama: veri.aciklama, kaynak: veri.kaynak } }));
        } catch {
            setGecerlilik(prev => ({ ...prev, [key]: { yukleniyor: false, durum: "bilinmiyor", aciklama: "Bağlantı hatası.", kaynak: null } }));
        }
    }

    async function maddeAc(ref: MaddeRef) {
        setMaddeYukleniyor(true);
        setAktifMadde(null);
        try {
            const res = await fetch(
                `${API_BASE}/api/mevzuat/madde?kanun=${encodeURIComponent(ref.kanun)}&madde=${ref.madde_no}`,
                { headers: { Authorization: `Bearer ${token}` } },
            );
            const veri: MaddeBilgi = await res.json();
            setAktifMadde(veri);
        } catch {
            setAktifMadde({ kanun: ref.kanun, ad: ref.kanun, madde_no: ref.madde_no, metin: null, kaynak_url: null });
        } finally {
            setMaddeYukleniyor(false);
        }
    }

    function handleKeyDown(e: React.KeyboardEvent) {
        if (e.key === "Enter") ara();
    }

    return (
        <div style={{ maxWidth: "760px", margin: "0 auto" }}>
            <h2 style={{
                fontSize: "1rem",
                fontWeight: 600,
                color: "var(--gold)",
                fontFamily: "Georgia, serif",
                marginBottom: "1.25rem",
                letterSpacing: "0.05em",
            }}>
                İçtihat Arama
            </h2>

            {/* Mahkeme türü */}
            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
                {MAHKEMELER.map(({ id, label, aktif }) => (
                    <button
                        key={id}
                        onClick={() => aktif ? setMahkeme(id) : undefined}
                        title={aktif ? undefined : "Yakında"}
                        style={{
                            padding: "0.35rem 0.9rem",
                            background: "transparent",
                            border: `1px solid ${mahkeme === id && aktif ? "var(--gold)" : "var(--border)"}`,
                            borderRadius: "5px",
                            color: mahkeme === id && aktif ? "var(--gold)" : "var(--muted)",
                            fontSize: "0.8rem",
                            cursor: aktif ? "pointer" : "not-allowed",
                            fontFamily: "Georgia, serif",
                            opacity: aktif ? 1 : 0.4,
                        }}
                    >
                        {label}{!aktif && <span style={{ fontSize: "0.65rem", marginLeft: "0.35rem" }}>·</span>}
                    </button>
                ))}
            </div>

            {/* Arama modu */}
            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1.25rem" }}>
                {(["metin", "numara"] as Mod[]).map((m) => (
                    <button
                        key={m}
                        onClick={() => { setMod(m); setKararlar([]); setHata(null); }}
                        style={{
                            padding: "0.35rem 0.9rem",
                            background: "transparent",
                            border: `1px solid ${mod === m ? "var(--gold)" : "var(--border)"}`,
                            borderRadius: "5px",
                            color: mod === m ? "var(--gold)" : "var(--muted)",
                            fontSize: "0.8rem",
                            cursor: "pointer",
                            fontFamily: "Georgia, serif",
                        }}
                    >
                        {m === "metin" ? "Metin ile Ara" : "Numara ile Ara"}
                    </button>
                ))}
            </div>

            {/* Form */}
            <div style={{
                background: "var(--surface)",
                border: "1px solid var(--border)",
                borderRadius: "8px",
                padding: "1.25rem",
                marginBottom: "1.5rem",
            }}>
                {mod === "metin" ? (
                    <div style={FIELD}>
                        <label style={LABEL}>Arama</label>
                        <input
                            style={INP}
                            value={sorgu}
                            onChange={e => setSorgu(e.target.value)}
                            onKeyDown={handleKeyDown}
                            placeholder='Örn: "kıdem tazminatı zamanaşımı"'
                        />
                    </div>
                ) : (
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                        <div style={FIELD}>
                            <label style={LABEL}>Esas No</label>
                            <input
                                style={INP}
                                value={esasNo}
                                onChange={e => setEsasNo(e.target.value)}
                                onKeyDown={handleKeyDown}
                                placeholder="2024/12345"
                            />
                        </div>
                        <div style={FIELD}>
                            <label style={LABEL}>Karar No</label>
                            <input
                                style={INP}
                                value={kararNo}
                                onChange={e => setKararNo(e.target.value)}
                                onKeyDown={handleKeyDown}
                                placeholder="2024/6789"
                            />
                        </div>
                    </div>
                )}

                {/* Daire — sadece Yargıtay'da göster */}
                {mahkeme === "yargitay" && (
                    <div style={FIELD}>
                        <label style={LABEL}>Daire</label>
                        <select
                            style={{ ...INP, appearance: "none" } as CSSProperties}
                            value={daire}
                            onChange={e => setDaire(e.target.value)}
                        >
                            {DAIRELER.map(d => (
                                <option key={d} value={d}>{d === "" ? "Tüm Daireler" : d}</option>
                            ))}
                        </select>
                    </div>
                )}

                {/* Tarih aralığı */}
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                    <div style={FIELD}>
                        <label style={LABEL}>Başlangıç Tarihi</label>
                        <input
                            type="date"
                            style={INP}
                            value={tarihBaslangic}
                            onChange={e => setTarihBaslangic(e.target.value)}
                        />
                    </div>
                    <div style={FIELD}>
                        <label style={LABEL}>Bitiş Tarihi</label>
                        <input
                            type="date"
                            style={INP}
                            value={tarihBitis}
                            onChange={e => setTarihBitis(e.target.value)}
                        />
                    </div>
                </div>

                <button
                    onClick={ara}
                    disabled={yukleniyor}
                    style={{
                        padding: "0.6rem 1.5rem",
                        background: yukleniyor ? "var(--border)" : "var(--gold)",
                        border: "none",
                        borderRadius: "6px",
                        color: "#0f1117",
                        fontSize: "0.875rem",
                        fontWeight: 700,
                        fontFamily: "Georgia, serif",
                        cursor: yukleniyor ? "not-allowed" : "pointer",
                        letterSpacing: "0.04em",
                    }}
                >
                    {yukleniyor ? "Aranıyor…" : "Ara →"}
                </button>
            </div>

            {/* Hata */}
            {hata && (
                <div style={{
                    padding: "0.75rem 1rem",
                    background: "#1e1010",
                    border: "1px solid #5a2a2a",
                    borderRadius: "6px",
                    color: "#ff7a7a",
                    fontSize: "0.85rem",
                    marginBottom: "1rem",
                }}>
                    {hata}
                </div>
            )}

            {/* Sonuçlar */}
            {kararlar.length > 0 && (
                <div>
                    <p style={{ fontSize: "0.75rem", color: "var(--muted)", marginBottom: "0.75rem" }}>
                        {kararlar.length} karar bulundu
                    </p>
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                        {kararlar.map((k, i) => (
                            <div
                                key={i}
                                style={{
                                    background: "var(--surface)",
                                    border: "1px solid var(--border)",
                                    borderRadius: "8px",
                                    padding: "1rem 1.25rem",
                                }}
                            >
                                {/* Başlık satırı */}
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem", marginBottom: "0.5rem" }}>
                                    <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text)" }}>
                                        Yargıtay {k.daire}
                                    </span>
                                    <span style={{ fontSize: "0.75rem", color: "var(--muted)", whiteSpace: "nowrap" }}>
                                        {k.karar_tarihi}
                                    </span>
                                </div>

                                {/* Esas / Karar No + Geçerlilik Badge (A6) */}
                                <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", marginBottom: "0.5rem", flexWrap: "wrap" }}>
                                    <p style={{ fontSize: "0.8rem", color: "var(--muted)", margin: 0 }}>
                                        E. {k.esas_no} &nbsp;/&nbsp; K. {k.karar_no}
                                    </p>
                                    {(() => {
                                        const g = gecerlilik[k.karar_no];
                                        if (!g) return (
                                            <button
                                                onClick={() => gecerlilikKontrol(k)}
                                                style={{
                                                    padding: "0.15rem 0.55rem",
                                                    background: "transparent",
                                                    border: "1px solid var(--border)",
                                                    borderRadius: "4px",
                                                    color: "var(--muted)",
                                                    fontSize: "0.68rem",
                                                    cursor: "pointer",
                                                    letterSpacing: "0.02em",
                                                }}
                                            >
                                                Geçerlilik Kontrol
                                            </button>
                                        );
                                        if (g.yukleniyor) return (
                                            <span style={{ fontSize: "0.68rem", color: "var(--muted)" }}>Kontrol ediliyor…</span>
                                        );
                                        const badge = g.durum ? GECERLILIK_BADGE[g.durum] : null;
                                        return badge ? (
                                            <span
                                                title={g.kaynak ? `${g.kaynak.daire} — E. ${g.kaynak.esas_no} / K. ${g.kaynak.karar_no}` : g.aciklama}
                                                style={{
                                                    padding: "0.15rem 0.55rem",
                                                    background: badge.bg,
                                                    border: `1px solid ${badge.renk}`,
                                                    borderRadius: "4px",
                                                    color: badge.renk,
                                                    fontSize: "0.68rem",
                                                    letterSpacing: "0.02em",
                                                    cursor: g.kaynak ? "pointer" : "default",
                                                }}
                                                onClick={() => g.kaynak && window.open(g.kaynak.orijinal_link, "_blank")}
                                            >
                                                {badge.label}
                                            </span>
                                        ) : null;
                                    })()}
                                </div>

                                {/* Özet */}
                                {k.ozet && (
                                    <p style={{
                                        fontSize: "0.82rem",
                                        color: "var(--text)",
                                        lineHeight: 1.6,
                                        marginBottom: "0.75rem",
                                        opacity: 0.85,
                                    }}>
                                        {k.ozet}
                                    </p>
                                )}

                                {/* Mevzuat köprüleri (A3) */}
                                {k.maddeler && k.maddeler.length > 0 && (
                                    <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
                                        {k.maddeler.map((m, mi) => (
                                            <button
                                                key={mi}
                                                onClick={() => maddeAc(m)}
                                                title={`${m.kanun} m.${m.madde_no} — madde metnini görüntüle`}
                                                style={{
                                                    padding: "0.2rem 0.55rem",
                                                    background: "rgba(201,168,76,0.08)",
                                                    border: "1px solid rgba(201,168,76,0.35)",
                                                    borderRadius: "4px",
                                                    color: "var(--gold)",
                                                    fontSize: "0.72rem",
                                                    cursor: "pointer",
                                                    fontFamily: "inherit",
                                                    letterSpacing: "0.02em",
                                                }}
                                            >
                                                {m.kanun} m.{m.madde_no}
                                            </button>
                                        ))}
                                    </div>
                                )}

                                {/* Butonlar + Atıf Popover (A4) */}
                                <div style={{ position: "relative", display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                                    <button
                                        onClick={() => setAtifPopover(atifPopover === k.karar_no ? null : k.karar_no)}
                                        style={{
                                            padding: "0.3rem 0.75rem",
                                            background: "transparent",
                                            border: `1px solid ${atifPopover === k.karar_no ? "var(--gold)" : "var(--border)"}`,
                                            borderRadius: "4px",
                                            color: atifPopover === k.karar_no ? "var(--gold)" : "var(--muted)",
                                            fontSize: "0.75rem",
                                            cursor: "pointer",
                                            transition: "all 0.15s",
                                        }}
                                    >
                                        Atıf Kopyala ▾
                                    </button>

                                    {k.orijinal_link && (
                                        <a
                                            href={k.orijinal_link}
                                            target="_blank"
                                            rel="noreferrer"
                                            style={{
                                                padding: "0.3rem 0.75rem",
                                                background: "transparent",
                                                border: "1px solid var(--border)",
                                                borderRadius: "4px",
                                                color: "var(--muted)",
                                                fontSize: "0.75rem",
                                                textDecoration: "none",
                                            }}
                                        >
                                            Kaynağa Git ↗
                                        </a>
                                    )}

                                    {/* Format seçim popover'ı */}
                                    {atifPopover === k.karar_no && (
                                        <div style={{
                                            position: "absolute",
                                            top: "calc(100% + 6px)",
                                            left: 0,
                                            background: "var(--surface)",
                                            border: "1px solid var(--border)",
                                            borderRadius: "8px",
                                            padding: "0.5rem",
                                            zIndex: 100,
                                            minWidth: "340px",
                                            boxShadow: "0 4px 20px rgba(0,0,0,0.4)",
                                        }}>
                                            {ATIF_FORMATLARI.map(fmt => {
                                                const key = `${k.karar_no}/${fmt.id}`;
                                                const kopyalandi = kopyalanan === key;
                                                return (
                                                    <div
                                                        key={fmt.id}
                                                        style={{
                                                            display: "flex",
                                                            alignItems: "center",
                                                            justifyContent: "space-between",
                                                            gap: "0.75rem",
                                                            padding: "0.5rem 0.6rem",
                                                            borderRadius: "5px",
                                                            background: kopyalandi ? "rgba(201,168,76,0.08)" : "transparent",
                                                        }}
                                                    >
                                                        <div style={{ flex: 1, minWidth: 0 }}>
                                                            <p style={{ fontSize: "0.68rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase", marginBottom: "0.2rem" }}>
                                                                {fmt.label}
                                                            </p>
                                                            <p style={{ fontSize: "0.76rem", color: "var(--muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                                                {fmt.format(k)}
                                                            </p>
                                                        </div>
                                                        <button
                                                            onClick={() => atifKopyala(k, fmt.id)}
                                                            style={{
                                                                padding: "0.25rem 0.6rem",
                                                                background: "transparent",
                                                                border: `1px solid ${kopyalandi ? "var(--gold)" : "var(--border)"}`,
                                                                borderRadius: "4px",
                                                                color: kopyalandi ? "var(--gold)" : "var(--muted)",
                                                                fontSize: "0.72rem",
                                                                cursor: "pointer",
                                                                whiteSpace: "nowrap",
                                                                flexShrink: 0,
                                                            }}
                                                        >
                                                            {kopyalandi ? "✓" : "Kopyala"}
                                                        </button>
                                                    </div>
                                                );
                                            })}
                                        </div>
                                    )}
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Atıf popover kapatma overlay'i — görünmez, tıklandığında popover kapanır */}
            {atifPopover && (
                <div
                    onClick={() => setAtifPopover(null)}
                    style={{ position: "fixed", inset: 0, zIndex: 99 }}
                />
            )}

            {/* Madde Modal (A3) */}
            {(maddeYukleniyor || aktifMadde) && (
                <div
                    onClick={() => setAktifMadde(null)}
                    style={{
                        position: "fixed",
                        inset: 0,
                        background: "rgba(0,0,0,0.65)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        zIndex: 1000,
                        padding: "1rem",
                    }}
                >
                    <div
                        onClick={e => e.stopPropagation()}
                        style={{
                            background: "var(--surface)",
                            border: "1px solid var(--border)",
                            borderRadius: "10px",
                            padding: "1.5rem",
                            maxWidth: "560px",
                            width: "100%",
                            maxHeight: "70vh",
                            overflowY: "auto",
                        }}
                    >
                        {maddeYukleniyor ? (
                            <p style={{ color: "var(--muted)", fontSize: "0.875rem" }}>Yükleniyor…</p>
                        ) : aktifMadde && (
                            <>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
                                    <div>
                                        <p style={{ fontSize: "0.7rem", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: "0.25rem" }}>
                                            {aktifMadde.ad}
                                        </p>
                                        <p style={{ fontSize: "1rem", fontWeight: 700, color: "var(--text)" }}>
                                            Madde {aktifMadde.madde_no}
                                        </p>
                                    </div>
                                    <button
                                        onClick={() => setAktifMadde(null)}
                                        style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.2rem", cursor: "pointer" }}
                                    >
                                        ×
                                    </button>
                                </div>

                                {aktifMadde.metin ? (
                                    <pre style={{
                                        fontSize: "0.82rem",
                                        lineHeight: 1.7,
                                        color: "var(--text)",
                                        whiteSpace: "pre-wrap",
                                        fontFamily: "inherit",
                                        marginBottom: "1rem",
                                        background: "var(--bg)",
                                        border: "1px solid var(--border)",
                                        borderRadius: "6px",
                                        padding: "0.75rem",
                                    }}>
                                        {aktifMadde.metin}
                                    </pre>
                                ) : (
                                    <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: "1rem" }}>
                                        Bu kanun henüz yerel veritabanında indeksli değil.
                                    </p>
                                )}

                                {aktifMadde.kaynak_url && (
                                    <a
                                        href={aktifMadde.kaynak_url}
                                        target="_blank"
                                        rel="noreferrer"
                                        style={{
                                            display: "inline-block",
                                            padding: "0.4rem 1rem",
                                            border: "1px solid var(--gold)",
                                            borderRadius: "5px",
                                            color: "var(--gold)",
                                            fontSize: "0.8rem",
                                            textDecoration: "none",
                                        }}
                                    >
                                        Mevzuat.gov.tr'de Görüntüle ↗
                                    </a>
                                )}
                            </>
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}
