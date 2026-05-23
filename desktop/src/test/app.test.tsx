/**
 * app.test.tsx — App smoke testleri
 *
 * Mock'lar:
 *   - @tauri-apps/plugin-store  (Tauri Store API — AuthContext kullanır)
 *   - Dashboard                 (ağır bağımlılıkları engeller)
 *   - LoginPage                 (ağır bağımlılıkları engeller)
 */
import { render, screen } from "@testing-library/react";
import App from "../App";

// ── Tauri plugin-store mock ───────────────────────────────────────────────────
vi.mock("@tauri-apps/plugin-store", () => ({
    load: vi.fn().mockResolvedValue({
        get:    vi.fn().mockResolvedValue(null),
        set:    vi.fn().mockResolvedValue(undefined),
        delete: vi.fn().mockResolvedValue(undefined),
        save:   vi.fn().mockResolvedValue(undefined),
    }),
}));

// ── Ağır sekme bileşenlerini stub'la ─────────────────────────────────────────
vi.mock("../Dashboard", () => ({
    default: () => <div data-testid="dashboard">Dashboard</div>,
}));

vi.mock("../LoginPage", () => ({
    default: () => <div data-testid="login-page">Giriş Sayfası</div>,
}));

// ── Testler ───────────────────────────────────────────────────────────────────

describe("App", () => {
    it("App bileşeni hatasız render oluyor", () => {
        expect(() => render(<App />)).not.toThrow();
    });

    it("MemoryRouter context'inde çalışıyor — login veya dashboard görünür", async () => {
        const { findByTestId } = render(<App />);
        // Token yoksa login, varsa dashboard — ikisi de kabul edilir
        const el = await findByTestId(/login-page|dashboard/);
        expect(el).toBeInTheDocument();
    });
});
