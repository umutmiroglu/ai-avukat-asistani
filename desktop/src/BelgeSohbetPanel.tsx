/**
 * BelgeSohbetPanel.tsx — B11: Belge bazlı RAG sohbet paneli.
 *
 * Açık belge → ChromaDB'den ilgili chunk'lar → LLM yanıtı.
 * Asistan yanıtları LegalTextRenderer ile gösterilir.
 */
import { useState, useRef, useEffect } from "react";
import { useAuth, API_BASE } from "./AuthContext";
import LegalTextRenderer from "./LegalTextRenderer";

interface Mesaj { rol: "user" | "assistant"; icerik: string }

interface Belge {
    id: string;
    dosya_adi: string;
    dosya_boyutu: number;
    yuklenme_tarihi: string;
}

interface Props {
    davaId: string;
    belge:  Belge;
    onKapat: () => void;
}

export default function BelgeSohbetPanel({ davaId, belge, onKapat }: Props) {
    const { token } = useAuth();
    const [mesajlar,   setMesajlar]   = useState<Mesaj[]>([]);
    const [giriş,      setGiris]      = useState("");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata,       setHata]       = useState<string | null>(null);

    const listRef  = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);

    useEffect(() => {
        listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
    }, [mesajlar, yukleniyor]);

    useEffect(() => { inputRef.current?.focus(); }, []);

    async function gonder() {
        const soru = giriş.trim();
        if (!soru || yukleniyor) return;

        const yeniMesajlar: Mesaj[] = [...mesajlar, { rol: "user", icerik: soru }];
        setMesajlar(yeniMesajlar);
        setGiris("");
        setYukleniyor(true);
        setHata(null);

        try {
            const res = await fetch(
                `${API_BASE}/api/kasam/${davaId}/belge/${belge.id}/soru`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
                    body: JSON.stringify({
                        soru,
                        mesajlar: yeniMesajlar.slice(0, -1), // geçmiş (son kullanıcı hariç)
                    }),
                }
            );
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

    function klavye(e: React.KeyboardEvent<HTMLTextAreaElement>) {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); gonder(); }
    }

    return (
        <div style={{
            background: "var(--bg)",
            border: "1px solid rgba(201,168,76,0.3)",
            borderTop: "none",
            borderRadius: "0 0 8px 8px",
            display: "flex",
            flexDirection: "column",
            height: "420px",
        }}>
            {/* Başlık */}
            <div style={{
                display: "flex", justifyContent: "space-between", alignItems: "center",
                padding: "0.65rem 1rem",
                borderBottom: "1px solid var(--border)",
                background: "var(--surface)",
            }}>
                <div>
                    <span style={{ fontSize: "0.78rem", color: "var(--gold)", letterSpacing: "0.06em", textTransform: "uppercase" }}>
                        Belge Sohbeti
                    </span>
                    <p style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: "0.1rem" }}>
                        📄 {belge.dosya_adi}
                    </p>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                    {mesajlar.length > 0 && (
                        <button
                            onClick={() => setMesajlar([])}
                            style={{ background: "transparent", border: "1px solid var(--border)", borderRadius: "4px", color: "var(--muted)", fontSize: "0.72rem", padding: "0.2rem 0.55rem", cursor: "pointer" }}
                        >
                            Temizle
                        </button>
                    )}
                    <button
                        onClick={onKapat}
                        style={{ background: "transparent", border: "none", color: "var(--muted)", fontSize: "1.1rem", cursor: "pointer", lineHeight: 1 }}
                        title="Kapat"
                    >
                        ×
                    </button>
                </div>
            </div>

            {/* Mesaj listesi */}
            <div
                ref={listRef}
                style={{
                    flex: 1, overflowY: "auto", padding: "0.875rem 1rem",
                    display: "flex", flexDirection: "column", gap: "0.75rem",
                }}
            >
                {mesajlar.length === 0 && !yukleniyor && (
                    <div style={{ textAlign: "center", marginTop: "2rem" }}>
                        <p style={{ fontSize: "1.3rem", marginBottom: "0.5rem" }}>💬</p>
                        <p style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                            Bu belge hakkında sorularınızı sorun.
                        </p>
                        <p style={{ fontSize: "0.75rem", color: "var(--muted)", marginTop: "0.3rem", opacity: 0.7 }}>
                            Örn: "Bilirkişi kusur oranını kime vermiş?" · "İmzalayanlar kimler?"
                        </p>
                    </div>
                )}

                {mesajlar.map((m, i) => (
                    <div key={i} style={{ display: "flex", justifyContent: m.rol === "user" ? "flex-end" : "flex-start" }}>
                        <div style={{
                            maxWidth: "88%",
                            padding: "0.6rem 0.875rem",
                            borderRadius: m.rol === "user" ? "10px 10px 3px 10px" : "10px 10px 10px 3px",
                            background: m.rol === "user" ? "rgba(201,168,76,0.12)" : "var(--surface)",
                            border: m.rol === "user" ? "1px solid rgba(201,168,76,0.25)" : "1px solid var(--border)",
                        }}>
                            {m.rol === "user" ? (
                                <span style={{ fontSize: "0.82rem", color: "var(--text)", whiteSpace: "pre-wrap", fontFamily: "Georgia, serif", lineHeight: 1.6 }}>
                                    {m.icerik}
                                </span>
                            ) : (
                                <LegalTextRenderer text={m.icerik} />
                            )}
                        </div>
                    </div>
                ))}

                {yukleniyor && (
                    <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                        <div style={{
                            width: "22px", height: "22px",
                            border: "2px solid var(--border)", borderTop: "2px solid var(--gold)",
                            borderRadius: "50%", animation: "jussi-spin 0.9s linear infinite", flexShrink: 0,
                        }} />
                        <style>{`@keyframes jussi-spin { to { transform: rotate(360deg); } }`}</style>
                        <span style={{ fontSize: "0.78rem", color: "var(--muted)" }}>Belgeden yanıt aranıyor…</span>
                    </div>
                )}

                {hata && (
                    <div style={{ padding: "0.5rem 0.75rem", background: "#3a1515", border: "1px solid #6b2020", borderRadius: "5px", color: "#f08080", fontSize: "0.78rem" }}>
                        {hata}
                    </div>
                )}
            </div>

            {/* Giriş */}
            <div style={{ padding: "0.75rem 1rem", borderTop: "1px solid var(--border)", display: "flex", gap: "0.5rem", alignItems: "flex-end" }}>
                <textarea
                    ref={inputRef}
                    rows={2}
                    value={giriş}
                    onChange={e => setGiris(e.target.value)}
                    onKeyDown={klavye}
                    placeholder="Sorunuzu yazın… (Enter: gönder)"
                    disabled={yukleniyor}
                    style={{
                        flex: 1, padding: "0.55rem 0.75rem",
                        background: "#0f1117", border: "1px solid var(--border)",
                        borderRadius: "6px", color: "var(--text)",
                        fontSize: "0.82rem", fontFamily: "Georgia, serif",
                        resize: "none", outline: "none", lineHeight: 1.5,
                        opacity: yukleniyor ? 0.6 : 1,
                    }}
                />
                <button
                    onClick={gonder}
                    disabled={!giriş.trim() || yukleniyor}
                    style={{
                        padding: "0.55rem 1rem", background: "var(--gold)", color: "#0f1117",
                        border: "none", borderRadius: "6px", fontSize: "0.82rem", fontWeight: 600,
                        cursor: !giriş.trim() || yukleniyor ? "not-allowed" : "pointer",
                        opacity: !giriş.trim() || yukleniyor ? 0.4 : 1,
                        whiteSpace: "nowrap", alignSelf: "flex-end",
                    }}
                >
                    Sor
                </button>
            </div>
        </div>
    );
}
