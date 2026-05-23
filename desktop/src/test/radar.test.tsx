/**
 * radar.test.tsx — RadarSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import RadarSekmesi from "../RadarSekmesi";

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
            json: vi.fn().mockResolvedValue([]),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderRadar() {
    return render(
        <MemoryRouter>
            <RadarSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("RadarSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderRadar()).not.toThrow();
    });

    it("Mevzuat Değişiklik Radar başlığı görünüyor", () => {
        renderRadar();
        expect(screen.getByText(/Mevzuat Değişiklik Radar/i)).toBeInTheDocument();
    });

    it("takip ekleme input alanı ve Takibe Al butonu mevcut", () => {
        renderRadar();
        expect(
            screen.getByPlaceholderText(/İş Kanunu md\.17/i)
        ).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /Takibe Al/i })).toBeInTheDocument();
    });

    it("boş gecmis durumunda 'Henüz değişiklik tespit edilmedi' mesajı görünüyor", async () => {
        renderRadar();
        expect(
            await screen.findByText(/Henüz değişiklik tespit edilmedi/i)
        ).toBeInTheDocument();
    });
});
