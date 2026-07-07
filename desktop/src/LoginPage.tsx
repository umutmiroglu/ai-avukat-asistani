/**
 * LoginPage.tsx — Daylight Counsel · merkezî tek kolon login.
 * Logo + tek satır tagline + form, sıkı dikey ritim. Çelik Grisi palet.
 */
import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";
import Wordmark from "./components/Wordmark";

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
        <div className="login-shell">
            <div className="login-card">
                <Wordmark className="login-mark" />
                <p className="login-tagline">
                    Türk hukukuna özel çok ajanlı yapay zeka hukuk asistanı
                </p>

                <form className="login-form" onSubmit={handleSubmit}>
                    <div className="login-field">
                        <label className="login-label" htmlFor="u">E-posta veya kullanıcı adı</label>
                        <input
                            id="u"
                            type="text"
                            value={username}
                            onChange={e => setUsername(e.target.value)}
                            placeholder="e-posta veya kullanıcı adınız"
                            required
                            autoFocus
                            autoComplete="username"
                            className="login-input"
                        />
                    </div>

                    <div className="login-field">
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

                    <div style={{ textAlign: "right", marginTop: "-0.5rem" }}>
                        <Link to="/sifre-sifirla" style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
                            Şifremi unuttum
                        </Link>
                    </div>

                    {error && <div className="login-error">{error}</div>}

                    <button type="submit" disabled={loading} className="login-submit-btn">
                        {loading ? "Doğrulanıyor…" : "Giriş yap →"}
                    </button>
                </form>

                <p style={{ fontSize: "0.8rem", color: "var(--muted)", textAlign: "center", marginTop: "0.75rem" }}>
                    Hesabınız yok mu?{" "}
                    <Link to="/kayit" style={{ color: "var(--gold)" }}>14 gün ücretsiz deneyin</Link>
                </p>

                <p className="login-foot">
                    Bu sistem hukuki tavsiye sunmaz. Tüm çıktılar taslak niteliğindedir
                    ve bir avukat tarafından denetlenmelidir.
                </p>
                <div className="login-version">Jussi v2.0</div>
            </div>
        </div>
    );
}
