// desktop/src/IcraSekmesi.tsx
import { useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { Ikon } from "./icons";
import { useModulBanner } from "./BannerContext";

const ICRA_ACIKLAMALAR = [
    "İİK md.58 uyumlu icra takip talebi — alacaklı bilgileri, anapara ve faiz hesabı",
    "Banka hesabı, taşınır ve taşınmaz için haciz talepnamesi",
];

export default function IcraSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();
    const headers = { Authorization: `Bearer ${token}` };

    const { state, baslat, sifirla } = useJobStatus("/api/icra", { headers });

    const [form, setForm] = useState({
        alacakli: "", borclu: "", anapara: "",
        faiz_baslangic: "", takip_turu: "ilamsiz", faiz_turu: "yasal_faiz",
    });
    const [aktif, setAktif] = useState(0);
    const [validasyonHata, setValidasyonHata] = useState<string | null>(null);

    const yukleniyor = state.durum === "isleniyor";
    const sonuc = state.durum === "tamamlandi" ? state.sonuc : null;
    const hata = validasyonHata ?? (state.durum === "hata" ? state.hata : null);

    const bolumler = sonuc ? sonuc.split("\n\n---\n\n") : [];
    const bolumIsimleri = ["Takip Talebi", "Haciz Talepnamesi"];

    async function gonder() {
        if (!form.alacakli || !form.anapara || !form.faiz_baslangic) {
            setValidasyonHata("Alacaklı, anapara ve faiz başlangıç tarihi zorunludur.");
            return;
        }
        setValidasyonHata(null);
        sifirla();
        setAktif(0);

        try {
            const r = await fetch(`${API_BASE}/api/icra`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({ ...form, anapara: parseFloat(form.anapara) }),
            });
            if (!r.ok) throw new Error((await r.json()).hata || "Hata");
            const { job_id } = await r.json();
            baslat(job_id);
        } catch (e: unknown) {
            // POST hatası — useJobStatus state'i "hata"ya çeviremeyiz doğrudan,
            // ama baslat çağrılmadığı için state "bos" kalır; hatayı logla
            console.error("İcra POST hatası:", e);
        }
    }

    return (
        <div className="p-6 max-w-4xl mx-auto space-y-6">
            <div>
                <h2 className="text-xl font-semibold text-[var(--text)]">İcra Takip Üreteci</h2>
                <p className="text-[var(--text-2)] text-sm mt-1">
                    İİK md.58 uyumlu icra takip talebi ve haciz talepnamesi.
                </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
                {[
                    { key: "alacakli", label: "Alacaklı", placeholder: "Ali Yılmaz" },
                    { key: "borclu", label: "Borçlu", placeholder: "Veli Demir A.Ş." },
                ].map(({ key, label, placeholder }) => (
                    <div key={key}>
                        <label className="text-xs text-[var(--text-2)] mb-1 block">{label}</label>
                        <input
                            className="w-full rounded px-3 py-2 text-sm"
                            placeholder={placeholder}
                            value={(form as Record<string, string>)[key]}
                            onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                        />
                    </div>
                ))}
                <div>
                    <label className="text-xs text-[var(--text-2)] mb-1 block">Anapara (TRY)</label>
                    <input
                        data-tur="icra-anapara"
                        type="number"
                        className="w-full rounded px-3 py-2 text-sm"
                        placeholder="50000"
                        value={form.anapara}
                        onChange={(e) => setForm({ ...form, anapara: e.target.value })}
                    />
                </div>
                <div>
                    <label className="text-xs text-[var(--text-2)] mb-1 block">Faiz Başlangıç Tarihi</label>
                    <input
                        type="date"
                        className="w-full rounded px-3 py-2 text-sm"
                        value={form.faiz_baslangic}
                        onChange={(e) => setForm({ ...form, faiz_baslangic: e.target.value })}
                    />
                </div>
                <div>
                    <label className="text-xs text-[var(--text-2)] mb-1 block">Takip Türü</label>
                    <select
                        data-tur="icra-takip"
                        className="w-full rounded px-3 py-2 text-sm"
                        value={form.takip_turu}
                        onChange={(e) => setForm({ ...form, takip_turu: e.target.value })}
                    >
                        <option value="ilamsiz">İlamsız</option>
                        <option value="ilamli">İlamlı</option>
                    </select>
                </div>
                <div>
                    <label className="text-xs text-[var(--text-2)] mb-1 block">Faiz Türü</label>
                    <select
                        className="w-full rounded px-3 py-2 text-sm"
                        value={form.faiz_turu}
                        onChange={(e) => setForm({ ...form, faiz_turu: e.target.value })}
                    >
                        <option value="yasal_faiz">Yasal Faiz (%9)</option>
                        <option value="genel_temerrut">Genel Temerrüt (%12)</option>
                        <option value="ticari_temerrut">Ticari Temerrüt (%24)</option>
                    </select>
                </div>
            </div>

            {hata && <p className="text-[var(--error-text)] text-sm">{hata}</p>}
            <button
                data-tur="icra-gonder"
                onClick={gonder}
                disabled={yukleniyor}
                className="btn-primary"
                style={{ padding: "0.7rem 1.6rem", fontSize: "0.95rem" }}
            >
                {yukleniyor ? "Hazırlanıyor..." : <><Ikon name="ai" size={16} /> İcra Belgelerini Oluştur</>}
            </button>

            {sonuc && (
                <div className="border border-[var(--border)] rounded-lg overflow-hidden">
                    <div className="flex border-b border-[var(--border)]">
                        {bolumIsimleri.map((isim, i) => (
                            <button
                                key={i}
                                onClick={() => { setAktif(i); goster(isim, ICRA_ACIKLAMALAR[i] ?? ""); }}
                                className={`px-4 py-2 text-sm transition-colors ${
                                    aktif === i
                                        ? "bg-[var(--blue-surface)] text-[var(--blue)] border-b-2 border-[var(--blue)]"
                                        : "text-[var(--text-2)] hover:text-[var(--text)]"
                                }`}
                            >
                                {isim}
                            </button>
                        ))}
                    </div>
                    <div className="p-4">
                        <pre className="text-sm text-[var(--text)] whitespace-pre-wrap font-sans leading-relaxed">
                            {bolumler[aktif] ?? ""}
                        </pre>
                        <button
                            onClick={() => navigator.clipboard.writeText(bolumler[aktif] ?? "")}
                            className="mt-3 text-xs text-[var(--text-2)] hover:text-[var(--text)] border border-[var(--border)] px-3 py-1 rounded transition-colors"
                        >
                            Kopyala
                        </button>
                    </div>
                </div>
            )}

            <p className="text-xs text-[var(--text-muted)]">
                Bu taslak hukuki tavsiye değildir. Avukat kontrolü zorunludur.
            </p>
        </div>
    );
}
