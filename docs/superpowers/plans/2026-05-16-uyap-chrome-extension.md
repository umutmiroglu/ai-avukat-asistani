# UYAP Chrome Extension Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** UYAP avukat portalındaki dava sayfasını tespit eden, meta veri + PDF ekleri okuyup Jussi Dava Kasası'na gönderen Chrome extension.

**Architecture:** Manifest V3 Chrome extension — `content.js` UYAP DOM'unu parse eder ve floating buton enjekte eder; `background.js` service worker PDF'leri UYAP session cookie'siyle fetch edip `POST /api/kasam/uyap-aktar` endpoint'ine multipart gönderir. Backend tek endpoint ile kasa oluşturur, dosyaları kaydeder ve ChromaDB'ye indeksler.

**Tech Stack:** Vanilla JS (Manifest V3), FastAPI, `dava_kasasi_db.py`, `belge_rag.py`, `kvkk.py` regex JS port, pytest

---

## Dosya Haritası

| Dosya | İşlem | Sorumluluk |
|-------|-------|------------|
| `chrome-extension/manifest.json` | Oluştur | MV3 config, izinler, content script tanımı |
| `chrome-extension/content.js` | Oluştur | UYAP DOM parse, floating buton, KVKK JS, onay overlay |
| `chrome-extension/background.js` | Oluştur | PDF fetch, API endpoint seçimi, Jussi'ye gönderim |
| `chrome-extension/popup.html` | Oluştur | Login formu + bağlantı durumu HTML |
| `chrome-extension/popup.js` | Oluştur | Popup mantığı, JWT yönetimi |
| `chrome-extension/styles.css` | Oluştur | Floating buton + overlay stilleri |
| `app.py` | Değiştir | `POST /api/kasam/uyap-aktar` endpoint ekle |
| `tests/test_uyap_aktar.py` | Oluştur | Backend endpoint pytest testleri |

---

## Task 1: Chrome Extension Scaffold

**Files:**
- Create: `chrome-extension/manifest.json`
- Create: `chrome-extension/styles.css`

- [ ] **Adım 1: `manifest.json` oluştur**

```json
{
  "manifest_version": 3,
  "name": "Jussi — UYAP Entegrasyonu",
  "version": "1.0.0",
  "description": "UYAP'taki dava dosyalarını Jussi Dava Kasası'na aktar.",
  "permissions": ["activeTab", "storage"],
  "host_permissions": [
    "https://avukat.uyap.gov.tr/*",
    "http://localhost:8080/*",
    "https://api.jussi.tr/*"
  ],
  "background": {
    "service_worker": "background.js"
  },
  "content_scripts": [
    {
      "matches": [
        "https://avukat.uyap.gov.tr/*"
      ],
      "js": ["content.js"],
      "css": ["styles.css"],
      "run_at": "document_idle"
    }
  ],
  "action": {
    "default_popup": "popup.html",
    "default_title": "Jussi"
  }
}
```

- [ ] **Adım 2: `styles.css` oluştur**

```css
#jussi-floating-btn {
  position: fixed;
  bottom: 24px;
  right: 24px;
  z-index: 999999;
  background: #1e3a5f;
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 10px 16px;
  font-size: 14px;
  font-family: system-ui, sans-serif;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(0,0,0,0.3);
  display: flex;
  align-items: center;
  gap: 8px;
  transition: background 0.2s;
}
#jussi-floating-btn:hover { background: #2a4f80; }
#jussi-floating-btn.hazir { background: #1e3a5f; }
#jussi-floating-btn.yukleniyor { background: #555; cursor: wait; }
#jussi-floating-btn.basarili { background: #1a6b3c; }
#jussi-floating-btn.hata { background: #8b0000; }
#jussi-floating-btn.gri { background: #888; cursor: not-allowed; }

#jussi-overlay {
  position: fixed;
  bottom: 80px;
  right: 24px;
  z-index: 999999;
  background: #fff;
  border: 1px solid #ccc;
  border-radius: 10px;
  padding: 20px;
  width: 340px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.2);
  font-family: system-ui, sans-serif;
  font-size: 14px;
}
#jussi-overlay h3 {
  margin: 0 0 12px;
  font-size: 15px;
  color: #1e3a5f;
}
#jussi-overlay .meta-satir {
  display: flex;
  gap: 8px;
  margin-bottom: 6px;
}
#jussi-overlay .meta-etiket {
  color: #666;
  min-width: 80px;
}
#jussi-overlay .pdf-liste {
  margin: 12px 0;
  max-height: 120px;
  overflow-y: auto;
}
#jussi-overlay .pdf-satir {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
#jussi-overlay .butonlar {
  display: flex;
  gap: 8px;
  margin-top: 14px;
  justify-content: flex-end;
}
#jussi-overlay .btn-iptal {
  padding: 7px 14px;
  border: 1px solid #ccc;
  background: #fff;
  border-radius: 6px;
  cursor: pointer;
}
#jussi-overlay .btn-gonder {
  padding: 7px 14px;
  background: #1e3a5f;
  color: #fff;
  border: none;
  border-radius: 6px;
  cursor: pointer;
}
#jussi-overlay .btn-gonder:hover { background: #2a4f80; }
```

- [ ] **Adım 3: Commit**

```bash
git add chrome-extension/manifest.json chrome-extension/styles.css
git commit -m "feat: E35 — Chrome extension scaffold (manifest + styles)"
```

---

## Task 2: content.js — UYAP DOM Parse + Floating Buton

**Files:**
- Create: `chrome-extension/content.js`

- [ ] **Adım 1: KVKK JS regex portunu + DOM parse fonksiyonlarını yaz**

```js
// chrome-extension/content.js

// ── KVKK — kvkk.py regex port ─────────────────────────────────────────────
const DESENLER = [
    { desen: /\bTR\d{24}\b/g,                                      etiket: "IBAN"      },
    { desen: /(?:\+90\s?|0)(?:5\d{2})\s?\d{3}\s?\d{2}\s?\d{2}/g,  etiket: "TELEFON"   },
    { desen: /(?<!\d)\d{11}(?!\d)/g,                                etiket: "TC_KIMLIK" },
    { desen: /[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}/g, etiket: "EMAIL"     },
    { desen: /\b\d{2}\s?[A-ZÜÖŞĞÇİ]{1,3}\s?\d{2,4}\b/g,           etiket: "PLAKA"     },
];

function anonimize(metin) {
    if (!metin) return metin;
    const sayaclar = {};
    for (const { desen, etiket } of DESENLER) {
        metin = metin.replace(new RegExp(desen.source, desen.flags), () => {
            sayaclar[etiket] = (sayaclar[etiket] || 0) + 1;
            return `[${etiket}_${String(sayaclar[etiket]).padStart(2, "0")}]`;
        });
    }
    return metin;
}

// ── DOM Parse ─────────────────────────────────────────────────────────────
function metaVeriCek() {
    // UYAP sayfasında inspect edilerek kesinleştirilecek selector'lar.
    // Her selector için birden fazla deneme — hangisi eşleşirse o kullanılır.
    function dene(...selectors) {
        for (const sel of selectors) {
            const el = document.querySelector(sel);
            if (el && el.innerText.trim()) return el.innerText.trim();
        }
        return "";
    }

    return {
        esas_no:      dene(".esas-no", "#esasNo", "[data-esas]", "td.esasNo"),
        mahkeme:      dene(".mahkeme-adi", "#mahkemeAdi", "[data-mahkeme]"),
        davaci:       dene(".davaci", ".taraf-davaci", "[data-davaci]"),
        davali:       dene(".davali", ".taraf-davali", "[data-davali]"),
        dava_turu:    dene(".dava-turu", "#davaTuru", "[data-dava-turu]"),
        durusma_tar:  dene(".durusma-tarihi", "#durusmaTarihi", "[data-durusma]"),
    };
}

function pdfLinkleriniCek() {
    const linkler = document.querySelectorAll('a[href*=".pdf"], a[href*="belge-indir"], a[href*="evrak"]');
    const sonuc = [];
    for (const a of linkler) {
        const href = a.href;
        const ad = a.innerText.trim() || a.getAttribute("title") || href.split("/").pop() || "belge.pdf";
        if (href && !sonuc.find(x => x.url === href)) {
            sonuc.push({ url: href, ad: ad.endsWith(".pdf") ? ad : ad + ".pdf" });
        }
    }
    return sonuc;
}

function sayfaTaninabildimi(meta) {
    // En az esas_no veya mahkeme bilgisi varsa tanındı sayılır
    return !!(meta.esas_no || meta.mahkeme);
}
```

- [ ] **Adım 2: Floating buton inject + overlay fonksiyonlarını ekle**

```js
// ── Floating Buton ────────────────────────────────────────────────────────
let _meta = null;
let _pdfler = null;

function butonOlustur() {
    _meta = metaVeriCek();
    _pdfler = pdfLinkleriniCek();

    const btn = document.createElement("button");
    btn.id = "jussi-floating-btn";

    if (sayfaTaninabildimi(_meta)) {
        btn.className = "hazir";
        btn.innerHTML = "🏛 Kasaya Ekle";
        btn.addEventListener("click", overlayGoster);
    } else {
        btn.className = "gri";
        btn.innerHTML = "🏛 Jussi";
        btn.title = "Sayfa yapısı tanınamadı — manuel giriş için Jussi'yi açın";
        btn.disabled = true;
    }

    document.body.appendChild(btn);
}

function overlayGoster() {
    // Varsa eskiyi kaldır
    document.getElementById("jussi-overlay")?.remove();

    // KVKK uygula
    const anonMeta = {
        esas_no:     _meta.esas_no,          // esas no anonimleştirilmez
        mahkeme:     _meta.mahkeme,
        davaci:      anonimize(_meta.davaci),
        davali:      anonimize(_meta.davali),
        dava_turu:   _meta.dava_turu,
        durusma_tar: _meta.durusma_tar,
    };

    const overlay = document.createElement("div");
    overlay.id = "jussi-overlay";
    overlay.innerHTML = `
        <h3>🏛 Jussi — Kasaya Ekle</h3>
        <div class="meta-satir"><span class="meta-etiket">Esas No</span><span>${anonMeta.esas_no || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Mahkeme</span><span>${anonMeta.mahkeme || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Davacı</span><span>${anonMeta.davaci || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Davalı</span><span>${anonMeta.davali || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Tür</span><span>${anonMeta.dava_turu || "—"}</span></div>
        <div style="margin-top:10px;font-weight:bold;">Ekler (${_pdfler.length} PDF):</div>
        <div class="pdf-liste">
            ${_pdfler.length === 0
                ? '<div style="color:#888">PDF bulunamadı</div>'
                : _pdfler.map((p, i) => `
                    <div class="pdf-satir">
                        <input type="checkbox" id="pdf_${i}" checked data-url="${p.url}" data-ad="${p.ad}">
                        <label for="pdf_${i}">${p.ad}</label>
                    </div>`).join("")
            }
        </div>
        <div class="butonlar">
            <button class="btn-iptal" id="jussi-iptal">İptal</button>
            <button class="btn-gonder" id="jussi-gonder">Kasaya Ekle ▶</button>
        </div>
    `;

    document.body.appendChild(overlay);

    document.getElementById("jussi-iptal").addEventListener("click", () => {
        overlay.remove();
    });

    document.getElementById("jussi-gonder").addEventListener("click", () => {
        const seciliPdfler = [];
        overlay.querySelectorAll("input[type=checkbox]:checked").forEach(cb => {
            seciliPdfler.push({ url: cb.dataset.url, ad: cb.dataset.ad });
        });

        overlay.remove();
        gonder(anonMeta, seciliPdfler);
    });
}

function gonder(anonMeta, pdfler) {
    const btn = document.getElementById("jussi-floating-btn");
    btn.className = "yukleniyor";
    btn.innerHTML = "⏳ Gönderiliyor...";
    btn.disabled = true;

    chrome.runtime.sendMessage(
        { action: "kasayaEkle", meta: anonMeta, pdfUrls: pdfler },
        (yanit) => {
            if (yanit && yanit.basarili) {
                btn.className = "basarili";
                btn.innerHTML = "✓ Kasaya eklendi";
                btn.disabled = false;
                setTimeout(() => {
                    btn.className = "hazir";
                    btn.innerHTML = "🏛 Kasaya Ekle";
                    btn.disabled = false;
                }, 3000);
            } else {
                btn.className = "hata";
                btn.innerHTML = "✗ Hata — Tekrar dene";
                btn.disabled = false;
                btn.addEventListener("click", overlayGoster, { once: true });
            }
        }
    );
}

// ── Başlat ────────────────────────────────────────────────────────────────
// DOM hazır olana kadar bekle
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", butonOlustur);
} else {
    butonOlustur();
}
```

- [ ] **Adım 3: Commit**

```bash
git add chrome-extension/content.js
git commit -m "feat: E35 — content.js UYAP DOM parse + floating buton + KVKK JS"
```

---

## Task 3: popup.html + popup.js — Login UI

**Files:**
- Create: `chrome-extension/popup.html`
- Create: `chrome-extension/popup.js`

- [ ] **Adım 1: `popup.html` oluştur**

```html
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<style>
  body { width: 280px; font-family: system-ui, sans-serif; font-size: 14px; margin: 0; padding: 16px; }
  h2 { margin: 0 0 14px; color: #1e3a5f; font-size: 16px; }
  input { width: 100%; padding: 7px 8px; margin-bottom: 10px; border: 1px solid #ccc;
          border-radius: 6px; box-sizing: border-box; font-size: 14px; }
  .btn { width: 100%; padding: 9px; background: #1e3a5f; color: #fff;
         border: none; border-radius: 6px; cursor: pointer; font-size: 14px; }
  .btn:hover { background: #2a4f80; }
  .btn-secondary { background: #fff; color: #1e3a5f; border: 1px solid #1e3a5f; }
  .btn-secondary:hover { background: #f0f4fa; }
  .hata { color: #c00; font-size: 12px; margin-bottom: 8px; }
  .durum-satir { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: #888; display: inline-block; }
  .dot.yerel { background: #1a6b3c; }
  .dot.bulut { background: #2a4f80; }
  .son-islem { font-size: 12px; color: #666; margin: 8px 0; min-height: 18px; }
  .gizli { display: none; }
</style>
</head>
<body>
  <h2>🏛 Jussi</h2>

  <!-- Giriş paneli -->
  <div id="panel-giris">
    <input id="kullanici" type="text" placeholder="Kullanıcı adı">
    <input id="sifre" type="password" placeholder="Şifre">
    <div id="giris-hata" class="hata gizli"></div>
    <button class="btn" id="btn-giris">Giriş Yap</button>
  </div>

  <!-- Bağlı panel -->
  <div id="panel-bagli" class="gizli">
    <div class="durum-satir">
      <span class="dot" id="baglan-dot"></span>
      <span id="baglan-yazi">Kontrol ediliyor...</span>
    </div>
    <div id="kullanici-adi" style="font-weight:bold; margin-bottom:6px;"></div>
    <div class="son-islem" id="son-islem"></div>
    <button class="btn" id="btn-kasa-ac" style="margin-bottom:8px;">Kasayı Aç</button>
    <button class="btn btn-secondary" id="btn-cikis">Çıkış Yap</button>
  </div>
</body>
<script src="popup.js"></script>
</html>
```

- [ ] **Adım 2: `popup.js` oluştur**

```js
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
```

- [ ] **Adım 3: Commit**

```bash
git add chrome-extension/popup.html chrome-extension/popup.js
git commit -m "feat: E35 — popup login UI + bağlantı durumu"
```

---

## Task 4: background.js — PDF Fetch + Jussi API Gönderim

**Files:**
- Create: `chrome-extension/background.js`

- [ ] **Adım 1: `background.js` oluştur**

```js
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

// ── Mesaj Dinleyici ───────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((mesaj, _sender, yanit) => {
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

        if (pdfBlobs.length === 0 && mesaj.pdfUrls.length > 0) {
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
```

- [ ] **Adım 2: Commit**

```bash
git add chrome-extension/background.js
git commit -m "feat: E35 — background.js PDF fetch + retry + Jussi API gönderim"
```

---

## Task 5: Backend — `/api/kasam/uyap-aktar` Endpoint

**Files:**
- Modify: `app.py` (yeni route ekle, mevcut koda dokunma)
- Create: `tests/test_uyap_aktar.py`

- [ ] **Adım 1: Failing test yaz**

```python
# tests/test_uyap_aktar.py
import io
import json
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from app import app
    return TestClient(app)


@pytest.fixture
def token(client):
    res = client.post("/api/auth/login", json={"kullanici_adi": "jussi", "sifre": "jussi2026"})
    return res.json()["token"]


def test_uyap_aktar_meta_zorunlu(client, token):
    """meta alanı olmadan 422 döner."""
    res = client.post(
        "/api/kasam/uyap-aktar",
        headers={"Authorization": f"Bearer {token}"},
        data={},
    )
    assert res.status_code == 422


def test_uyap_aktar_kasa_olusturur(client, token):
    """Geçerli meta + PDF ile yeni kasa oluşturur."""
    meta = json.dumps({
        "esas_no": "2024/9999",
        "mahkeme": "Test Mahkemesi",
        "davaci": "[TC_KIMLIK_01]",
        "davali": "Test AŞ",
        "dava_turu": "Tüketici",
        "durusma_tar": "",
    })
    pdf_icerik = b"%PDF-1.4 test pdf content"
    res = client.post(
        "/api/kasam/uyap-aktar",
        headers={"Authorization": f"Bearer {token}"},
        data={"meta": meta},
        files=[("belgeler", ("test.pdf", io.BytesIO(pdf_icerik), "application/pdf"))],
    )
    assert res.status_code == 200
    data = res.json()
    assert "kasa_id" in data
    assert data["belgeler"] == 1
    assert data["durum"] == "isleniyor"


def test_uyap_aktar_pdf_olmadan(client, token):
    """PDF olmadan da kasa oluşturur (belgeler: 0)."""
    meta = json.dumps({
        "esas_no": "2024/8888",
        "mahkeme": "Test Mahkemesi",
        "davaci": "Test",
        "davali": "Test",
        "dava_turu": "",
        "durusma_tar": "",
    })
    res = client.post(
        "/api/kasam/uyap-aktar",
        headers={"Authorization": f"Bearer {token}"},
        data={"meta": meta},
    )
    assert res.status_code == 200
    assert res.json()["belgeler"] == 0


def test_uyap_aktar_auth_zorunlu(client):
    """JWT olmadan 401 döner."""
    res = client.post("/api/kasam/uyap-aktar", data={"meta": "{}"})
    assert res.status_code == 401
```

- [ ] **Adım 2: Testi çalıştır — FAIL beklenir**

```bash
pytest tests/test_uyap_aktar.py -v
```

Beklenen çıktı: `404 Not Found` veya `ImportError` — endpoint henüz yok.

- [ ] **Adım 3: `app.py`'e endpoint ekle**

`app.py` içinde `# ── B11:` bölümünden hemen önce şu kodu ekle:

```python
# ── E35: UYAP Chrome Extension — Aktar ────────────────────────────────────

class UyapMeta(BaseModel):
    esas_no:     str = ""
    mahkeme:     str = ""
    davaci:      str = ""
    davali:      str = ""
    dava_turu:   str = ""
    durusma_tar: str = ""


@app.post("/api/kasam/uyap-aktar")
async def uyap_aktar(
    meta: str = Form(...),
    belgeler: list[UploadFile] = File(default=[]),
    kullanici: str = Depends(require_auth),
):
    """UYAP Chrome Extension'dan gelen dava meta + PDF'leri kasaya ekler."""
    import belge_rag

    # meta parse
    try:
        meta_dict = json.loads(meta)
    except json.JSONDecodeError:
        raise HTTPException(400, "meta geçerli bir JSON string olmalı.")

    validated = UyapMeta(**meta_dict)

    # KVKK ikinci geçiş (extension zaten anonimize etti, güvenlik katmanı)
    kasa_adi = _kvkk.anonimize(
        validated.esas_no or validated.mahkeme or "UYAP Davası"
    )
    aciklama = (
        f"Mahkeme: {validated.mahkeme} | Tür: {validated.dava_turu}"
    ).strip(" |")

    # Yeni kasa oluştur
    kasa = _dkdb.dava_olustur(kullanici, kasa_adi, aciklama)
    dava_id = kasa["id"]

    dava_dir = _UPLOADS / kullanici / dava_id
    dava_dir.mkdir(parents=True, exist_ok=True)

    belge_sayisi = 0
    for dosya in belgeler:
        if not dosya.filename:
            continue
        dosya_adi = dosya.filename
        if not dosya_adi.lower().endswith(".pdf"):
            continue

        belge_uuid = str(uuid.uuid4())
        dosya_yolu = str(dava_dir / f"{belge_uuid}.pdf")
        icerik = await dosya.read()
        with open(dosya_yolu, "wb") as f:
            f.write(icerik)

        belge = _dkdb.belge_ekle(dava_id, kullanici, dosya_adi, dosya_yolu, len(icerik))
        # Arka planda indeksle (hata olsa bile kasa oluşturulmuş olur)
        try:
            belge_rag.belge_indeksle(belge["id"], dosya_yolu)
        except Exception:
            pass

        belge_sayisi += 1

    return {
        "kasa_id": dava_id,
        "kasa_url": f"/api/kasam/{dava_id}",
        "belgeler": belge_sayisi,
        "durum": "isleniyor",
    }
```

`app.py` başındaki import satırına `Form` eklendiğinden emin ol:
```python
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
```

- [ ] **Adım 4: Testi çalıştır — PASS beklenir**

```bash
pytest tests/test_uyap_aktar.py -v
```

Beklenen çıktı:
```
tests/test_uyap_aktar.py::test_uyap_aktar_meta_zorunlu      PASSED
tests/test_uyap_aktar.py::test_uyap_aktar_kasa_olusturur    PASSED
tests/test_uyap_aktar.py::test_uyap_aktar_pdf_olmadan       PASSED
tests/test_uyap_aktar.py::test_uyap_aktar_auth_zorunlu      PASSED
```

- [ ] **Adım 5: Tüm testlerin hâlâ geçtiğini doğrula**

```bash
pytest tests/ -v
```

Beklenen: tüm testler PASSED.

- [ ] **Adım 6: Commit**

```bash
git add app.py tests/test_uyap_aktar.py
git commit -m "feat: E35 — POST /api/kasam/uyap-aktar backend endpoint + testler"
```

---

## Task 6: Manuel Test — Uçtan Uca

**Files:**
- Create: `chrome-extension/test/mock_uyap.html`

- [ ] **Adım 1: Mock UYAP sayfası oluştur (selector doğrulama için)**

```html
<!DOCTYPE html>
<html lang="tr">
<head><meta charset="UTF-8"><title>Mock UYAP Dava Sayfası</title></head>
<body>
<h1>UYAP Avukat Portal — Test Sayfası</h1>
<div class="esas-no">2024/12345</div>
<div class="mahkeme-adi">İstanbul 3. İş Mahkemesi</div>
<div class="davaci">Ahmet Yılmaz (05321234567)</div>
<div class="davali">Test Şirketi AŞ</div>
<div class="dava-turu">İş Hukuku</div>
<div class="durusma-tarihi">15.06.2026</div>
<br>
<a href="/belge/ornek1.pdf">dava_dilekce.pdf</a>
<a href="/belge/ornek2.pdf">bilirkisi_raporu.pdf</a>
</body>
</html>
```

- [ ] **Adım 2: Extension'ı Chrome'a yükle ve test et**

```
1. chrome://extensions/ aç
2. "Geliştirici modu" aç
3. "Paketlenmemiş uzantı yükle" → chrome-extension/ klasörünü seç
4. chrome-extension/test/mock_uyap.html dosyasını tarayıcıda aç (file:// URL)
5. Floating buton görünüyor mu? → ✓
6. Butona tıkla → overlay açılıyor mu? → ✓
7. KVKK maskelendi mi? (05321234567 → [TELEFON_01]) → ✓
8. Popup'ta giriş yap (jussi / jussi2026)
9. "Kasaya Ekle ▶" tıkla → backend'e istek gidiyor mu? → ✓
10. GET /api/kasam ile yeni kasanın oluştuğunu doğrula
```

> **Not:** `file://` URL'de `credentials: "include"` PDF fetch'i çalışmaz — bu normal. Gerçek UYAP sayfasında (https://avukat.uyap.gov.tr) test edilmeli.

- [ ] **Adım 3: Commit**

```bash
git add chrome-extension/test/mock_uyap.html
git commit -m "feat: E35 — mock UYAP test sayfası"
```

---

## Tamamlanma Kriteri

- [ ] `pytest tests/test_uyap_aktar.py -v` → 4/4 PASSED
- [ ] `pytest tests/ -v` → tüm testler PASSED
- [ ] Chrome'da extension yüklü, mock sayfada floating buton görünüyor
- [ ] Popup'ta login çalışıyor, bağlantı göstergesi doğru
- [ ] Meta veride KVKK maskesi uygulanmış (overlay'de `[TELEFON_01]` gibi)
- [ ] Gerçek UYAP sayfasında selector'lar doğrulandı (content.js'deki `dene()` fonksiyonu güncellendi)
