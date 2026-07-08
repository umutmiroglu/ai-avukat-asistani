/**
 * konsey.test.tsx — KonseyTartismasi smoke testleri
 */
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import KonseyTartismasi from "../KonseyTartismasi";

const MESAJLAR = [
    { rol: "hakim",  ajan: "İlk Derece Hakim", icerik: "Ön değerlendirme metni.", deneme: 0 },
    { rol: "davaci", ajan: "Davacı Avukatı",   icerik: "İddia metni.",            deneme: 0 },
    { rol: "davali", ajan: "Davalı Avukatı",   icerik: "Savunma metni.",          deneme: 0 },
    { rol: "anti",   ajan: "Anti-Hakim",       icerik: "İtiraz metni.",           deneme: 0 },
];

describe("KonseyTartismasi", () => {
    it("boş listede boş-durum mesajı gösterir", () => {
        render(<KonseyTartismasi mesajlar={[]} canli={false} />);
        expect(screen.getByText(/tartışma kaydı bulunmuyor/i)).toBeInTheDocument();
    });

    it("mesajları ajan adı + içerikle render eder", () => {
        render(<KonseyTartismasi mesajlar={MESAJLAR} canli={false} />);
        expect(screen.getByText("İlk Derece Hakim")).toBeInTheDocument();
        expect(screen.getByText("İddia metni.")).toBeInTheDocument();
        expect(screen.getByText("Anti-Hakim")).toBeInTheDocument();
    });

    it("canlı modda 'yazıyor' göstergesini gösterir", () => {
        render(<KonseyTartismasi mesajlar={MESAJLAR} canli={true} yazan="Davacı Avukatı" />);
        expect(screen.getByText(/Davacı Avukatı yazıyor/i)).toBeInTheDocument();
    });
});
