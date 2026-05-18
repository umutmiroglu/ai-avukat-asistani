# Rehber Tur Animasyonu — Tasarım Belgesi

**Tarih:** 2026-05-18  
**Durum:** Onaylandı

## Özet

Her sekmeye ilk kez girildiğinde Spotlight + Tooltip tabanlı bir rehber tur çalışır. Ekranın geri kalanı karartılır, ilgili element altın çerçeveyle vurgulanır ve üstünde açıklama balonu görünür. Kullanıcı "İleri →" ile adımları ilerletir veya "Atla" ile kapatır. localStorage'a kaydedilir — bir daha gösterilmez.

## Kararlar

| Konu | Karar |
|------|-------|
| Stil | Spotlight (box-shadow punch) + Tooltip balonu |
| Tetikleyici | Her sekmeye ilk ziyarette (`localStorage: jussi_tur_<sekmeId>`) |
| Geçiş | Manuel "İleri →" butonu + "Atla" linki |
| Adım sayısı | Sekmeye göre değişir (1–3 arası) |
| Toplam adım | 17 adım, 9 sekme |

## Mimari

### Etkilenen Dosyalar

| Dosya | Değişiklik |
|-------|-----------|
| `desktop/src/tour-config.ts` | **Yeni** — 9 sekmenin adım tanımları |
| `desktop/src/TourOverlay.tsx` | **Yeni** — spotlight + tooltip bileşeni |
| `desktop/src/Dashboard.tsx` | **Küçük** — `<TourOverlay sekme={aktifSekme} />` eklenir |
| `desktop/src/DilekceSekmesi.tsx` | `data-tur` attribute (3 element) |
| `desktop/src/SablonSekmesi.tsx` | `data-tur` attribute (2 element) |
| `desktop/src/KontrolHub` (Dashboard.tsx içi) | `data-tur` attribute (2 element) |
| `desktop/src/EkonomiSekmesi.tsx` | `data-tur` attribute (2 element) |
| `desktop/src/IctihatSekmesi.tsx` | `data-tur` attribute (1 element) |
| `desktop/src/DavaKasasiSekmesi.tsx` | `data-tur` attribute (3 element) |
| `desktop/src/FinansSekmesi.tsx` | `data-tur` attribute (2 element) |

`AsistanSekmesi.tsx` ve `AbonelikSekmesi.tsx` mevcut CSS class'ları ile hedeflenir — dokunulmaz.

### `tour-config.ts`

```ts
export interface TurAdimi {
    hedef: string;      // CSS selector — querySelector ile bulunur
    baslik: string;     // tooltip başlığı
    aciklama: string;   // tooltip açıklaması
}

export const TUR_ADIMLARI: Partial<Record<string, TurAdimi[]>> = {
    dilekce: [
        { hedef: '[data-tur="davaci"]',   baslik: "Davacı Bilgisi",   aciklama: "Davacının adını ve bilgilerini girin. KVKK maskelemesi otomatik uygulanır." },
        { hedef: '[data-tur="olay"]',     baslik: "Olay Özeti",       aciklama: "Olayı kısaca anlatın — ne kadar detay, o kadar güçlü analiz." },
        { hedef: '[data-tur="gonder"]',   baslik: "Dossier Oluştur",  aciklama: "Formu doldurunca tıklayın. AI pipeline başlar, adımları gerçek zamanlı izlersiniz." },
    ],
    sablon: [
        { hedef: '[data-tur="sablon-sec"]',  baslik: "Şablon Seçin",    aciklama: "7 hazır şablon türünden birini seçin." },
        { hedef: '[data-tur="sablon-form"]', baslik: "Formu Doldurun",  aciklama: "Alanları doldurun, Jussi parametrik belgeyi üretir." },
    ],
    kontrol: [
        { hedef: '[data-tur="kontrol-metin"]',   baslik: "Dilekçeyi Yapıştırın", aciklama: "Denetlemek istediğiniz dilekçe veya belge metnini buraya yapıştırın." },
        { hedef: '[data-tur="kontrol-denetle"]', baslik: "Denetle",              aciklama: "HMK prosedürel kontrol ve Anti-Hakim stratejik analizi çalıştırır." },
    ],
    asistan: [
        { hedef: 'textarea',  baslik: "Sorunuzu Sorun", aciklama: "Mevzuat bazlı RAG sohbet — ChromaDB ve Llama ile hukuki sorularınızı yanıtlar." },
    ],
    ekonomi: [
        { hedef: '[data-tur="ekonomi-tur"]',     baslik: "Hesaplama Türü", aciklama: "Faiz, kıdem, harç veya vekalet hesabı seçin." },
        { hedef: '[data-tur="ekonomi-hesapla"]', baslik: "Hesapla",        aciklama: "Parametreleri girdikten sonra sonuçları anında görün." },
    ],
    ictihat: [
        { hedef: '[data-tur="ictihat-ara"]', baslik: "Karar Arama", aciklama: "Esas/karar no yazın (örn: 2024/1234) veya konu girin. Yargıtay, Danıştay, UYAP Emsal taranır." },
    ],
    kasam: [
        { hedef: '[data-tur="kasam-koleksiyon"]', baslik: "Koleksiyon Oluşturun", aciklama: "Davalarınızı klasörlere ayırın — 'Tahliye', 'İşçi Alacağı' gibi." },
        { hedef: '[data-tur="kasam-belge"]',      baslik: "Belge Yükleyin",       aciklama: "PDF veya Word dosyalarınızı yükleyin, ChromaDB'ye indekslenir." },
        { hedef: '[data-tur="kasam-sohbet"]',     baslik: "Belgelerle Konuşun",   aciklama: "'Bilirkişi raporunda kusur oranı kime verilmiş?' gibi sorular sorun." },
    ],
    finans: [
        { hedef: '[data-tur="finans-muvekkil"]', baslik: "Müvekkil Ekleyin", aciklama: "Müvekkil kaydı oluşturun, gelir ve giderlerinizi bağlayın." },
        { hedef: '[data-tur="finans-rapor"]',    baslik: "Rapor",            aciklama: "Tahsilat oranı, net kâr ve bekleyen alacaklarınızı tek bakışta görün." },
    ],
    abonelik: [
        { hedef: '.abonelik-plan-kart',  baslik: "Plan Detaylarınız", aciklama: "Mevcut planınız ve aylık kullanım istatistikleriniz burada." },
    ],
};
```

### `TourOverlay.tsx`

```tsx
interface Props {
    sekme: string;
}
```

**Akış:**
1. `localStorage.getItem('jussi_tur_' + sekme)` → varsa render etme
2. `TUR_ADIMLARI[sekme]` → adım listesi yoksa render etme
3. `aktifAdim` state (0'dan başlar) ile mevcut adımı takip et
4. `useEffect` → `document.querySelector(step.hedef)` → `getBoundingClientRect()` → spotlight konumunu hesapla
5. Render:
   - `position: fixed; inset: 0; z-index: 1000` — tıklama yakalayan transparan overlay
   - Spotlight div: `position: fixed`, hesaplanan koordinatlar, `box-shadow: 0 0 0 3px var(--gold), 0 0 0 9999px rgba(0,0,0,0.72)`
   - Tooltip div: spotlight'ın altında (veya üstünde, taşma varsa), başlık + açıklama + nokta göstergesi + "İleri →" / "Tamamla ✓" + "Atla"
6. İleri → `aktifAdim + 1`; son adımda veya Atla'da → `localStorage.setItem('jussi_tur_' + sekme, '1')` + unmount

**Tooltip konumlandırma:**
- Spotlight'ın altına yerleştirilir; ekranın altına taşıyorsa üstüne geçer
- Min-width: 220px, max-width: 300px

### `Dashboard.tsx`

`<main>` içinde `ModulBanner`'ın hemen altına:

```tsx
<TourOverlay sekme={aktifSekme} />
```

`TourOverlay` kendi içinde `position: fixed` kullandığından layout'u etkilemez.

## Adım İçerikleri

| Sekme | # | Hedef selector | Başlık |
|-------|:-:|---------------|--------|
| dilekce | 3 | `[data-tur="davaci"]`, `[data-tur="olay"]`, `[data-tur="gonder"]` | Davacı Bilgisi / Olay Özeti / Dossier Oluştur |
| sablon | 2 | `[data-tur="sablon-sec"]`, `[data-tur="sablon-form"]` | Şablon Seçin / Formu Doldurun |
| kontrol | 2 | `[data-tur="kontrol-metin"]`, `[data-tur="kontrol-denetle"]` | Dilekçeyi Yapıştırın / Denetle |
| asistan | 1 | `textarea` | Sorunuzu Sorun |
| ekonomi | 2 | `[data-tur="ekonomi-tur"]`, `[data-tur="ekonomi-hesapla"]` | Hesaplama Türü / Hesapla |
| ictihat | 1 | `[data-tur="ictihat-ara"]` | Karar Arama |
| kasam | 3 | `[data-tur="kasam-koleksiyon"]`, `[data-tur="kasam-belge"]`, `[data-tur="kasam-sohbet"]` | Koleksiyon / Belge / Sohbet |
| finans | 2 | `[data-tur="finans-muvekkil"]`, `[data-tur="finans-rapor"]` | Müvekkil / Rapor |
| abonelik | 1 | `.abonelik-plan-kart` | Plan Detaylarınız |

**Toplam: 17 adım**

## Spotlight Tekniği

```css
/* Highlight box — tüm ekranı karartır, kendisi şeffaf kalır */
.tour-spotlight {
    position: fixed;
    border-radius: 6px;
    box-shadow: 0 0 0 3px #c9a84c,        /* altın çerçeve */
                0 0 0 9999px rgba(0,0,0,0.72); /* karartma */
    pointer-events: none;
    z-index: 1001;
    transition: top 0.2s ease, left 0.2s ease, width 0.2s ease, height 0.2s ease;
}
```

## localStorage Anahtarları

`jussi_tur_dilekce`, `jussi_tur_sablon`, `jussi_tur_kontrol`, `jussi_tur_asistan`, `jussi_tur_ekonomi`, `jussi_tur_ictihat`, `jussi_tur_kasam`, `jussi_tur_finans`, `jussi_tur_abonelik`

Değer: `"1"` (görüldü). Silmek için: `localStorage.removeItem('jussi_tur_<sekme>')`.

## Kapsam Dışı

- Tur sıfırlama butonu (Ayarlar modülü yokken gerekli değil)
- `prefers-reduced-motion` desteği (tur animasyonsuz çalışır çünkü transition kaldırılabilir)
- Mobil Flutter uygulaması
- Önceki adıma dönme ("Geri" butonu yok)
