/**
 * arbkoc.test.tsx — ArabuluculukKocSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import ArabuluculukKocSekmesi from "../ArabuluculukKocSekmesi";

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
function renderArbKoc() {
    return render(
        <MemoryRouter>
            <ArabuluculukKocSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("ArabuluculukKocSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderArbKoc()).not.toThrow();
    });

    it("Hazırlık, Simülasyon ve Strateji Raporu sekme butonları mevcut", () => {
        renderArbKoc();
        expect(screen.getByRole("button", { name: /hazırlık/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /simülasyon/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /strateji raporu/i })).toBeInTheDocument();
    });

    it("BATNA/ZOPA Hesapla butonu başlangıçta devre dışı", () => {
        renderArbKoc();
        const btn = screen.getByRole("button", { name: /batna.*zopa.*hesapla/i });
        expect(btn).toBeInTheDocument();
        expect(btn).toBeDisabled();
    });
});
