/**
 * arabuluculuk.test.tsx — ArabuluculukSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import ArabuluculukSekmesi from "../ArabuluculukSekmesi";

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
            json: vi.fn().mockResolvedValue({ job_id: "test-job-123" }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderArabuluculuk() {
    return render(
        <MemoryRouter>
            <ArabuluculukSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("ArabuluculukSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderArabuluculuk()).not.toThrow();
    });

    it("Arabuluculuk Asistanı başlığı görünüyor", () => {
        renderArabuluculuk();
        expect(screen.getByText(/Arabuluculuk Asistanı/i)).toBeInTheDocument();
    });

    it("form alanları mevcut (Başvurucu Taraf ve Anlaşmazlık Konusu)", () => {
        renderArabuluculuk();
        expect(screen.getByPlaceholderText(/Ali Yılmaz/i)).toBeInTheDocument();
        expect(
            screen.getByPlaceholderText(/Anlaşmazlık konusunu/i)
        ).toBeInTheDocument();
    });

    it("Arabuluculuk Belgelerini Oluştur butonu başlangıçta etkin", () => {
        renderArabuluculuk();
        const btn = screen.getByRole("button", { name: /Arabuluculuk Belgelerini Oluştur/i });
        expect(btn).toBeInTheDocument();
        expect(btn).not.toBeDisabled();
    });
});
