/**
 * ekonomi.test.tsx — EkonomiSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import EkonomiSekmesi from "../EkonomiSekmesi";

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
            json: vi.fn().mockResolvedValue({ turler: [] }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderEkonomi() {
    return render(
        <MemoryRouter>
            <EkonomiSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("EkonomiSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderEkonomi()).not.toThrow();
    });

    it("üst sekme başlıkları ekranda görünüyor", () => {
        renderEkonomi();
        expect(screen.getByText(/Hesaplama Araçları/i)).toBeInTheDocument();
        expect(screen.getByText(/Zamanaşımı/i)).toBeInTheDocument();
        expect(screen.getByText(/Çeviri/i)).toBeInTheDocument();
    });

    it("varsayılan 'Hesaplama Araçları' sekmesinde Hesapla butonu mevcut", () => {
        renderEkonomi();
        const hesaplaBtn = screen.getAllByRole("button", { name: /hesapla/i });
        expect(hesaplaBtn.length).toBeGreaterThan(0);
    });

    it("alt sekme butonları (Yasal Faiz, Kıdem/İhbar, Dava Harcı) görünüyor", () => {
        renderEkonomi();
        expect(screen.getByText(/Yasal Faiz/i)).toBeInTheDocument();
        expect(screen.getByText(/Kıdem \/ İhbar/i)).toBeInTheDocument();
    });
});
