/**
 * LoginPage.tsx — Jussi giriş ekranı.
 * Kullanıcı adı + şifre ile API'ye bağlanır, token Tauri Store'a yazılır.
 */
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";

export default function LoginPage() {
    const { login } = useAuth();
    const navigate  = useNavigate();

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
        <div style={{
            minHeight:      "100vh",
            display:        "flex",
            alignItems:     "center",
            justifyContent: "center",
            background:     "var(--bg)",
            padding:        "1.5rem",
        }}>
            <div style={{
                width:        "100%",
                maxWidth:     "380px",
                background:   "var(--surface)",
                border:       "1px solid var(--border)",
                borderRadius: "12px",
                padding:      "2.5rem 2rem",
            }}>
                {/* Logo / Başlık */}
                <div style={{ textAlign: "center", marginBottom: "2rem" }}>
                    <div style={{
                        fontSize:     "2rem",
                        fontWeight:   700,
                        color:        "var(--gold)",
                        letterSpacing: "0.05em",
                        fontFamily:   "Georgia, serif",
                    }}>
                        Jussi
                    </div>
                    <div style={{
                        fontSize:  "0.8rem",
                        color:     "var(--muted)",
                        marginTop: "0.25rem",
                    }}>
                        Yapay Zeka Hukuk Asistanı
                    </div>
                </div>

                <form onSubmit={handleSubmit}>
                    {/* Kullanıcı adı */}
                    <label style={labelStyle}>Kullanıcı Adı</label>
                    <input
                        type="text"
                        value={username}
                        onChange={e => setUsername(e.target.value)}
                        placeholder="jussi"
                        required
                        autoFocus
                        autoComplete="username"
                        style={inputStyle}
                    />

                    {/* Şifre */}
                    <label style={{ ...labelStyle, marginTop: "1rem" }}>Şifre</label>
                    <input
                        type="password"
                        value={password}
                        onChange={e => setPassword(e.target.value)}
                        placeholder="••••••••"
                        required
                        autoComplete="current-password"
                        style={inputStyle}
                    />

                    {/* Hata mesajı */}
                    {error && (
                        <div style={{
                            marginTop:    "1rem",
                            padding:      "0.65rem 0.875rem",
                            background:   "#3a1515",
                            border:       "1px solid #6b2020",
                            borderRadius: "6px",
                            color:        "#f08080",
                            fontSize:     "0.85rem",
                        }}>
                            {error}
                        </div>
                    )}

                    {/* Giriş butonu */}
                    <button
                        type="submit"
                        disabled={loading}
                        style={{
                            marginTop:     "1.5rem",
                            width:         "100%",
                            padding:       "0.75rem",
                            background:    loading ? "var(--border)" : "var(--gold)",
                            color:         loading ? "var(--muted)" : "#0f1117",
                            border:        "none",
                            borderRadius:  "6px",
                            fontSize:      "0.95rem",
                            fontWeight:    600,
                            cursor:        loading ? "not-allowed" : "pointer",
                            fontFamily:    "Georgia, serif",
                            letterSpacing: "0.03em",
                            transition:    "background 0.15s",
                        }}
                        onMouseEnter={e => {
                            if (!loading) (e.target as HTMLButtonElement).style.background = "var(--gold-hover)";
                        }}
                        onMouseLeave={e => {
                            if (!loading) (e.target as HTMLButtonElement).style.background = "var(--gold)";
                        }}
                    >
                        {loading ? "Giriş yapılıyor…" : "Giriş Yap"}
                    </button>
                </form>
            </div>
        </div>
    );
}

const labelStyle: React.CSSProperties = {
    display:    "block",
    fontSize:   "0.8rem",
    color:      "var(--muted)",
    marginBottom: "0.35rem",
    letterSpacing: "0.04em",
    textTransform: "uppercase",
};

const inputStyle: React.CSSProperties = {
    width:        "100%",
    padding:      "0.65rem 0.875rem",
    background:   "#0f1117",
    border:       "1px solid var(--border)",
    borderRadius: "6px",
    color:        "var(--text)",
    fontSize:     "0.95rem",
    fontFamily:   "Georgia, serif",
    outline:      "none",
};
