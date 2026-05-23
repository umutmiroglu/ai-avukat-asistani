/**
 * kasam.test.tsx — DavaKasasiSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import DavaKasasiSekmesi from "../DavaKasasiSekmesi";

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

// ── Alt bileşen mock'ları ─────────────────────────────────────────────────────
vi.mock("../BelgeSohbetPanel",     () => ({ default: () => null }));
vi.mock("../RiskTablosu",          () => ({ default: () => null }));
vi.mock("../ZamanCizelgesi",       () => ({ default: () => null }));
vi.mock("../KarsilastirmaPanel",   () => ({ default: () => null }));
vi.mock("../KarsiTarafAnalizi",    () => ({ default: () => null }));
vi.mock("../SozlesmeAnalizi",      () => ({ default: () => null }));
vi.mock("../TanikSorgulamaPanel",  () => ({ default: () => null }));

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
function renderKasam() {
    return render(
        <MemoryRouter>
            <DavaKasasiSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("DavaKasasiSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderKasam()).not.toThrow();
    });

    it("Dava Kasası başlığı ekranda görünüyor", () => {
        renderKasam();
        expect(screen.getByText(/Dava Kasası/i)).toBeInTheDocument();
    });

    it("yeni dava dosyası oluşturma butonu mevcut", () => {
        renderKasam();
        expect(
            screen.getByRole("button", { name: /\+ Yeni Dava Dosyası/i })
        ).toBeInTheDocument();
    });

    it("boş durum mesajı görünüyor (dava yokken)", async () => {
        renderKasam();
        // Fetch boş liste döndürdüğünden boş ekran mesajı gelecek
        expect(
            await screen.findByText(/Henüz dava dosyası yok/i)
        ).toBeInTheDocument();
    });
});
