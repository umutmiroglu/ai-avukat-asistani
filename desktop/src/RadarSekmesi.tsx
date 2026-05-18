// desktop/src/RadarSekmesi.tsx
import { useState, useEffect } from "react";
import { API_BASE, useAuth } from "./AuthContext";

type TakipItem = { id: number; madde: string; url: string; eklenme: string };
type DegisiklikItem = {
    id: number;
    madde: string;
    baslik: string;
    ozet: string;
    resmi_gazete: string;
    tarih: string;
};

export default function RadarSekmesi() {
    const { token } = useAuth();
    const [takipler, setTakipler] = useState<TakipItem[]>([]);
    const [gecmis, setGecmis] = useState<DegisiklikItem[]>([]);
    const [yeniMadde, setYeniMadde] = useState("");
    const [hata, setHata] = useState<string | null>(null);

    const headers = { Authorization: `Bearer ${token}` };

    async function yukle() {
        try {
            const [t, g] = await Promise.all([
                fetch(`${API_BASE}/api/radar/takip`, { headers }).then((r) => r.json()),
                fetch(`${API_BASE}/api/radar/gecmis`, { headers }).then((r) => r.json()),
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

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <div>
                <h2 className="text-xl font-semibold text-amber-300">Mevzuat Değişiklik Radar</h2>
                <p className="text-zinc-400 text-sm mt-1">
                    Takip ettiğiniz kanun maddelerinde değişiklik olduğunda bildirim alın + etki analizi görün.
                </p>
            </div>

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
                        {gecmis.map((d) => (
                            <div
                                key={d.id}
                                className="border border-zinc-700 rounded p-3 space-y-1"
                            >
                                <div className="flex items-start justify-between">
                                    <span className="text-xs text-amber-400 font-medium">{d.madde}</span>
                                    <span className="text-xs text-zinc-500">{d.tarih.slice(0, 10)}</span>
                                </div>
                                <p className="text-sm text-white">{d.baslik}</p>
                                <p className="text-xs text-zinc-400">{d.ozet}</p>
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
                            </div>
                        ))}
                    </div>
                )}
            </div>

            <p className="text-xs text-zinc-500">
                Bildirimler mobil uygulamaya FCM push olarak gönderilir.
            </p>
        </div>
    );
}
