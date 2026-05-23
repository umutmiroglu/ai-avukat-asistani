/**
 * celiski.test.tsx — CeliskiSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import CeliskiSekmesi from "../CeliskiSekmesi";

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
function renderCeliski() {
    return render(
        <MemoryRouter>
            <CeliskiSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("CeliskiSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderCeliski()).not.toThrow();
    });

    it("Çelişki Tespiti başlığı mevcut", () => {
        renderCeliski();
        expect(screen.getByText(/çelişki tespiti/i)).toBeInTheDocument();
    });

    it("belge ekleme butonu mevcut ve görünür", () => {
        renderCeliski();
        const btn = screen.getByRole("button", { name: /belge ekle/i });
        expect(btn).toBeInTheDocument();
    });
});
