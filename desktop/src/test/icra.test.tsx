/**
 * icra.test.tsx — IcraSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import IcraSekmesi from "../IcraSekmesi";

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
            json: vi.fn().mockResolvedValue({ job_id: "test-icra-job-456" }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderIcra() {
    return render(
        <MemoryRouter>
            <IcraSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("IcraSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderIcra()).not.toThrow();
    });

    it("İcra Takip Üreteci başlığı görünüyor", () => {
        renderIcra();
        expect(screen.getByText(/İcra Takip Üreteci/i)).toBeInTheDocument();
    });

    it("form alanları mevcut (Alacaklı, Borçlu, Anapara)", () => {
        renderIcra();
        expect(screen.getByPlaceholderText(/Ali Yılmaz/i)).toBeInTheDocument();
        expect(screen.getByPlaceholderText(/Veli Demir A\.Ş\./i)).toBeInTheDocument();
        expect(screen.getByPlaceholderText(/50000/i)).toBeInTheDocument();
    });

    it("İcra Belgelerini Oluştur butonu başlangıçta etkin", () => {
        renderIcra();
        const btn = screen.getByRole("button", { name: /İcra Belgelerini Oluştur/i });
        expect(btn).toBeInTheDocument();
        expect(btn).not.toBeDisabled();
    });
});
