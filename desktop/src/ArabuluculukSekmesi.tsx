// desktop/src/ArabuluculukSekmesi.tsx
import { useState, useRef, useEffect } from "react";
import { API_BASE, useAuth } from "./AuthContext";

type Bolum = "basvuru" | "strateji" | "tutanak";

export default function ArabuluculukSekmesi() {
    const { token } = useAuth();
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    useEffect(() => () => {
        if (pollRef.current) clearInterval(pollRef.current);
    }, []);
    const [taraf1, setTaraf1] = useState("");
    const [taraf2, setTaraf2] = useState("");
    const [anlasmazlik, setAnlasmazlik] = useState("");
    const [dal, setDal] = useState("ticaret");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [adim, setAdim] = useState("");
    const [sonuc, setSonuc] = useState<string | null>(null);
    const [aktifBolum, setAktifBolum] = useState<Bolum>("basvuru");
    const [hata, setHata] = useState<string | null>(null);

    const bolumler = sonuc ? sonuc.split("\n\n---\n\n") : [];
    const bolumSirasi: Bolum[] = ["basvuru", "strateji", "tutanak"];
    const bolumIsimleri: Record<Bolum, string> = {
        basvuru: "Başvuru",
        strateji: "Strateji",
        tutanak: "Tutanak Taslağı",
    };

    async function gonder() {
        if (!taraf1.trim() || !anlasmazlik.trim()) {
            setHata("Taraf 1 ve anlaşmazlık alanları zorunludur.");
            return;
        }
        setHata(null);
        setYukleniyor(true);
        setSonuc(null);
        setAdim("Başlatılıyor...");

        try {
            const r = await fetch(`${API_BASE}/api/arabuluculuk`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({ taraf1, taraf2, anlasmazlik, dal }),
            });
            if (!r.ok) {
                const err = await r.json();
                throw new Error(err.hata || "Sunucu hatası");
            }
            const { job_id } = await r.json();

            pollRef.current = setInterval(async () => {
                try {
                    const durum = await fetch(`${API_BASE}/api/arabuluculuk/${job_id}`, {
                        headers: { Authorization: `Bearer ${token}` },
                    }).then((d) => d.json());

                    if (durum.durum === "tamamlandi") {
                        clearInterval(pollRef.current!);
                        pollRef.current = null;
                        setSonuc(durum.sonuc);
                        setYukleniyor(false);
                        setAdim("");
                    } else if (durum.durum === "hata") {
                        clearInterval(pollRef.current!);
                        pollRef.current = null;
                        setHata(durum.hata || "İşlem başarısız.");
                        setYukleniyor(false);
                    } else {
                        setAdim("İşleniyor...");
                    }
                } catch {
                    // geçici polling hatası — devam et
                }
            }, 3000);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
            setYukleniyor(false);
        }
    }

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <div>
                <h2 className="text-xl font-semibold text-amber-300">Arabuluculuk Asistanı</h2>
                <p className="text-zinc-400 text-sm mt-1">
                    Zorunlu arabuluculuk başvurusu, müzakere stratejisi ve anlaşma tutanağı taslağı.
                </p>
            </div>

            {/* Form */}
            <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                    <div>
                        <label className="text-xs text-zinc-400 mb-1 block">Başvurucu Taraf</label>
                        <input
                            className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                            placeholder="Ali Yılmaz"
                            value={taraf1}
                            onChange={(e) => setTaraf1(e.target.value)}
                        />
                    </div>
                    <div>
                        <label className="text-xs text-zinc-400 mb-1 block">Karşı Taraf</label>
                        <input
                            className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                            placeholder="Veli Demir A.Ş."
                            value={taraf2}
                            onChange={(e) => setTaraf2(e.target.value)}
                        />
                    </div>
                </div>

                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Hukuk Dalı</label>
                    <select
                        className="bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                        value={dal}
                        onChange={(e) => setDal(e.target.value)}
                    >
                        <option value="ticaret">Ticaret</option>
                        <option value="is">İş</option>
                        <option value="tuketici">Tüketici</option>
                        <option value="aile">Aile</option>
                    </select>
                </div>

                <div>
                    <label className="text-xs text-zinc-400 mb-1 block">Anlaşmazlık Konusu</label>
                    <textarea
                        className="w-full bg-zinc-800 border border-zinc-700 rounded px-3 py-2 text-sm text-white h-28 resize-none focus:outline-none focus:border-amber-500"
                        placeholder="Anlaşmazlık konusunu, talep edilen tutarı ve arka planı açıklayın..."
                        value={anlasmazlik}
                        onChange={(e) => setAnlasmazlik(e.target.value)}
                    />
                </div>

                {hata && <p className="text-red-400 text-sm">{hata}</p>}

                <button
                    onClick={gonder}
                    disabled={yukleniyor}
                    className="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 disabled:cursor-not-allowed text-white px-6 py-2 rounded text-sm font-medium transition-colors"
                >
                    {yukleniyor ? adim || "İşleniyor..." : "Arabuluculuk Dossieri Oluştur"}
                </button>
            </div>

            {/* Sonuç */}
            {sonuc && (
                <div className="border border-zinc-700 rounded-lg overflow-hidden">
                    <div className="flex border-b border-zinc-700">
                        {bolumSirasi.map((b) => (
                            <button
                                key={b}
                                onClick={() => setAktifBolum(b)}
                                className={`px-4 py-2 text-sm transition-colors ${
                                    aktifBolum === b
                                        ? "bg-zinc-700 text-amber-300 border-b-2 border-amber-400"
                                        : "text-zinc-400 hover:text-white"
                                }`}
                            >
                                {bolumIsimleri[b]}
                            </button>
                        ))}
                    </div>
                    <div className="p-4">
                        <pre className="text-sm text-zinc-200 whitespace-pre-wrap font-sans leading-relaxed">
                            {bolumler[bolumSirasi.indexOf(aktifBolum)] ?? ""}
                        </pre>
                        <button
                            onClick={() =>
                                navigator.clipboard.writeText(
                                    bolumler[bolumSirasi.indexOf(aktifBolum)] ?? ""
                                )
                            }
                            className="mt-3 text-xs text-zinc-400 hover:text-white border border-zinc-600 px-3 py-1 rounded transition-colors"
                        >
                            Kopyala
                        </button>
                    </div>
                </div>
            )}

            <p className="text-xs text-zinc-500">
                Bu çıktı hukuki tavsiye değildir. Avukat kontrolü zorunludur.
            </p>
        </div>
    );
}
