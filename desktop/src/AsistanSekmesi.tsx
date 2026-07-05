/**
 * AsistanSekmesi.tsx — A8: Çoklu Tur Bağlamsal Muhakeme Diyaloğu
 *
 * Hukuki asistanla zincirleme sohbet; tüm mesaj geçmişi her istekte
 * sunucuya iletilir, model önceki bağlamı korur.
 * Asistan yanıtları LegalTextRenderer ile gösterilir (kanun maddesi + içtihat).
 */
import { useState, useRef, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import LegalTextRenderer from "./LegalTextRenderer";
import MascotSprite from "./components/MascotSprite";
import { useMascot } from "./MascotContext";

interface Mesaj {
    rol: "user" | "assistant";
    icerik: string;
}

const ONERILER = [
    "İş akdinin haksız feshedildiğini düşünüyorum, ne yapabilirim?",
    "Ayıplı mal satışında tüketici hakları nelerdir?",
    "Boşanma davasında velayet kararını etkileyen faktörler neler?",
    "Kira artış oranı yasal sınırı nedir?",
];

export default function AsistanSekmesi() {
    const { token } = useAuth();
    const [mesajlar, setMesajlar] = useState<Mesaj[]>([]);
    const [giriş,    setGiris]   = useState("");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,     setHata]    = useState<string | null>(null);

    const listRef    = useRef<HTMLDivElement>(null);
    const inputRef   = useRef<HTMLTextAreaElement>(null);

    useEffect(() => {
        listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
    }, [mesajlar, yukleniyor]);

    async function gonder(metin?: string) {
        const icerik = (metin ?? giriş).trim();
        if (!icerik || yukleniyor) return;

        const yeniMesajlar: Mesaj[] = [...mesajlar, { rol: "user", icerik }];
        setMesajlar(yeniMesajlar);
        setGiris("");
        setYukleniyor(true);
        setHata(null);

        try {
            const res = await fetch(`${API_BASE}/api/asistan/sohbet`, {
                method:  "POST",
                headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                body: JSON.stringify({ mesajlar: yeniMesajlar }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Sunucu hatası.");
            }
            const { cevap } = await res.json();
            setMesajlar(prev => [...prev, { rol: "assistant", icerik: cevap }]);
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setYukleniyor(false);
            setTimeout(() => inputRef.current?.focus(), 50);
        }
    }

    function yeniSohbet() {
        setMesajlar([]);
        setGiris("");
        setHata(null);
        inputRef.current?.focus();
    }

    function klavye(e: React.KeyboardEvent<HTMLTextAreaElement>) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            gonder();
        }
    }

    // ── Boş ekran ─────────────────────────────────────────────────────────────

    if (mesajlar.length === 0 && !yukleniyor) {
        return (
            <div style={{ maxWidth: "760px", margin: "0 auto", display: "flex", flexDirection: "column", height: "calc(100vh - 140px)" }}>
                {/* Başlık */}
                <div style={{ textAlign: "center", marginBottom: "2rem", paddingTop: "2rem" }}>
                    <div style={{ fontSize: "2rem", marginBottom: "0.5rem" }}>⚖</div>
                    <p style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--gold)", fontFamily: "Georgia, serif" }}>
                        Hukuki Asistan
                    </p>
                    <p style={{ fontSize: "0.82rem", color: "var(--muted)", marginTop: "0.4rem" }}>
                        Türk hukuku üzerine sorularınızı sorun — önceki bağlamı hatırlayarak yanıtlarım.
                    </p>
                </div>

                {/* Öneri kartları */}
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "auto" }}>
                    {ONERILER.map((o, i) => (
                        <button
                            key={i}
                            onClick={() => gonder(o)}
                            style={{
                                background:   "var(--surface)",
                                border:       "1px solid var(--border)",
                                borderRadius: "8px",
                                padding:      "0.875rem 1rem",
                                color:        "var(--text)",
                                fontSize:     "0.82rem",
                                fontFamily:   "Georgia, serif",
                                textAlign:    "left",
                                cursor:       "pointer",
                                lineHeight:   1.5,
                                transition:   "border-color 0.15s",
                            }}
                            onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--border-gold)")}
                            onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
                        >
                            {o}
                        </button>
                    ))}
                </div>

                {/* Giriş */}
                <InputAlan
                    value={giriş}
                    onChange={setGiris}
                    onGonder={() => gonder()}
                    onKeyDown={klavye}
                    yukleniyor={false}
                    inputRef={inputRef}
                    showYeniSohbet={false}
                    onYeniSohbet={yeniSohbet}
                />
            </div>
        );
    }

    // ── Sohbet ekranı ─────────────────────────────────────────────────────────

    return (
        <div style={{
            maxWidth:      "760px",
            margin:        "0 auto",
            display:       "flex",
            flexDirection: "column",
            height:        "calc(100vh - 140px)",
        }}>
            {/* Mesaj listesi */}
            <div
                ref={listRef}
                style={{
                    flex:      1,
                    overflowY: "auto",
                    display:   "flex",
                    flexDirection: "column",
                    gap:       "1rem",
                    paddingBottom: "0.5rem",
                }}
            >
                {mesajlar.map((m, i) => (
                    <MesajBalonu key={i} mesaj={m} />
                ))}

                {yukleniyor && (
                    <div style={{
                        display:    "flex",
                        alignItems: "center",
                        gap:        "0.75rem",
                        padding:    "0.5rem 0",
                    }}>
                        <MascotSprite anim="think" size={48} />
                        <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Düşünüyor...</span>
                    </div>
                )}

                {hata && (
                    <div style={{
                        padding: "0.65rem 0.875rem",
                        background: "var(--error-bg)", border: "1px solid var(--error-border)",
                        borderRadius: "6px", color: "var(--error-text)", fontSize: "0.82rem",
                    }}>
                        {hata}
                    </div>
                )}
            </div>

            {/* Giriş alanı */}
            <InputAlan
                value={giriş}
                onChange={setGiris}
                onGonder={() => gonder()}
                onKeyDown={klavye}
                yukleniyor={yukleniyor}
                inputRef={inputRef}
                showYeniSohbet={true}
                onYeniSohbet={yeniSohbet}
            />
        </div>
    );
}

// ── Mesaj balonu ──────────────────────────────────────────────────────────────

function MesajBalonu({ mesaj }: { mesaj: Mesaj }) {
    const isUser = mesaj.rol === "user";
    return (
        <div style={{
            display:       "flex",
            justifyContent: isUser ? "flex-end" : "flex-start",
        }}>
            <div style={{
                maxWidth:     "85%",
                padding:      "0.75rem 1rem",
                borderRadius: isUser ? "12px 12px 4px 12px" : "12px 12px 12px 4px",
                background:   isUser ? "var(--gold-glow)" : "var(--surface)",
                border:       isUser ? "1px solid var(--border-gold)" : "1px solid var(--border)",
            }}>
                {isUser ? (
                    <span style={{ fontSize: "0.875rem", color: "var(--text)", whiteSpace: "pre-wrap", fontFamily: "Georgia, serif", lineHeight: 1.7 }}>
                        {mesaj.icerik}
                    </span>
                ) : (
                    <LegalTextRenderer text={mesaj.icerik} />
                )}
            </div>
        </div>
    );
}

// ── Giriş alanı bileşeni ─────────────────────────────────────────────────────

interface InputAlanProps {
    value:         string;
    onChange:      (v: string) => void;
    onGonder:      () => void;
    onKeyDown:     (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
    yukleniyor:    boolean;
    inputRef:      React.RefObject<HTMLTextAreaElement | null>;
    showYeniSohbet: boolean;
    onYeniSohbet:  () => void;
}

function InputAlan({ value, onChange, onGonder, onKeyDown, yukleniyor, inputRef, showYeniSohbet, onYeniSohbet }: InputAlanProps) {
    const { maskot } = useMascot();
    return (
        <div style={{
            borderTop:  "1px solid var(--border)",
            paddingTop: "0.875rem",
            marginTop:  "0.75rem",
            display:    "flex",
            flexDirection: "column",
            gap:        "0.5rem",
        }}>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "flex-end" }}>
                <textarea
                    ref={inputRef}
                    rows={3}
                    value={value}
                    onChange={e => onChange(e.target.value)}
                    onKeyDown={onKeyDown}
                    placeholder="Hukuki sorunuzu yazın… (Enter: gönder, Shift+Enter: yeni satır)"
                    disabled={yukleniyor}
                    style={{
                        flex:         1,
                        padding:      "0.65rem 0.875rem",
                        background:   "var(--surface)",
                        border:       "1px solid var(--border)",
                        borderRadius: "8px",
                        color:        "var(--text)",
                        fontSize:     "0.875rem",
                        fontFamily:   "Georgia, serif",
                        resize:       "none",
                        outline:      "none",
                        lineHeight:   1.6,
                        opacity:      yukleniyor ? 0.6 : 1,
                    }}
                />
                <div style={{ position: "relative", alignSelf: "flex-end" }}>
                    <MascotSprite anim="sit" size={64} style={{
                        position:  "absolute",
                        bottom:    "100%",
                        left:      "50%",
                        transform: "translateX(-50%)",
                        marginBottom: maskot === "bear" ? "-12px" : "-4px",
                    }} />
                    <button
                        onClick={onGonder}
                        disabled={!value.trim() || yukleniyor}
                        style={{
                            padding:      "0.65rem 1.25rem",
                            background:   "var(--blue)",
                            color:        "#fff",
                            border:       "none",
                            borderRadius: "8px",
                            fontSize:     "0.875rem",
                            fontWeight:   600,
                            cursor:       !value.trim() || yukleniyor ? "not-allowed" : "pointer",
                            opacity:      !value.trim() || yukleniyor ? 0.4 : 1,
                            fontFamily:   "Georgia, serif",
                            whiteSpace:   "nowrap",
                        }}
                    >
                        Gönder
                    </button>
                </div>
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: "0.7rem", color: "var(--muted)" }}>
                    Altın: kanun maddesi · Turuncu: içtihat atıfı — tıklayarak doğrulayın
                </span>
                {showYeniSohbet && (
                    <button
                        onClick={onYeniSohbet}
                        style={{
                            background:   "transparent",
                            border:       "1px solid var(--border)",
                            borderRadius: "5px",
                            color:        "var(--muted)",
                            fontSize:     "0.75rem",
                            padding:      "0.25rem 0.75rem",
                            cursor:       "pointer",
                        }}
                        onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
                        onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
                    >
                        Yeni Sohbet
                    </button>
                )}
            </div>
        </div>
    );
}
