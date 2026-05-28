# Jussi Maskot Karakterler — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** İki pixel art maskot karakteri (Kutup Ayısı / Koala) uygulamanın 5 konumuna entegre et; kullanıcı onboarding'de seçsin, ayarlardan değiştirebilsin.

**Architecture:** `MascotContext` localStorage'dan seçili karakteri okur, `MascotSprite` bileşeni `background-position` CSS animasyonuyla sprite sheet'i oynatır. Tüm entegrasyon noktaları `useMascot()` hook'u üzerinden karakteri alır.

**Tech Stack:** React 19, TypeScript, CSS keyframes + steps(), Tauri v2

---

## Dosya Haritası

| İşlem | Dosya | Sorumluluk |
|-------|-------|-----------|
| Kopyala | `desktop/public/mascot/*.png` | 14 sprite sheet — statik asset |
| Oluştur | `desktop/src/MascotContext.tsx` | localStorage state, `useMascot()` hook |
| Oluştur | `desktop/src/components/MascotSprite.tsx` | Yeniden kullanılabilir sprite oynatıcı |
| Değiştir | `desktop/src/index.css` | `@keyframes maskot-oyna` + `.maskot-*` sınıfları |
| Değiştir | `desktop/src/OnboardingModal.tsx` | 4. adım: karakter seçimi |
| Değiştir | `desktop/src/Dashboard.tsx` | MascotProvider, köşe maskotu, yükleme animasyonu |
| Değiştir | `desktop/src/AsistanSekmesi.tsx` | Sohbet: think → talk geçişi |
| Değiştir | `desktop/src/TourOverlay.tsx` | Tur tooltip'ine maskot ekle |

---

## Task 1: PNG'leri kopyala + CSS animasyon ekle

**Files:**
- Create: `desktop/public/mascot/` (14 PNG)
- Modify: `desktop/src/index.css`

- [ ] **Step 1: Klasör oluştur ve PNG'leri kopyala**

```bash
mkdir -p desktop/public/mascot
cp "/c/Users/umutm/Desktop/maskotların pngleri/"*.png desktop/public/mascot/
```

Sonra her dosyayı spec'teki isimle yeniden adlandır:

```bash
cd desktop/public/mascot

# Bear sprite'larını tanımla (Gemini adlarını spec adlarıyla eşleştir):
# bear-run     → hd2uyv
# bear-work    → xnwgkm
# bear-think   → svm9e0
# bear-celebrate → 9cfz81
# bear-wave    → h4mgxj
# bear-talk    → olllrf
# bear-idle    → 7snk59

mv Gemini_Generated_Image_hd2uyvhd2uyvhd2u.png bear-run.png
mv Gemini_Generated_Image_xnwgkmxnwgkmxnwg.png bear-work.png
mv Gemini_Generated_Image_svm9e0svm9e0svm9.png bear-think.png
mv Gemini_Generated_Image_9cfz819cfz819cfz.png bear-celebrate.png
mv Gemini_Generated_Image_h4mgxjh4mgxjh4mg.png bear-wave.png
mv Gemini_Generated_Image_olllrfolllrfolll.png bear-talk.png
mv Gemini_Generated_Image_7snk597snk597snk.png bear-idle.png

# Koala sprite'ları:
# koala-run       → d07ot2
# koala-work      → gevhov
# koala-think     → qvuabq
# koala-celebrate → 8ongv0
# koala-wave      → mtkdug
# koala-talk      → o4b812
# koala-idle      → ll1jcx

mv Gemini_Generated_Image_d07ot2d07ot2d07o.png koala-run.png
mv Gemini_Generated_Image_gevhovgevhovgevh.png koala-work.png
mv Gemini_Generated_Image_qvuabqqvuabqqvua.png koala-think.png
mv Gemini_Generated_Image_8ongv08ongv08ong.png koala-celebrate.png
mv Gemini_Generated_Image_mtkdugmtkdugmtkd.png koala-wave.png
mv Gemini_Generated_Image_o4b812o4b812o4b8.png koala-talk.png
mv Gemini_Generated_Image_ll1jcxll1jcxll1j.png koala-idle.png
```

- [ ] **Step 2: Dosyaların var olduğunu doğrula**

```bash
ls desktop/public/mascot/
```

Beklenen çıktı: 14 satır, `bear-*.png` ve `koala-*.png` dosyaları.

- [ ] **Step 3: CSS animasyon sınıflarını `index.css`'e ekle**

`desktop/src/index.css` dosyasının **en sonuna** ekle:

```css
/* ── Maskot Sprite Animasyonları ─────────────────────────────────────── */
@keyframes maskot-oyna {
    from { background-position-x: 0px; }
    to   { background-position-x: -256px; }
}

.maskot-sprite {
    width:               64px;
    height:              64px;
    background-repeat:   no-repeat;
    background-size:     256px 64px;
    background-position: 0 0;
    image-rendering:     pixelated;
    display:             inline-block;
    flex-shrink:         0;
}

.maskot-sprite[data-anim="run"]       { animation: maskot-oyna 0.5s steps(4) infinite; }
.maskot-sprite[data-anim="work"]      { animation: maskot-oyna 0.9s steps(4) infinite; }
.maskot-sprite[data-anim="think"]     { animation: maskot-oyna 1.2s steps(4) infinite; }
.maskot-sprite[data-anim="celebrate"] { animation: maskot-oyna 0.5s steps(4) infinite; }
.maskot-sprite[data-anim="wave"]      { animation: maskot-oyna 0.7s steps(4) infinite; }
.maskot-sprite[data-anim="talk"]      { animation: maskot-oyna 0.6s steps(4) infinite; }
.maskot-sprite[data-anim="idle"]      { animation: maskot-oyna 2.4s steps(4) infinite; }
```

- [ ] **Step 4: Commit**

```bash
git add desktop/public/mascot/ desktop/src/index.css
git commit -m "feat(maskot): PNG sprite'ları ekle + CSS animasyon sınıfları"
```

---

## Task 2: MascotContext.tsx oluştur

**Files:**
- Create: `desktop/src/MascotContext.tsx`

- [ ] **Step 1: Dosyayı oluştur**

`desktop/src/MascotContext.tsx`:

```tsx
import { createContext, useContext, useState, useCallback, ReactNode } from "react";

export type MaskotTur = "bear" | "koala";
export type MaskotAnim = "run" | "work" | "think" | "celebrate" | "wave" | "talk" | "idle";

const STORAGE_KEY = "jussi_mascot";

interface MascotCtx {
    maskot:    MaskotTur;
    setMaskot: (m: MaskotTur) => void;
    spriteUrl: (anim: MaskotAnim) => string;
}

const MascotContext = createContext<MascotCtx>({
    maskot:    "bear",
    setMaskot: () => {},
    spriteUrl: (anim) => `/mascot/bear-${anim}.png`,
});

export function MascotProvider({ children }: { children: ReactNode }) {
    const [maskot, setMaskotState] = useState<MaskotTur>(
        () => (localStorage.getItem(STORAGE_KEY) as MaskotTur | null) ?? "bear"
    );

    const setMaskot = useCallback((m: MaskotTur) => {
        localStorage.setItem(STORAGE_KEY, m);
        setMaskotState(m);
    }, []);

    const spriteUrl = useCallback(
        (anim: MaskotAnim) => `/mascot/${maskot}-${anim}.png`,
        [maskot]
    );

    return (
        <MascotContext.Provider value={{ maskot, setMaskot, spriteUrl }}>
            {children}
        </MascotContext.Provider>
    );
}

export const useMascot = () => useContext(MascotContext);
```

- [ ] **Step 2: Commit**

```bash
git add desktop/src/MascotContext.tsx
git commit -m "feat(maskot): MascotContext + useMascot hook"
```

---

## Task 3: MascotSprite.tsx bileşeni oluştur

**Files:**
- Create: `desktop/src/components/MascotSprite.tsx`

- [ ] **Step 1: `components/` dizininin var olduğunu kontrol et**

```bash
ls desktop/src/components/ 2>/dev/null || mkdir desktop/src/components
```

- [ ] **Step 2: Bileşeni oluştur**

`desktop/src/components/MascotSprite.tsx`:

```tsx
import { useMascot, MaskotAnim } from "../MascotContext";

interface Props {
    anim:      MaskotAnim;
    size?:     number;   // görünen piksel boyutu, varsayılan 64
    className?: string;
    style?:    React.CSSProperties;
}

/**
 * MascotSprite — Seçili maskotun sprite sheet animasyonunu oynatır.
 *
 * Kullanım:
 *   <MascotSprite anim="run" size={128} />
 *
 * size=128 → CSS transform: scale(2) kullanır (64px × 2 = 128px görünür).
 * Asıl DOM boyutu her zaman 64×64'tür; scale ile büyütülür.
 */
export default function MascotSprite({ anim, size = 64, className, style }: Props) {
    const { spriteUrl } = useMascot();
    const scale = size / 64;

    return (
        <div
            className={`maskot-sprite${className ? ` ${className}` : ""}`}
            data-anim={anim}
            style={{
                backgroundImage: `url(${spriteUrl(anim)})`,
                transform:       scale !== 1 ? `scale(${scale})` : undefined,
                transformOrigin: "top left",
                ...style,
            }}
            aria-hidden="true"
        />
    );
}
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/components/MascotSprite.tsx
git commit -m "feat(maskot): MascotSprite yeniden kullanılabilir bileşen"
```

---

## Task 4: OnboardingModal — 4. adım karakter seçimi

**Files:**
- Modify: `desktop/src/OnboardingModal.tsx`

- [ ] **Step 1: Import'ları güncelle**

`desktop/src/OnboardingModal.tsx` dosyasının en üstündeki import satırını güncelle:

```tsx
import { useState } from "react";
import { useMascot, MaskotTur } from "./MascotContext";
```

- [ ] **Step 2: `Props` ve `adim` tipini 4 adıma genişlet**

```tsx
interface Props {
    onClose:      () => void;
    initialStep?: 1 | 2 | 3 | 4;
}

export default function OnboardingModal({ onClose, initialStep = 1 }: Props) {
    const [adim, setAdim]         = useState<1 | 2 | 3 | 4>(initialStep);
    const [kvkkOnay, setKvkkOnay] = useState(false);
    const { maskot, setMaskot }   = useMascot();
```

- [ ] **Step 3: İlerleme çubuğunu 4 adıma güncelle**

Mevcut `[1, 2, 3].map(...)` satırını bul ve değiştir:

```tsx
{/* İlerleme çubuğu */}
<div style={{ display: "flex", height: "3px" }}>
    {[1, 2, 3, 4].map(n => (
        <div key={n} style={{
            flex:       1,
            background: adim >= n ? "var(--gold)" : "var(--border)",
            transition: "background 0.3s",
        }} />
    ))}
</div>
```

- [ ] **Step 4: Adım 3'teki "Başlamaya Hazırım" butonunu adım 4'e yönlendir**

Mevcut `tamamla` çağrısını `setAdim(4)` ile değiştir:

```tsx
{/* ─── ADIM 3 — Sistem Turu ─── */}
{adim === 3 && (
    <>
        {/* ... mevcut içerik aynı ... */}
        <div style={{ display: "flex", gap: "0.75rem" }}>
            <button style={btnSecondaryStyle} onClick={() => setAdim(2)}>
                ← Geri
            </button>
            <button style={btnStyle} onClick={() => setAdim(4)}>
                Devam et →
            </button>
        </div>
    </>
)}
```

- [ ] **Step 5: Adım 4'ü ekle — karakter seçim ekranı**

`{adim === 3 && ...}` bloğunun hemen **altına** ekle:

```tsx
{/* ─── ADIM 4 — Asistan Seç ─── */}
{adim === 4 && (
    <>
        <h2 style={h2Style}>Asistanını seç</h2>
        <p style={{ fontSize: "0.85rem", color: "var(--muted)", marginBottom: "1.5rem", lineHeight: 1.5 }}>
            Jussi'nin maskotu olarak seninle çalışacak. İstediğin zaman ayarlardan değiştirebilirsin.
        </p>

        <div style={{ display: "flex", gap: "1rem", marginBottom: "1.75rem" }}>
            {(["bear", "koala"] as MaskotTur[]).map(tur => {
                const secili = maskot === tur;
                return (
                    <button
                        key={tur}
                        onClick={() => setMaskot(tur)}
                        style={{
                            flex:         1,
                            padding:      "1.25rem 0.75rem",
                            background:   secili ? "rgba(201,168,76,0.12)" : "#0f1117",
                            border:       `2px solid ${secili ? "var(--gold)" : "var(--border)"}`,
                            borderRadius: "10px",
                            cursor:       "pointer",
                            display:      "flex",
                            flexDirection: "column",
                            alignItems:   "center",
                            gap:          "0.75rem",
                            transition:   "border-color 0.2s, background 0.2s",
                        }}
                    >
                        <img
                            src={`/mascot/${tur}-wave.png`}
                            alt={tur === "bear" ? "Kutup Ayısı" : "Koala"}
                            style={{
                                width:           "64px",
                                height:          "64px",
                                imageRendering:  "pixelated",
                                objectFit:       "none",
                                objectPosition:  "0 0",
                            }}
                        />
                        <div style={{ fontSize: "0.88rem", fontWeight: 600, color: secili ? "var(--gold)" : "var(--text)", fontFamily: "Georgia, serif" }}>
                            {tur === "bear" ? "Kutup Ayısı" : "Koala"}
                        </div>
                        <div style={{ fontSize: "0.75rem", color: "var(--muted)", textAlign: "center", lineHeight: 1.4 }}>
                            {tur === "bear" ? "Otoriter · Kıdemli" : "Neşeli · Sıcak"}
                        </div>
                    </button>
                );
            })}
        </div>

        <div style={{ display: "flex", gap: "0.75rem" }}>
            <button style={btnSecondaryStyle} onClick={() => setAdim(3)}>
                ← Geri
            </button>
            <button style={btnStyle} onClick={tamamla}>
                Başlamaya Hazırım
            </button>
        </div>
    </>
)}
```

- [ ] **Step 6: Adım sayacını 4'e güncelle**

```tsx
{/* Adım sayacı */}
<div style={{ textAlign: "center", paddingBottom: "1rem", fontSize: "0.75rem", color: "var(--muted)" }}>
    {adim} / 4
</div>
```

- [ ] **Step 7: Commit**

```bash
git add desktop/src/OnboardingModal.tsx
git commit -m "feat(maskot): onboarding 4. adım karakter seçimi"
```

---

## Task 5: Dashboard — MascotProvider + köşe maskotu + yükleme

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Step 1: Import'ları ekle**

`Dashboard.tsx` üstüne ekle:

```tsx
import { MascotProvider } from "./MascotContext";
import MascotSprite from "./components/MascotSprite";
```

- [ ] **Step 2: `Dashboard` export'unu MascotProvider ile sar**

Mevcut:
```tsx
export default function Dashboard() {
    return <BannerProvider><DashboardInner /></BannerProvider>;
}
```

Yeni:
```tsx
export default function Dashboard() {
    return (
        <MascotProvider>
            <BannerProvider><DashboardInner /></BannerProvider>
        </MascotProvider>
    );
}
```

- [ ] **Step 3: Köşe maskotunu sidebar'a ekle**

`DashboardInner` içinde sidebar `<aside>` elementinin `<div className="sidebar-footer">` öncesine ekle:

```tsx
{/* Köşe Maskotu */}
<div style={{ marginTop: "auto", padding: "0 0 8px 0", display: "flex", justifyContent: "center", position: "relative" }}>
    <div
        style={{ cursor: "pointer", position: "relative" }}
        title="Merhaba! Nasıl yardımcı olabilirim?"
    >
        <MascotSprite anim="idle" size={48} />
    </div>
</div>
```

- [ ] **Step 4: Commit**

```bash
git add desktop/src/Dashboard.tsx
git commit -m "feat(maskot): Dashboard MascotProvider + sidebar köşe maskotu"
```

---

## Task 6: ModulBanner — banner'a maskot ekle

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Step 1: `ModulBanner` bileşenini güncelle**

`Dashboard.tsx` içindeki `ModulBanner` fonksiyonunu bul ve değiştir:

```tsx
function ModulBanner({ label, Icon, aciklama }: {
    label: string;
    Icon: () => React.ReactElement;
    aciklama: string;
}) {
    return (
        <div className="modul-banner" aria-hidden="true">
            <div className="modul-banner-shimmer" />
            <span className="modul-banner-icon"><Icon /></span>
            <span className="modul-banner-label">{label}</span>
            <span className="modul-banner-sep">·</span>
            <span className="modul-banner-desc">{aciklama}</span>
            <MascotSprite
                anim="wave"
                size={48}
                style={{ marginLeft: "auto", flexShrink: 0 }}
            />
        </div>
    );
}
```

- [ ] **Step 2: Commit**

```bash
git add desktop/src/Dashboard.tsx
git commit -m "feat(maskot): ModulBanner'a wave maskotu ekle"
```

---

## Task 7: AsistanSekmesi — sohbet maskotu

**Files:**
- Modify: `desktop/src/AsistanSekmesi.tsx`

- [ ] **Step 1: Import ekle**

`AsistanSekmesi.tsx` üstüne ekle:

```tsx
import MascotSprite from "./components/MascotSprite";
```

- [ ] **Step 2: Yükleniyor durumunu bul**

Dosyada `yukleniyor` state'inin gösterildiği JSX'i bul. Genellikle şöyle bir pattern var:

```tsx
{yukleniyor && (
    <div ...>
        {/* mevcut loading göstergesi */}
    </div>
)}
```

Bu bloğu şununla değiştir (mevcut loading göstergesi varsa kaldır ya da maskotla değiştir):

```tsx
{yukleniyor && (
    <div style={{
        display:    "flex",
        alignItems: "center",
        gap:        "0.75rem",
        padding:    "0.5rem 0",
    }}>
        <MascotSprite anim="think" size={48} />
        <span style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Düşünüyor...</span>
    </div>
)}
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/AsistanSekmesi.tsx
git commit -m "feat(maskot): AsistanSekmesi sohbet maskotu (think)"
```

---

## Task 8: TourOverlay — tur tooltip maskotu

**Files:**
- Modify: `desktop/src/TourOverlay.tsx`

- [ ] **Step 1: Import ekle**

`TourOverlay.tsx` üstüne ekle:

```tsx
import MascotSprite from "./components/MascotSprite";
```

- [ ] **Step 2: Tooltip içine maskot ekle**

Mevcut tooltip `<div>` içindeki ilk satırı bul:

```tsx
<div style={{ fontSize: "0.82rem", color: "#c9a84c", fontWeight: 600, marginBottom: "4px" }}>
    {step.baslik}
</div>
```

Bu satırın **üstüne** bir flex container ekle:

```tsx
{/* Tooltip üst kısım: maskot + başlık */}
<div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
    <MascotSprite anim="talk" size={40} style={{ flexShrink: 0 }} />
    <div style={{ fontSize: "0.82rem", color: "#c9a84c", fontWeight: 600 }}>
        {step.baslik}
    </div>
</div>
```

Mevcut başlık `<div>`'ini kaldır (artık yukarıdaki flex container içinde).

- [ ] **Step 3: Commit**

```bash
git add desktop/src/TourOverlay.tsx
git commit -m "feat(maskot): TourOverlay tooltip maskotu (talk)"
```

---

## Task 9: Sidebar footer — karakter değiştirme butonu

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Step 1: `useMascot` import'unu kontrol et**

Task 5'te zaten `MascotProvider` import edildi. `useMascot` da eklenmeli:

```tsx
import { MascotProvider, useMascot } from "./MascotContext";
```

- [ ] **Step 2: `DashboardInner`'a maskot toggle ekle**

`DashboardInner` fonksiyonunun başındaki hook'lara ekle:

```tsx
const { maskot, setMaskot } = useMascot();
```

- [ ] **Step 3: Sidebar footer'a toggle butonu ekle**

`<div className="sidebar-footer">` içine mevcut butonların **üstüne** ekle:

```tsx
{/* Karakter değiştirme butonu */}
<button
    className="sidebar-icon-btn"
    onClick={() => setMaskot(maskot === "bear" ? "koala" : "bear")}
    title={maskot === "bear" ? "Koala'ya geç" : "Kutup Ayısı'na geç"}
    style={{ fontSize: "14px", lineHeight: 1 }}
>
    {maskot === "bear" ? "🐨" : "🐻‍❄️"}
</button>
```

- [ ] **Step 4: Commit**

```bash
git add desktop/src/Dashboard.tsx
git commit -m "feat(maskot): sidebar'a karakter değiştirme butonu"
```

---

## Task 10: Uçtan uca test

**Files:**
- Read: `desktop/src/` (görsel kontrol)

- [ ] **Step 1: Dev server'ı başlat**

```bash
cd desktop && npm run dev
```

- [ ] **Step 2: Onboarding akışını test et**

`localStorage`'dan `jussi_onboarding_done` ve `jussi_mascot` key'lerini sil:

Tarayıcı konsolunda:
```js
localStorage.removeItem("jussi_onboarding_done");
localStorage.removeItem("jussi_mascot");
location.reload();
```

Kontrol listesi:
- [ ] 4 adım gösteriliyor (ilerleme çubuğu 4 bölümlü)
- [ ] Adım 4'te iki karakter kartı görünüyor, sprite frame 1 gösteriliyor
- [ ] Karta tıklayınca seçim vurgulanıyor
- [ ] "Başlamaya Hazırım" tıklayınca modal kapanıyor

- [ ] **Step 3: Sprite animasyonlarını test et**

- [ ] Sidebar köşede idle animasyonu oynuyor
- [ ] Modül banner'ında wave animasyonu oynuyor
- [ ] Asistan sekmesinde soru sorulunca think animasyonu görünüyor
- [ ] TourOverlay açıldığında talk animasyonu oynuyor

- [ ] **Step 4: Karakter değişimini test et**

- [ ] Sidebar footer'daki emoji butonuna tıklayınca tüm sprite'lar değişiyor
- [ ] `localStorage.getItem("jussi_mascot")` doğru değeri döndürüyor
- [ ] Sayfa yenilendikten sonra seçim korunuyor

- [ ] **Step 5: Pixelated render kontrolü**

- [ ] Sprite'lar bulanık değil, piksel kenarları keskin
- [ ] `image-rendering: pixelated` CSS uygulanmış

- [ ] **Step 6: Final commit**

```bash
git add -A
git commit -m "feat(maskot): Jussi maskot sistemi tamamlandı — Kutup Ayısı + Koala, 5 entegrasyon noktası"
```
