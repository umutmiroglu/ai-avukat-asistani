// chrome-extension/popup.js

const API_ENDPOINTS = [
    "http://localhost:8080",
    "https://api.jussi.tr",
];

async function apiBase() {
    try {
        const ctrl = new AbortController();
        const tid = setTimeout(() => ctrl.abort(), 1000);
        await fetch("http://localhost:8080/health", { signal: ctrl.signal });
        clearTimeout(tid);
        return { url: "http://localhost:8080", tip: "yerel" };
    } catch {
        return { url: "https://api.jussi.tr", tip: "bulut" };
    }
}

async function girisBilgisiAl() {
    return new Promise(resolve => {
        chrome.storage.local.get(["jwt", "kullanici", "sonIslem"], resolve);
    });
}

async function girisBilgisiKaydet(jwt, kullanici) {
    return new Promise(resolve => {
        chrome.storage.local.set({ jwt, kullanici }, resolve);
    });
}

async function cikisYap() {
    return new Promise(resolve => {
        chrome.storage.local.remove(["jwt", "kullanici", "sonIslem"], resolve);
    });
}

// ── UI Yönetimi ──────────────────────────────────────────────────────────
function panelGoster(panel) {
    document.getElementById("panel-giris").classList.toggle("gizli", panel !== "giris");
    document.getElementById("panel-bagli").classList.toggle("gizli", panel !== "bagli");
}

async function bagliPaneliGuncelle(kullanici) {
    document.getElementById("kullanici-adi").textContent = kullanici;
    const { sonIslem } = await girisBilgisiAl();
    document.getElementById("son-islem").textContent = sonIslem || "";

    const { url, tip } = await apiBase();
    const dot = document.getElementById("baglan-dot");
    const yazi = document.getElementById("baglan-yazi");
    dot.className = "dot " + tip;
    yazi.textContent = tip === "yerel" ? "● Yerel sunucu" : "● Bulut (api.jussi.tr)";

    document.getElementById("btn-kasa-ac").dataset.baseUrl = url;
}

// ── Event Handlers ────────────────────────────────────────────────────────
document.getElementById("btn-giris").addEventListener("click", async () => {
    const kullanici = document.getElementById("kullanici").value.trim();
    const sifre = document.getElementById("sifre").value;
    const hataDiv = document.getElementById("giris-hata");
    hataDiv.classList.add("gizli");

    if (!kullanici || !sifre) {
        hataDiv.textContent = "Kullanıcı adı ve şifre gerekli.";
        hataDiv.classList.remove("gizli");
        return;
    }

    const { url } = await apiBase();
    try {
        const res = await fetch(`${url}/api/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ kullanici_adi: kullanici, sifre }),
        });
        if (!res.ok) {
            hataDiv.textContent = "Kullanıcı adı veya şifre hatalı.";
            hataDiv.classList.remove("gizli");
            return;
        }
        const data = await res.json();
        await girisBilgisiKaydet(data.token, kullanici);
        panelGoster("bagli");
        await bagliPaneliGuncelle(kullanici);
    } catch {
        hataDiv.textContent = "Sunucuya bağlanılamadı.";
        hataDiv.classList.remove("gizli");
    }
});

document.getElementById("btn-cikis").addEventListener("click", async () => {
    await cikisYap();
    panelGoster("giris");
});

document.getElementById("btn-kasa-ac").addEventListener("click", (e) => {
    const baseUrl = e.target.dataset.baseUrl || "https://api.jussi.tr";
    chrome.tabs.create({ url: baseUrl });
});

// ── Başlangıç ─────────────────────────────────────────────────────────────
(async () => {
    const { jwt, kullanici } = await girisBilgisiAl();
    if (jwt && kullanici) {
        panelGoster("bagli");
        await bagliPaneliGuncelle(kullanici);
    } else {
        panelGoster("giris");
    }
})();
