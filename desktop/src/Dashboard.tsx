/**
 * Dashboard.tsx — 6 sekmeli ana ekran.
 */
import { useState, useRef, useEffect } from "react";
import { useAuth } from "./AuthContext";
import { useTheme } from "./ThemeContext";
import OnboardingModal, { onboardingDone } from "./OnboardingModal";
import DilekceSekmesi from "./DilekceSekmesi";
import IctihatSekmesi from "./IctihatSekmesi";
import AsistanSekmesi from "./AsistanSekmesi";
import DavaKasasiSekmesi from "./DavaKasasiSekmesi";
import SablonSekmesi from "./SablonSekmesi";
import PolitikaSekmesi from "./PolitikaSekmesi";
import UslupSekmesi from "./UslupSekmesi";
import EkonomiSekmesi from "./EkonomiSekmesi";
import AbonelikSekmesi from "./AbonelikSekmesi";
import FinansSekmesi from "./FinansSekmesi";
import TourOverlay from "./TourOverlay";

const SEKMELER = [
    { id: "dilekce",  label: "Dilekçe",  ikon: "📝", aciklama: "Adversarial AI ile 4 fazlı hukuki dossier üretin"              },
    { id: "sablon",   label: "Şablon",   ikon: "📋", aciklama: "Hazır şablonlardan parametrik belge ve sözleşme üretin"          },
    { id: "kontrol",  label: "Kontrol",  ikon: "🔍", aciklama: "HMK prosedürel denetim ve Anti-Hakim stratejik analizi"          },
    { id: "asistan",  label: "Asistan",  ikon: "💬", aciklama: "Mevzuat bazlı RAG sohbet — sorularınızı doğrudan sorun"          },
    { id: "ekonomi",  label: "Ekonomi",  ikon: "📊", aciklama: "Yasal faiz, kıdem, harç hesaplama ve zamanaşımı takibi"          },
    { id: "ictihat",  label: "İçtihat",  ikon: "⚖️",  aciklama: "Yargıtay · Danıştay · UYAP Emsal — karar no ile doğrudan arama" },
    { id: "kasam",    label: "Kasam",    ikon: "🗂️",  aciklama: "Dava dosyalarınızı yönetin, belgelerle soru sorun"               },
    { id: "finans",   label: "Finans",   ikon: "💰", aciklama: "Müvekkil, gelir ve gider takibi ile büro finansını yönetin"      },
    { id: "abonelik", label: "Abonelik", ikon: "👤", aciklama: "Plan detayları ve aylık kullanım istatistikleriniz"              },
] as const;

type SekmeId = (typeof SEKMELER)[number]["id"];

type KontrolSekme = "politika" | "uslup";


function KontrolHub() {
    const [alt, setAlt] = useState<KontrolSekme>("politika");
    const TAB = (id: KontrolSekme, label: string) => (
        <button
            onClick={() => setAlt(id)}
            style={{
                padding:      "0.55rem 1.1rem",
                background:   "transparent",
                border:       "none",
                borderBottom: alt === id ? "2px solid var(--gold)" : "2px solid transparent",
                color:        alt === id ? "var(--gold)" : "var(--muted)",
                fontSize:     "0.85rem",
                fontWeight:   alt === id ? 600 : 400,
                cursor:       "pointer",
                fontFamily:   "Georgia, serif",
            }}
        >{label}</button>
    );
    return (
        <div>
            <div style={{ display: "flex", borderBottom: "1px solid var(--border)", marginBottom: "1.25rem" }}>
                {TAB("politika", "🏛 Büro Politikaları")}
                {TAB("uslup",   "🎭 Üslup Profili")}
            </div>
            {alt === "politika" && <PolitikaSekmesi />}
            {alt === "uslup"   && <UslupSekmesi />}
        </div>
    );
}

export default function Dashboard() {
    const { username, tier, logout } = useAuth();
    const { theme, toggleTheme } = useTheme();
    const [aktifSekme, setAktifSekme]   = useState<SekmeId>("dilekce");
    const [showOnboard, setShowOnboard] = useState(!onboardingDone());
    const tabRefs    = useRef<(HTMLButtonElement | null)[]>([]);
    const [indicator, setIndicator] = useState({ left: 0, width: 0 });

    useEffect(() => {
        const idx = SEKMELER.findIndex(s => s.id === aktifSekme);
        const el  = tabRefs.current[idx];
        if (el) setIndicator({ left: el.offsetLeft, width: el.offsetWidth });
    }, [aktifSekme]);
    const [onboardStep, setOnboardStep] = useState<1 | 2 | 3>(1);
    const aktifSekmeObj = SEKMELER.find(s => s.id === aktifSekme)!;

    const TIER_RENK: Record<string, string> = {
        stajyer:       "#6b7280",
        solo_pro:      "#c9a84c",
        buro_standard: "#60a5fa",
        buro_pro:      "#a78bfa",
    };
    const TIER_AD: Record<string, string> = {
        stajyer:       "Stajyer",
        solo_pro:      "Solo Pro",
        buro_standard: "Büro Standard",
        buro_pro:      "Büro Pro",
    };

    function openOnboard(step: 1 | 2 | 3) {
        setOnboardStep(step);
        setShowOnboard(true);
    }

    return (
        <div style={{
            minHeight:     "100vh",
            background:    "var(--bg)",
            display:       "flex",
            flexDirection: "column",
        }}>
            {showOnboard && (
                <OnboardingModal
                    initialStep={onboardStep}
                    onClose={() => setShowOnboard(false)}
                />
            )}

            {/* Üst başlık */}
            <header style={{
                display:        "flex",
                alignItems:     "center",
                justifyContent: "space-between",
                padding:        "0.875rem 1.5rem",
                background:     "var(--surface)",
                borderBottom:   "1px solid var(--border)",
            }}>
                <span style={{
                    fontSize:      "1.25rem",
                    fontWeight:    700,
                    color:         "var(--gold)",
                    fontFamily:    "Georgia, serif",
                    letterSpacing: "0.05em",
                }}>
                    Jussi
                </span>
                <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
                    <span style={{ fontSize: "0.85rem", color: "var(--muted)" }}>{username}</span>
                    <span style={{
                        fontSize:     "0.7rem",
                        background:   TIER_RENK[tier ?? "stajyer"] + "22",
                        border:       `1px solid ${TIER_RENK[tier ?? "stajyer"]}`,
                        color:        TIER_RENK[tier ?? "stajyer"],
                        borderRadius: "4px",
                        padding:      "0.15rem 0.5rem",
                        fontFamily:   "Georgia, serif",
                    }}>
                        {TIER_AD[tier ?? "stajyer"] ?? tier}
                    </span>
                    <button
                        onClick={toggleTheme}
                        title={theme === "dark" ? "Açık temaya geç" : "Koyu temaya geç"}
                        style={{
                            background:   "transparent",
                            border:       "1px solid var(--border)",
                            borderRadius: "5px",
                            color:        "var(--muted)",
                            fontSize:     "1rem",
                            cursor:       "pointer",
                            padding:      "0.25rem 0.5rem",
                            lineHeight:   1,
                        }}
                        onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
                        onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
                    >
                        {theme === "dark" ? "☀" : "☾"}
                    </button>
                    <button
                        onClick={logout}
                        style={{
                            padding:      "0.35rem 0.875rem",
                            background:   "transparent",
                            border:       "1px solid var(--border)",
                            borderRadius: "5px",
                            color:        "var(--muted)",
                            fontSize:     "0.8rem",
                            cursor:       "pointer",
                        }}
                        onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
                        onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
                    >
                        Çıkış
                    </button>
                </div>
            </header>

            {/* Sekme barı */}
            <nav style={{
                background:   "var(--surface)",
                borderBottom: "1px solid var(--border)",
                display:      "flex",
                padding:      "0 1.5rem",
                position:     "relative",
                overflowX:    "auto",
            }}>
                {SEKMELER.map(({ id, label, ikon }, i) => (
                    <button
                        key={id}
                        ref={el => { tabRefs.current[i] = el; }}
                        onClick={() => setAktifSekme(id)}
                        style={{
                            padding:    "0.75rem 1.1rem",
                            background: "transparent",
                            border:     "none",
                            display:    "flex",
                            alignItems: "center",
                            gap:        "0.375rem",
                            color:      aktifSekme === id ? "var(--gold)" : "var(--muted)",
                            fontSize:   "0.875rem",
                            fontWeight: aktifSekme === id ? 600 : 400,
                            cursor:     "pointer",
                            fontFamily: "Georgia, serif",
                            transition: "color 0.15s",
                            whiteSpace: "nowrap",
                            flexShrink: 0,
                        }}
                    >
                        <span style={{ fontSize: "0.95rem" }}>{ikon}</span>
                        <span>{label}</span>
                    </button>
                ))}
                {/* Kayıyan gösterge */}
                <div style={{
                    position:      "absolute",
                    bottom:        0,
                    left:          indicator.left,
                    width:         indicator.width,
                    height:        "2px",
                    background:    "var(--gold)",
                    transition:    "left 200ms ease, width 200ms ease",
                    pointerEvents: "none",
                }} />
            </nav>

            {/* İçerik */}
            <main style={{ flex: 1, overflow: "hidden", display: "flex", flexDirection: "column" }}>

                {/* Modül bilgi bandı — sekme geçişinde 3.5 sn gösterilir */}
                <div key={aktifSekme} className="modul-bilgi">
                    <div style={{
                        display:      "flex",
                        alignItems:   "center",
                        gap:          "0.75rem",
                        padding:      "8px 1.5rem",
                        borderBottom: "1px solid var(--border)",
                        background:   "linear-gradient(90deg, var(--gold-shadow), transparent)",
                    }}>
                        <span style={{ fontSize: "1.1rem", flexShrink: 0 }}>{aktifSekmeObj.ikon}</span>
                        <div>
                            <div style={{
                                fontSize:      "0.8125rem",
                                color:         "var(--gold)",
                                fontWeight:    600,
                                letterSpacing: "0.04em",
                                fontFamily:    "Georgia, serif",
                            }}>{aktifSekmeObj.label}</div>
                            <div style={{
                                fontSize:   "0.625rem",
                                color:      "var(--muted)",
                                marginTop:  "1px",
                                lineHeight: 1.4,
                            }}>{aktifSekmeObj.aciklama}</div>
                        </div>
                    </div>
                </div>

                <TourOverlay sekme={aktifSekme} />

                {/* Modül içeriği — key değişince animasyon tetiklenir */}
                <div
                    key={aktifSekme}
                    className="modul-gecis"
                    style={{ flex: 1, padding: "1.5rem", overflow: "auto" }}
                >
                    {aktifSekme === "dilekce"  && <DilekceSekmesi />}
                    {aktifSekme === "sablon"   && <SablonSekmesi />}
                    {aktifSekme === "kontrol"  && <KontrolHub />}
                    {aktifSekme === "asistan"  && <AsistanSekmesi />}
                    {aktifSekme === "ekonomi"  && <EkonomiSekmesi />}
                    {aktifSekme === "ictihat"  && <IctihatSekmesi />}
                    {aktifSekme === "kasam"    && <DavaKasasiSekmesi />}
                    {aktifSekme === "finans"   && <FinansSekmesi />}
                    {aktifSekme === "abonelik" && <AbonelikSekmesi />}
                </div>
            </main>

            {/* Footer */}
            <footer style={{
                borderTop:  "1px solid var(--border)",
                padding:    "0.65rem 1.5rem",
                display:    "flex",
                alignItems: "center",
                gap:        "1.5rem",
                background: "var(--surface)",
            }}>
                <span style={{ fontSize: "0.72rem", color: "var(--muted)", flex: 1 }}>
                    ⚠ Bu sistem hukuki tavsiye vermez. Tüm içerikler taslak niteliğindedir.
                </span>
                <button onClick={() => openOnboard(2)} style={footerBtnStyle}>
                    KVKK Aydınlatma
                </button>
                <button onClick={() => openOnboard(1)} style={footerBtnStyle}>
                    Hukuki Uyarı
                </button>
            </footer>
        </div>
    );
}

const footerBtnStyle: React.CSSProperties = {
    background:     "transparent",
    border:         "none",
    color:          "var(--muted)",
    fontSize:       "0.72rem",
    cursor:         "pointer",
    padding:        0,
    textDecoration: "underline",
};
