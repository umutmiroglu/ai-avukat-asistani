/**
 * kazanma.test.tsx — KazanmaSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import KazanmaSekmesi from "../KazanmaSekmesi";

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
        username:        "test",
        tier:            "solo_pro",
        isAuthenticated: true,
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

// ── fetch mock ────────────────────────────────────────────────────────────────
beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
        ok:   true,
        json: vi.fn().mockResolvedValue([]),
    }));
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderKazanma() {
    return render(
        <MemoryRouter>
            <KazanmaSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("KazanmaSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderKazanma()).not.toThrow();
    });

    it("Analiz ve Geçmiş sekme butonları mevcut", () => {
        renderKazanma();
        // "Analiz" sekme butonu — emoji→Ikon göçünden sonra textContent SVG içerir, /analiz/i ile bul
        const analizSekme = screen.getAllByRole("button", { name: /analiz/i })
            .find(btn => /analiz/i.test(btn.textContent ?? ""));
        expect(analizSekme).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /geçmiş/i })).toBeInTheDocument();
    });

    it("Kazanma Analizi Yap butonu mevcut ve dava özeti boşken devre dışı", () => {
        renderKazanma();
        const btn = screen.getByRole("button", { name: /kazanma analizi yap/i });
        expect(btn).toBeInTheDocument();
        expect(btn).toBeDisabled();
    });
});
