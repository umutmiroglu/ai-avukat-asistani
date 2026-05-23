/**
 * abonelik.test.tsx — AbonelikSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AbonelikSekmesi from "../AbonelikSekmesi";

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
    vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue({
            ok:   true,
            json: vi.fn().mockResolvedValue({
                username:       "test",
                tier:           "solo_pro",
                aylik_kullanim: 5,
                aylik_limit:    150,
            }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderBileseni() {
    return render(
        <MemoryRouter>
            <AbonelikSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("AbonelikSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("plan isimleri görünüyor: Stajyer, Solo Pro, Büro Standard, Büro Pro", () => {
        renderBileseni();
        expect(screen.getByText(/stajyer/i)).toBeInTheDocument();
        expect(screen.getByText(/solo pro/i)).toBeInTheDocument();
        expect(screen.getByText(/büro standard/i)).toBeInTheDocument();
        expect(screen.getByText(/büro pro/i)).toBeInTheDocument();
    });

    it("Paddle bilgilendirme notu görünüyor", () => {
        renderBileseni();
        expect(screen.getByText(/paddle üzerinden yönetilir/i)).toBeInTheDocument();
    });
});
