/**
 * dava_dna.test.tsx — DavaDnaSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import DavaDnaSekmesi from "../DavaDnaSekmesi";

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
            json: vi.fn().mockResolvedValue({ davalar: [] }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderBileseni() {
    return render(
        <MemoryRouter>
            <DavaDnaSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("DavaDnaSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("Dava DNA Haritası başlık metni görünüyor", () => {
        renderBileseni();
        expect(screen.getByText(/dava dna haritası/i)).toBeInTheDocument();
    });

    it("Yeni Analiz ve Kayıtlı mod butonları mevcut", () => {
        renderBileseni();
        expect(screen.getByRole("button", { name: /yeni analiz/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /kayıtlı/i })).toBeInTheDocument();
    });
});
