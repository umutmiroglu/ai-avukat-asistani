/**
 * kayit_page.test.tsx — KayitPage smoke testleri
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import KayitPage from "../KayitPage";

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
        token:           null,
        username:        null,
        tier:            null,
        isAuthenticated: false,
        login:           vi.fn(),
        logout:          vi.fn(),
        tokenIleGiris:   vi.fn(),
    })),
    API_BASE: "http://localhost:8080",
    AuthProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(() =>
        Promise.resolve({ ok: true, json: () => Promise.resolve({}) })
    ));
});

function renderKayit() {
    return render(
        <MemoryRouter>
            <KayitPage />
        </MemoryRouter>
    );
}

describe("KayitPage", () => {
    it("bileşen hatasız render edilebiliyor", () => {
        expect(() => renderKayit()).not.toThrow();
    });

    it("e-posta ve şifre alanları ile kod gönder butonu mevcut", () => {
        renderKayit();
        expect(screen.getByLabelText(/e-posta/i)).toBeInTheDocument();
        expect(screen.getAllByLabelText(/şifre/i).length).toBeGreaterThanOrEqual(2);
        expect(screen.getByRole("button", { name: /kod gönder/i })).toBeInTheDocument();
    });

    it("KVKK onay kutusu mevcut", () => {
        renderKayit();
        expect(screen.getByRole("checkbox")).toBeInTheDocument();
    });

    it("davet kodu alanı mevcut", () => {
        renderKayit();
        expect(screen.getByLabelText(/davet kodu/i)).toBeInTheDocument();
    });
});
