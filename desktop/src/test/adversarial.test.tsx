/**
 * adversarial.test.tsx — AdversarialSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdversarialSekmesi from "../AdversarialSekmesi";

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
function renderAdversarial() {
    return render(
        <MemoryRouter>
            <AdversarialSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("AdversarialSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderAdversarial()).not.toThrow();
    });

    it("simülasyon modu seçim butonları mevcut", () => {
        renderAdversarial();
        expect(screen.getByRole("button", { name: /karşı taraf/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /hakim/i })).toBeInTheDocument();
    });

    it("Simülasyonu Başlat butonu mevcut ve form boşken devre dışı", () => {
        renderAdversarial();
        const btn = screen.getByRole("button", { name: /simülasyonu başlat/i });
        expect(btn).toBeInTheDocument();
        expect(btn).toBeDisabled();
    });
});
