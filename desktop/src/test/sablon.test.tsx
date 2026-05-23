/**
 * sablon.test.tsx — SablonSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import SablonSekmesi from "../SablonSekmesi";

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

// ── LegalTextRenderer mock ───────────────────────────────────────────────────
vi.mock("../LegalTextRenderer", () => ({
    default: () => null,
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
            json: vi.fn().mockResolvedValue({ metin: "Test belgesi içeriği" }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderSablon() {
    return render(
        <MemoryRouter>
            <SablonSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("SablonSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderSablon()).not.toThrow();
    });

    it("Şablon & Belge Üreticisi başlığı görünüyor", () => {
        renderSablon();
        expect(screen.getByText(/Şablon & Belge Üreticisi/i)).toBeInTheDocument();
    });

    it("şablon kartları listeleniyor (İhtarname, Kira Sözleşmesi, NDA)", () => {
        renderSablon();
        expect(screen.getByText(/İhtarname/i)).toBeInTheDocument();
        expect(screen.getByText(/Kira Sözleşmesi/i)).toBeInTheDocument();
        expect(screen.getByText(/Gizlilik \(NDA\)/i)).toBeInTheDocument();
    });

    it("şablon seçim açıklaması ekranda görünüyor", () => {
        renderSablon();
        expect(
            screen.getByText(/Şablon seçin, formu doldurun/i)
        ).toBeInTheDocument();
    });
});
