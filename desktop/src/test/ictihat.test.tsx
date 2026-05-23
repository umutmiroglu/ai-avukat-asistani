/**
 * ictihat.test.tsx — IctihatSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import IctihatSekmesi from "../IctihatSekmesi";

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
            json: vi.fn().mockResolvedValue({ kararlar: [], koleksiyonlar: [] }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderIctihat() {
    return render(
        <MemoryRouter>
            <IctihatSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("IctihatSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderIctihat()).not.toThrow();
    });

    it("İçtihat Arama başlığı ekranda görünüyor", () => {
        renderIctihat();
        expect(screen.getByText(/İçtihat Arama/i)).toBeInTheDocument();
    });

    it("arama input alanı mevcut", () => {
        renderIctihat();
        const input = screen.getByPlaceholderText(/kıdem tazminatı zamanaşımı/i);
        expect(input).toBeInTheDocument();
    });

    it("'Metin ile Ara' ve 'Numara ile Ara' sekme butonları görünüyor", () => {
        renderIctihat();
        expect(screen.getByText(/Metin ile Ara/i)).toBeInTheDocument();
        expect(screen.getByText(/Numara ile Ara/i)).toBeInTheDocument();
    });
});
