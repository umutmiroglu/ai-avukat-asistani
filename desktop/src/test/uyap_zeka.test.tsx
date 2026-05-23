/**
 * uyap_zeka.test.tsx — UyapZekaSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import UyapZekaSekmesi from "../UyapZekaSekmesi";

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
            json: vi.fn().mockResolvedValue({ aktiviteler: [] }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderBileseni() {
    return render(
        <MemoryRouter>
            <UyapZekaSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("UyapZekaSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("UYAP Zeka başlık metni görünüyor", () => {
        renderBileseni();
        expect(screen.getByText(/uyap zeka/i)).toBeInTheDocument();
    });

    it("aktivite yokken boş durum mesajı görünüyor", async () => {
        renderBileseni();
        expect(await screen.findByText(/henüz uyap aktivitesi yok/i)).toBeInTheDocument();
    });
});
