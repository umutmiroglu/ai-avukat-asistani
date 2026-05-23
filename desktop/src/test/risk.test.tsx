/**
 * risk.test.tsx — RiskSkoruSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import RiskSkoruSekmesi from "../RiskSkoruSekmesi";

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
function renderRisk() {
    return render(
        <MemoryRouter>
            <RiskSkoruSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("RiskSkoruSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderRisk()).not.toThrow();
    });

    it("Sözleşme Risk Analizi başlığı mevcut", () => {
        renderRisk();
        expect(screen.getByText(/sözleşme risk analizi/i)).toBeInTheDocument();
    });

    it("Analiz Başlat butonu mevcut ve başlangıçta devre dışı", () => {
        renderRisk();
        const btn = screen.getByRole("button", { name: /analiz başlat/i });
        expect(btn).toBeInTheDocument();
        expect(btn).toBeDisabled();
    });
});
