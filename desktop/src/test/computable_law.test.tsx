/**
 * computable_law.test.tsx — ComputableLawSekmesi smoke testleri
 */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import ComputableLawSekmesi from "../ComputableLawSekmesi";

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

// ── React Flow mock ───────────────────────────────────────────────────────────
vi.mock("@xyflow/react", () => ({
    ReactFlow:      () => null,
    Controls:       () => null,
    Background:     () => null,
    MiniMap:        () => null,
    useNodesState:  () => [[], vi.fn()],
    useEdgesState:  () => [[], vi.fn()],
    addEdge:        vi.fn(),
    Position:       { Top: "top", Bottom: "bottom", Left: "left", Right: "right" },
    Handle:         () => null,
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
function renderBileseni() {
    return render(
        <MemoryRouter>
            <ComputableLawSekmesi />
        </MemoryRouter>
    );
}

// ── Testler ───────────────────────────────────────────────────────────────────

describe("ComputableLawSekmesi", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderBileseni()).not.toThrow();
    });

    it("alt sekme butonları mevcut: Stüdyo, Kütüphane, Dava Değerlendir", () => {
        renderBileseni();
        expect(screen.getByRole("button", { name: /stüdyo/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /kütüphane/i })).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /dava değerlendir/i })).toBeInTheDocument();
    });

    it("başlangıçta Stüdyo sekmesi açık ve Karar Ağacı Oluştur butonu devre dışı", () => {
        renderBileseni();
        const btn = screen.getByRole("button", { name: /karar ağacı oluştur/i });
        expect(btn).toBeInTheDocument();
        expect(btn).toBeDisabled();
    });
});
