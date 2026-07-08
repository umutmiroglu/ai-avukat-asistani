/**
 * davet_kodlari.test.tsx — DavetKodlariSekmesi smoke testleri
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import DavetKodlariSekmesi from "../DavetKodlariSekmesi";

vi.mock("../AuthContext", () => ({
    API_BASE: "http://test",
    useAuth: () => ({ token: "t" }),
}));

beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(() =>
        Promise.resolve({ ok: true, json: () => Promise.resolve([]) })
    ));
});

describe("DavetKodlariSekmesi", () => {
    it("hatasız render + Kod Üret butonu", () => {
        render(<DavetKodlariSekmesi />);
        expect(screen.getByRole("button", { name: /kod üret/i })).toBeInTheDocument();
    });

    it("kod listesi için fetch çağrılır", () => {
        render(<DavetKodlariSekmesi />);
        expect(fetch).toHaveBeenCalledWith(
            expect.stringContaining("/api/admin/davet-kodlari"),
            expect.any(Object)
        );
    });
});
