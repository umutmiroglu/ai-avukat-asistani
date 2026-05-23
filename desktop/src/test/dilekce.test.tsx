/**
 * dilekce.test.tsx — DilekceSekmesi smoke testleri
 *
 * Mock'lar:
 *   - @tauri-apps/plugin-store  (Tauri Store API)
 *   - AuthContext               (token sağlar)
 *   - LegalTextRenderer         (derin bağımlılıkları engeller)
 *   - AiYenidenYazMenu          (derin bağımlılıkları engeller)
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import DilekceSekmesi from "../DilekceSekmesi";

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
        token:           "test-token",
        username:        "test-user",
        tier:            "solo_pro",
        isAuthenticated: true,
        login:           vi.fn(),
        logout:          vi.fn(),
    })),
    API_BASE: "http://localhost:8080",
}));

// ── Alt bileşen mock'ları ─────────────────────────────────────────────────────
vi.mock("../LegalTextRenderer", () => ({
    default: ({ text }: { text: string }) => <span>{text}</span>,
}));

vi.mock("../AiYenidenYazMenu", () => ({
    default: () => null,
}));

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderDilekce() {
    return render(
        <MemoryRouter>
            <DilekceSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("DilekceSekmesi", () => {
    it("bileşen hatasız render oluyor", () => {
        expect(() => renderDilekce()).not.toThrow();
    });

    it("6 form alanı (textarea) mevcut", () => {
        renderDilekce();
        // ALANLAR sabiti 6 textarea üretir
        const textarealar = screen.getAllByRole("textbox");
        expect(textarealar.length).toBeGreaterThanOrEqual(6);
    });

    it("6 alan label'ı sayfada görünüyor", () => {
        renderDilekce();
        // Label'lar htmlFor olmadan render edilir — getByText ile kontrol
        expect(screen.getByText(/davacı bilgisi/i)).toBeInTheDocument();
        expect(screen.getByText(/davalı bilgisi/i)).toBeInTheDocument();
        expect(screen.getByText(/olay özeti/i)).toBeInTheDocument();
        expect(screen.getByText(/^talep$/i)).toBeInTheDocument();
        expect(screen.getByText(/deliller/i)).toBeInTheDocument();
        expect(screen.getByText(/karşı taraf argümanları/i)).toBeInTheDocument();
    });

    it("'Davayı Gönder' butonu mevcut", () => {
        renderDilekce();
        const btn = screen.getByRole("button", { name: /davayı gönder/i });
        expect(btn).toBeInTheDocument();
    });
});
