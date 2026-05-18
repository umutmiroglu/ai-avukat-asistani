/**
 * LoginPage.tsx — Midnight Counsel split-screen login.
 * Left: brand panel with grid texture + feature pills (lexchat energy)
 * Right: clean form with blue-focused interactions (emsaldava credibility)
 */
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";

export default function LoginPage() {
    const { login }  = useAuth();
    const navigate   = useNavigate();

    const [username, setUsername] = useState("");
    const [password, setPassword] = useState("");
    const [loading,  setLoading]  = useState(false);
    const [error,    setError]    = useState<string | null>(null);

    async function handleSubmit(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            await login(username, password);
            navigate("/", { replace: true });
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="login-shell">

            {/* ── Left — brand panel ──────────────────────────────────── */}
            <div className="login-brand">
                <div className="login-corner tl" />
                <div className="login-corner tr" />
                <div className="login-corner bl" />
                <div className="login-corner br" />

                <div className="login-brand-content">
                    {/* Scales glyph */}
                    <div className="login-scales">
                        <svg width="52" height="52" viewBox="0 0 52 52" fill="none" style={{ margin: "0 auto", display: "block" }}>
                            <line x1="26" y1="6" x2="26" y2="46" stroke="var(--gold)" strokeWidth="1" strokeOpacity="0.5"/>
                            <line x1="10" y1="14" x2="42" y2="14" stroke="var(--gold)" strokeWidth="1" strokeOpacity="0.5"/>
                            {/* left pan strings */}
                            <line x1="12" y1="14" x2="8"  y2="28" stroke="var(--gold)" strokeWidth="0.8" strokeOpacity="0.4"/>
                            <line x1="12" y1="14" x2="16" y2="28" stroke="var(--gold)" strokeWidth="0.8" strokeOpacity="0.4"/>
                            {/* right pan strings */}
                            <line x1="40" y1="14" x2="36" y2="28" stroke="var(--blue)" strokeWidth="0.8" strokeOpacity="0.4"/>
                            <line x1="40" y1="14" x2="44" y2="28" stroke="var(--blue)" strokeWidth="0.8" strokeOpacity="0.4"/>
                            {/* pans */}
                            <path d="M6 28 Q12 33 18 28"  stroke="var(--gold)" strokeWidth="1.4" fill="none" strokeOpacity="0.65"/>
                            <path d="M34 28 Q40 33 46 28" stroke="var(--blue)" strokeWidth="1.4" fill="none" strokeOpacity="0.65"/>
                            {/* base */}
                            <line x1="18" y1="46" x2="34" y2="46" stroke="var(--text-2)" strokeWidth="1.2" strokeOpacity="0.35"/>
                            <circle cx="26" cy="6" r="2" fill="var(--gold)" fillOpacity="0.6"/>
                        </svg>
                    </div>

                    <div className="login-brand-name">
                        <span>J</span>USSI
                    </div>

                    <div className="login-brand-divider" />

                    <div className="login-brand-tagline">
                        Türk hukukuna özel<br />
                        çok-ajan AI hukuk asistanı
                    </div>

                    {/* Feature pills — lexchat style */}
                    <div className="login-pills">
                        <div className="login-pill">
                            <span className="login-pill-dot" style={{ background: "var(--gold)" }} />
                            Adversarial 4 fazlı dossier üretimi
                        </div>
                        <div className="login-pill">
                            <span className="login-pill-dot" />
                            Yargıtay · Danıştay emsal arama
                        </div>
                        <div className="login-pill">
                            <span className="login-pill-dot" style={{ background: "var(--gold)" }} />
                            ChromaDB mevzuat RAG + yargi-mcp
                        </div>
                    </div>
                </div>

                <div className="login-brand-footer">
                    Jussi · AI Destekli Hukuk Platformu
                </div>
            </div>

            {/* ── Right — form panel ──────────────────────────────────── */}
            <div className="login-form-panel">
                <div className="login-form-card">
                    <p className="login-form-eyebrow">Güvenli Giriş</p>
                    <h1 className="login-form-title">Hesabınıza girin</h1>
                    <p className="login-form-subtitle">Sisteme erişmek için kimlik doğrulama gereklidir.</p>

                    <form onSubmit={handleSubmit}>
                        <div style={{ marginBottom: "1rem" }}>
                            <label className="login-label" htmlFor="u">Kullanıcı Adı</label>
                            <input
                                id="u"
                                type="text"
                                value={username}
                                onChange={e => setUsername(e.target.value)}
                                placeholder="kullanıcı adı"
                                required
                                autoFocus
                                autoComplete="username"
                                className="login-input"
                            />
                        </div>

                        <div>
                            <label className="login-label" htmlFor="p">Şifre</label>
                            <input
                                id="p"
                                type="password"
                                value={password}
                                onChange={e => setPassword(e.target.value)}
                                placeholder="••••••••"
                                required
                                autoComplete="current-password"
                                className="login-input"
                            />
                        </div>

                        {error && <div className="login-error">{error}</div>}

                        <button
                            type="submit"
                            disabled={loading}
                            className="login-submit-btn"
                        >
                            {loading ? "Doğrulanıyor…" : "Giriş Yap →"}
                        </button>
                    </form>

                    <div className="login-divider-row">
                        <span>Jussi v2.0</span>
                    </div>

                    {/* Legal disclaimer */}
                    <p style={{
                        fontSize:   "0.68rem",
                        color:      "var(--muted)",
                        lineHeight: 1.7,
                        fontStyle:  "italic",
                        fontFamily: "var(--font-display)",
                    }}>
                        Bu sistem hukuki tavsiye sunmaz. Tüm çıktılar taslak
                        niteliğindedir ve bir avukat tarafından denetlenmelidir.
                    </p>
                </div>
            </div>
        </div>
    );
}
