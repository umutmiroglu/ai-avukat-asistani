/**
 * AbonelikSekmesi.tsx — Fiyatlandırma planları + Paddle checkout.
 * Kullanıcının mevcut tierını ve aylık kullanımını gösterir.
 */
import { useEffect, useState } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { Ikon } from "./icons";

interface KullaniciBilgi {
    username: string;
    tier: string;
    aylik_kullanim: number;
    aylik_limit: number;
    email?: string;
}

const PLANLAR = [
    {
        id:    "stajyer",
        ad:    "Stajyer",
        fiyat: "Ücretsiz",
        limit: "5 dava/ay",
        renk:  "var(--text-muted)",
        ozellikler: ["Dilekçe Oluşturucu", "PDF / Word export", "Temel içtihat arama"],
        paddle_link: null as string | null,
    },
    {
        id:    "solo_pro",
        ad:    "Solo Pro",
        fiyat: "1.500 ₺/ay",
        limit: "150 dava/ay",
        renk:  "var(--gold)",
        ozellikler: ["Tüm Stajyer özellikleri", "Dava Kasası (5 GB)", "Mevzuat bazlı hukuki asistan", "Dava Ekonomisi", "Zamanaşımı alarmları"],
        paddle_link: (import.meta.env.VITE_PADDLE_LINK_SOLO_PRO as string | undefined) ?? "#",
    },
    {
        id:    "buro_standard",
        ad:    "Büro Standart",
        fiyat: "4.500 ₺/ay/seat",
        limit: "300 dava/ay",
        renk:  "var(--blue)",
        ozellikler: ["Tüm Solo Pro özellikleri", "Büro politika yönetimi", "Üslup profili", "Çoklu kullanıcı", "Öncelikli destek"],
        paddle_link: (import.meta.env.VITE_PADDLE_LINK_BURO_STANDARD as string | undefined) ?? "#",
    },
    {
        id:    "buro_pro",
        ad:    "Büro Pro",
        fiyat: "6.000 ₺/ay/seat",
        limit: "Sınırsız",
        renk:  "var(--purple)",
        ozellikler: ["Tüm Büro Standart özellikleri", "Sınırsız dava", "API erişimi", "Özel entegrasyon desteği"],
        paddle_link: (import.meta.env.VITE_PADDLE_LINK_BURO_PRO as string | undefined) ?? "#",
    },
];

export default function AbonelikSekmesi() {
    const { token, tier: mevcutTier } = useAuth();
    const [bilgi,    setBilgi]    = useState<KullaniciBilgi | null>(null);
    const [yuklendi, setYuklendi] = useState(false);

    useEffect(() => {
        fetch(`${API_BASE}/api/kullanici/ben`, {
            headers: { Authorization: `Bearer ${token}` },
        })
            .then(r => r.json())
            .then((d: KullaniciBilgi) => setBilgi(d))
            .catch(() => {})
            .finally(() => setYuklendi(true));
    }, [token]);

    const KART: React.CSSProperties = {
        background: "var(--surface)",
        border: "1px solid var(--border)",
        borderRadius: "10px",
        padding: "1.5rem",
        display: "flex",
        flexDirection: "column",
        gap: "0.75rem",
    };

    return (
        <div style={{ maxWidth: "960px", margin: "0 auto" }}>
            {/* Mevcut kullanım */}
            {yuklendi && bilgi && (
                <div data-tur="abonelik-plan" style={{ ...KART, marginBottom: "2rem", flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>Mevcut Plan</p>
                        <p style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--gold)", fontFamily: "Georgia, serif" }}>
                            {PLANLAR.find(p => p.id === bilgi.tier)?.ad ?? (bilgi.tier === "deneme" ? "14 Gün Deneme" : bilgi.tier)}
                        </p>
                    </div>
                    <div style={{ textAlign: "right" }}>
                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>Bu Ayki Kullanım</p>
                        <p style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--text)" }}>
                            {bilgi.aylik_kullanim} / {bilgi.aylik_limit === 9999 ? "∞" : bilgi.aylik_limit}
                        </p>
                        <div style={{ marginTop: "0.4rem", height: "4px", background: "var(--border)", borderRadius: "2px", width: "160px" }}>
                            <div style={{
                                height: "100%",
                                borderRadius: "2px",
                                background: bilgi.aylik_kullanim / bilgi.aylik_limit > 0.8 ? "var(--error-text)" : "var(--blue)",
                                width: `${Math.min(100, (bilgi.aylik_kullanim / Math.max(bilgi.aylik_limit, 1)) * 100)}%`,
                            }} />
                        </div>
                    </div>
                </div>
            )}

            {/* Plan kartları */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "1rem" }}>
                {PLANLAR.map(plan => {
                    const aktif = plan.id === (mevcutTier ?? "stajyer");
                    return (
                        <div key={plan.id} style={{
                            ...KART,
                            border: `1px solid ${aktif ? plan.renk : "var(--border)"}`,
                            position: "relative",
                        }}>
                            {aktif && (
                                <span style={{
                                    position: "absolute", top: "-10px", left: "50%", transform: "translateX(-50%)",
                                    background: plan.renk, color: "#fff", fontSize: "0.65rem",
                                    fontWeight: 700, padding: "0.15rem 0.6rem", borderRadius: "10px",
                                }}>
                                    MEVCUT PLAN
                                </span>
                            )}
                            <p style={{ fontSize: "0.72rem", color: plan.renk, textTransform: "uppercase", letterSpacing: "0.08em" }}>{plan.ad}</p>
                            <p style={{ fontSize: "1.3rem", fontWeight: 700, color: "var(--text)", fontFamily: "Georgia, serif" }}>{plan.fiyat}</p>
                            <p style={{ fontSize: "0.78rem", color: "var(--muted)" }}>{plan.limit}</p>
                            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", flexDirection: "column", gap: "0.35rem", flexGrow: 1 }}>
                                {plan.ozellikler.map(o => (
                                    <li key={o} style={{ fontSize: "0.78rem", color: "var(--text)", display: "flex", gap: "0.4rem", alignItems: "center" }}>
                                        <Ikon name="check" size={13} /> {o}
                                    </li>
                                ))}
                            </ul>
                            {!aktif && plan.paddle_link && (
                                <a
                                    href={plan.paddle_link}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    style={{
                                        display: "block", textAlign: "center", padding: "0.55rem",
                                        background: `color-mix(in srgb, ${plan.renk} 13%, transparent)`, border: `1px solid ${plan.renk}`,
                                        borderRadius: "6px", color: plan.renk, fontSize: "0.82rem",
                                        fontWeight: 600, textDecoration: "none", marginTop: "0.5rem",
                                    }}
                                >
                                    Planı Seç →
                                </a>
                            )}
                        </div>
                    );
                })}
            </div>

            <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "1.5rem", lineHeight: 1.5, textAlign: "center" }}>
                Abonelik Paddle üzerinden yönetilir. KDV otomatik uygulanır. İptal istediğiniz zaman.
                Yükseltme sonrası planınız otomatik güncellenir (birkaç saniye içinde).
            </p>
        </div>
    );
}
