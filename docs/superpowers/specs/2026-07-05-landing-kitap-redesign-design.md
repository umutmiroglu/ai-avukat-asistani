# jussi.tr Landing — "Kitap" Redesign Tasarımı

**Tarih:** 2026-07-05
**Dosya:** `landing/index.html` (tek dosya, bağımlılıksız — bu yapı korunur)
**Ön koşul:** Daylight Counsel palet geçişi tamamlandı (commit `f77f672`).

## Özet

Scroll-hijack landing, "kitap" metaforuyla yeniden kurulur: her sahne tam ekran bir
kitap sayfasıdır; scroll, sayfaları soldan ciltli 3D dönüşle çevirir (görünmez kitap —
cilt çerçevesi yok, metafor harekette yaşar). İçerik 7 sahneden 12 sayfalık bölümlü
kitaba genişler; 27 modül 5 tematik bölümde anlatılır.

Kullanıcı kararları: kapsam = içerik güncelleme + görsel zenginlik; animasyon = tam
sayfa cilt dönüşü; içerik = bölümlü kitap; cilt görünürlüğü = görünmez kitap; teknik =
sayfa-tabanlı vanilla motor (kütüphane yok).

## 1. Kitap Yapısı — 12 Sayfa

| # | Sayfa | İçerik |
|---|-------|--------|
| 1 | Kapak | Mevcut hero içeriği kitap kapağı duygusuyla: JUSSI wordmark, tagline, CTA |
| 2 | Sorun | Mevcut pain sahnesi; metinler güncellenir (Lexpera+ChatGPT 4.050 TL kıyası kalır) |
| 3 | İçindekiler | Yeni sayfa: 5 bölüm listesi; satıra tıklama o sayfaya çevirir; nav linkleri buraya bağlanır |
| 4–8 | Bölüm I–V | 27 modül, 5 tematik bölüm (aşağıda) |
| 9 | Nasıl Çalışır | Mevcut 3 adımlı pipeline sahnesi korunur |
| 10 | Fiyat | Mevcut 3 kart; tier bilgileri güncellenir |
| 11 | SSS | Mevcut akordeon korunur |
| 12 | Arka Kapak | CTA — Hesap Oluştur, kapanış |

### Bölümler ve modül dağılımı

- **Bölüm I — Dava Hazırlığı:** Dilekçe Stüdyosu, Şablonlar, HMK Kontrolü, Üslup
  DNA'sı, Adversarial Simülatör, Kazanma Olasılığı
- **Bölüm II — İçtihat & Araştırma:** İçtihat Motoru, Hukuki Asistan, Mevzuat Radarı,
  Etki Analizi, Computable Law, Hukuki Çeviri
- **Bölüm III — Dava Yönetimi:** Dava Kasası (belge RAG, kronoloji, çelişki tespiti,
  karşı taraf analizi), Dava DNA, Sözleşme Risk Skoru, E-Tebligat, UYAP Zekâsı
- **Bölüm IV — Büro & Müvekkil:** Büro Finansı, Büro Zekâ Paneli, Müvekkil Portalı,
  WhatsApp AI, Video Konferans, Beceri Sistemi
- **Bölüm V — Takip & Tahsilat:** İcra Takip Üreteci, Arabuluculuk Asistanı,
  Arabuluculuk Koçu (BATNA), Hukuki Hesaplamalar

Bölüm sayfası düzeni: sol üstte büyük Spectral bölüm numarası; modül adları
kart/liste; köşede stilize mini-UI vinyeti (CSS-çizimi temsilî arayüz — gerçek ekran
görüntüsü değil).

## 2. Sayfa Dönüş Mekaniği

- Belge yüksekliği = `sayfa sayısı × dönüş mesafesi`; dönüş mesafesi ≈ 1.4 ×
  viewport yüksekliği (ekrana göre ölçeklenir; sabit piksel eşiği yok).
- Scroll konumu sürekli değere çevrilir: `küresel ilerleme = sayfaIndeksi +
  dönüşOranı` (örn. 2.35 = 3. sayfa %35 çevrilmiş).
- Aktif sayfa sol kenardan `rotateY(0 → -170deg)` döner; dönüş scroll'a birebir
  bağlı (scrub) — durunca durur, geri sarınca kapanır.
- Derinlik üç katmandan: dönen sayfada ilerlemeye bağlı bükülme-gölge gradyanı;
  altta yere düşen yumuşak gölge; alttaki sayfa 0.92 → 1 opacity ile aydınlanır.
- Sayfanın arka yüzü boş kâğıt dokusu (`backface-visibility`); `perspective:
  1800px` gövdede; dönen sayfada `will-change: transform`.
- Sayfa-yerel ilerleme: içerik reveal'ları sayfa tam açıldığında sıralı fade-up
  (`revealOnce` deseninin sayfa-yerel versiyonu).
- Navigasyon: İçindekiler tıklaması ve nav linkleri `easeScroll` ile hedefe kayar —
  aradaki sayfalar hızlı çevrilerek geçilir (atlama yok).
- Korunanlar: preloader, custom cursor, magnetic butonlar, partikül canvas'ı
  (yalnız kapakta), progress bar → "4 / 12" sayfa göstergesine dönüşür.
- Numara dili: bölüm numaraları Roma (Bölüm I–V), sayfa numaraları her yerde
  Arabic (gösterge "4 / 12", sayfa altı "— 4 —").

## 3. Sayfa İçi Görsel Zenginlik

**Vinyetler** (bölüm başına 1 adet, CSS-çizimi):

| Bölüm | Vinyet |
|-------|--------|
| I | Dilekçe Stüdyosu penceresi — 4 sekmeli dossier, satır satır "yazılan" metin çizgileri |
| II | İçtihat arama kartı — sorgu satırı + belirip sıralanan 3 karar kartı |
| III | Kronoloji — soldan sağa çizilen timeline, sırayla parlayan noktalar |
| IV | Büro Zekâ paneli — yükselen mini bar grafik + WhatsApp balonu |
| V | İcra hesabı — sayaçla artan tutar satırı |

**Sayaçlar:** Sorun sayfasında "4.050 TL"; İçindekiler'de "10.463 içtihat · 27 modül ·
8 hukuk dalı" — sayfa açılınca 0'dan sayar (600ms, ease-out).

**Mikro dokunuşlar:** Bölüm numaralarında mürekkep-dolma (opacity +
letter-spacing daralması); her sayfa altında `— 4 —` sayfa numarası (görünmez
kitabın tek kalıcı iması); modül kartlarında hover köşe kıvrımı (16px, sağ üst).

**Ölçülülük:** sayfa başına en fazla 1 vinyet + 1 sayaç; animasyonlar tek seferlik;
döngülü animasyon yok.

## 4. Mobil, Erişilebilirlik, Performans

- **Mobil (≤768px):** 3D dönüş kapalı; sayfalar dikey akışta alt alta; reveal'lar
  korunur; İçindekiler anchor listesi olur.
- **Reduced motion:** `prefers-reduced-motion: reduce` → dönüşler anlık geçiş.
- **Erişilebilirlik:** tüm sayfalar DOM'da (display:none yok) → Ctrl+F ve ekran
  okuyucu çalışır; görünmeyen sayfalara `aria-hidden` + `inert`; PageDown/PageUp
  ve ok tuşları sayfa çevirir.
- **Performans:** yalnız aktif + komşu 2 sayfada `will-change`; dönüş yokken
  transform temizlenir; vinyet animasyonları yalnız sayfa görünürken. Hedef: 60fps
  dönüş, Lighthouse perf ≥ 90.
- **SEO:** eksik `og:image`, `og:description` meta etiketleri eklenir.

## 5. Teknik Mimari

- Tek dosya (`landing/index.html`), sıfır bağımlılık korunur.
- `PAGES` config dizisi: `{ id, baslik, romaNo, bolum? }` — sayfa eklemek dizi
  elemanı + `<section>` eklemekten ibaret.
- Motor iki parça: `scrollY → { pageIndex, turnProgress }` çeviren saf fonksiyon
  (~80 satır) + rAF `render()` (mevcut desen).
- Eski motor (7200px sabit eşikli crossfade `update()`) tamamen silinir;
  `revealOnce`, `easeScroll`, preloader, cursor, magnetic, FAQ toggle korunur.

## 6. Test ve Doğrulama

- Headless Chrome, 3 viewport (1440×900, 1024×768, 390×844) ekran görüntüsü;
  animasyon donması için `*{transition:none;animation:none}` kopya tekniği.
- Scroll matematiği: sayfa-indeks fonksiyonuna inline `console.assert` test bloğu
  (yalnız `localhost`ta çalışır).
- Manuel kontrol listesi: scrub ileri/geri, İçindekiler navigasyonu, klavye,
  reduced-motion, mobil akış, Ctrl+F.

## Kapsam Dışı

- Gerçek ürün ekran görüntüleri (vinyetler CSS-çizimi temsilîdir)
- Landing dışı sayfalar (blog, docs vb. yok)
- Analytics/tracking eklenmesi
- Çoklu dil (site Türkçe kalır)
