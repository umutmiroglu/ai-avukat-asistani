/**
 * background.test.js — background.js fonksiyonları için Jest test suite'i
 *
 * background.js CommonJS/ESM export kullanmadığından vm.runInThisContext()
 * ile yüklenir; fonksiyonlar global scope'a yazılır.
 *
 * NOT: chrome.runtime.onMessage.addListener dosya yüklenince çağrılır;
 * setup.js'deki mock bunu güvenle yakalar.
 */

const fs = require("fs");
const vm = require("vm");
const path = require("path");

// ── background.js'i global scope'a yükle ─────────────────────────────────
const kod = fs.readFileSync(path.resolve(__dirname, "../background.js"), "utf8");

// AbortController — jsdom tarafından sağlanır; yoksa polyfill
if (typeof global.AbortController === "undefined") {
    global.AbortController = class {
        constructor() {
            this.signal = {};
        }
        abort() {}
    };
}

vm.runInThisContext(kod);

// ==========================================================================
// apiBase() — Yerel/uzak API URL tespiti
// ==========================================================================
describe("apiBase()", () => {
    beforeEach(() => {
        jest.clearAllMocks();
        jest.useFakeTimers();
    });

    afterEach(() => {
        jest.useRealTimers();
    });

    it("localhost:8080 erişilebilirse 'http://localhost:8080' döner", async () => {
        global.fetch.mockResolvedValueOnce({ ok: true });

        const promise = apiBase();
        // AbortController timeout'unu tetikle
        jest.runAllTimers();

        const sonuc = await promise;
        expect(sonuc).toBe("http://localhost:8080");
    });

    it("fetch başarısız olursa 'https://api.jussi.tr' döner", async () => {
        global.fetch.mockRejectedValueOnce(new Error("ECONNREFUSED"));

        const promise = apiBase();
        jest.runAllTimers();

        const sonuc = await promise;
        expect(sonuc).toBe("https://api.jussi.tr");
    });
});

// ==========================================================================
// jwtAl() — Chrome storage'dan JWT okuma
// ==========================================================================
describe("jwtAl()", () => {
    beforeEach(() => {
        jest.clearAllMocks();
    });

    it("storage'da jwt varsa döner", async () => {
        global.chrome.storage.local.get.mockImplementation((keys, cb) => {
            cb({ jwt: "test-jwt-token" });
        });

        const sonuc = await jwtAl();
        expect(sonuc).toBe("test-jwt-token");
    });

    it("storage'da jwt yoksa null döner", async () => {
        global.chrome.storage.local.get.mockImplementation((keys, cb) => {
            cb({});
        });

        const sonuc = await jwtAl();
        expect(sonuc).toBeNull();
    });
});

// ==========================================================================
// pdfGetir() — PDF indirme ve boyut kontrolü
// ==========================================================================
describe("pdfGetir()", () => {
    beforeEach(() => {
        jest.clearAllMocks();
    });

    it("fetch başarılı ve blob küçükse blob döner", async () => {
        const kucukBlob = new Blob(["pdf icerik"], { type: "application/pdf" });
        global.fetch.mockResolvedValueOnce({
            ok: true,
            blob: () => Promise.resolve(kucukBlob),
        });

        const sonuc = await pdfGetir("http://ornek.com/belge.pdf");
        expect(sonuc).toBe(kucukBlob);
    });

    it("fetch 404 dönerse hata fırlatır", async () => {
        global.fetch.mockResolvedValueOnce({
            ok: false,
            status: 404,
            blob: () => Promise.resolve(new Blob([])),
        });

        await expect(pdfGetir("http://ornek.com/yok.pdf")).rejects.toThrow("HTTP 404");
    });

    it("50 MB üzeri blob için 'çok büyük' hatası fırlatır", async () => {
        const buyukBoyut = 51 * 1024 * 1024; // 51 MB
        // Gerçek Blob oluşturmak çok bellek alır; size property'sini mock'layarak simüle et
        const sahteBlob = { size: buyukBoyut, type: "application/pdf" };
        global.fetch.mockResolvedValueOnce({
            ok: true,
            blob: () => Promise.resolve(sahteBlob),
        });

        await expect(pdfGetir("http://ornek.com/buyuk.pdf")).rejects.toThrow("çok büyük");
    });
});

// ==========================================================================
// apiGonder() — FormData ile API çağrısı ve retry mantığı
// ==========================================================================
describe("apiGonder()", () => {
    beforeEach(() => {
        jest.clearAllMocks();
        jest.useFakeTimers();
    });

    afterEach(() => {
        jest.useRealTimers();
    });

    it("başarılı API yanıtında JSON döner", async () => {
        const beklenenyAnit = { kasa_id: "abc-123" };
        global.fetch.mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve(beklenenyAnit),
        });

        const meta = { mahkeme: "Test Mahkemesi", esas_no: "2024/1" };
        const pdfler = [{ blob: new Blob(["pdf"]), ad: "belge.pdf" }];

        const promise = apiGonder(meta, pdfler, "https://api.jussi.tr", "test-jwt");
        jest.runAllTimers();

        const sonuc = await promise;
        expect(sonuc).toEqual(beklenenyAnit);
    });

    it("401 yanıtında 'JWT_SURESI_DOLDU' hatası fırlatır", async () => {
        global.fetch.mockResolvedValueOnce({
            ok: false,
            status: 401,
            json: () => Promise.resolve({}),
        });

        const meta = { mahkeme: "Test", esas_no: "2024/1" };
        const pdfler = [{ blob: new Blob(["pdf"]), ad: "belge.pdf" }];

        const promise = apiGonder(meta, pdfler, "https://api.jussi.tr", "gecersiz-jwt");
        jest.runAllTimers();

        await expect(promise).rejects.toThrow("JWT_SURESI_DOLDU");
    });

    it("tüm retry'lar başarısız olursa hata fırlatır", async () => {
        // MAX_RETRY = 3; her deneme için hata döndür
        global.fetch
            .mockRejectedValueOnce(new Error("Ağ hatası"))
            .mockRejectedValueOnce(new Error("Ağ hatası"))
            .mockRejectedValueOnce(new Error("Ağ hatası"));

        const meta = { mahkeme: "Test", esas_no: "2024/1" };
        const pdfler = [{ blob: new Blob(["pdf"]), ad: "belge.pdf" }];

        const promise = apiGonder(meta, pdfler, "https://api.jussi.tr", "test-jwt");
        // Her retry arasındaki setTimeout'ları ileri al
        jest.runAllTimers();

        await expect(promise).rejects.toThrow("Ağ hatası");
        // 3 deneme yapıldığını doğrula
        expect(global.fetch).toHaveBeenCalledTimes(3);
    });
});

// ==========================================================================
// uyapOlayGonder() — UYAP olay POST isteği
// ==========================================================================
describe("uyapOlayGonder()", () => {
    beforeEach(() => {
        jest.clearAllMocks();
    });

    it("başarılı POST isteğinde JSON döner", async () => {
        const beklenenYanit = { status: "ok", olay_id: "xyz-789" };
        global.fetch.mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve(beklenenYanit),
        });

        const olay = {
            olay_tipi: "yeni_dava",
            dava_no: "2024/999",
            mahkeme: "Ankara 1. Asliye Hukuk",
            aciklama: "Test olay",
            ek_veri: {},
        };

        const sonuc = await uyapOlayGonder(olay, "https://api.jussi.tr", "test-jwt");
        expect(sonuc).toEqual(beklenenYanit);
        expect(global.fetch).toHaveBeenCalledWith(
            "https://api.jussi.tr/api/uyap/olay",
            expect.objectContaining({
                method: "POST",
                headers: expect.objectContaining({
                    "Authorization": "Bearer test-jwt",
                    "Content-Type": "application/json",
                }),
            })
        );
    });

    it("fetch başarısız olursa hata fırlatır", async () => {
        global.fetch.mockRejectedValueOnce(new Error("Bağlantı kesildi"));

        const olay = { olay_tipi: "karar", dava_no: "2024/1" };

        await expect(
            uyapOlayGonder(olay, "https://api.jussi.tr", "test-jwt")
        ).rejects.toThrow("Bağlantı kesildi");
    });
});
