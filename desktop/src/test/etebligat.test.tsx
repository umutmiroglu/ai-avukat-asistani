/**
 * etebligat.test.tsx — EtebligatSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import EtebligatSekmesi from "../EtebligatSekmesi";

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
            json: vi.fn().mockResolvedValue({ tebligatlar: [], bekleyenler: [] }),
        })
    );

    // localStorage token
    vi.spyOn(Storage.prototype, "getItem").mockReturnValue("test-token");
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderBileseni() {
    return render(
        <MemoryRouter>
            <EtebligatSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("EtebligatSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("başlık ve alt başlık metni görünüyor", () => {
        renderBileseni();
        expect(screen.getByText(/e-tebligat yönetimi/i)).toBeInTheDocument();
        expect(screen.getByText(/hmk\/i̇i̇k süre takibi/i)).toBeInTheDocument();
    });

    it("Gelen, Giden, Gönder sekme butonları mevcut", () => {
        renderBileseni();
        // Butonlar emoji içerebilir; textContent üzerinden kontrol edilir
        const buttons = screen.getAllByRole("button");
        const labels = buttons.map(b => b.textContent ?? "");
        expect(labels.some(l => /gelen/i.test(l))).toBe(true);
        expect(labels.some(l => /giden/i.test(l))).toBe(true);
        expect(labels.some(l => /gönder/i.test(l))).toBe(true);
    });
});
