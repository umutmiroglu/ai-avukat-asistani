/**
 * content.test.js — content.js fonksiyonları için Jest test suite'i
 *
 * content.js CommonJS/ESM export kullanmadığından vm.runInThisContext()
 * ile yüklenir; fonksiyonlar global scope'a yazılır.
 */

const fs = require("fs");
const vm = require("vm");
const path = require("path");

// ── content.js'i global scope'a yükle ────────────────────────────────────
const kod = fs.readFileSync(path.resolve(__dirname, "../content.js"), "utf8");

// content.js yüklenince tetiklenen global'ler için mock'lar
global.MutationObserver = class {
    observe() {}
    disconnect() {}
};

// document.readyState "complete" olarak ayarla — DOMContentLoaded callback
// tetiklenmesin, sadece fonksiyonlar tanımlanır hâle gelsin
Object.defineProperty(document, "readyState", {
    value: "complete",
    writable: true,
    configurable: true,
});

// document.body mock — butonOlustur() body.appendChild çağırır
// jsdom zaten bunu sağlıyor; location.href için de jsdom'un varsayılanı yeterli

vm.runInThisContext(kod);

// ── Yardımcı: DOM'a element ekle ─────────────────────────────────────────
function domEkle(html) {
    document.body.innerHTML = html;
}

function domTemizle() {
    document.body.innerHTML = "";
}

// ==========================================================================
// esc() — XSS escape fonksiyonu
// ==========================================================================
describe("esc()", () => {
    it("boş string için boş string döner", () => {
        expect(esc("")).toBe("");
    });

    it("null için boş string döner", () => {
        expect(esc(null)).toBe("");
    });

    it("& karakterini &amp; olarak kaçar", () => {
        expect(esc("A & B")).toBe("A &amp; B");
    });

    it("< karakterini &lt; olarak kaçar", () => {
        expect(esc("<script>")).toBe("&lt;script>");
    });

    it("> karakterini &gt; olarak kaçar", () => {
        expect(esc("x > y")).toBe("x &gt; y");
    });

    it('" karakterini &quot; olarak kaçar', () => {
        expect(esc('say "hi"')).toBe("say &quot;hi&quot;");
    });
});

// ==========================================================================
// anonimize() — KVKK maskeleme fonksiyonu
// ==========================================================================
describe("anonimize()", () => {
    it("IBAN'ı maskeler (TR ile başlayan 26 karakter)", () => {
        const sonuc = anonimize("IBAN: TR330006100519786457841326 ödeme yapıldı");
        expect(sonuc).toContain("[IBAN_01]");
        expect(sonuc).not.toContain("TR330006100519786457841326");
    });

    it("telefon numarasını maskeler (05xx xxx xx xx formatı)", () => {
        const sonuc = anonimize("Telefon: 05321234567");
        expect(sonuc).toContain("[TELEFON_01]");
        expect(sonuc).not.toContain("05321234567");
    });

    it("TC kimlik numarasını maskeler (11 hane)", () => {
        const sonuc = anonimize("TC: 12345678901");
        expect(sonuc).toContain("[TC_KIMLIK_01]");
        expect(sonuc).not.toContain("12345678901");
    });

    it("e-posta adresini maskeler", () => {
        const sonuc = anonimize("Email: test.kullanici@ornek.com");
        expect(sonuc).toContain("[EMAIL_01]");
        expect(sonuc).not.toContain("test.kullanici@ornek.com");
    });

    it("plakayı maskeler (34 ABC 123 formatı)", () => {
        const sonuc = anonimize("Araç plakası: 34 ABC 123");
        expect(sonuc).toContain("[PLAKA_01]");
        expect(sonuc).not.toContain("34 ABC 123");
    });

    it("birden fazla aynı tip için artan numara verir ([IBAN_01], [IBAN_02])", () => {
        const sonuc = anonimize(
            "İlk: TR330006100519786457841326 İkinci: TR610006200117220651428129"
        );
        expect(sonuc).toContain("[IBAN_01]");
        expect(sonuc).toContain("[IBAN_02]");
    });
});

// ==========================================================================
// sayfaTaninabildimi() — Sayfa tanıma kontrolü
// ==========================================================================
describe("sayfaTaninabildimi()", () => {
    it("esas_no varsa true döner", () => {
        expect(sayfaTaninabildimi({ esas_no: "2024/1234", mahkeme: "" })).toBe(true);
    });

    it("mahkeme varsa true döner", () => {
        expect(sayfaTaninabildimi({ esas_no: "", mahkeme: "İstanbul 3. İş Mahkemesi" })).toBe(true);
    });

    it("ikisi de yoksa false döner", () => {
        expect(sayfaTaninabildimi({ esas_no: "", mahkeme: "" })).toBe(false);
    });
});

// ==========================================================================
// pdfLinkleriniCek() — PDF link çıkarma
// ==========================================================================
describe("pdfLinkleriniCek()", () => {
    beforeEach(() => {
        domTemizle();
    });

    it("DOM'daki .pdf linklerini döner", () => {
        domEkle(`
            <a href="http://uyap.gov.tr/belge/dilekce.pdf">dilekce.pdf</a>
            <a href="http://uyap.gov.tr/belge/karar.pdf">karar.pdf</a>
        `);
        const sonuc = pdfLinkleriniCek();
        expect(sonuc.length).toBe(2);
        expect(sonuc[0].url).toContain("dilekce.pdf");
        expect(sonuc[1].url).toContain("karar.pdf");
    });

    it("aynı URL'yi iki kez içermeyen — duplicate'leri filtreler", () => {
        domEkle(`
            <a href="http://uyap.gov.tr/belge/tekrar.pdf">Belge 1</a>
            <a href="http://uyap.gov.tr/belge/tekrar.pdf">Belge 2</a>
        `);
        const sonuc = pdfLinkleriniCek();
        expect(sonuc.length).toBe(1);
    });
});

// ==========================================================================
// metaVeriCek() — DOM'dan meta veri okuma
// ==========================================================================
describe("metaVeriCek()", () => {
    beforeEach(() => {
        domTemizle();
    });

    it("selector bulunamadığında boş string döner", () => {
        domEkle("<div>İlgisiz içerik</div>");
        const meta = metaVeriCek();
        expect(meta.esas_no).toBe("");
        expect(meta.mahkeme).toBe("");
        expect(meta.davaci).toBe("");
        expect(meta.davali).toBe("");
    });
});
