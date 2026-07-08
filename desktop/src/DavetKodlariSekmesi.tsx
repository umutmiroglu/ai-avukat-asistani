/**
 * DavetKodlariSekmesi.tsx — Admin: tek kullanımlık davet kodu üret + takip.
 */
import { useState, useEffect, useCallback } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { Ikon } from "./icons";

interface Kod {
    kod: string; olusturan: string | null; kullanan: string | null;
    kullanildi: string | null; olusturuldu: string;
}

export default function DavetKodlariSekmesi() {
    const { token } = useAuth();
    const [kodlar, setKodlar] = useState<Kod[]>([]);
    const [adet, setAdet]     = useState(5);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata]     = useState<string | null>(null);
    const [kopyalanan, setKopyalanan] = useState<string | null>(null);

    const yukle = useCallback(async () => {
        try {
            const r = await fetch(`${API_BASE}/api/admin/davet-kodlari`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (r.ok) setKodlar(await r.json());
        } catch { /* sessiz */ }
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    async function uret() {
        setYukleniyor(true); setHata(null);
        try {
            const r = await fetch(`${API_BASE}/api/admin/davet-kodu`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
                body: JSON.stringify({ adet }),
            });
            if (!r.ok) throw new Error("Kod üretilemedi.");
            await yukle();
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally { setYukleniyor(false); }
    }

    const kullanilmayan = kodlar.filter(k => !k.kullanan).length;

    return (
        <div style={{ padding: 24, maxWidth: 720, margin: "0 auto" }}>
            <h2 style={{ color: "var(--gold)", fontSize: "1.25rem", fontWeight: 600, display: "flex", alignItems: "center", gap: 6 }}>
                <Ikon name="kilit" size={16} /> Davet Kodları
            </h2>
            <p style={{ color: "var(--silver-dim)", fontSize: "0.85rem", marginTop: 4 }}>
                Kapalı beta için tek kullanımlık kodlar. {kullanilmayan} kullanılmamış kod var.
            </p>

            <div style={{ display: "flex", alignItems: "center", gap: 8, margin: "16px 0" }}>
                <input type="number" min={1} max={100} value={adet}
                    onChange={e => setAdet(Math.max(1, Math.min(100, Number(e.target.value) || 1)))}
                    style={{ width: 72, background: "var(--bg-1)", border: "1px solid var(--border-silver)", borderRadius: 6, padding: "8px 10px", color: "var(--text)" }} />
                <button onClick={uret} disabled={yukleniyor}
                    style={{ background: "var(--gold-dim)", color: "var(--bg)", border: "none", borderRadius: 6, padding: "8px 16px", fontWeight: 600, cursor: yukleniyor ? "not-allowed" : "pointer" }}>
                    {yukleniyor ? "Üretiliyor…" : "Kod Üret"}
                </button>
            </div>
            {hata && <div style={{ color: "var(--error-text)", fontSize: "0.85rem", marginBottom: 8 }}>{hata}</div>}

            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {kodlar.length === 0 ? (
                    <div style={{ color: "var(--silver-dim)", fontSize: "0.9rem", padding: "24px 0", textAlign: "center" }}>
                        Henüz kod üretilmedi.
                    </div>
                ) : kodlar.map(k => (
                    <div key={k.kod} style={{
                        display: "flex", alignItems: "center", justifyContent: "space-between",
                        background: "var(--bg-1)", border: "1px solid var(--border-silver)", borderRadius: 8, padding: "10px 14px",
                        opacity: k.kullanan ? 0.55 : 1,
                    }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                            <code style={{ color: "var(--gold)", fontSize: "0.95rem", letterSpacing: "0.08em" }}>{k.kod}</code>
                            {k.kullanan
                                ? <span style={{ fontSize: "0.78rem", color: "var(--silver-dim)" }}>· {k.kullanan} ({(k.kullanildi || "").slice(0, 10)})</span>
                                : <span style={{ fontSize: "0.72rem", color: "var(--success)", border: "1px solid var(--success-border)", borderRadius: 4, padding: "1px 6px" }}>kullanılmadı</span>}
                        </div>
                        {!k.kullanan && (
                            <button onClick={() => { navigator.clipboard.writeText(k.kod); setKopyalanan(k.kod); }}
                                style={{ background: "transparent", border: "none", color: kopyalanan === k.kod ? "var(--success)" : "var(--silver-dim)", cursor: "pointer", fontSize: "0.78rem", display: "inline-flex", alignItems: "center", gap: 4 }}>
                                <Ikon name="kopyala" size={13} /> {kopyalanan === k.kod ? "Kopyalandı" : "Kopyala"}
                            </button>
                        )}
                    </div>
                ))}
            </div>
        </div>
    );
}
