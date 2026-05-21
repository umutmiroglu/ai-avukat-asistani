// chrome-extension/content.js

// ── XSS Escape ────────────────────────────────────────────────────────────
function esc(str) {
    if (!str) return "";
    return str.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
              .replace(/"/g,"&quot;").replace(/'/g,"&#39;");
}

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
    return !!(meta.esas_no || meta.mahkeme);
}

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
    document.getElementById("jussi-overlay")?.remove();

    const anonMeta = {
        esas_no:     _meta.esas_no,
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
        <div class="meta-satir"><span class="meta-etiket">Esas No</span><span>${esc(anonMeta.esas_no) || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Mahkeme</span><span>${esc(anonMeta.mahkeme) || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Davacı</span><span>${esc(anonMeta.davaci) || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Davalı</span><span>${esc(anonMeta.davali) || "—"}</span></div>
        <div class="meta-satir"><span class="meta-etiket">Tür</span><span>${esc(anonMeta.dava_turu) || "—"}</span></div>
        <div style="margin-top:10px;font-weight:bold;">Ekler (${_pdfler.length} PDF):</div>
        <div class="pdf-liste">
            ${_pdfler.length === 0
                ? '<div style="color:#888">PDF bulunamadı</div>'
                : _pdfler.map((p, i) => `
                    <div class="pdf-satir">
                        <input type="checkbox" id="pdf_${i}" checked data-url="${esc(p.url)}" data-ad="${esc(p.ad)}">
                        <label for="pdf_${i}">${esc(p.ad)}</label>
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
            if (chrome.runtime.lastError) {
                btn.className = "hata";
                btn.innerHTML = "✗ Hata — Tekrar dene";
                btn.disabled = false;
                btn.addEventListener("click", overlayGoster, { once: true });
                return;
            }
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

// ── B3: UYAP Zeka — Otomatik Olay Tespiti ────────────────────────────────

/**
 * UYAP sayfasındaki URL ve DOM değişikliklerini izler.
 * Yeni dava, duruşma tarihi, karar gibi olayları tespit edip
 * Jussi backend'ine bildirir.
 */

function uyapOlayGonder(olay) {
    chrome.runtime.sendMessage({ action: "uyapOlay", olay }, () => {
        if (chrome.runtime.lastError) {
            // Sessizce devam et — olay kayıp olsa da kullanıcıyı engelleme
        }
    });
}

function uyapKararTespitEt() {
    // Karar sayfası göstergeleri
    const kararEl = document.querySelector(
        ".karar-sonucu, #kararDetay, [data-karar-tipi], .mahkeme-karari"
    );
    if (!kararEl) return;

    const kararMetni = kararEl.innerText.trim();
    if (!kararMetni || kararMetni.length < 10) return;

    const meta = metaVeriCek();
    uyapOlayGonder({
        olay_tipi: "karar",
        dava_no: meta.esas_no,
        mahkeme: meta.mahkeme,
        aciklama: kararMetni.slice(0, 500),
        ek_veri: { url: location.href },
    });
}

function uyapDurusmaTespitEt() {
    // Duruşma tarihi belirlendi göstergeleri
    const durusmaEl = document.querySelector(
        ".durusma-tayin, #durusmaTarihiAtandi, [data-durusma-yeni], .durusma-bildirim"
    );
    if (!durusmaEl) return;

    const durusmaMetni = durusmaEl.innerText.trim();
    if (!durusmaMetni) return;

    const meta = metaVeriCek();
    uyapOlayGonder({
        olay_tipi: "durusma_tarihi",
        dava_no: meta.esas_no,
        mahkeme: meta.mahkeme,
        aciklama: durusmaMetni.slice(0, 300),
        ek_veri: { durusma_tarihi: meta.durusma_tar, url: location.href },
    });
}

function uyapYeniDavaTespitEt() {
    // Yeni dava oluşturma sayfası göstergesi
    const yeniDavaEl = document.querySelector(
        ".dava-acildi, #yeniDavaOnay, [data-dava-yeni='true']"
    );
    if (!yeniDavaEl) return;

    const meta = metaVeriCek();
    if (!meta.esas_no) return;

    uyapOlayGonder({
        olay_tipi: "yeni_dava",
        dava_no: meta.esas_no,
        mahkeme: meta.mahkeme,
        aciklama: `Yeni dava: ${meta.dava_turu || "Belirtilmemiş"}`,
        ek_veri: {
            davaci: meta.davaci,
            davali: meta.davali,
            dava_turu: meta.dava_turu,
            url: location.href,
        },
    });
}

// URL değişimlerini izle (SPA navigasyonu)
let _sonUrl = location.href;
let _olaySayac = {};

const _urlGozlemci = new MutationObserver(() => {
    if (location.href === _sonUrl) return;
    _sonUrl = location.href;
    _olaySayac = {};  // Yeni sayfa — sayaçları sıfırla

    // Kısa gecikmeyle DOM'un yüklenmesini bekle
    setTimeout(() => {
        uyapKararTespitEt();
        uyapDurusmaTespitEt();
        uyapYeniDavaTespitEt();
    }, 1500);
});

_urlGozlemci.observe(document.body, { childList: true, subtree: true });

// ── Başlat ────────────────────────────────────────────────────────────────
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
        butonOlustur();
        // İlk yüklemede de olay tespiti yap
        setTimeout(() => {
            uyapKararTespitEt();
            uyapDurusmaTespitEt();
        }, 2000);
    });
} else {
    butonOlustur();
    setTimeout(() => {
        uyapKararTespitEt();
        uyapDurusmaTespitEt();
    }, 2000);
}
