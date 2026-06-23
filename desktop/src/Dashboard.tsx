/**
 * Dashboard.tsx — Labeled sidebar shell (lexchat × emsaldava × Obsidian Aurum).
 */
import { useState, useEffect } from "react";
import { MascotProvider, useMascot } from "./MascotContext";
import MascotSprite from "./components/MascotSprite";
import { BannerProvider, useModulBanner } from "./BannerContext";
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
import ArabuluculukSekmesi from "./ArabuluculukSekmesi";
import FinansSekmesi from "./FinansSekmesi";
import IcraSekmesi from "./IcraSekmesi";
import RadarSekmesi from "./RadarSekmesi";
import CeviriSekmesi from "./CeviriSekmesi";
import VideoKonferansSekmesi from "./VideoKonferansSekmesi";
import RiskSkoruSekmesi from "./RiskSkoruSekmesi";
import CeliskiSekmesi from "./CeliskiSekmesi";
import AdversarialSekmesi from "./AdversarialSekmesi";
import ArabuluculukKocSekmesi from "./ArabuluculukKocSekmesi";
import SkillsSekmesi from "./SkillsSekmesi";
import KazanmaSekmesi from "./KazanmaSekmesi";
import ComputableLawSekmesi from "./ComputableLawSekmesi";
import BuroZekaSekmesi from "./BuroZekaSekmesi";
import MuvekkilPortalSekmesi from "./MuvekkilPortalSekmesi";
import EtebligatSekmesi from "./EtebligatSekmesi";
import UyapZekaSekmesi from "./UyapZekaSekmesi";
import WhatsAppSekmesi from "./WhatsAppSekmesi";
import DavaDnaSekmesi from "./DavaDnaSekmesi";
import TourOverlay from "./TourOverlay";
import Wordmark from "./components/Wordmark";

/* ── Icons ───────────────────────────────────────────────────────────────── */
const W = 17;
const ico = (d: string | string[], extra?: string) => (
    <svg width={W} height={W} viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"
        className={extra}>
        {(Array.isArray(d) ? d : [d]).map((p, i) => <path key={i} d={p} />)}
    </svg>
);

const Icons = {
    Dilekce:  () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><line x1="10" y1="9" x2="8" y2="9"/>
        </svg>
    ),
    Sablon:   () => ico(["M4 6h16M4 10h16M4 14h10"]),
    Kontrol:  () => ico("M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10zM9 12l2 2 4-4"),
    Asistan:  () => ico("M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"),
    Ekonomi:  () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>
        </svg>
    ),
    Ictihat:  () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <line x1="12" y1="4" x2="12" y2="20"/>
            <path d="M5 9h4l3-5 3 5h4"/><path d="M5 15h4l3 5 3-5h4"/>
        </svg>
    ),
    Kasam:    () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/><line x1="12" y1="11" x2="12" y2="17"/><line x1="9" y1="14" x2="15" y2="14"/>
        </svg>
    ),
    Finans:   () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <rect x="1" y="4" width="22" height="16" rx="2"/><line x1="1" y1="10" x2="23" y2="10"/>
        </svg>
    ),
    Arabuluculuk: () => ico(["M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2", "M9 7a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", "M23 21v-2a4 4 0 0 0-3-3.87", "M16 3.13a4 4 0 0 1 0 7.75"]),
    Radar:    () => ico(["M1 6l11 6 11-6", "M1 12l11 6 11-6"]),
    Ceviri:   () => ico(["M5 8l4 4-4 4", "M11 12h8", "M21 5c0 7.18-5.82 13-13 13H3"]),
    Video:    () => ico(["M23 7l-7 5 7 5V7z", "M1 5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V5z"]),
    Risk:     () => ico(["M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z", "M12 9v4", "M12 17h.01"]),
    Celiski:     () => ico(["M18 6L6 18", "M6 6l12 12"]),
    Adversarial:    () => ico(["M14.5 10c-.83 0-1.5-.67-1.5-1.5v-5c0-.83.67-1.5 1.5-1.5s1.5.67 1.5 1.5v5c0 .83-.67 1.5-1.5 1.5z", "M20.5 10H19V8.5c0-.83.67-1.5 1.5-1.5s1.5.67 1.5 1.5-.67 1.5-1.5 1.5z", "M9.5 14c.83 0 1.5.67 1.5 1.5v5c0 .83-.67 1.5-1.5 1.5S8 21.33 8 20.5v-5c0-.83.67-1.5 1.5-1.5z", "M3.5 14H5v1.5c0 .83-.67 1.5-1.5 1.5S2 16.33 2 15.5 2.67 14 3.5 14z", "M14 14.5V16h-4v-1.5", "M10 9.5V8h4v1.5"]),
    ArbKoc:         () => ico(["M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2", "M9 7a4 4 0 1 0 0-8 4 4 0 0 0 0 8", "M23 21v-2a4 4 0 0 0-3-3.87", "M16 3.13a4 4 0 0 1 0 7.75"]),
    Skills:         () => ico(["M13 2L3 14h9l-1 8 10-12h-9l1-8z"]),
    Kazanma:        () => ico(["M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"]),
    ComputableLaw:  () => ico(["M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2z", "M8 12h8", "M12 8v8"]),
    MuvekkilPortal: () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
            <line x1="19" y1="11" x2="23" y2="11"/><line x1="21" y1="9" x2="21" y2="13"/>
        </svg>
    ),
    Etebligat: () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
            <polyline points="22,6 12,13 2,6"/>
        </svg>
    ),
    BuroZeka: () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <rect x="2" y="3" width="20" height="14" rx="2"/><polyline points="8 21 12 17 16 21"/><line x1="7" y1="8" x2="7" y2="8.01"/><polyline points="11 8 17 8"/><line x1="7" y1="12" x2="7" y2="12.01"/><polyline points="11 12 17 12"/>
        </svg>
    ),
    UyapZeka: () => ico(["M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71", "M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"]),
    DavaDna:  () => ico(["M3 3l4.5 4.5", "M20.5 3l-4.5 4.5", "M12 3v4", "M3 21l4.5-4.5", "M20.5 21l-4.5-4.5", "M12 21v-4", "M7.5 7.5c0 2.5 4.5 4.5 4.5 4.5s4.5-2 4.5-4.5", "M7.5 16.5c0-2.5 4.5-4.5 4.5-4.5s4.5 2 4.5 4.5"]),
    Icra:     () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="9" y1="15" x2="15" y2="15"/><line x1="9" y1="11" x2="15" y2="11"/>
        </svg>
    ),
    WhatsApp: () => (
        <svg width={W} height={W} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
            <line x1="9" y1="10" x2="9" y2="10"/><line x1="12" y1="10" x2="12" y2="10"/><line x1="15" y1="10" x2="15" y2="10"/>
        </svg>
    ),
    Abonelik: () => ico(["M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2", "M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8z"]),
    Sun:      () => (
        <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/>
            <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/>
            <line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/>
            <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
        </svg>
    ),
    Moon:     () => ico("M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"),
    Logout:   () => (
        <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
        </svg>
    ),
};

/* ── Navigation config ───────────────────────────────────────────────────── */

// Chevron icon for group headers
const ChevronDown = ({ open }: { open: boolean }) => (
    <svg width={7} height={7} viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"
        style={{ flexShrink: 0, transform: open ? "rotate(0deg)" : "rotate(-90deg)", transition: "transform 0.18s" }}>
        <path d="M6 9l6 6 6-6"/>
    </svg>
);

const SEKMELER = [
    { id: "dilekce",  label: "Dilekçe",  Icon: Icons.Dilekce,  aciklama: "Adversarial AI ile 4 fazlı hukuki dossier"    },
    { id: "ictihat",  label: "İçtihat",  Icon: Icons.Ictihat,  aciklama: "Yargıtay · Danıştay · UYAP Emsal"             },
    { id: "kasam",    label: "Kasam",    Icon: Icons.Kasam,    aciklama: "Dava dosyaları ve belge yönetimi"              },
    { id: "asistan",  label: "Asistan",  Icon: Icons.Asistan,  aciklama: "Mevzuat bazlı RAG sohbet"                      },
    { id: "ekonomi",  label: "Ekonomi",  Icon: Icons.Ekonomi,  aciklama: "Yasal faiz, harç hesaplama, zamanaşımı"        },
    { id: "sablon",   label: "Şablon",   Icon: Icons.Sablon,   aciklama: "Parametrik belge ve sözleşme üretin"           },
    { id: "kontrol",  label: "Kontrol",  Icon: Icons.Kontrol,  aciklama: "HMK prosedürel ve stratejik denetim"           },
    { id: "arabuluculuk", label: "Arabuluculuk", Icon: Icons.Arabuluculuk, aciklama: "Zorunlu arabuluculuk başvurusu ve müzakere stratejisi" },
    { id: "icra",     label: "İcra Takip", Icon: Icons.Icra,  aciklama: "İİK md.58 uyumlu icra takip talebi ve haciz talepnamesi" },
    { id: "radar",    label: "Mevzuat Radar", Icon: Icons.Radar,   aciklama: "Kanun değişikliklerini takip et, etki analizi al" },
    { id: "ceviri",   label: "Çeviri",       Icon: Icons.Ceviri, aciklama: "Hukuki belgeleri 12 dilde çevir, Word olarak indir" },
    { id: "video",    label: "Video Görüşme", Icon: Icons.Video,  aciklama: "Müvekkille güvenli video konferans — link paylaş, katıl" },
    { id: "risk",     label: "Risk Analizi", Icon: Icons.Risk,   aciklama: "Sözleşme maddelerini TBK/TTK/TKHK'ya göre tarayın" },
    { id: "celiski",     label: "Çelişki",    Icon: Icons.Celiski,     aciklama: "Belgeler arası tarih, miktar ve ifade çelişkilerini bul" },
    { id: "adversarial", label: "Simülatör",  Icon: Icons.Adversarial, aciklama: "Karşı taraf itirazlarını öngör — duruşma öncesi hazırlık" },
    { id: "arbkoc",      label: "Arabuluculuk Koç", Icon: Icons.ArbKoc, aciklama: "BATNA/ZOPA hesapla, müzakere stratejisi al ve simüle et" },
    { id: "skills",      label: "Skills",           Icon: Icons.Skills, aciklama: "Tekrar kullandığınız iş akışlarını skill olarak kaydedin" },
    { id: "kazanma",     label: "Kazanma Analizi",  Icon: Icons.Kazanma, aciklama: "Dava kazanma olasılığını R1→Sonnet pipeline ile analiz edin" },
    { id: "computable_law", label: "Computable Law", Icon: Icons.ComputableLaw, aciklama: "Kanun maddelerini karar ağacına çevir, davaları adım adım değerlendir" },
    { id: "muvekkil_portal", label: "Müvekkil Portal", Icon: Icons.MuvekkilPortal, aciklama: "Müvekkillere dava portalı davet et, belge paylaş, dava durumu bildir" },
    { id: "etebligat",      label: "E-Tebligat",      Icon: Icons.Etebligat,      aciklama: "PTT e-tebligat yönetimi, HMK/İİK süre takibi ve uyarıları" },
    { id: "buro_zeka",    label: "Büro Zekası",     Icon: Icons.BuroZeka,     aciklama: "Büro performans metrikleri ve AI koç haftalık analiz raporu" },
    { id: "uyap_zeka", label: "UYAP Zeka",         Icon: Icons.UyapZeka, aciklama: "UYAP'ta gezinirken otomatik duruşma ve karar analizi" },
    { id: "dava_dna",  label: "Dava DNA",           Icon: Icons.DavaDna,  aciklama: "Belge yükle, AI ile zaman çizelgesi ve delil haritası çıkar" },
    { id: "whatsapp",  label: "WhatsApp",  Icon: Icons.WhatsApp,  aciklama: "Müvekkil WhatsApp mesajlarına AI önerisiyle yanıt ver" },
    { id: "finans",   label: "Finans",   Icon: Icons.Finans,   aciklama: "Müvekkil, gelir ve gider takibi"               },
    { id: "abonelik", label: "Plan",     Icon: Icons.Abonelik, aciklama: "Abonelik planı ve kullanım istatistikleriniz"  },
] as const;

type SekmeId = (typeof SEKMELER)[number]["id"];

const SEKMELER_MAP = new Map(SEKMELER.map(s => [s.id, s]));

const GRUPLAR: Array<{ id: string; label: string; sekmeler: SekmeId[] }> = [
    { id: "hazirlik",  label: "Hazırlık",   sekmeler: ["dilekce", "sablon", "kontrol", "skills", "uyap_zeka"] },
    { id: "arastirma", label: "Araştırma",  sekmeler: ["ictihat", "asistan", "radar", "computable_law"] },
    { id: "yonetim",   label: "Yönetim",    sekmeler: ["kasam", "dava_dna", "kazanma", "celiski", "adversarial"] },
    { id: "uzlasma",   label: "Uzlaşma",    sekmeler: ["arabuluculuk", "arbkoc", "icra", "risk"] },
    { id: "muvekkil",  label: "Müvekkil",   sekmeler: ["muvekkil_portal", "whatsapp", "etebligat", "video", "ceviri"] },
    { id: "buro",      label: "Büro",       sekmeler: ["buro_zeka", "finans", "ekonomi", "abonelik"] },
];

/* ── Modül Giriş Bandı ───────────────────────────────────────────────────── */
function ModulBanner({ label, Icon, aciklama }: {
    label: string;
    Icon: () => React.ReactElement;
    aciklama: string;
}) {
    return (
        <div className="modul-banner" aria-hidden="true">
            <div className="modul-banner-shimmer" />
            <span className="modul-banner-icon"><Icon /></span>
            <span className="modul-banner-label">{label}</span>
            <span className="modul-banner-sep">·</span>
            <span className="modul-banner-desc">{aciklama}</span>
            <MascotSprite
                anim="wave"
                size={48}
                style={{ marginLeft: "auto", flexShrink: 0 }}
            />
        </div>
    );
}

type KontrolSekme = "politika" | "uslup";

const KONTROL_ACIKLAMALAR: Record<KontrolSekme, string> = {
    politika: "Büro içi yasaklı konu ve ifade kuralları — dossier üretimine otomatik uygulanır",
    uslup:    "Kendi dilekçelerinizden üslup profili çıkarın, AI yazımına kişisel ton kazandırın",
};

function KontrolHub() {
    const { goster }  = useModulBanner();
    const [alt, setAlt] = useState<KontrolSekme>("politika");

    function switchAlt(id: KontrolSekme) {
        setAlt(id);
        goster(id === "politika" ? "Büro Politikaları" : "Üslup Profili", KONTROL_ACIKLAMALAR[id]);
    }

    const tabStyle = (id: KontrolSekme): React.CSSProperties => ({
        padding:      "0.52rem 1.1rem",
        background:   "transparent",
        border:       "none",
        borderBottom: alt === id ? "2px solid var(--blue)" : "2px solid transparent",
        color:        alt === id ? "var(--blue)" : "var(--muted)",
        fontSize:     "0.82rem",
        fontWeight:   alt === id ? 500 : 400,
        cursor:       "pointer",
        fontFamily:   "var(--font-body)",
        transition:   "color 0.15s, border-color 0.15s",
    });
    return (
        <div>
            <div style={{ display: "flex", borderBottom: "1px solid var(--border)", marginBottom: "1.25rem" }}>
                <button style={tabStyle("politika")} onClick={() => switchAlt("politika")}>Büro Politikaları</button>
                <button style={tabStyle("uslup")}    onClick={() => switchAlt("uslup")}>Üslup Profili</button>
            </div>
            {alt === "politika" && <PolitikaSekmesi />}
            {alt === "uslup"   && <UslupSekmesi />}
        </div>
    );
}

const TIER_CLASS: Record<string, string> = {
    stajyer:       "tier-stajyer",
    solo_pro:      "tier-solo_pro",
    buro_standard: "tier-buro_standard",
    buro_pro:      "tier-buro_pro",
};
const TIER_AD: Record<string, string> = {
    stajyer:       "Stajyer",
    solo_pro:      "Solo Pro",
    buro_standard: "Büro Standard",
    buro_pro:      "Büro Pro",
};

/* ── Dashboard ───────────────────────────────────────────────────────────── */
export default function Dashboard() {
    return (
        <MascotProvider>
            <BannerProvider><DashboardInner /></BannerProvider>
        </MascotProvider>
    );
}

function DashboardInner() {
    const { username, tier, logout } = useAuth();
    const { theme, toggleTheme }     = useTheme();
    const { banner, goster }         = useModulBanner();
    const { maskot, setMaskot }      = useMascot();
    const [aktifSekme, setAktifSekme]   = useState<SekmeId>("dilekce");
    const [showOnboard, setShowOnboard] = useState(!onboardingDone());
    const [onboardStep, setOnboardStep] = useState<1 | 2 | 3 | 4>(1);
    const [acikGruplar, setAcikGruplar] = useState<Set<string>>(() => new Set(["hazirlik"]));
    const [maskotAnim,  setMaskotAnim]  = useState<"work" | "wave">("work");

    // Wake Lock — ekranı uyanık tut, sekme geri gelince yenile
    useEffect(() => {
        if (!("wakeLock" in navigator)) return;
        let lock: WakeLockSentinel | null = null;

        async function iste() {
            try { lock = await (navigator as any).wakeLock.request("screen"); } catch {}
        }

        function gorunurOlunca() {
            if (document.visibilityState === "visible") iste();
        }

        iste();
        document.addEventListener("visibilitychange", gorunurOlunca);
        return () => {
            document.removeEventListener("visibilitychange", gorunurOlunca);
            lock?.release();
        };
    }, []);

    useEffect(() => {
        if (showOnboard) return;
        const s = SEKMELER.find(x => x.id === aktifSekme)!;
        goster(s.label, s.aciklama, s.Icon);
    }, [aktifSekme, showOnboard]);

    function sekmeAc(id: SekmeId) {
        setAktifSekme(id);
        const grup = GRUPLAR.find(g => g.sekmeler.includes(id));
        if (grup) setAcikGruplar(prev => prev.has(grup.id) ? prev : new Set([...prev, grup.id]));
    }

    function grupToggle(grupId: string) {
        setAcikGruplar(prev => {
            const next = new Set(prev);
            if (next.has(grupId)) next.delete(grupId); else next.add(grupId);
            return next;
        });
    }

    const aktifObj = SEKMELER.find(s => s.id === aktifSekme)!;
    const tierKey  = tier ?? "stajyer";

    function openOnboard(step: 1 | 2 | 3) {
        setOnboardStep(step);
        setShowOnboard(true);
    }

    return (
        <div className="app-shell">
            {showOnboard && (
                <OnboardingModal
                    initialStep={onboardStep}
                    onClose={() => setShowOnboard(false)}
                />
            )}

            {/* ── Sidebar ─────────────────────────────────────────────── */}
            <aside className="sidebar">
                {/* Wordmark */}
                <div className="sidebar-logo">
                    <Wordmark className="sidebar-wordmark" />
                    <span className="sidebar-tagline">Hukuk AI</span>
                </div>

                {/* Navigation — collapsible groups */}
                <nav className="sidebar-nav">
                    {GRUPLAR.map(grup => {
                        const acik = acikGruplar.has(grup.id);
                        const hasActive = grup.sekmeler.includes(aktifSekme);
                        return (
                            <div key={grup.id} className="sidebar-nav-group">
                                <button
                                    className={`sidebar-nav-group-header${hasActive ? " has-active" : ""}`}
                                    onClick={() => grupToggle(grup.id)}
                                    title={acik ? "Daralt" : "Genişlet"}
                                >
                                    <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                        {grup.label}
                                    </span>
                                    <ChevronDown open={acik} />
                                </button>
                                {acik && (
                                    <div className="sidebar-nav-group-items">
                                        {grup.sekmeler.map(id => {
                                            const sekme = SEKMELER_MAP.get(id)!;
                                            return (
                                                <button
                                                    key={sekme.id}
                                                    className={`sidebar-nav-item${aktifSekme === sekme.id ? " active" : ""}`}
                                                    onClick={() => sekmeAc(sekme.id)}
                                                    aria-label={sekme.label}
                                                    title={sekme.aciklama}
                                                >
                                                    <span className="nav-icon"><sekme.Icon /></span>
                                                    <span className="nav-label">{sekme.label}</span>
                                                </button>
                                            );
                                        })}
                                    </div>
                                )}
                            </div>
                        );
                    })}
                </nav>

                {/* Köşe Maskotu */}
                <div style={{ padding: "0 0 8px 0", display: "flex", justifyContent: "center" }}>
                    <div
                        style={{ cursor: "pointer" }}
                        title="Merhaba! Nasıl yardımcı olabilirim?"
                    >
                        <MascotSprite anim="idle" size={48} />
                    </div>
                </div>

                {/* Footer controls */}
                <div className="sidebar-footer">
                    {/* Karakter değiştirme butonu */}
                    <button
                        className="sidebar-icon-btn"
                        onClick={() => setMaskot(maskot === "bear" ? "koala" : "bear")}
                        title={maskot === "bear" ? "Koala'ya geç" : "Kutup Ayısı'na geç"}
                        style={{ fontSize: "14px", lineHeight: 1 }}
                    >
                        {maskot === "bear" ? "🐨" : "🐻‍❄️"}
                    </button>
                    <button
                        className="sidebar-icon-btn"
                        onClick={toggleTheme}
                        title={theme === "dark" ? "Açık tema" : "Koyu tema"}
                    >
                        {theme === "dark" ? <Icons.Sun /> : <Icons.Moon />}
                    </button>
                    <button
                        className="sidebar-icon-btn"
                        onClick={logout}
                        title="Çıkış yap"
                    >
                        <Icons.Logout />
                    </button>
                </div>
            </aside>

            {/* ── Main ────────────────────────────────────────────────── */}
            <div className="app-main">
                {/* Header */}
                <header className="app-header">
                    <div className="app-header-module">
                        <div className="app-header-module-name">{aktifObj.label}</div>
                        <div className="app-header-module-desc">{aktifObj.aciklama}</div>
                    </div>
                    <div className="app-header-actions">
                        <span className="username-chip">{username}</span>
                        <span className={`tier-badge ${TIER_CLASS[tierKey] ?? "tier-stajyer"}`}>
                            {TIER_AD[tierKey] ?? tierKey}
                        </span>
                    </div>
                </header>

                {/* Content */}
                <div className="app-content" style={{ position: "relative" }}>
                    {!showOnboard && banner && <ModulBanner key={banner.id} label={banner.label} Icon={banner.Icon ?? aktifObj.Icon} aciklama={banner.aciklama} />}
                    <TourOverlay sekme={aktifSekme} />
                    {/* Sağ kenar work maskotu — tıklayınca Asistan */}
                    <div
                        onClick={() => {
                            setMaskotAnim("wave");
                            setTimeout(() => setMaskotAnim("work"), 1500);
                            sekmeAc("asistan");
                        }}
                        title="Asistana sor"
                        style={{
                            position:  "absolute",
                            right:     "-8px",
                            top:       "50%",
                            transform: "translateY(-50%)",
                            opacity:   0.4,
                            cursor:    "pointer",
                            zIndex:    10,
                            transition: "opacity 0.2s",
                        }}
                        onMouseEnter={e => (e.currentTarget.style.opacity = "0.85")}
                        onMouseLeave={e => (e.currentTarget.style.opacity = "0.4")}
                    >
                        <MascotSprite anim={maskotAnim} size={56} />
                    </div>
                    <div key={aktifSekme} className="app-content-inner modul-gecis">
                        {aktifSekme === "dilekce"  && <DilekceSekmesi />}
                        {aktifSekme === "sablon"   && <SablonSekmesi />}
                        {aktifSekme === "kontrol"  && <KontrolHub />}
                        {aktifSekme === "asistan"  && <AsistanSekmesi />}
                        {aktifSekme === "ekonomi"  && <EkonomiSekmesi />}
                        {aktifSekme === "ictihat"  && <IctihatSekmesi />}
                        {aktifSekme === "kasam"    && <DavaKasasiSekmesi />}
                        {aktifSekme === "arabuluculuk" && <ArabuluculukSekmesi />}
                        {aktifSekme === "icra"      && <IcraSekmesi />}
                        {aktifSekme === "radar"     && <RadarSekmesi />}
                        {aktifSekme === "ceviri"   && <CeviriSekmesi />}
                        {aktifSekme === "video"    && <VideoKonferansSekmesi />}
                        {aktifSekme === "risk"     && <RiskSkoruSekmesi />}
                        {aktifSekme === "celiski"      && <CeliskiSekmesi />}
                        {aktifSekme === "adversarial"  && <AdversarialSekmesi />}
                        {aktifSekme === "arbkoc"       && <ArabuluculukKocSekmesi />}
                        {aktifSekme === "skills"       && <SkillsSekmesi />}
                        {aktifSekme === "kazanma"       && <KazanmaSekmesi />}
                        {aktifSekme === "computable_law" && <ComputableLawSekmesi />}
                        {aktifSekme === "muvekkil_portal" && <MuvekkilPortalSekmesi />}
                        {aktifSekme === "etebligat"       && <EtebligatSekmesi />}
                        {aktifSekme === "buro_zeka"    && <BuroZekaSekmesi />}
                        {aktifSekme === "uyap_zeka"   && <UyapZekaSekmesi />}
                        {aktifSekme === "dava_dna"    && <DavaDnaSekmesi />}
                        {aktifSekme === "whatsapp"    && <WhatsAppSekmesi />}
                        {aktifSekme === "finans"   && <FinansSekmesi />}
                        {aktifSekme === "abonelik" && <AbonelikSekmesi />}
                    </div>
                </div>

                {/* Footer */}
                <footer className="app-footer">
                    <span className="app-footer-disclaimer">
                        ⚠ Bu sistem hukuki tavsiye vermez. Tüm içerikler taslak niteliğindedir.
                    </span>
                    <button className="footer-link-btn" onClick={() => openOnboard(2)}>KVKK Aydınlatma</button>
                    <button className="footer-link-btn" onClick={() => openOnboard(1)}>Hukuki Uyarı</button>
                </footer>
            </div>
        </div>
    );
}
