// chrome-extension/background.js

const MAX_PDF_BOYUT = 50 * 1024 * 1024; // 50 MB
const MAX_RETRY = 3;
const RETRY_GECIKME_MS = 1500;

async function apiBase() {
    try {
        const ctrl = new AbortController();
        const tid = setTimeout(() => ctrl.abort(), 1000);
        await fetch("http://localhost:8080/health", { signal: ctrl.signal });
        clearTimeout(tid);
        return "http://localhost:8080";
    } catch {
        return "https://api.jussi.tr";
    }
}

async function jwtAl() {
    return new Promise(resolve => {
        chrome.storage.local.get(["jwt"], d => resolve(d.jwt || null));
    });
}

async function sonIslemKaydet(ozet) {
    return new Promise(resolve => {
        chrome.storage.local.set({ sonIslem: ozet }, resolve);
    });
}

async function pdfGetir(url) {
    const res = await fetch(url, { credentials: "include" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const blob = await res.blob();
    if (blob.size > MAX_PDF_BOYUT) {
        throw new Error(`PDF çok büyük: ${(blob.size / 1024 / 1024).toFixed(1)} MB`);
    }
    return blob;
}

async function apiGonder(meta, pdfler, baseUrl, jwt) {
    const form = new FormData();
    form.append("meta", JSON.stringify(meta));

    for (const { blob, ad } of pdfler) {
        form.append("belgeler", blob, ad);
    }

    let sonHata = null;
    for (let deneme = 0; deneme < MAX_RETRY; deneme++) {
        try {
            const res = await fetch(`${baseUrl}/api/kasam/uyap-aktar`, {
                method: "POST",
                headers: { "Authorization": `Bearer ${jwt}` },
                body: form,
            });
            if (res.status === 401) throw new Error("JWT_SURESI_DOLDU");
            if (!res.ok) throw new Error(`API ${res.status}`);
            return await res.json();
        } catch (e) {
            sonHata = e;
            if (e.message === "JWT_SURESI_DOLDU") throw e;
            if (deneme < MAX_RETRY - 1) {
                await new Promise(r => setTimeout(r, RETRY_GECIKME_MS));
            }
        }
    }
    throw sonHata;
}

// ── B3: UYAP Zeka — Olay Gönderici ──────────────────────────────────────
async function uyapOlayGonder(olay, baseUrl, jwt) {
    const res = await fetch(`${baseUrl}/api/uyap/olay`, {
        method: "POST",
        headers: {
            "Authorization": `Bearer ${jwt}`,
            "Content-Type": "application/json",
        },
        body: JSON.stringify(olay),
    });
    if (!res.ok) throw new Error(`API ${res.status}`);
    return res.json();
}

// ── Mesaj Dinleyici ───────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((mesaj, _sender, yanit) => {
    // B3: UYAP Zeka olayı
    if (mesaj.action === "uyapOlay") {
        (async () => {
            const jwt = await jwtAl();
            if (!jwt) return;  // Giriş yapılmamışsa sessizce geç
            const baseUrl = await apiBase();
            try {
                await uyapOlayGonder(mesaj.olay, baseUrl, jwt);
            } catch (e) {
                // Olay kaydedilemese de kullanıcıyı engelleme
            }
        })();
        return false;  // Sync yanıt (content.js yanıt beklemez)
    }

    if (mesaj.action !== "kasayaEkle") return false;

    (async () => {
        const jwt = await jwtAl();
        if (!jwt) {
            yanit({ basarili: false, hata: "Lütfen önce giriş yapın." });
            return;
        }

        const baseUrl = await apiBase();

        // PDF'leri indir
        const pdfBlobs = [];
        const hataliPdfler = [];
        for (const { url, ad } of mesaj.pdfUrls) {
            try {
                const blob = await pdfGetir(url);
                pdfBlobs.push({ blob, ad });
            } catch (e) {
                hataliPdfler.push({ ad, neden: e.message });
            }
        }

        if (pdfBlobs.length === 0) {
            yanit({ basarili: false, hata: "Hiçbir PDF indirilemedi." });
            return;
        }

        // API'ye gönder
        try {
            const sonuc = await apiGonder(mesaj.meta, pdfBlobs, baseUrl, jwt);
            const ozet = `${mesaj.meta.mahkeme || mesaj.meta.esas_no || "Dava"} — az önce`;
            await sonIslemKaydet(ozet);
            yanit({
                basarili: true,
                kasa_id: sonuc.kasa_id,
                hatali_pdfler: hataliPdfler,
            });
        } catch (e) {
            if (e.message === "JWT_SURESI_DOLDU") {
                yanit({ basarili: false, hata: "Oturumunuzun süresi doldu. Popup'tan tekrar giriş yapın." });
            } else {
                yanit({ basarili: false, hata: e.message });
            }
        }
    })();

    return true; // async yanıt için
});
