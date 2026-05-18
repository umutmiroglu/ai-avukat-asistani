# Modül Giriş Animasyonu — Tasarım Belgesi

**Tarih:** 2026-05-18  
**Durum:** Onaylandı

## Özet

Jussi desktop uygulamasında her sekme geçişinde üstte kısa süre açılan bir "altın karşılama bandı" gösterilir. Bant modülün ikon, adı ve tek satır açıklamasını taşır; 3 saniye sonra kapanır ve içerik her zaman görünür kalır.

## Kararlar

| Konu | Karar |
|------|-------|
| Animasyon stili | Altın gradient bant — üstten açılır, kaybolur |
| Tetikleyici | Her sekme geçişinde (her seferinde) |
| Bant içeriği | İkon + modül adı + tek satır açıklama |
| Süre | 3 saniye (0–0.5s açılış, 0.5–2.1s görünür, 2.1–3s kapanış) |

## Mimari

### Değişen tek dosya: `desktop/src/Dashboard.tsx`

`SEKMELER` dizisine `ikon` ve `aciklama` alanları eklenir:

```ts
const SEKMELER = [
  { id: "dilekce",  label: "Dilekçe",   ikon: "📝", aciklama: "Adversarial AI ile 4 fazlı hukuki dossier üretin" },
  { id: "sablon",   label: "Şablon",    ikon: "📋", aciklama: "Hazır şablonlardan parametrik belge ve sözleşme üretin" },
  { id: "kontrol",  label: "Kontrol",   ikon: "🔍", aciklama: "HMK prosedürel denetim ve Anti-Hakim stratejik analizi" },
  { id: "asistan",  label: "Asistan",   ikon: "💬", aciklama: "Mevzuat bazlı RAG sohbet — sorularınızı doğrudan sorun" },
  { id: "ekonomi",  label: "Ekonomi",   ikon: "📊", aciklama: "Yasal faiz, kıdem, harç hesaplama ve zamanaşımı takibi" },
  { id: "ictihat",  label: "İçtihat",   ikon: "⚖️", aciklama: "Yargıtay · Danıştay · UYAP Emsal — karar no ile doğrudan arama" },
  { id: "kasam",    label: "Kasam",     ikon: "🗂️", aciklama: "Dava dosyalarınızı yönetin, belgelerle soru sorun" },
  { id: "finans",   label: "Finans",    ikon: "💰", aciklama: "Müvekkil, gelir ve gider takibi ile büro finansını yönetin" },
  { id: "abonelik", label: "Abonelik",  ikon: "👤", aciklama: "Plan detayları ve aylık kullanım istatistikleriniz" },
] as const;
```

### `ModulBanner` bileşeni (Dashboard.tsx içinde, inline)

```tsx
function ModulBanner({ ikon, ad, aciklama }: { ikon: string; ad: string; aciklama: string }) {
  return (
    <div style={{ /* altın gradient bant stili, CSS animation */ }}>
      <span>{ikon}</span>
      <div>
        <div>{ad}</div>
        <div>{aciklama}</div>
      </div>
    </div>
  );
}
```

### Ana içerik alanında render

```tsx
<main style={{ flex: 1, overflow: "auto", padding: "1.5rem" }}>
  <ModulBanner
    key={aktifSekme}          {/* key değişince React yeniden mount eder → animasyon oynar */}
    ikon={aktifSekmeObj.ikon}
    ad={aktifSekmeObj.label}
    aciklama={aktifSekmeObj.aciklama}
  />
  {aktifSekme === "dilekce"  && <DilekceSekmesi />}
  {/* ... */}
</main>
```

`key={aktifSekme}` React'in bileşeni tamamen yeniden mount etmesini sağlar; böylece CSS `animation` her geçişte sıfırdan oynar — JavaScript'e gerek yoktur.

## CSS Animasyonu

```css
@keyframes modulBannerSlide {
  0%   { max-height: 0;    opacity: 0; padding: 0 1.5rem; }
  15%  { max-height: 60px; opacity: 1; padding: 8px 1.5rem; }
  70%  { max-height: 60px; opacity: 1; }
  100% { max-height: 0;    opacity: 0; padding: 0 1.5rem; }
}
```

Stil özellikleri:
- Arka plan: `linear-gradient(90deg, #c9a84c18, #c9a84c06)`
- Alt kenarlık: `1px solid #c9a84c44`
- Modül adı rengi: `var(--gold)` (#c9a84c), 13px, font-weight 600
- Açıklama rengi: #aaa, 10px
- Süre: `3s ease forwards`

## Kapsam Dışı

- 9 modül dosyasına (DilekceSekmesi.tsx vb.) dokunulmaz
- localStorage/kalıcı "görüldü" takibi yok (her geçişte çalışır)
- Animasyon durdurma/atlama butonu yok
- Mobil uygulama (Flutter) bu kapsamın dışında

## Etkilenen Dosyalar

| Dosya | Değişiklik |
|-------|-----------|
| `desktop/src/Dashboard.tsx` | `SEKMELER` dizisi güncellenir, `ModulBanner` bileşeni eklenir, `<main>` içine render edilir |

Başka hiçbir dosya değişmez.
