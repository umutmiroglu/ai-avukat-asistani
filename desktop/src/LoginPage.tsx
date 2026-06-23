/**
 * LoginPage.tsx — Daylight Counsel · merkezî tek kolon login.
 * Logo + tek satır tagline + form, sıkı dikey ritim. Çelik Grisi palet.
 */
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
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
                    Türk hukukuna özel çok ajanlı yapay zekâ hukuk asistanı
                </p>

                <form className="login-form" onSubmit={handleSubmit}>
                    <div className="login-field">
                        <label className="login-label" htmlFor="u">Kullanıcı adı</label>
                        <input
                            id="u"
                            type="text"
                            value={username}
                            onChange={e => setUsername(e.target.value)}
                            placeholder="kullanıcı adınız"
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

                    {error && <div className="login-error">{error}</div>}

                    <button type="submit" disabled={loading} className="login-submit-btn">
                        {loading ? "Doğrulanıyor…" : "Giriş yap →"}
                    </button>
                </form>

                <p className="login-foot">
                    Bu sistem hukuki tavsiye sunmaz. Tüm çıktılar taslak niteliğindedir
                    ve bir avukat tarafından denetlenmelidir.
                </p>
                <div className="login-version">Jussi v2.0</div>
            </div>
        </div>
    );
}
