/**
 * buro_zeka.test.tsx — BuroZekaSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import BuroZekaSekmesi from "../BuroZekaSekmesi";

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
            json: vi.fn().mockResolvedValue({}),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderBileseni() {
    return render(
        <MemoryRouter>
            <BuroZekaSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("BuroZekaSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("alt sekme butonları mevcut: Büro Metrikleri ve Yapay Zeka Koç Analizi", () => {
        renderBileseni();
        expect(screen.getByRole("button", { name: /büro metrikleri/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /yapay zeka koç analizi/i })).toBeInTheDocument();
    });

    it("Yapay Zeka Koç Analizi sekmesinde başlat butonu mevcut", async () => {
        renderBileseni();
        // AI Koç sekmesine geç
        screen.getByRole("button", { name: /yapay zeka koç analizi/i }).click();
        expect(await screen.findByRole("button", { name: /yapay zeka koç analizi başlat/i })).toBeInTheDocument();
    });
});
