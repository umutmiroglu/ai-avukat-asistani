/**
 * SifreSifirlaPage.tsx — Şifre sıfırlama: e-posta → kod + yeni şifre.
 */
import { FormEvent, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_BASE } from "./AuthContext";
import Wordmark from "./components/Wordmark";

type Adim = "istek" | "kod";

export default function SifreSifirlaPage() {
    const navigate = useNavigate();

    const [adim,      setAdim]      = useState<Adim>("istek");
    const [email,     setEmail]     = useState("");
    const [kod,       setKod]       = useState("");
    const [yeniSifre, setYeniSifre] = useState("");
    const [loading,   setLoading]   = useState(false);
    const [error,     setError]     = useState<string | null>(null);
    const [mesaj,     setMesaj]     = useState<string | null>(null);
    const yonlendirRef = useRef<ReturnType<typeof setTimeout> | null>(null);

    // Başarı sonrası yönlendirme zamanlayıcısını unmount'ta temizle
    useEffect(() => () => {
        if (yonlendirRef.current) clearTimeout(yonlendirRef.current);
    }, []);

    async function istekGonder(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/sifre-sifirla-istek`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "İstek başarısız.");
            }
            setAdim("kod");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Bağlantı hatası.");
        } finally {
            setLoading(false);
        }
    }

    async function sifirla(e: FormEvent) {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const res = await fetch(`${API_BASE}/api/auth/sifre-sifirla`, {
                method:  "POST",
                headers: { "Content-Type": "application/json" },
                body:    JSON.stringify({ email, kod, yeni_sifre: yeniSifre }),
            });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error((err as { detail?: string }).detail ?? "Sıfırlama başarısız.");
            }
            setMesaj("Şifreniz güncellendi. Giriş sayfasına yönlendiriliyorsunuz…");
            yonlendirRef.current = setTimeout(() => navigate("/login", { replace: true }), 1500);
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
                <p className="login-tagline">Şifre sıfırlama</p>

                {adim === "istek" ? (
                    <form className="login-form" onSubmit={istekGonder}>
                        <div className="login-field">
                            <label className="login-label" htmlFor="e">E-posta</label>
                            <input
                                id="e" type="email" value={email}
                                onChange={e => setEmail(e.target.value)}
                                placeholder="kayıtlı e-posta adresiniz"
                                required autoFocus autoComplete="email"
                                className="login-input"
                            />
                        </div>
                        {error && <div className="login-error">{error}</div>}
                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Gönderiliyor…" : "Sıfırlama kodu gönder →"}
                        </button>
                    </form>
                ) : (
                    <form className="login-form" onSubmit={sifirla}>
                        <div className="login-field">
                            <label className="login-label" htmlFor="k">Doğrulama kodu</label>
                            <input
                                id="k" type="text" inputMode="numeric" value={kod}
                                onChange={e => setKod(e.target.value)}
                                placeholder="123456" required maxLength={6}
                                autoFocus className="login-input"
                            />
                        </div>
                        <div className="login-field">
                            <label className="login-label" htmlFor="y">Yeni şifre</label>
                            <input
                                id="y" type="password" value={yeniSifre}
                                onChange={e => setYeniSifre(e.target.value)}
                                placeholder="en az 8 karakter" required minLength={8}
                                autoComplete="new-password" className="login-input"
                            />
                        </div>
                        {error && <div className="login-error">{error}</div>}
                        {mesaj && <div style={{ color: "var(--success)", fontSize: "0.82rem" }}>{mesaj}</div>}
                        <button type="submit" disabled={loading} className="login-submit-btn">
                            {loading ? "Güncelleniyor…" : "Şifreyi güncelle →"}
                        </button>
                    </form>
                )}

                <p className="login-foot">
                    <Link to="/login" style={{ color: "var(--gold)" }}>← Girişe dön</Link>
                </p>
            </div>
        </div>
    );
}
