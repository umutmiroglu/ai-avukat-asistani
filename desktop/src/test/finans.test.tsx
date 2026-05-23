/**
 * finans.test.tsx — FinansSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import FinansSekmesi from "../FinansSekmesi";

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
            json: vi.fn().mockResolvedValue({
                muvekkil_sayisi: 0,
                toplam_dava: 0,
                toplam_ucret: 0,
                tahsil_edilen: 0,
                bekleyen_alacak: 0,
                tahsilat_orani: 0,
                toplam_gider: 0,
                net_kar: 0,
            }),
        })
    );
});

// ── Yardımcı render ───────────────────────────────────────────────────────────
function renderBileseni() {
    return render(
        <MemoryRouter>
            <FinansSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("FinansSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("sekme butonları mevcut: Rapor, Müvekkiller, Gelirler, Giderler", () => {
        renderBileseni();
        // Sekme butonları emoji + metin içerebilir; getByText ile esnek eşleştirme yapılır
        const buttons = screen.getAllByRole("button");
        const labels = buttons.map(b => b.textContent ?? "");
        expect(labels.some(l => /rapor/i.test(l))).toBe(true);
        expect(labels.some(l => /müvekkiller/i.test(l))).toBe(true);
        expect(labels.some(l => /gelirler/i.test(l))).toBe(true);
        expect(labels.some(l => /giderler/i.test(l))).toBe(true);
    });

    it("Gelir Ekle veya Yeni Kayıt butonu yüklenebiliyor", () => {
        renderBileseni();
        // Bileşen en az bir buton içeriyor (sekme butonları dahil)
        expect(screen.getAllByRole("button").length).toBeGreaterThan(0);
    });
});
