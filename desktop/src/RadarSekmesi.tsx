// desktop/src/RadarSekmesi.tsx — B8: Mevzuat Değişiklik Zekası
import { useState, useEffect } from "react";
import { API_BASE, useAuth } from "./AuthContext";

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
        kritik: { cls: "bg-red-900 text-red-300 border border-red-700", label: "🔴 KRİTİK" },
        onemli: { cls: "bg-amber-900 text-amber-300 border border-amber-700", label: "🟡 ÖNEMLİ" },
        bilgi:  { cls: "bg-zinc-800 text-zinc-300 border border-zinc-600",   label: "🟢 BİLGİ"  },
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
        ? "border-red-800 bg-red-950"
        : seviye === "onemli"
        ? "border-amber-800 bg-amber-950"
        : "border-zinc-700 bg-zinc-800";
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
                <h2 className="text-xl font-semibold text-amber-300">📡 Mevzuat Değişiklik Radar</h2>
                <p className="text-zinc-400 text-sm mt-1">
                    Takip ettiğiniz kanun maddelerinde değişiklik olduğunda bildirim alın ve aktif davalarınıza etkisini görün.
                </p>
            </div>

            {/* Özet Sayaçlar */}
            {(kritikSayisi > 0 || onemliSayisi > 0) && (
                <div className="flex gap-3">
                    {kritikSayisi > 0 && (
                        <div className="flex items-center gap-2 bg-red-950 border border-red-800 rounded px-3 py-2">
                            <span className="text-red-300 text-sm font-medium">
                                🔴 {kritikSayisi} kritik değişiklik
                            </span>
                        </div>
                    )}
                    {onemliSayisi > 0 && (
                        <div className="flex items-center gap-2 bg-amber-950 border border-amber-800 rounded px-3 py-2">
                            <span className="text-amber-300 text-sm font-medium">
                                🟡 {onemliSayisi} önemli değişiklik
                            </span>
                        </div>
                    )}
                </div>
            )}

            {/* Takip Ekle */}
            <div className="flex gap-2">
                <input
                    className="flex-1 bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                    placeholder="örn: İş Kanunu md.17, TBK md.125, TKHK md.11"
                    value={yeniMadde}
                    onChange={(e) => setYeniMadde(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && ekle()}
                />
                <button
                    onClick={ekle}
                    className="bg-amber-600 hover:bg-amber-500 text-white px-4 py-2 rounded text-sm font-medium transition-colors"
                >
                    Takibe Al
                </button>
            </div>
            {hata && <p className="text-red-400 text-sm">{hata}</p>}

            {/* Takip Listesi */}
            {takipler.length > 0 && (
                <div>
                    <h3 className="text-sm font-medium text-zinc-300 mb-2">
                        Takip Listesi ({takipler.length})
                    </h3>
                    <div className="space-y-1">
                        {takipler.map((t) => (
                            <div
                                key={t.id}
                                className="flex items-center justify-between bg-zinc-800 rounded px-3 py-2"
                            >
                                <span className="text-sm text-white">{t.madde}</span>
                                <button
                                    onClick={() => sil(t.madde)}
                                    className="text-xs text-zinc-500 hover:text-red-400 transition-colors"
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
                <h3 className="text-sm font-medium text-zinc-300 mb-2">
                    Son Değişiklikler {gecmis.length > 0 && `(${gecmis.length})`}
                </h3>
                {gecmis.length === 0 ? (
                    <p className="text-zinc-500 text-sm">
                        Henüz değişiklik tespit edilmedi. Radar her sabah 08:00'de çalışır.
                    </p>
                ) : (
                    <div className="space-y-3">
                        {gecmis.map((d) => {
                            const acik = acikId === d.id;
                            return (
                                <div
                                    key={d.id}
                                    className="border border-zinc-700 rounded overflow-hidden"
                                >
                                    {/* Başlık satırı */}
                                    <div className="p-3 space-y-2">
                                        <div className="flex items-start justify-between gap-2">
                                            <div className="flex items-center gap-2 flex-wrap">
                                                <span className="text-xs text-amber-400 font-medium">{d.madde}</span>
                                                {etkiBadge(d.etki_seviyesi)}
                                            </div>
                                            <span className="text-xs text-zinc-500 shrink-0">{d.tarih.slice(0, 10)}</span>
                                        </div>
                                        <p className="text-sm text-white">{d.baslik}</p>
                                        <p className="text-xs text-zinc-400">{d.ozet}</p>
                                        <div className="flex items-center gap-3 flex-wrap">
                                            {d.resmi_gazete && (
                                                <a
                                                    href={d.resmi_gazete}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                    className="text-xs text-blue-400 hover:underline"
                                                >
                                                    Resmi Gazete →
                                                </a>
                                            )}
                                            {/* Etki analizi butonu */}
                                            {d.etkilenen_davalar && d.etkilenen_davalar.length > 0 ? (
                                                <button
                                                    onClick={() => setAcikId(acik ? null : d.id)}
                                                    className="text-xs text-amber-400 hover:text-amber-300 transition-colors"
                                                >
                                                    {acik
                                                        ? "▲ Gizle"
                                                        : `▼ ${d.etkilenen_davalar.length} dava etkileniyor`}
                                                </button>
                                            ) : (
                                                <button
                                                    onClick={() => tetikleAnaliz(d.id)}
                                                    disabled={tetikleYukleniyor === d.id}
                                                    className="text-xs text-zinc-500 hover:text-zinc-300 transition-colors disabled:opacity-50"
                                                >
                                                    {tetikleYukleniyor === d.id
                                                        ? "⏳ Analiz yapılıyor..."
                                                        : "Davalarıma etkisini analiz et"}
                                                </button>
                                            )}
                                        </div>
                                    </div>

                                    {/* Etkilenen Davalar */}
                                    {acik && d.etkilenen_davalar && d.etkilenen_davalar.length > 0 && (
                                        <div className="border-t border-zinc-700 bg-zinc-900 p-3 space-y-2">
                                            <p className="text-xs font-medium text-zinc-400 mb-2">Etkilenen Davalar:</p>
                                            {d.etkilenen_davalar.map((ed, i) => (
                                                <div
                                                    key={i}
                                                    className={`border rounded p-3 space-y-1 ${etkiRengi(ed.etki_seviyesi)}`}
                                                >
                                                    <div className="flex items-center gap-2">
                                                        {etkiBadge(ed.etki_seviyesi)}
                                                        <span className="text-sm text-white font-medium">{ed.dava_adi}</span>
                                                    </div>
                                                    <p className="text-xs text-zinc-300">{ed.etki_aciklama}</p>
                                                    {ed.onerilen_aksiyon && (
                                                        <p className="text-xs text-amber-400">
                                                            💡 {ed.onerilen_aksiyon}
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

            <p className="text-xs text-zinc-500">
                Bildirimler mobil uygulamaya FCM push olarak gönderilir. Radar her sabah 08:00'de otomatik çalışır.
            </p>
        </div>
    );
}
