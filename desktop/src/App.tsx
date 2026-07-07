import { MemoryRouter, BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext";
import { ThemeProvider } from "./ThemeContext";
import LoginPage  from "./LoginPage";
import KayitPage  from "./KayitPage";
import SifreSifirlaPage from "./SifreSifirlaPage";
import Dashboard  from "./Dashboard";
import type { ReactNode } from "react";

const isTauri = typeof window !== "undefined"
    && !!(window as unknown as Record<string, unknown>).__TAURI_INTERNALS__;
// Web production build'de Vite base ("/app/") router basename olur; dev/test'te "/"
const basename = import.meta.env.BASE_URL.replace(/\/$/, "") || "/";

function ProtectedRoute({ children }: { children: ReactNode }) {
    const { isAuthenticated } = useAuth();
    return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
}

function AppRoutes() {
    const { isAuthenticated } = useAuth();
    return (
        <Routes>
            <Route
                path="/login"
                element={isAuthenticated ? <Navigate to="/" replace /> : <LoginPage />}
            />
            <Route
                path="/kayit"
                element={isAuthenticated ? <Navigate to="/" replace /> : <KayitPage />}
            />
            <Route
                path="/sifre-sifirla"
                element={isAuthenticated ? <Navigate to="/" replace /> : <SifreSifirlaPage />}
            />
            <Route
                path="/"
                element={
                    <ProtectedRoute>
                        <Dashboard />
                    </ProtectedRoute>
                }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
    );
}

export default function App() {
    return (
        <ThemeProvider>
            <AuthProvider>
                {isTauri ? (
                    <MemoryRouter initialEntries={["/"]}>
                        <AppRoutes />
                    </MemoryRouter>
                ) : (
                    <BrowserRouter basename={basename}>
                        <AppRoutes />
                    </BrowserRouter>
                )}
            </AuthProvider>
        </ThemeProvider>
    );
}
