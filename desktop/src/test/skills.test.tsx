/**
 * skills.test.tsx — SkillsSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import SkillsSekmesi from "../SkillsSekmesi";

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
function renderSkills() {
    return render(
        <MemoryRouter>
            <SkillsSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("SkillsSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderSkills()).not.toThrow();
    });

    it("Beceri Kütüphanesi başlığı ve Yeni Beceri butonu mevcut", () => {
        renderSkills();
        expect(screen.getByText(/beceri kütüphanesi/i)).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /\+ yeni beceri/i })).toBeInTheDocument();
    });

    it("skill listesini almak için fetch çağrısı yapılıyor", () => {
        renderSkills();
        expect(fetch).toHaveBeenCalledWith(
            expect.stringContaining("/api/skills"),
            expect.any(Object)
        );
    });
});
