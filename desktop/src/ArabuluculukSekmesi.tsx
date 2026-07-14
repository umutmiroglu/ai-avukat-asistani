// desktop/src/ArabuluculukSekmesi.tsx
import { useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

type Bolum = "basvuru" | "strateji" | "tutanak";

const ARB_BOLUM_ACIKLAMALAR: Record<"basvuru" | "strateji" | "tutanak", string> = {
    basvuru:  "Kanun md.18/A uyumlu arabuluculuk başvuru formu ve tarafların özet pozisyonları",
    strateji: "BATNA analizi, müzakere çerçevesi ve tavsiye edilen açılış pozisyonu",
    tutanak:  "Tarafların mutabık kalabileceği olası anlaşma tutanak taslağı",
};

export default function ArabuluculukSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();
    const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/arabuluculuk",
        {
            interval: 3000,
            headers: { Authorization: `Bearer ${token}` },
        }
    );

    const [taraf1, setTaraf1] = useState("");
    const [taraf2, setTaraf2] = useState("");
    const [anlasmazlik, setAnlasmazlik] = useState("");
    const [dal, setDal] = useState("ticaret");
    const [aktifBolum, setAktifBolum] = useState<Bolum>("basvuru");
    const [formHata, setFormHata] = useState<string | null>(null);

    const yukleniyor = jobState.durum === "isleniyor";
    const sonuc = jobState.durum === "tamamlandi" ? jobState.sonuc : null;
    const hata = jobState.durum === "hata" ? jobState.hata : null;

    const bolumler = sonuc ? sonuc.split("\n\n---\n\n") : [];
    const bolumSirasi: Bolum[] = ["basvuru", "strateji", "tutanak"];
    const bolumIsimleri: Record<Bolum, string> = {
        basvuru: "Başvuru",
        strateji: "Strateji",
        tutanak: "Tutanak Taslağı",
    };

    async function gonder() {
        if (!taraf1.trim() || !anlasmazlik.trim()) {
            setFormHata("Taraf 1 ve anlaşmazlık alanları zorunludur.");
            return;
        }
        setFormHata(null);
        jobSifirla();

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
            jobBaslat(job_id);
        } catch (e: unknown) {
            setFormHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        }
    }

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <div>
                <h2 className="text-xl font-semibold text-[var(--text)]">Arabuluculuk Asistanı</h2>
                <p className="text-[var(--text-2)] text-sm mt-1">
                    Zorunlu arabuluculuk başvurusu, müzakere stratejisi ve anlaşma tutanağı taslağı.
                </p>
            </div>

            {/* Form */}
            <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                    <div>
                        <label className="text-xs text-[var(--text-2)] mb-1 block">Başvurucu Taraf</label>
                        <input
                            data-tur="arabuluculuk-taraf"
                            className="w-full rounded px-3 py-2 text-sm"
                            placeholder="Ali Yılmaz"
                            value={taraf1}
                            onChange={(e) => setTaraf1(e.target.value)}
                        />
                    </div>
                    <div>
                        <label className="text-xs text-[var(--text-2)] mb-1 block">Karşı Taraf</label>
                        <input
                            className="w-full rounded px-3 py-2 text-sm"
                            placeholder="Veli Demir A.Ş."
                            value={taraf2}
                            onChange={(e) => setTaraf2(e.target.value)}
                        />
                    </div>
                </div>

                <div>
                    <label className="text-xs text-[var(--text-2)] mb-1 block">Hukuk Dalı</label>
                    <select
                        data-tur="arabuluculuk-dal"
                        className="rounded px-3 py-2 text-sm"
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
                    <label className="text-xs text-[var(--text-2)] mb-1 block">Anlaşmazlık Konusu</label>
                    <textarea
                        data-tur="arabuluculuk-anlasmazlik"
                        className="w-full bg-[var(--surface-2)] border border-[var(--border)] rounded px-3 py-2 text-sm text-white h-28 resize-none focus:outline-none focus:border-[var(--blue)]"
                        placeholder="Anlaşmazlık konusunu, talep edilen tutarı ve arka planı açıklayın..."
                        value={anlasmazlik}
                        onChange={(e) => setAnlasmazlik(e.target.value)}
                    />
                </div>

                {(formHata || hata) && (
                    <p className="text-[var(--error-text)] text-sm">{formHata ?? hata}</p>
                )}

                <button
                    data-tur="arabuluculuk-gonder"
                    onClick={gonder}
                    disabled={yukleniyor}
                    className="btn-primary"
                    style={{ padding: "0.7rem 1.6rem", fontSize: "0.95rem" }}
                >
                    {yukleniyor
                        ? jobState.adimlar.at(-1) ?? "İşleniyor..."
                        : <><Ikon name="ai" size={16} /> Arabuluculuk Belgelerini Oluştur</>}
                </button>
            </div>

            {/* Sonuç */}
            {sonuc && (
                <div className="border border-[var(--border)] rounded-lg overflow-hidden">
                    <div className="flex border-b border-[var(--border)]">
                        {bolumSirasi.map((b) => (
                            <button
                                key={b}
                                onClick={() => { setAktifBolum(b); goster(bolumIsimleri[b], ARB_BOLUM_ACIKLAMALAR[b]); }}
                                className={`px-4 py-2 text-sm transition-colors ${
                                    aktifBolum === b
                                        ? "bg-[var(--blue-surface)] text-[var(--blue)] border-b-2 border-[var(--blue)]"
                                        : "text-[var(--text-2)] hover:text-[var(--text)]"
                                }`}
                            >
                                {bolumIsimleri[b]}
                            </button>
                        ))}
                    </div>
                    <div className="p-4">
                        <pre className="text-sm text-[var(--text)] whitespace-pre-wrap font-sans leading-relaxed">
                            {bolumler[bolumSirasi.indexOf(aktifBolum)] ?? ""}
                        </pre>
                        <button
                            onClick={() =>
                                navigator.clipboard.writeText(
                                    bolumler[bolumSirasi.indexOf(aktifBolum)] ?? ""
                                )
                            }
                            className="mt-3 text-xs text-[var(--text-2)] hover:text-[var(--text)] border border-[var(--border)] px-3 py-1 rounded transition-colors"
                        >
                            Kopyala
                        </button>
                    </div>
                </div>
            )}

            <p className="text-xs text-[var(--text-muted)]">
                Bu çıktı hukuki tavsiye değildir. Avukat kontrolü zorunludur.
            </p>
        </div>
    );
}
