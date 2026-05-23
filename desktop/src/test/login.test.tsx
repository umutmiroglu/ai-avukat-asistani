/**
 * login.test.tsx — LoginPage smoke testleri
 *
 * Mock'lar:
 *   - @tauri-apps/plugin-store  (Tauri Store API)
 *   - AuthContext               (login/logout/isAuthenticated)
 *   - react-router-dom useNavigate
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import LoginPage from "../LoginPage";

// ── Tauri plugin-store mock ───────────────────────────────────────────────────
vi.mock("@tauri-apps/plugin-store", () => ({
    load: vi.fn().mockResolvedValue({
        get:    vi.fn().mockResolvedValue(null),
        set:    vi.fn().mockResolvedValue(undefined),
        delete: vi.fn().mockResolvedValue(undefined),
        save:   vi.fn().mockResolvedValue(undefined),
    }),
}));

// ── AuthContext mock ──────────────────────────────────────────────────────────
vi.mock("../AuthContext", () => ({
    useAuth: vi.fn(() => ({
        token:           null,
        username:        null,
        tier:            null,
        isAuthenticated: false,
        login:           vi.fn(),
        logout:          vi.fn(),
    })),
    API_BASE: "http://localhost:8080",
}));

// ── useNavigate mock ──────────────────────────────────────────────────────────
const mockNavigate = vi.fn();
vi.mock("react-router-dom", async (importOriginal) => {
    const actual = await importOriginal<typeof import("react-router-dom")>();
    return {
        ...actual,
        useNavigate: () => mockNavigate,
    };
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderLoginPage() {
    return render(
        <MemoryRouter>
            <LoginPage />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("LoginPage", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderLoginPage()).not.toThrow();
    });

    it("kullanıcı adı ve şifre input'ları mevcut", () => {
        renderLoginPage();
        expect(screen.getByLabelText(/kullanıcı adı/i)).toBeInTheDocument();
        expect(screen.getByLabelText(/şifre/i)).toBeInTheDocument();
    });

    it("giriş butonu mevcut ve etkin", () => {
        renderLoginPage();
        const btn = screen.getByRole("button", { name: /giriş yap/i });
        expect(btn).toBeInTheDocument();
        expect(btn).not.toBeDisabled();
    });
});
