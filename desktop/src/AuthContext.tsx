/**
 * AuthContext.tsx — JWT token yönetimi + Tauri Store kalıcı saklama.
 *
 * Token, Tauri Store'da `auth.bin` dosyasında saklanır.
 * Uygulama açıldığında otomatik yüklenir; logout'ta silinir.
 */
import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { load } from "@tauri-apps/plugin-store";

const STORE_FILE = "auth.bin";
const TOKEN_KEY  = "token";
const USER_KEY   = "username";
const TIER_KEY   = "jussi_tier";

export const API_BASE = "https://api.jussi.tr";

interface AuthContextType {
    token:           string | null;
    username:        string | null;
    tier:            string | null;
    isAuthenticated: boolean;
    login:           (username: string, password: string) => Promise<void>;
    logout:          () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
    const [token,    setToken]    = useState<string | null>(null);
    const [username, setUsername] = useState<string | null>(null);
    const [tier,     setTier]     = useState<string | null>(null);
    const [ready,    setReady]    = useState(false);

    // Tauri Store'dan kayıtlı token'ı yükle
    useEffect(() => {
        (async () => {
            try {
                const store = await load(STORE_FILE);
                const savedToken    = await store.get<string>(TOKEN_KEY);
                const savedUsername = await store.get<string>(USER_KEY);
                const savedTier = await store.get<string>(TIER_KEY);
                if (savedToken) {
                    setToken(savedToken);
                    setUsername(savedUsername ?? null);
                    setTier(savedTier ?? null);
                }
            } catch {
                // Henüz store dosyası yok — normal ilk açılış
            } finally {
                setReady(true);
            }
        })();
    }, []);

    async function login(user: string, pass: string): Promise<void> {
        const res = await fetch(`${API_BASE}/api/auth/login`, {
            method:  "POST",
            headers: { "Content-Type": "application/json" },
            body:    JSON.stringify({ username: user, password: pass }),
        });

        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error((err as { detail?: string }).detail ?? "Giriş başarısız.");
        }

        const data = (await res.json()) as { token: string; username: string; tier?: string };
        const tierValue = data.tier ?? "stajyer";
        const store = await load(STORE_FILE);
        await store.set(TOKEN_KEY, data.token);
        await store.set(USER_KEY, data.username);
        await store.set(TIER_KEY, tierValue);
        await store.save();

        setToken(data.token);
        setUsername(data.username);
        setTier(tierValue);
    }

    async function logout(): Promise<void> {
        const store = await load(STORE_FILE);
        await store.delete(TOKEN_KEY);
        await store.delete(USER_KEY);
        await store.delete(TIER_KEY);
        await store.save();

        setToken(null);
        setUsername(null);
        setTier(null);
    }

    // Store yüklenene kadar boş render — beyaz flash önler
    if (!ready) return null;

    return (
        <AuthContext.Provider value={{ token, username, tier, isAuthenticated: !!token, login, logout }}>
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth(): AuthContextType {
    const ctx = useContext(AuthContext);
    if (!ctx) throw new Error("useAuth, AuthProvider içinde kullanılmalı.");
    return ctx;
}
