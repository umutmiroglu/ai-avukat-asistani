# UI/UX Cilalama Batch'i — Tasarım Dokümanı

**Tarih:** 2026-07-06
**Kapsam:** Desktop (Tauri + React) frontend görsel/UX cilalama
**Durum:** Onaylandı (brainstorming) → plan aşamasına geçiliyor

## Amaç

Kullanıcının uygulamayı gezerken tespit ettiği görsel/UX tutarsızlıklarını
gidermek. Tümü frontend (`desktop/src/`) değişikliğidir; backend'e dokunulmaz.

## Kapsam Dışı (önemli)

Brainstorming'de netleşti: aşağıdakiler **gerçek bug değil**, yerel sahte
backend (`dev_login_stub.py`) artefaktıdır ve bu batch'e dahil DEĞİLDİR:

- **Finans sekmesi "hata"** — stub `/api/finans/rapor`'a `[]` döndürüyor,
  `rapor.aylik_gelir.map(...)` patlıyor. Production'da endpoint gerçek objeyi
  döndürür, sorun yoktur.
- **Kazanma "bug"** — aynı kök neden (stub `[]` → `.map` çökmesi).
- **Arabuluculuk/İcra belge üretimi** — backend'e iş gönderir; stub ile gerçek
  belge üretilemez. Bu batch'te yalnızca ilgili **buton görünümü** düzeltilir.

Bu sekmeler ErrorBoundary sayesinde artık tüm uygulamayı çökertmiyor; yerelde
hata paneli gösteriyor. Gerçek veri diğer PC / VPS'te görülür.

## İş Kalemleri

### A) Paylaşılan outline-ikon altyapısı + emoji göçü

**Sorun:** Sidebar profesyonel outline SVG ikonlar (`Dashboard.tsx` içindeki
`Icons`, `stroke=currentColor`, dolgusuz) kullanırken, sekmelerin **içinde**
~300 renkli emoji var (240'ı `✓`, kalanı 📊👤💰📋🎯📄 vb.). Tutarsız ve
"Midnight Counsel" tasarım diliyle uyumsuz.

**Karar:** Kapsam = **hepsi** (dekoratif + `✓/✗/⚠` gibi anlam işaretleri dahil).
Anlam işaretleri semantik renk alır (check=yeşil, x=kırmızı, warn=amber).

**Yaklaşım:**
1. Yeni dosya `desktop/src/icons.tsx`:
   - `ico(d, extra?)` yardımcısı (Dashboard'dan taşınır) — tek/çok path SVG.
   - `<Ikon name size color />` bileşeni + adlandırılmış ikon seti. Kapsanacak
     kavramlar (emoji envanterinden): grafik, kişi, para, liste/pano, hedef,
     belge, arama, kıvılcım/AI, terazi, tokmak, klasör, takvim, uyarı, onay,
     çarpı, ok, kalem, çöp, indir, yükle, gönder vb.
   - Semantik yardımcılar: `<Ikon name="check" />` yeşil, `x` kırmızı, `warn` amber.
2. `Dashboard.tsx` içindeki `Icons` objesi `icons.tsx`'ten beslenir (duplikasyon
   kaldırılır; sidebar görünümü değişmez).
3. ~30 sekme dosyasında emoji → `<Ikon>` değişimi. Dosya dosya, gruplar hâlinde.
   - `✓ Var` → `<Ikon name="check" /> Var` deseni.
   - Buton/başlık emojileri → eşleşen outline ikon, metin korunur.

**Etkilenen dosyalar (emoji envanteri, azalan):** ArabuluculukKocSekmesi,
DilekceSekmesi, DavaKasasiSekmesi, DavaDnaSekmesi, SablonSekmesi, UslupSekmesi,
SkillsSekmesi, LegalTextRenderer, WhatsAppSekmesi, KazanmaSekmesi, UyapZekaSekmesi,
EkonomiSekmesi, AdversarialSekmesi, IctihatSekmesi, EtebligatSekmesi,
ComputableLawSekmesi, RadarSekmesi, OnboardingModal, CeliskiSekmesi,
KarsilastirmaPanel, BuroZekaSekmesi, AiYenidenYazMenu, TanikSorgulamaPanel,
SozlesmeAnalizi, RiskTablosu, FinansSekmesi ve diğerleri.

### B) Sekme bazlı görsel düzeltmeler

**B1 — PolitikaSekmesi alt-sekme butonları.** "Büro Politikaları" / "Büro Kimliği"
butonları Tailwind class'larıyla yazılmış (`bg-[var(--blue)] text-white`) ve
**tanımsız** `var(--text-muted)` / `var(--text-2)` değişkenlerini kullanıyor →
kötü görünüyor. Uygulamanın geri kalanının inline-style + altın-vurgu tab
desenine (bkz. EtebligatSekmesi/FinansSekmesi `TAB()` deseni) çevrilecek.

**B2 — EtebligatSekmesi Gelen/Giden/Gönder tab butonları.** Padding ve font-size
artırılarak büyütülecek (tık alanı + okunabilirlik).

**B3 — Arabuluculuk & İcra birincil butonları.** "Oluştur" / "Belgeleri Oluştur"
submit butonları uygulamanın birincil-buton stiline getirilecek (diğer sekmelerle
tutarlı). Yalnızca görünüm; backend akışı değişmez.

**B4 — ComputableLawSekmesi Türkçeleştirme.** Görünen İngilizce metinler
Türkçeleştirilecek: alt sekme adları (studio→Stüdyo, library→Kütüphane,
evaluate→Değerlendir), node/düğüm etiketleri, buton ve boş-durum metinleri.
Kod içi tip adları (`AltSekme = "studio"...`) değişebilir ama kullanıcıya görünen
tüm string'ler Türkçe olur.

### C) Tutorial genişletme

**Sorun:** `tour-config.ts` (`TUR_ADIMLARI`) yalnızca ~11 sekmeyi kapsıyor,
adımlar kısa. Kullanıcı: detaylı + tüm modüllerde istiyor.

**Karar:** 27 sekmenin tamamı, her birine 2-4 adım, açıklayıcı (ne işe yarar +
nasıl kullanılır + ipucu).

**Yaklaşım:**
1. `tour-config.ts` — eksik ~16 sekme için tur adımları eklenir, mevcut ~11
   zenginleştirilir.
2. Tur adımları `data-tur="..."` seçicilerini hedefler. Kapsanmayan sekmelerdeki
   hedef elemanlara gereken `data-tur` etiketleri eklenir.
3. `TourOverlay.tsx` — hedef seçici bulunamazsa güvenli davranış doğrulanır
   (adım atlanır veya genel intro gösterilir; gerekiyorsa küçük bir dayanıklılık
   düzeltmesi yapılır).

## Uygulama Sırası

1. `icons.tsx` altyapı + Dashboard `Icons` refactor (görünüm değişmeden).
2. Emoji göçü — sekme grupları hâlinde.
3. Görsel düzeltmeler (B1–B4).
4. Tutorial genişletme (C).

## Test / Doğrulama

- Değişiklikler tauri dev'de HMR ile canlı görülür.
- `desktop/` Vitest smoke testleri (mevcut 75+ test) kırılmamalı: `npm run test`.
- ErrorBoundary korumada kalır.
- Her sekme açıldığında beyaz ekran / import hatası olmamalı (icons.tsx doğru
  export eder).

## Riskler

- **Hacim:** ~300 emoji değişimi mekanik ama geniş; gruplarken import satırlarının
  eklenmesi unutulmamalı. `<Ikon>` bileşeni tek import ile çözülür.
- **`data-tur` eksikliği:** Tur hedefleri olmayan sekmelerde anchor eklemek her
  sekmeye küçük dokunuş gerektirir.
- **Türkçe tip adı değişimi (B4):** ComputableLaw'da tip literal'leri değişirse
  ilgili tüm referanslar güncellenmeli (tek dosya, sınırlı risk).
