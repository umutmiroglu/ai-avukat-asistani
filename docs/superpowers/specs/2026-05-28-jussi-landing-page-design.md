# Jussi Landing Page — Design Spec

**Tarih:** 2026-05-28  
**Durum:** Onaylı — implementasyona hazır

---

## 1. Proje Özeti

`jussi.tr` domain'inde yayınlanacak tanıtım sitesi. Hedef: avukatları ürünü keşfettirip `api.jussi.tr`'de hesap oluşturmaya yönlendirmek.

**Birincil CTA:** "HESAP OLUŞTUR" → `https://api.jussi.tr`  
**Hedef kitle:** Solo avukatlar ve küçük hukuk büroları, Türkiye  
**Konum:** `landing/` klasörü, bu repo → Vercel deploy → `jussi.tr`

---

## 2. Tech Stack

- **Saf HTML5 + CSS3 + Vanilla JS** — framework yok, build adımı yok
- Google Fonts: `Source Serif 4` (serif başlıklar) + `Plus Jakarta Sans` (body)
- Animasyonlar: CSS keyframes + `IntersectionObserver` API
- Tek dosya: `landing/index.html` (self-contained, inline CSS + JS)
- Deploy: Vercel root directory = `landing/`

---

## 3. Tasarım Sistemi — "Midnight Counsel"

### Renkler
```
--navy:     #0D1B2A   /* arka plan, ana zemin */
--navy-1:   #0A1420   /* daha koyu bölümler */
--navy-2:   #111E30   /* öne çıkan kart arka planı */
--gold:     #D4AF5A   /* şampanya altın — başlık aksan, CTA */
--gold-dim: #B8973A   /* gradient başlangıç */
--silver:   #8BAABB   /* body metin, açıklamalar */
--silver-2: #6A8FA8   /* ikincil metin, subtitle */
--silver-3: #A8C4D4   /* vurgulu silver — strong tagları */
--cream:    #EDE8DF   /* birincil metin rengi */
--muted:    #4A6A80   /* placeholder, footer metin */
```

### Tipografi
- **Display/H1:** Source Serif 4, 700 weight, italic em → altın renk
- **H2–H3:** Source Serif 4, 600–700 weight
- **Body:** Plus Jakarta Sans, 400–500 weight
- **Label/eyebrow:** Plus Jakarta Sans, 10–11px, letter-spacing: 4px, uppercase
- **Fiyat:** Source Serif 4, 700 weight, altın renk

### Sınırlar & Detaylar
- Köşe yuvarlaklığı: max 4px (keskin, hukuki his)
- Altın çizgi: `linear-gradient(90deg, #D4AF5A, #8BAABB, transparent)`
- Izgara separatörler: `1px solid rgba(212,175,90,0.08)`
- Backdrop blur: nav'da `blur(14px)`
- Dekoratif `§` sembolü: `rgba(212,175,90,0.03)` opacity, büyük serif

---

## 4. Animasyon Sistemi

### Hero (sayfa yüklenmesinde — tetikleyici: load)
| Element | Animasyon | Gecikme |
|---|---|---|
| Eyebrow çizgisi | `width: 0 → 48px` | 0.3s |
| Eyebrow metni | `translateX(12px) → 0` + fade | 0.6s |
| H1 satırı | `translateY(110%) → 0` (clip mask) | 0.5s |
| Subtitle | `translateY(110%) → 0` (clip mask) | 0.7s |
| Gold divider çizgisi | `width: 0 → 72px` | 1.1s |
| Açıklama metni | `translateY(18px) → 0` + fade | 1.0s |
| Fiyat kutusu | fade-up + sürekli `pricePulse` | 1.2s |
| CTA row | fade-up | 1.35s |
| İstatistikler | fade-up | 1.5s |
| Dekoratif `§` | `scale(0.92) → 1` + opacity 0 → 0.032 | 0.4s |

### Sayaç Animasyonları (hero stats)
- `0 → 19+`, `0 → %63`, `0 → 8`, `0 → 10K+`
- Duration: 1600ms, easing: `cubic-bezier(0.16, 1, 0.3, 1)` (ease-out cubic)
- Tetikleyici: hero yüklendikten 1.8s sonra

### CTA Butonu
- Sürekli shimmer efekti: beyaz diagonal ışık soldan sağa kayar (3s interval)
- Hover: `translateY(-2px)` + hafif opacity düşüşü

### Nav
- Başlangıç: şeffaf, border yok
- Scroll > 40px: `background rgba(10,20,32,0.92)` + `backdrop-filter: blur(14px)` + gold border alt çizgi
- Transition: 0.4s ease

### Scroll Tetikli (IntersectionObserver, threshold: 0.12)
| Class | Animasyon |
|---|---|
| `.reveal` | `translateY(32px) → 0` + fade, 0.75s |
| `.reveal-left` | `translateX(-32px) → 0` + fade, 0.75s |
| `.reveal-right` | `translateX(32px) → 0` + fade, 0.75s |
| `.stagger > *` | Her çocuk 100ms gecikme farkıyla fade-up |
| `.draw-line` | `width: 0 → 64px`, 1s ease |
| `.step-connector-line` | `width: 0 → 100%`, 1.2s ease (stagger visible'dan 400ms sonra) |

### Micro-interactions
- Feature kartları hover: alt gold çizgi `scaleX(0) → 1` soldan sağa
- Pain point kartları hover: `border-bottom-color` → gold
- FAQ accordion: `max-height` transition, ok 45° döner
- Pricing CTA hover: `translateY(-1px)` + opacity

### Arka Plan
- Hero: diyagonal çizgi deseni (`repeating-linear-gradient`) + radyal gradyanlar
- `bgPulse` keyframe: opacity 0.7 ↔ 1, 8s infinite alternate

---

## 5. Section Listesi ve İçerik

### 5.1 Nav (fixed, z-index: 100)
- **Sol:** `J.USSI` logo (nokta altın renk)
- **Sağ:** Özellikler · Nasıl Çalışır · Fiyat · SSS · [HESAP OLUŞTUR buton]
- Scroll'da cam efekti

### 5.2 Hero
**Layout:** Magazine cover — sol hizalı, tam yükseklik  
**Içerik:**
- Eyebrow: `YAPAY ZEKA · TÜRK HUKUKU` (gümüş, spaced)
- H1: `Hukuki Zeka,` (cream) — `Zeka` italik altın
- Subtitle: `artık erişilebilir fiyatta.` (gümüş-2, italic serif, light weight)
- Gold-silver gradient çizgi (divider)
- Açıklama: "19+ modül, 8 hukuk dalı, 10.463 içtihat. CrewAI çok-ajan mimarisi ile dakikalar içinde 4 bölümlü Hukuki Dossier — analiz, dilekçe, strateji, emsal."
- Fiyat kutusu: `1.500 TRY / ay` (pulse border animasyonu)
- CTA: `HESAP OLUŞTUR` (gold gradient buton, shimmer) + `Nasıl Çalışır? ↓` (ghost link)
- Stats: 19+ Modül · %63 Tasarruf · 8 Hukuk Dalı · 10K+ İçtihat (sayaç)
- Dekoratif `§` sağda, çok düşük opacity

### 5.3 Acı Noktaları (Pain Points)
**Başlık:** "Bildik sorunlar," — subtitle: "Avukatlık zaten yeterince karmaşık. Araçların bunu zorlaştırması gerekmiyor."  
**Layout:** 2×2 kart grid (stagger animasyon)

| İkon | Başlık | Açıklama |
|---|---|---|
| ⏳ | Dilekçe yazmak saatler alıyor | Her dava için emsal taraması, format araştırması, taslak. Hukuki analiz yerine yazı işleri. |
| 🔍 | İçtihat bulmak zahmetli | Binlerce karar arasında ilgili emsal bulmak sistemsiz ve zaman alıcı. |
| 🔄 | Her dava sıfırdan başlıyor | Benzer davaların analizleri, stratejileri, dilekçeleri — her seferinde yeniden üretiliyor. |
| 🔗 | Araçlar birbirine bağlı değil | Araştırma, yazma, hesaplama — dağınık platformlar, sürekli geçiş. |

**Solution banner** (altın bordered): "Jussi tüm bunları *tek platformda* çözüyor." + bounce ok animasyonu

### 5.4 Özellikler
**Başlık:** "Her dava için doğru araç."  
**Layout:** 3×3 grid, her kart hover'da alt gold çizgi

| İkon | Başlık | Tag |
|---|---|---|
| ⚖️ | Hukuki Dossier | ÇEKIRDEK ÖZELLİK |
| 📚 | İçtihat Motoru | RAG + ChromaDB |
| 📊 | Kazanma Analizi | Llama 4 · Maverick |
| 🏛️ | 8 Hukuk Dalı | hierarchy.yaml |
| 📋 | Dilekçe Stüdyosu | UDF + DOCX + PDF |
| 🔔 | Mevzuat Radar | Günlük Tarama |
| 🤝 | Arabuluculuk Asistanı | Arabuluculuk Kanunu |
| 📱 | Desktop + Mobil | Tauri · Flutter · MV3 |
| 🔒 | KVKK Uyumlu | P0 Güvenlik ✓ |

### 5.5 Nasıl Çalışır
**Başlık:** "3 adımda Hukuki Dossier."  
**Layout:** Yatay 3 adım, aralarında altın çizgi (scroll'da uzar)

| Adım | Başlık | Açıklama | Detail |
|---|---|---|---|
| I | Davayı Anlatın | 6 alan form | "İşe iade davası açmak istiyorum..." |
| II | Yapay Zeka Çalışır | Baş Hakim → 2 avukat → inceleme → nihai hüküm | İş Hukuku → Llama 4 Maverick |
| III | Dossier'i Alın | 4 bölüm: Analiz, Dilekçe, Strateji, Emsal | PDF · DOCX · UYAP UDF |

### 5.6 Fiyatlandırma
**Başlık:** "Büronuzun ölçeğine göre seçin."  
**Sub:** "14 gün ücretsiz deneme. Kredi kartı gerekmez."  
**Layout:** 3 kolon, ortadaki featured (üst altın border, "EN POPÜLER" badge)

| Tier | Fiyat | Limit | Özellikler |
|---|---|---|---|
| Stajyer | Ücretsiz | 5 dava/ay | Dossier temel, içtihat, hesaplama |
| Solo Pro ⭐ | 1.500 TRY/ay | 150 dava/ay | Tüm 19 modül, Desktop+Mobil, Kazanma, UYAP Extension, Müvekkil Portalı |
| Büro Pro | Özel fiyat | Sınırsız | Çok kullanıcı, fine-tuning, SLA, öncelikli destek |

### 5.7 SSS (Accordion)
6 soru, accordion (tek seferde bir açık):

1. Jussi hukuki tavsiye veriyor mu? → hukuki analiz asistanı, nihai sorumluluk avukatta
2. Verilerim güvende mi? → KVKK, JWT, Paddle, güvenlik denetimi
3. Hangi hukuk dallarını destekliyor? → 8 dal listesi
4. Desktop uygulaması hangi sistemlerde? → Windows .msi, macOS yol haritasında, web+mobil hepsi
5. İçtihat veritabanı güncel mi? → 10.463 karar, Resmi Gazete günlük
6. Aboneliği iptal edebilir miyim? → taahhüt yok, Paddle üzerinden

### 5.8 Footer
- **Logo + açıklama:** "Türk hukuku için özerk yapay zeka danışmanı."
- **Sütunlar:** Ürün / Hukuki / İletişim
- **Alt bar:** © 2026 Jussi + Gizlilik · KVKK · Koşullar

---

## 6. Section Arası Geçişler

Her section arası: `height: 1px`, `linear-gradient(90deg, transparent, rgba(212,175,90,0.18), rgba(138,170,187,0.12), transparent)`

Alternan arka planlar:
- Hero: `#0D1B2A`
- Pain Points: `#0A1420` (navy-1)
- Features: `#0D1B2A`
- How it Works: `#0A1420`
- Pricing: `#0D1B2A`
- FAQ: `#0A1420`
- Footer: `#0A1420`

---

## 7. Responsive

- **Desktop (≥1024px):** Tüm multi-column layout'lar aktif
- **Tablet (768–1023px):** Features 2 kolon, pain points 2 kolon, pricing 1 kolon
- **Mobil (<768px):** Tüm grid'ler 1 kolon, nav hamburger menüye dönüşür, hero font boyutları küçülür

---

## 8. SEO & Meta

```html
<title>Jussi — Türk Hukuku için Yapay Zeka Danışmanı</title>
<meta name="description" content="19+ modül, 8 hukuk dalı, 10.463 içtihat. CrewAI ile saniyeler içinde Hukuki Dossier. Solo Pro 1.500 TRY/ay.">
<meta property="og:title" content="Jussi — Hukuki Zeka, Artık Erişilebilir">
<meta property="og:description" content="Türk hukuku için özerk yapay zeka danışmanı.">
<meta property="og:url" content="https://jussi.tr">
<link rel="canonical" href="https://jussi.tr">
```

---

## 9. Rakip Referans Yok

Site içinde hiçbir rakip marka adı geçmez. Acı noktaları kendi değer önermesiyle anlatılır.

---

## 10. Vercel Deploy

```
landing/
  index.html   ← tek dosya, self-contained
  vercel.json  ← { "rewrites": [{ "source": "/(.*)", "destination": "/index.html" }] }
```

Custom domain: `jussi.tr` → Vercel DNS ayarları
