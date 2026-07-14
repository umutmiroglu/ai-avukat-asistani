// desktop/src/RadarSekmesi.tsx — B8: Mevzuat Değişiklik Zekası
import { useState, useEffect } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { Ikon } from "./icons";

type TakipItem = { id: number; madde: string; url: string; eklenme: string };

type EtkilenenDava = {
    dava_id: string;
    dava_adi: string;
    etki_seviyesi: "kritik" | "onemli" | "bilgi";
    etki_aciklama: string;
    onerilen_aksiyon: string;
};

type DegisiklikItem = {
    id: number;
    madde: string;
    baslik: string;
    ozet: string;
    resmi_gazete: string;
    tarih: string;
    etki_seviyesi?: "kritik" | "onemli" | "bilgi" | null;
    etkilenen_davalar?: EtkilenenDava[];
};

function etkiBadge(seviye: DegisiklikItem["etki_seviyesi"]) {
    if (!seviye) return null;
    const cfg = {
        kritik: { cls: "bg-[var(--error-bg)] text-[var(--error-text)] border border-[var(--error-border)]", label: <span className="inline-flex items-center gap-1"><Ikon name="x" size={12} /> KRİTİK</span> },
        onemli: { cls: "bg-[var(--warn-bg)] text-[var(--warn)] border border-[var(--warn-border)]", label: <span className="inline-flex items-center gap-1"><Ikon name="warn" size={12} /> ÖNEMLİ</span> },
        bilgi:  { cls: "bg-[var(--surface-2)] text-[var(--text-2)] border border-[var(--border)]",   label: <span className="inline-flex items-center gap-1"><Ikon name="check" size={12} /> BİLGİ</span>  },
    };
    const c = cfg[seviye];
    return (
        <span className={`text-xs font-medium px-2 py-0.5 rounded ${c.cls}`}>
            {c.label}
        </span>
    );
}

function etkiRengi(seviye: EtkilenenDava["etki_seviyesi"]) {
    return seviye === "kritik"
        ? "border-[var(--error-border)] bg-[var(--error-bg)]"
        : seviye === "onemli"
        ? "border-[var(--warn-border)] bg-[var(--warn-bg)]"
        : "border-[var(--border)] bg-[var(--surface-2)]";
}

export default function RadarSekmesi() {
    const { token } = useAuth();
    const [takipler, setTakipler] = useState<TakipItem[]>([]);
    const [gecmis, setGecmis] = useState<DegisiklikItem[]>([]);
    const [yeniMadde, setYeniMadde] = useState("");
    const [hata, setHata] = useState<string | null>(null);
    const [acikId, setAcikId] = useState<number | null>(null);
    const [tetikleYukleniyor, setTetikleYukleniyor] = useState<number | null>(null);

    const headers = { Authorization: `Bearer ${token}` };

    async function yukle() {
        try {
            const [t, g] = await Promise.all([
                fetch(`${API_BASE}/api/radar/takip`, { headers }).then((r) => r.json()),
                fetch(`${API_BASE}/api/radar/gecmis-zengin`, { headers }).then((r) => r.json()),
            ]);
            setTakipler(Array.isArray(t) ? t : []);
            setGecmis(Array.isArray(g) ? g : []);
        } catch {
            // bağlantı hatası — sessizce geç
        }
    }

    useEffect(() => { yukle(); }, []);

    async function ekle() {
        if (!yeniMadde.trim()) return;
        setHata(null);
        const r = await fetch(`${API_BASE}/api/radar/takip`, {
            method: "POST",
            headers: { ...headers, "Content-Type": "application/json" },
            body: JSON.stringify({ madde: yeniMadde.trim(), url: "" }),
        });
        if (r.ok) {
            setYeniMadde("");
            yukle();
        } else {
            setHata("Eklenemedi.");
        }
    }

    async function sil(madde: string) {
        await fetch(`${API_BASE}/api/radar/takip/${encodeURIComponent(madde)}`, {
            method: "DELETE",
            headers,
        });
        yukle();
    }

    async function tetikleAnaliz(degisiklikId: number) {
        setTetikleYukleniyor(degisiklikId);
        try {
            await fetch(`${API_BASE}/api/mevzuat/etki-analizi/tetikle`, {
                method: "POST",
                headers: { ...headers, "Content-Type": "application/json" },
                body: JSON.stringify({ degisiklik_id: degisiklikId }),
            });
            await yukle();
            setAcikId(degisiklikId);
        } catch {
            // sessizce geç
        } finally {
            setTetikleYukleniyor(null);
        }
    }

    const kritikSayisi = gecmis.filter((d) => d.etki_seviyesi === "kritik").length;
    const onemliSayisi = gecmis.filter((d) => d.etki_seviyesi === "onemli").length;

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <div>
                <h2 className="text-xl font-semibold text-[var(--text)] flex items-center gap-2"><Ikon name="zil" size={20} /> Mevzuat Değişiklik Radarı</h2>
                <p className="text-[var(--text-2)] text-sm mt-1">
                    Takip ettiğiniz kanun maddelerinde değişiklik olduğunda bildirim alın ve aktif davalarınıza etkisini görün.
                </p>
            </div>

            {/* Özet Sayaçlar */}
            {(kritikSayisi > 0 || onemliSayisi > 0) && (
                <div className="flex gap-3">
                    {kritikSayisi > 0 && (
                        <div className="flex items-center gap-2 bg-[var(--error-bg)] border border-[var(--error-border)] rounded px-3 py-2">
                            <span className="text-[var(--error-text)] text-sm font-medium flex items-center gap-1">
                                <Ikon name="x" size={14} /> {kritikSayisi} kritik değişiklik
                            </span>
                        </div>
                    )}
                    {onemliSayisi > 0 && (
                        <div className="flex items-center gap-2 bg-[var(--warn-bg)] border border-[var(--warn-border)] rounded px-3 py-2">
                            <span className="text-[var(--warn)] text-sm font-medium flex items-center gap-1">
                                <Ikon name="warn" size={14} /> {onemliSayisi} önemli değişiklik
                            </span>
                        </div>
                    )}
                </div>
            )}

            {/* Takip Ekle */}
            <div className="flex gap-2">
                <input
                    data-tur="radar-madde"
                    className="flex-1 rounded px-3 py-2 text-sm"
                    placeholder="örn: İş Kanunu md.17, TBK md.125, TKHK md.11"
                    value={yeniMadde}
                    onChange={(e) => setYeniMadde(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && ekle()}
                />
                <button
                    data-tur="radar-ekle"
                    onClick={ekle}
                    className="bg-[var(--blue)] hover:bg-[var(--blue-hover)] text-white px-4 py-2 rounded text-sm font-medium transition-colors"
                >
                    Takibe Al
                </button>
            </div>
            {hata && <p className="text-[var(--error-text)] text-sm">{hata}</p>}

            {/* Takip Listesi */}
            {takipler.length > 0 && (
                <div>
                    <h3 className="text-sm font-medium text-[var(--text-2)] mb-2">
                        Takip Listesi ({takipler.length})
                    </h3>
                    <div className="space-y-1">
                        {takipler.map((t) => (
                            <div
                                key={t.id}
                                className="flex items-center justify-between bg-[var(--surface-2)] rounded px-3 py-2"
                            >
                                <span className="text-sm text-white">{t.madde}</span>
                                <button
                                    onClick={() => sil(t.madde)}
                                    className="text-xs text-[var(--text-muted)] hover:text-[var(--error-text)] transition-colors"
                                >
                                    Kaldır
                                </button>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Değişiklik Geçmişi */}
            <div>
                <h3 className="text-sm font-medium text-[var(--text-2)] mb-2">
                    Son Değişiklikler {gecmis.length > 0 && `(${gecmis.length})`}
                </h3>
                {gecmis.length === 0 ? (
                    <p className="text-[var(--text-muted)] text-sm">
                        Henüz değişiklik tespit edilmedi. Radar her sabah 08:00'de çalışır.
                    </p>
                ) : (
                    <div className="space-y-3">
                        {gecmis.map((d) => {
                            const acik = acikId === d.id;
                            return (
                                <div
                                    key={d.id}
                                    className="border border-[var(--border)] rounded overflow-hidden"
                                >
                                    {/* Başlık satırı */}
                                    <div className="p-3 space-y-2">
                                        <div className="flex items-start justify-between gap-2">
                                            <div className="flex items-center gap-2 flex-wrap">
                                                <span className="text-xs text-[var(--gold)] font-medium">{d.madde}</span>
                                                {etkiBadge(d.etki_seviyesi)}
                                            </div>
                                            <span className="text-xs text-[var(--text-muted)] shrink-0">{d.tarih.slice(0, 10)}</span>
                                        </div>
                                        <p className="text-sm text-white">{d.baslik}</p>
                                        <p className="text-xs text-[var(--text-2)]">{d.ozet}</p>
                                        <div className="flex items-center gap-3 flex-wrap">
                                            {d.resmi_gazete && (
                                                <a
                                                    href={d.resmi_gazete}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="text-xs text-[var(--blue)] hover:underline"
                                                >
                                                    Resmi Gazete →
                                                </a>
                                            )}
                                            {/* Etki analizi butonu */}
                                            {d.etkilenen_davalar && d.etkilenen_davalar.length > 0 ? (
                                                <button
                                                    onClick={() => setAcikId(acik ? null : d.id)}
                                                    className="text-xs text-[var(--gold)] hover:text-[var(--gold-hover)] transition-colors"
                                                >
                                                    {acik
                                                        ? "▲ Gizle"
                                                        : `▼ ${d.etkilenen_davalar.length} dava etkileniyor`}
                                                </button>
                                            ) : (
                                                <button
                                                    onClick={() => tetikleAnaliz(d.id)}
                                                    disabled={tetikleYukleniyor === d.id}
                                                    className="text-xs text-[var(--text-muted)] hover:text-[var(--text-2)] transition-colors disabled:opacity-50"
                                                >
                                                    {tetikleYukleniyor === d.id
                                                        ? <span className="inline-flex items-center gap-1"><Ikon name="bekle" size={13} /> Analiz yapılıyor...</span>
                                                        : "Davalarıma etkisini analiz et"}
                                                </button>
                                            )}
                                        </div>
                                    </div>

                                    {/* Etkilenen Davalar */}
                                    {acik && d.etkilenen_davalar && d.etkilenen_davalar.length > 0 && (
                                        <div className="border-t border-[var(--border)] bg-[var(--bg-1)] p-3 space-y-2">
                                            <p className="text-xs font-medium text-[var(--text-2)] mb-2">Etkilenen Davalar:</p>
                                            {d.etkilenen_davalar.map((ed, i) => (
                                                <div
                                                    key={i}
                                                    className={`border rounded p-3 space-y-1 ${etkiRengi(ed.etki_seviyesi)}`}
                                                >
                                                    <div className="flex items-center gap-2">
                                                        {etkiBadge(ed.etki_seviyesi)}
                                                        <span className="text-sm text-white font-medium">{ed.dava_adi}</span>
                                                    </div>
                                                    <p className="text-xs text-[var(--text-2)]">{ed.etki_aciklama}</p>
                                                    {ed.onerilen_aksiyon && (
                                                        <p className="text-xs text-[var(--gold)] flex items-center gap-1">
                                                            <Ikon name="bilgi" size={13} /> {ed.onerilen_aksiyon}
                                                        </p>
                                                    )}
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                )}
            </div>

            <p className="text-xs text-[var(--text-muted)]">
                Bildirimler mobil uygulamanıza anlık bildirim olarak gönderilir. Radar her sabah 08:00'de otomatik çalışır.
            </p>
        </div>
    );
}
