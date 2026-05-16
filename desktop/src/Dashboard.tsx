/**
 * Dashboard.tsx — 6 sekmeli ana ekran.
 */
import { useState } from "react";
import { useAuth } from "./AuthContext";
import DilekceSekmesi from "./DilekceSekmesi";
import IctihatSekmesi from "./IctihatSekmesi";
import AsistanSekmesi from "./AsistanSekmesi";
import DavaKasasiSekmesi from "./DavaKasasiSekmesi";
import SablonSekmesi from "./SablonSekmesi";

const SEKMELER = [
    { id: "dilekce", label: "Dilekçe"  },
    { id: "sablon",  label: "Şablon"   },
    { id: "kontrol", label: "Kontrol"  },
    { id: "asistan", label: "Asistan"  },
    { id: "ekonomi", label: "Ekonomi"  },
    { id: "ictihat", label: "İçtihat"  },
    { id: "kasam",   label: "Kasam"    },
] as const;

type SekmeId = (typeof SEKMELER)[number]["id"];

function YakindaPlaceholder({ baslik }: { baslik: string }) {
    return (
        <div style={{
            display:        "flex",
            flexDirection:  "column",
            alignItems:     "center",
            justifyContent: "center",
            height:         "60vh",
            gap:            "1rem",
        }}>
            <div style={{ fontSize: "2.5rem" }}>⚖</div>
            <p style={{ fontSize: "1rem", color: "var(--gold)", fontWeight: 600 }}>{baslik}</p>
            <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>Aşama 3'te eklenecek</p>
        </div>
    );
}

export default function Dashboard() {
    const { username, logout } = useAuth();
    const [aktifSekme, setAktifSekme] = useState<SekmeId>("dilekce");

    return (
        <div style={{
            minHeight:     "100vh",
            background:    "var(--bg)",
            display:       "flex",
            flexDirection: "column",
        }}>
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
            }}>
                {SEKMELER.map(({ id, label }) => (
                    <button
                        key={id}
                        onClick={() => setAktifSekme(id)}
                        style={{
                            padding:      "0.75rem 1.25rem",
                            background:   "transparent",
                            border:       "none",
                            borderBottom: aktifSekme === id
                                ? "2px solid var(--gold)"
                                : "2px solid transparent",
                            color:        aktifSekme === id ? "var(--gold)" : "var(--muted)",
                            fontSize:     "0.875rem",
                            fontWeight:   aktifSekme === id ? 600 : 400,
                            cursor:       "pointer",
                            fontFamily:   "Georgia, serif",
                            transition:   "color 0.15s",
                        }}
                    >
                        {label}
                    </button>
                ))}
            </nav>

            {/* İçerik */}
            <main style={{ flex: 1, overflow: "auto", padding: "1.5rem" }}>
                {aktifSekme === "dilekce" && <DilekceSekmesi />}
                {aktifSekme === "sablon"  && <SablonSekmesi />}
                {aktifSekme === "kontrol" && <YakindaPlaceholder baslik="Dilekçe Kontrolü" />}
                {aktifSekme === "asistan" && <AsistanSekmesi />}
                {aktifSekme === "ekonomi" && <YakindaPlaceholder baslik="Dava Ekonomisi" />}
                {aktifSekme === "ictihat" && <IctihatSekmesi />}
                {aktifSekme === "kasam"   && <DavaKasasiSekmesi />}
            </main>
        </div>
    );
}
