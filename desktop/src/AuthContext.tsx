/**
 * AuthContext.tsx — JWT token yönetimi + Tauri Store kalıcı saklama.
 *
 * Token, Tauri Store'da `auth.bin` dosyasında saklanır.
 * Uygulama açıldığında otomatik yüklenir; logout'ta silinir.
 */
import { createContext, useContext, useEffect, useState, ReactNode } from "react";

const STORE_FILE = "auth.bin";
const TOKEN_KEY  = "token";
const USER_KEY   = "username";
const TIER_KEY   = "jussi_tier";

const isTauri = typeof window !== "undefined" && !!(window as unknown as Record<string, unknown>).__TAURI_INTERNALS__;

async function storeGet(key: string): Promise<string | null> {
    if (isTauri) {
        const { load } = await import("@tauri-apps/plugin-store");
        const store = await load(STORE_FILE);
        return (await store.get<string>(key)) ?? null;
    }
    return localStorage.getItem(key);
}

async function storeSet(key: string, value: string): Promise<void> {
    if (isTauri) {
        const { load } = await import("@tauri-apps/plugin-store");
        const store = await load(STORE_FILE);
        await store.set(key, value);
        await store.save();
    } else {
        localStorage.setItem(key, value);
    }
}

async function storeDel(key: string): Promise<void> {
    if (isTauri) {
        const { load } = await import("@tauri-apps/plugin-store");
        const store = await load(STORE_FILE);
        await store.delete(key);
        await store.save();
    } else {
        localStorage.removeItem(key);
    }
}

export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined)
    ?? (import.meta.env.DEV ? "http://localhost:8080" : "https://api.jussi.tr");

interface AuthContextType {
    token:           string | null;
    username:        string | null;
    tier:            string | null;
    isAuthenticated: boolean;
    login:           (username: string, password: string) => Promise<void>;
    logout:          () => Promise<void>;
    tokenIleGiris:   (token: string, username: string, tier: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
    const [token,    setToken]    = useState<string | null>(null);
    const [username, setUsername] = useState<string | null>(null);
    const [tier,     setTier]     = useState<string | null>(null);
    const [ready,    setReady]    = useState(false);

    // Store'dan kayıtlı token'ı yükle
    useEffect(() => {
        (async () => {
            try {
                const savedToken    = await storeGet(TOKEN_KEY);
                const savedUsername = await storeGet(USER_KEY);
                const savedTier     = await storeGet(TIER_KEY);
                if (savedToken) {
                    setToken(savedToken);
                    setUsername(savedUsername);
                    setTier(savedTier);
                }
            } catch {
                // normal ilk açılış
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
        await storeSet(TOKEN_KEY, data.token);
        await storeSet(USER_KEY, data.username);
        await storeSet(TIER_KEY, tierValue);

        setToken(data.token);
        setUsername(data.username);
        setTier(tierValue);
    }

    async function logout(): Promise<void> {
        await storeDel(TOKEN_KEY);
        await storeDel(USER_KEY);
        await storeDel(TIER_KEY);

        setToken(null);
        setUsername(null);
        setTier(null);
    }

    async function tokenIleGiris(t: string, user: string, tierValue: string): Promise<void> {
        await storeSet(TOKEN_KEY, t);
        await storeSet(USER_KEY, user);
        await storeSet(TIER_KEY, tierValue);
        setToken(t);
        setUsername(user);
        setTier(tierValue);
    }

    // Store yüklenene kadar boş render — beyaz flash önler
    if (!ready) return null;

    return (
        <AuthContext.Provider value={{ token, username, tier, isAuthenticated: !!token, login, logout, tokenIleGiris }}>
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth(): AuthContextType {
    const ctx = useContext(AuthContext);
    if (!ctx) throw new Error("useAuth, AuthProvider içinde kullanılmalı.");
    return ctx;
}
