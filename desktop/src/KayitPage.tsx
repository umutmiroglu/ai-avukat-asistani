/**
 * KayitPage.tsx — Self-servis kayıt: e-posta + şifre → doğrulama kodu → otomatik giriş.
 * Login sayfasının Daylight Counsel stilini (login-* sınıfları) kullanır.
 */
import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_BASE, useAuth } from "./AuthContext";
import Wordmark from "./components/Wordmark";

type Adim = "form" | "kod";

export default function KayitPage() {
    const { tokenIleGiris } = useAuth();
    const navigate = useNavigate();

    const [adim,       setAdim]       = useState<Adim>("form");
    const [email,      setEmail]      = useState("");
    const [sifre,      setSifre]      = useState("");
    const [sifre2,     setSifre2]     = useState("");
    const [kvkkOnay,   setKvkkOnay]   = useState(false);
    const [davetKodu,  setDavetKodu]  = useState("");
    const [kod,        setKod]        = useState("");
    const [loading,    setLoading]    = useState(false);
    const [error,      setError]      = useState<string | null>(null);

    async function kodGonder(e: FormEvent) {
        e.preventDefault();
        setError(null);
        if (sifre !== sifre2) { setError("Şifreler eşleşmiyor."); return; }
        if (!kvkkOnay) { setError("Devam etmek için aydınlatma metnini onaylayın."); return; }
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/kayit`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email, sifre, davet_kodu: davetKodu }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Kayıt başarısız.");
            }
            setAdim("kod");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    async function dogrula(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/dogrula`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email, kod }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Doğrulama başarısız.");
            }
            const data = (await res.json()) as { token: string; username: string; tier: string };
            await tokenIleGiris(data.token, data.username, data.tier);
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
                    14 gün ücretsiz deneyin — kredi kartı gerekmez
                </p>

                {adim === "form" ? (
                    <form className="login-form" onSubmit={kodGonder}>
                        <div className="login-field">
                            <label className="login-label" htmlFor="dk">Davet Kodu</label>
                            <input
                                id="dk" type="text" value={davetKodu}
                                onChange={e => setDavetKodu(e.target.value.toUpperCase())}
                                placeholder="Size gönderilen kod"
                                required autoFocus
                                style={{ letterSpacing: "0.08em" }}
                                className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="e">E-posta</label>
                            <input
                                id="e" type="email" value={email}
                                onChange={e => setEmail(e.target.value)}
                                placeholder="avukat@buro.av.tr"
                                required autoComplete="email"
                                className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="s1">Şifre</label>
                            <input
                                id="s1" type="password" value={sifre}
                                onChange={e => setSifre(e.target.value)}
                                placeholder="en az 8 karakter" required minLength={8}
                                autoComplete="new-password" className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="s2">Şifre (tekrar)</label>
                            <input
                                id="s2" type="password" value={sifre2}
                                onChange={e => setSifre2(e.target.value)}
                                placeholder="••••••••" required minLength={8}
                                autoComplete="new-password" className="login-input"
                            />
                        </div>
                        <label style={{ display: "flex", gap: "0.5rem", alignItems: "flex-start",
                                        fontSize: "0.78rem", color: "var(--muted)", cursor: "pointer" }}>
                            <input
                                type="checkbox" checked={kvkkOnay}
                                onChange={e => setKvkkOnay(e.target.checked)}
                                style={{ marginTop: "0.15rem" }}
                            />
                            <span>
                                KVKK aydınlatma metnini okudum; kişisel verilerimin belirtilen
                                amaçlarla işlenmesine onay veriyorum.
                            </span>
                        </label>

                        {error && <div className="login-error">{error}</div>}

                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Gönderiliyor…" : "Kod gönder →"}
                        </button>
                    </form>
                ) : (
                    <form className="login-form" onSubmit={dogrula}>
                        <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
                            <strong style={{ color: "var(--text)" }}>{email}</strong> adresine
                            6 haneli doğrulama kodu gönderdik. Spam klasörünü de kontrol edin.
                        </p>
                        <div className="login-field">
                            <label className="login-label" htmlFor="k">Doğrulama kodu</label>
                            <input
                                id="k" type="text" inputMode="numeric" value={kod}
                                onChange={e => setKod(e.target.value)}
                                placeholder="123456" required maxLength={6}
                                autoFocus className="login-input"
                            />
                        </div>

                        {error && <div className="login-error">{error}</div>}

                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Doğrulanıyor…" : "Hesabı oluştur →"}
                        </button>
                        <button
                            type="button" onClick={() => { setAdim("form"); setError(null); }}
                            style={{ background: "transparent", border: "none",
                                     color: "var(--muted)", fontSize: "0.78rem",
                                     cursor: "pointer", textDecoration: "underline" }}
                        >
                            ← Bilgileri düzelt
                        </button>
                    </form>
                )}

                <p className="login-foot">
                    Zaten hesabınız var mı? <Link to="/login" style={{ color: "var(--gold)" }}>Giriş yapın</Link>
                </p>
            </div>
        </div>
    );
}
