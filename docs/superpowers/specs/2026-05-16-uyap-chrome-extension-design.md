# UYAP Chrome Extension — Tasarım Dokümanı

**Tarih:** 2026-05-16  
**Durum:** Onaylandı  
**Özellik:** Grup E #35 — UYAP Entegrasyonu

---

## Özet

UYAP avukat portalında açık olan dava sayfasını tespit eden, meta veriyi ve PDF eklerini çekip Jussi'nin Dava Kasası'na gönderen bir Chrome extension. Sadece okuma — UYAP'a hiçbir şey yazılmaz.

---

## Kapsam

- UYAP avukat portalından dava meta verisi + PDF ekleri okuma
- KVKK anonimleştirmesi (JS portu) — ham isim hiçbir zaman API'ye gitmiyor
- Jussi Dava Kasası'na otomatik kasa oluşturma + PDF indeksleme
- Local (localhost:8080) → remote (api.jussi.tr) fallback bağlantısı
- JWT auth (chrome.storage.local)
- Floating buton + kullanıcı onay ekranı

**Kapsam dışı:** UYAP'a belge gönderme, otomatik form doldurma, native messaging.

---

## Dosya Yapısı

```
chrome-extension/
  manifest.json          — Manifest V3, permissions, content script tanımları
  content.js             — UYAP DOM parse, floating buton inject
  background.js          — Service worker: PDF indir, Jussi API'ye gönder
  popup.html             — Login UI + bağlantı durumu (HTML)
  popup.js               — Popup mantığı
  styles.css             — Floating buton + overlay stilleri
  icons/                 — 16/48/128px ikonlar (Jussi logosu)
```

---

## Mimari

```
UYAP dava sayfası
  → content.js  DOM parse (esas no, mahkeme, taraflar, PDF linkleri)
  → Floating buton → kullanıcı "Kasaya Ekle" tıklar
  → KVKK anonimleştirme (JS) → onay overlay
  → Kullanıcı onaylar
  → background.js'e mesaj: { meta, pdfUrls[] }
  → background.js PDF'leri session cookie ile fetch eder
  → localhost:8080/health dener (1s timeout) → başarısızsa api.jussi.tr
  → POST /api/kasas/yeni (JWT + meta + PDF'ler multipart)
  → Dava Kasası'nda yeni kasa oluşur, PDF'ler ChromaDB'ye indekslenir
  → kasa_id döner → popup'ta "Kasayı Aç" linki
```

---

## İzinler (manifest.json)

```json
"permissions": ["activeTab", "storage", "downloads"],
"host_permissions": [
  "https://avukat.uyap.gov.tr/*",
  "http://localhost:8080/*",
  "https://api.jussi.tr/*"
]
```

---

## UYAP Sayfa Tespiti & DOM Parse

**URL pattern:**
```
https://avukat.uyap.gov.tr/*/dava-detay*
https://avukat.uyap.gov.tr/*/dosya*
```

**Çekilen meta veriler:**
| Alan | DOM Selector (tahmini — gerçek sayfada doğrulanacak) |
|------|------------------------------------------------------|
| Esas No | `.esas-no`, `#esasNo` |
| Mahkeme | `.mahkeme-adi` |
| Davacı / Davalı | `.taraf-bilgisi` |
| Dava Türü | `.dava-turu` |
| Duruşma Tarihi | `.durusma-tarihi` |

**PDF tespiti:**
```js
document.querySelectorAll('a[href*=".pdf"], a[href*="belge-indir"]')
```

**Fallback:** DOM parse başarısız olursa (UYAP tasarım değişikliği) floating buton gri olur. Hover'da "Sayfa yapısı tanınamadı — manuel giriş için Jussi'yi açın" mesajı gösterir. Sessizce çökmez.

> Selector'lar geliştirme sırasında gerçek UYAP sayfasında inspect edilerek kesinleştirilecek. Değişirse yalnızca `content.js` güncellenir.

---

## Floating Buton & Onay Overlay

**Floating buton:**
- Sağ alt köşe, `position: fixed` — UYAP arayüzüyle çakışmaz
- 3 durum: 🔵 Hazır / ⚪ Gri (tanınamadı) / 🔄 Yükleniyor

**Onay overlay:**
```
┌─────────────────────────────────────┐
│  Jussi — Kasaya Ekle                │
│                                     │
│  Esas No:  2024/1234                │
│  Mahkeme:  İstanbul 3. İş Mah.      │
│  Davacı:   [KVKK_01]                │
│  Davalı:   [KVKK_02]                │
│                                     │
│  Ekler (3 PDF):                     │
│  ☑ dava_dilekce.pdf                 │
│  ☑ bilirkisi_raporu.pdf             │
│  ☑ tanık_ifadesi.pdf                │
│                                     │
│  [İptal]        [Kasaya Ekle ▶]     │
└─────────────────────────────────────┘
```

**KVKK:** Meta veriye anonimleştirme overlay gösterilmeden önce uygulanır. Ham isim hiçbir zaman API'ye gitmez.

**Gönderim sonrası:** Başarı → buton 3sn yeşil. Hata → kırmızı + "Tekrar dene".

---

## Background Service Worker

**PDF indirme:**
```js
const response = await fetch(pdfUrl, { credentials: "include" })
// UYAP oturumu tarayıcıda açık — session cookie otomatik taşınır
```

**Bağlantı seçimi:**
```js
async function apiBase() {
    try {
        await fetch("http://localhost:8080/health", { signal: AbortSignal.timeout(1000) })
        return "http://localhost:8080"
    } catch {
        return "https://api.jussi.tr"
    }
}
```

**Hata yönetimi:**
| Senaryo | Davranış |
|---------|----------|
| PDF fetch 403 | O PDF atlanır, diğerleri gönderilir, kullanıcı uyarılır |
| Jussi API timeout | 3 kez retry, sonra hata mesajı |
| JWT süresi dolmuş | Popup'ta "Yeniden giriş yap" bildirimi |
| PDF > 50MB | Uyarı gösterilir, kullanıcı onaylarsa gönderilir |

---

## Popup UI

**Giriş yapılmamış:**
- Kullanıcı adı + şifre formu
- `POST /api/auth/login` → JWT → `chrome.storage.local`

**Giriş yapılmış:**
- Kullanıcı adı + bağlantı göstergesi (Yerel / Bulut / Bağlantı yok)
- Son işlem özeti
- "Kasayı Aç" butonu (Tauri varsa öne getirir, yoksa api.jussi.tr açar)
- "Çıkış Yap"

---

## Backend: `/api/kasas/yeni` Endpoint

**`app.py`'e eklenecek yeni route:**

```
POST /api/kasas/yeni
Authorization: Bearer <jwt>
Content-Type: multipart/form-data

meta: str              ← JSON string
belgeler: List[UploadFile]
```

**İşlem sırası:**
1. `meta` parse + KVKK ikinci geçiş
2. `dava_kasasi_db.py` → yeni kasa kaydı
3. Her PDF → `belge_rag.py` → ChromaDB indeksle
4. `kasa_id` döner

**Yanıt:**
```json
{
  "kasa_id": "abc123",
  "kasa_url": "/kasas/abc123",
  "belgeler": 3,
  "durum": "isleniyor"
}
```

`dava_kasasi_db.py` ve `belge_rag.py` değişmez — yalnızca `app.py`'e yeni route eklenir.

---

## Mevcut Kodla Entegrasyon

| Mevcut modül | Kullanım |
|---|---|
| `kvkk.py` | JS'e port edilir (regex aynı mantık) |
| `auth.py` | `/api/auth/login` endpoint'i aynen kullanılır |
| `dava_kasasi_db.py` | Yeni kasa oluşturma |
| `belge_rag.py` | PDF → ChromaDB indeksleme |
| `app.py` | Yalnızca 1 yeni route eklenir |

---

## Geliştirme Sırası

1. `chrome-extension/` dizini + `manifest.json`
2. `content.js` — floating buton + DOM parse (selector'ları gerçek UYAP'ta doğrula)
3. `popup.html/js` — login + bağlantı durumu
4. `background.js` — PDF fetch + API gönderim
5. `app.py` — `/api/kasas/yeni` endpoint
6. Uçtan uca test: UYAP dava sayfası → Dava Kasası
