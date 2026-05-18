# Tasarım: UI Polish + Dark/Light Mode Altyapısı

**Tarih:** 2026-05-18  
**Durum:** Onaylandı  
**Kapsam:** Jussi Desktop (Tauri + React 19 + Tailwind v4)

---

## Motivasyon

Mevcut UI işlevsel ama "ruhsuz ve amatörce" hissettiriyor. Temel sorunlar:

- Tema sistemi tek-renk, dark-only; light mode yok
- Sekme geçişleri anlık snap — hiçbir şey hissedilmiyor
- Tab barında ikonlar `SEKMELER` dizisinde tanımlı ama gösterilmiyor
- `ModulBanner` 3 saniyede kayboluyor; kullanıcı nerede olduğunu kaybediyor
- Button/input stilleri her yerde farklı inline objeler — tutarsız
- Gölge/derinlik yok; tüm yüzeyler düz
- Rakip analizi tamamlandıktan sonra renk paleti değişecek; o değişimin kolayca yapılabilmesi için token sistemi hazır olmalı

---

## Tasarım Kararları

### 1. Tema Sistemi — CSS Variable Tokens

`index.css`'teki `:root {}` bloğu iki temaya ayrılır. Renk paleti **değişmez** — sadece sistematik hale gelir ve light mode karşılıkları eklenir.

```css
/* Varsayılan: dark */
:root {
  --bg: #0f1117;
  --surface: #1a1d27;
  --surface-hover: #222536;
  --border: #2a2d3a;
  --gold: #c9a84c;
  --gold-hover: #e0bf6a;
  --text: #e8e6e1;
  --muted: #888;
  --shadow: 0 1px 3px rgba(0,0,0,0.4);
}

/* Light mode */
[data-theme="light"] {
  --bg: #f5f4f0;
  --surface: #ffffff;
  --surface-hover: #f0efe9;
  --border: #e2e0d8;
  --gold: #9c7a28;
  --gold-hover: #b8912e;
  --text: #1a1a1a;
  --muted: #6b6b6b;
  --shadow: 0 1px 3px rgba(0,0,0,0.12);
}
```

**ThemeContext.tsx** yeni bir context dosyası olarak eklenir:
- `useTheme()` hook'u: `theme` ("dark" | "light") + `toggleTheme()` döndürür
- `localStorage["jussi_theme"]` ile tercih kalıcı tutulur
- Mount'ta `document.documentElement.dataset.theme` set edilir
- `App.tsx`'e `ThemeProvider` sarılır — `AuthProvider`'ın dışına, en dıştaki wrapper olarak (`ThemeProvider > AuthProvider > ...`)

**Toggle butonu** `Dashboard.tsx` header'ına eklenir — güneş (☀) / ay (☾) SVG ikonu, mevcut Çıkış butonu soluna.

---

### 2. Tab Barı — İkon + Kayıyan Gösterge

#### İkonlar
`SEKMELER` dizisindeki `ikon` alanları zaten mevcut. `Dashboard.tsx` nav kısmındaki tab button'larında `label` yanına ikon eklenir:

```tsx
<button>
  <span>{sekme.ikon}</span>
  <span>{sekme.label}</span>
</button>
```

#### Kayıyan Gösterge
Şu an her tab kendi `borderBottom` ile aktif durumu gösteriyor. Bu kaldırılır; tab barının en altına konumlandırılmış tek bir `<div>` (`position: absolute`, `height: 2px`, `background: var(--gold)`) eklenir. Aktif tab değişince bu göstergenin `left` ve `width` değerleri CSS transition ile kayar.

Uygulama: `useRef` ile tab elementlerinin `offsetLeft` / `offsetWidth` değerleri okunur, inline style olarak göstergeye yazılır. Transition: `left 200ms ease, width 200ms ease`.

---

### 3. Modül Geçiş Animasyonu

`Dashboard.tsx`'teki `<main>` içindeki içerik wrapper'ına `key={aktifSekme}` zaten var (ModulBanner'da). Bu pattern `<div>` içerik alanına taşınır.

CSS class `modul-gecis` eklenir:

```css
@keyframes modulGecis {
  from { opacity: 0; transform: translateY(4px); }
  to   { opacity: 1; transform: translateY(0); }
}

.modul-gecis {
  animation: modulGecis 120ms ease forwards;
}
```

Sekme değişince React `key` prop değiştiğinden bileşen unmount/mount olur — animasyon otomatik tetiklenir, ek state gerekmez.

---

### 4. Kalıcı Modül Başlığı

`ModulBanner` kaldırılır. Yerine `<main>` içeriğinin en üstüne kalıcı, sade bir başlık şeridi gelir:

```
[ikon]  Dilekçe                           ← başlık satırı (her zaman görünür)
```

Style: `padding: 0.75rem 1.5rem`, `border-bottom: 1px solid var(--border)`, arka plan şeffaf. Açıklama metni (`aciklama`) bu başlık satırında alt satır olarak küçük font ile gösterilir. `modulBannerSlide` animasyonu ve `index.css`'teki `@keyframes modulBannerSlide` kaldırılır.

---

### 5. CSS Yardımcı Sınıfları

`index.css`'e üç button class ve genişletilmiş focus stilleri eklenir. Mevcut bileşenler tek tek güncellenmez — bu class'lar ileriki yeni bileşenler için referans ve en çok tekrar eden inline style'ların kademeli yedeği olur.

```css
/* Butonlar */
.btn-primary { background: var(--gold); color: #0f1117; border: none; border-radius: 6px; padding: 0.65rem 1.25rem; font-weight: 600; cursor: pointer; transition: background 0.15s; }
.btn-primary:hover { background: var(--gold-hover); }
.btn-primary:disabled { background: var(--border); color: var(--muted); cursor: not-allowed; }

.btn-ghost { background: transparent; border: 1px solid var(--border); color: var(--muted); border-radius: 6px; padding: 0.5rem 1rem; cursor: pointer; transition: border-color 0.15s; }
.btn-ghost:hover { border-color: var(--gold); color: var(--text); }

.btn-danger { background: transparent; border: 1px solid #6b2020; color: #f08080; border-radius: 6px; padding: 0.5rem 1rem; cursor: pointer; }
.btn-danger:hover { background: #3a1515; }

/* Focus ring */
input:focus, textarea:focus, select:focus {
  border-color: var(--gold) !important;
  box-shadow: 0 0 0 2px rgba(201,168,76,0.15);
  outline: none;
}

/* Gölge yardımcısı */
.card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; box-shadow: var(--shadow); }
```

---

## Etkilenen Dosyalar

| Dosya | Değişiklik |
|---|---|
| `desktop/src/index.css` | `[data-theme="light"]` ekle, yardımcı class'lar, `modul-gecis` animasyonu, `modulBannerSlide` kaldır |
| `desktop/src/ThemeContext.tsx` | Yeni — theme context + localStorage |
| `desktop/src/App.tsx` | `ThemeProvider` sarmalı ekle |
| `desktop/src/Dashboard.tsx` | Theme toggle butonu, kayıyan tab göstergesi, ikonlu tab'lar, kalıcı modül başlığı, `ModulBanner` kaldır |

---

## Kapsam Dışı

- Logo/marka kimliği (profesyonel tasarımcıya gidecek)
- Renk paleti değişikliği (rakip analizi sonrası ayrı sprint)
- Mevcut inline style'ların Tailwind'e taşınması (ileriki sprint)
- Mevcut sekme bileşenlerinin iç tasarımı (form, tablo vb.)

---

## Test Kriterleri

- Light mode toggle çalışıyor, tercih uygulama kapatılıp açılınca korunuyor
- Sekme geçişinde `modul-gecis` animasyonu görünüyor (120ms)
- Kayıyan tab göstergesi tüm 9 sekme arasında doğru konumlanıyor
- Modül başlığı her sekme değişiminde güncelleniyor
- `textarea:focus` ve `select:focus` ring görünüyor
- Dark ve light modda tüm metinler okunabilir kontrasta sahip
