/**
 * asistan.test.tsx — AsistanSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AsistanSekmesi from "../AsistanSekmesi";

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
            json: vi.fn().mockResolvedValue({ cevap: "Test yanıtı" }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderAsistan() {
    return render(
        <MemoryRouter>
            <AsistanSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("AsistanSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderAsistan()).not.toThrow();
    });

    it("boş ekranda öneri kartları görünüyor", () => {
        renderAsistan();
        expect(
            screen.getByText(/İş akdinin haksız feshedildiğini/i)
        ).toBeInTheDocument();
    });

    it("gönder butonu başlangıçta devre dışı (metin boş)", () => {
        renderAsistan();
        const btn = screen.getByRole("button", { name: /gönder/i });
        expect(btn).toBeDisabled();
    });

    it("Hukuki Asistan başlığı ekranda yer alıyor", () => {
        renderAsistan();
        expect(screen.getByText(/Hukuki Asistan/i)).toBeInTheDocument();
    });
});
