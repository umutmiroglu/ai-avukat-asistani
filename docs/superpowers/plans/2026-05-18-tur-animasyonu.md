# Rehber Tur Animasyonu — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Her sekmeye ilk girişte Spotlight + Tooltip tabanlı rehber tur çalıştır; localStorage'a kaydedilir, bir daha gösterilmez.

**Architecture:** `tour-config.ts` tüm adım tanımlarını tutar. `TourOverlay` bileşeni `position: fixed` ile spotlight + tooltip render eder, `getBoundingClientRect()` ile hedef elementi konumlandırır. Hedef elementler `data-tur="..."` attribute'u ile işaretlenir. Dashboard `<TourOverlay sekme={aktifSekme} />` ekler.

**Tech Stack:** React 19 + TypeScript, inline styles (no Tailwind), localStorage.

---

### Task 1: Create `tour-config.ts`

**Files:**
- Create: `desktop/src/tour-config.ts`

- [ ] **Step 1: Create the file**

```ts
export interface TurAdimi {
    hedef: string;
    baslik: string;
    aciklama: string;
}

export const TUR_ADIMLARI: Partial<Record<string, TurAdimi[]>> = {
    dilekce: [
        { hedef: '[data-tur="davaci"]',   baslik: "Davacı Bilgisi",  aciklama: "Davacının adını ve bilgilerini girin. KVKK maskelemesi otomatik uygulanır." },
        { hedef: '[data-tur="olay"]',     baslik: "Olay Özeti",      aciklama: "Olayı kısaca anlatın — ne kadar detay, o kadar güçlü analiz." },
        { hedef: '[data-tur="gonder"]',   baslik: "Dossier Oluştur", aciklama: "Formu doldurunca tıklayın. AI pipeline başlar, adımları gerçek zamanlı izlersiniz." },
    ],
    sablon: [
        { hedef: '[data-tur="sablon-sec"]',  baslik: "Şablon Seçin",   aciklama: "7 hazır şablon türünden birini seçin." },
        { hedef: '[data-tur="sablon-form"]', baslik: "Formu Doldurun", aciklama: "Alanları doldurun, Jussi parametrik belgeyi üretir." },
    ],
    kontrol: [
        { hedef: '[data-tur="kontrol-metin"]',   baslik: "Dilekçeyi Yapıştırın", aciklama: "Denetlemek istediğiniz dilekçe veya belge metnini buraya yapıştırın." },
        { hedef: '[data-tur="kontrol-denetle"]', baslik: "Denetle",              aciklama: "Büro politikalarınıza uygunluk denetimi çalıştırır." },
    ],
    asistan: [
        { hedef: "textarea", baslik: "Sorunuzu Sorun", aciklama: "Mevzuat bazlı RAG sohbet — ChromaDB ve Llama ile hukuki sorularınızı yanıtlar." },
    ],
    ekonomi: [
        { hedef: '[data-tur="ekonomi-tur"]',     baslik: "Hesaplama Türü", aciklama: "Faiz, kıdem, harç veya vekalet hesabı seçin." },
        { hedef: '[data-tur="ekonomi-hesapla"]', baslik: "Hesapla",        aciklama: "Parametreleri girdikten sonra sonuçları anında görün." },
    ],
    ictihat: [
        { hedef: '[data-tur="ictihat-ara"]', baslik: "Karar Arama", aciklama: "Esas/karar no yazın (örn: 2024/1234) veya konu girin. Yargıtay, Danıştay, UYAP Emsal taranır." },
    ],
    kasam: [
        { hedef: '[data-tur="kasam-koleksiyon"]', baslik: "Dava Dosyası Oluşturun", aciklama: "Davalarınızı klasörlere ayırın — 'Tahliye', 'İşçi Alacağı' gibi." },
        { hedef: '[data-tur="kasam-belge"]',      baslik: "Belge Yükleyin",          aciklama: "PDF dosyalarınızı yükleyin, ChromaDB'ye indekslenir." },
        { hedef: '[data-tur="kasam-sohbet"]',     baslik: "Belgelerle Konuşun",      aciklama: "'Bilirkişi raporunda kusur oranı kime verilmiş?' gibi sorular sorun." },
    ],
    finans: [
        { hedef: '[data-tur="finans-muvekkil"]', baslik: "Müvekkil Ekleyin", aciklama: "Müvekkil kaydı oluşturun, gelir ve giderlerinizi bağlayın." },
        { hedef: '[data-tur="finans-rapor"]',    baslik: "Rapor",            aciklama: "Tahsilat oranı, net kâr ve bekleyen alacaklarınızı tek bakışta görün." },
    ],
    abonelik: [
        { hedef: '[data-tur="abonelik-plan"]', baslik: "Plan Detaylarınız", aciklama: "Mevcut planınız ve aylık kullanım istatistikleriniz burada." },
    ],
};
```

- [ ] **Step 2: Commit**

```bash
git add desktop/src/tour-config.ts
git commit -m "feat: tour-config.ts — 17-adım tur tanımları (9 sekme)"
```

---

### Task 2: Create `TourOverlay.tsx`

**Files:**
- Create: `desktop/src/TourOverlay.tsx`

- [ ] **Step 1: Create the component**

```tsx
import { useState, useEffect, useCallback } from "react";
import { TUR_ADIMLARI } from "./tour-config";

interface SpotRect { top: number; left: number; width: number; height: number; }
interface Props     { sekme: string; }

export default function TourOverlay({ sekme }: Props) {
    const [aktifAdim, setAktifAdim] = useState(0);
    const [goster,    setGoster]    = useState(false);
    const [spotRect,  setSpotRect]  = useState<SpotRect | null>(null);

    const adimlar = TUR_ADIMLARI[sekme];

    const kapat = useCallback(() => {
        localStorage.setItem(`jussi_tur_${sekme}`, "1");
        setGoster(false);
    }, [sekme]);

    // Tab değişince: localStorage kontrolü + sıfırlama
    useEffect(() => {
        if (!adimlar || localStorage.getItem(`jussi_tur_${sekme}`)) {
            setGoster(false);
            return;
        }
        setGoster(true);
        setAktifAdim(0);
        setSpotRect(null);
    }, [sekme]); // eslint-disable-line react-hooks/exhaustive-deps

    // Adım değişince: spotlight konumlandır
    useEffect(() => {
        if (!goster || !adimlar) return;
        const step = adimlar[aktifAdim];
        if (!step) return;
        requestAnimationFrame(() => {
            const el = document.querySelector(step.hedef);
            if (!el) {
                // Element yoksa (conditional render) adımı atla
                if (aktifAdim < adimlar.length - 1) setAktifAdim(a => a + 1);
                else kapat();
                return;
            }
            const r = el.getBoundingClientRect();
            setSpotRect({
                top:    r.top    - 6,
                left:   r.left   - 6,
                width:  r.width  + 12,
                height: r.height + 12,
            });
        });
    }, [goster, aktifAdim, sekme, kapat]); // eslint-disable-line react-hooks/exhaustive-deps

    function ileri() {
        if (!adimlar) return;
        if (aktifAdim < adimlar.length - 1) setAktifAdim(a => a + 1);
        else kapat();
    }

    if (!goster || !adimlar || !spotRect) return null;

    const step = adimlar[aktifAdim];
    if (!step) return null;

    const TOOLTIP_H = 140;
    const tipBelow  = spotRect.top + spotRect.height + 12;
    const showAbove = tipBelow + TOOLTIP_H > window.innerHeight - 20;
    const tipTop    = showAbove ? spotRect.top - TOOLTIP_H - 8 : tipBelow;
    const tipLeft   = Math.min(spotRect.left, window.innerWidth - 320);

    return (
        <>
            {/* Tıklama yakalayan transparan overlay — tıklama = Atla */}
            <div
                onClick={kapat}
                style={{ position: "fixed", inset: 0, zIndex: 1000, background: "transparent" }}
            />

            {/* Spotlight */}
            <div style={{
                position:      "fixed",
                top:           spotRect.top,
                left:          spotRect.left,
                width:         spotRect.width,
                height:        spotRect.height,
                borderRadius:  "6px",
                boxShadow:     "0 0 0 3px #c9a84c, 0 0 0 9999px rgba(0,0,0,0.72)",
                pointerEvents: "none",
                zIndex:        1001,
                transition:    "top 0.2s ease, left 0.2s ease, width 0.2s ease, height 0.2s ease",
            }} />

            {/* Tooltip */}
            <div
                onClick={e => e.stopPropagation()}
                style={{
                    position:      "fixed",
                    top:           tipTop,
                    left:          tipLeft,
                    zIndex:        1002,
                    background:    "var(--surface)",
                    border:        "1px solid #c9a84c",
                    borderRadius:  "7px",
                    padding:       "12px 14px",
                    minWidth:      "220px",
                    maxWidth:      "300px",
                    boxShadow:     "0 4px 24px rgba(0,0,0,0.6)",
                    fontFamily:    "Georgia, serif",
                    pointerEvents: "auto",
                }}
            >
                <div style={{ fontSize: "0.82rem", color: "#c9a84c", fontWeight: 600, marginBottom: "4px" }}>
                    {step.baslik}
                </div>
                <div style={{ fontSize: "0.75rem", color: "#ccc", lineHeight: 1.5 }}>
                    {step.aciklama}
                </div>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: "10px" }}>
                    <div style={{ display: "flex", gap: "4px" }}>
                        {adimlar.map((_, i) => (
                            <div key={i} style={{
                                width:        "5px",
                                height:       "5px",
                                borderRadius: "50%",
                                background:   i === aktifAdim ? "#c9a84c" : "#2a2d3a",
                            }} />
                        ))}
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                        <button
                            onClick={ileri}
                            style={{
                                background:   "#c9a84c",
                                color:        "#0f1117",
                                border:       "none",
                                borderRadius: "4px",
                                padding:      "3px 10px",
                                fontSize:     "0.75rem",
                                fontFamily:   "Georgia, serif",
                                fontWeight:   600,
                                cursor:       "pointer",
                            }}
                        >
                            {aktifAdim < adimlar.length - 1 ? "İleri →" : "Tamamla ✓"}
                        </button>
                        <span
                            onClick={kapat}
                            style={{ fontSize: "0.72rem", color: "#888", textDecoration: "underline", cursor: "pointer" }}
                        >
                            Atla
                        </span>
                    </div>
                </div>
            </div>
        </>
    );
}
```

- [ ] **Step 2: Commit**

```bash
git add desktop/src/TourOverlay.tsx
git commit -m "feat: TourOverlay.tsx — spotlight+tooltip guided tour bileşeni"
```

---

### Task 3: Wire TourOverlay into Dashboard.tsx

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

`TourOverlay` `position: fixed` kullandığından layout'u etkilemez. `ModulBanner`'ın hemen altına eklenir.

- [ ] **Step 1: Add TourOverlay import**

`desktop/src/Dashboard.tsx` dosyasının import bölümünde, mevcut importların en altına ekle:

```tsx
import TourOverlay from "./TourOverlay";
```

- [ ] **Step 2: Add `<TourOverlay>` after `<ModulBanner>`**

Find:
```tsx
<ModulBanner
    key={aktifSekme}
    ikon={aktifSekmeObj.ikon}
    ad={aktifSekmeObj.label}
    aciklama={aktifSekmeObj.aciklama}
/>
```

Change to:
```tsx
<ModulBanner
    key={aktifSekme}
    ikon={aktifSekmeObj.ikon}
    ad={aktifSekmeObj.label}
    aciklama={aktifSekmeObj.aciklama}
/>
<TourOverlay sekme={aktifSekme} />
```

- [ ] **Step 3: Verify TypeScript compiles**

```bash
cd desktop && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors (or only pre-existing warnings).

- [ ] **Step 4: Commit**

```bash
git add desktop/src/Dashboard.tsx
git commit -m "feat: Dashboard — TourOverlay entegrasyonu"
```

---

### Task 4: Add `data-tur` to DilekceSekmesi.tsx

**Files:**
- Modify: `desktop/src/DilekceSekmesi.tsx`

Targets: `davaci` (textarea wrapper), `olay` (textarea wrapper), `gonder` (submit button).

- [ ] **Step 1: Add conditional data-tur to ALANLAR.map wrapper div**

Find (around line 378):
```tsx
{ALANLAR.map(({ key, label, rows }) => (
    <div key={key} style={{ marginBottom: "1rem" }}>
```

Change to:
```tsx
{ALANLAR.map(({ key, label, rows }) => (
    <div
        key={key}
        style={{ marginBottom: "1rem" }}
        data-tur={key === "davaci" ? "davaci" : key === "olay_ozeti" ? "olay" : undefined}
    >
```

- [ ] **Step 2: Add data-tur to submit button**

Find (around line 425):
```tsx
<button
    onClick={gonder}
    disabled={!form.davaci.trim() || !form.olay_ozeti.trim()}
    style={{
```

Change to:
```tsx
<button
    data-tur="gonder"
    onClick={gonder}
    disabled={!form.davaci.trim() || !form.olay_ozeti.trim()}
    style={{
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/DilekceSekmesi.tsx
git commit -m "feat: DilekceSekmesi — data-tur (davaci/olay/gonder)"
```

---

### Task 5: Add `data-tur` to SablonSekmesi.tsx

**Files:**
- Modify: `desktop/src/SablonSekmesi.tsx`

Targets: `sablon-sec` (şablon grid wrapper div, visible on load), `sablon-form` (form section wrapper, visible after template selection). TourOverlay skips `sablon-form` if not rendered.

- [ ] **Step 1: Add data-tur to the template grid div**

Find (around line 197):
```tsx
<div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: "0.875rem" }}>
```

Change to:
```tsx
<div data-tur="sablon-sec" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: "0.875rem" }}>
```

- [ ] **Step 2: Add data-tur to the form outer wrapper**

Find (around line 224):
```tsx
<div style={{ maxWidth: "680px", margin: "0 auto" }}>
    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.5rem" }}>
        <button
            onClick={geri}
```

Change to:
```tsx
<div data-tur="sablon-form" style={{ maxWidth: "680px", margin: "0 auto" }}>
    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.5rem" }}>
        <button
            onClick={geri}
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/SablonSekmesi.tsx
git commit -m "feat: SablonSekmesi — data-tur (sablon-sec/sablon-form)"
```

---

### Task 6: Add `data-tur` to PolitikaSekmesi.tsx (Kontrol sekmesi)

**Files:**
- Modify: `desktop/src/PolitikaSekmesi.tsx`

The kontrol tab renders KontrolHub (Dashboard.tsx) which defaults to PolitikaSekmesi. The "Metin Denetleme" section (lines 305–324) holds the actual textarea and Denetle button.

Targets: `kontrol-metin` (textarea at line 305), `kontrol-denetle` (button at line 312).

- [ ] **Step 1: Add data-tur to the dilekçe textarea**

Find (around line 305):
```tsx
<textarea
    rows={6}
    value={denetimMetni}
    onChange={e => setDenetimMetni(e.target.value)}
    placeholder="Denetlenecek dilekçe veya belge metnini buraya yapıştırın…"
    style={{ ...INP, resize: "vertical", marginBottom: "0.5rem" }}
/>
```

Change to:
```tsx
<textarea
    data-tur="kontrol-metin"
    rows={6}
    value={denetimMetni}
    onChange={e => setDenetimMetni(e.target.value)}
    placeholder="Denetlenecek dilekçe veya belge metnini buraya yapıştırın…"
    style={{ ...INP, resize: "vertical", marginBottom: "0.5rem" }}
/>
```

- [ ] **Step 2: Add data-tur to the Denetle button**

Find (around line 312):
```tsx
<button
    onClick={denetle}
    disabled={denetimYukleniyor || !denetimMetni.trim() || politikalar.length === 0}
    style={{
        padding: "0.45rem 1.25rem", background: "var(--gold)", color: "#0f1117",
```

Change to:
```tsx
<button
    data-tur="kontrol-denetle"
    onClick={denetle}
    disabled={denetimYukleniyor || !denetimMetni.trim() || politikalar.length === 0}
    style={{
        padding: "0.45rem 1.25rem", background: "var(--gold)", color: "#0f1117",
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/PolitikaSekmesi.tsx
git commit -m "feat: PolitikaSekmesi — data-tur (kontrol-metin/kontrol-denetle)"
```

---

### Task 7: Add `data-tur` to EkonomiSekmesi.tsx

**Files:**
- Modify: `desktop/src/EkonomiSekmesi.tsx`

Targets: `ekonomi-tur` (select inside FaizHesaplayici, visible on first load since default tab is "faiz"), `ekonomi-hesapla` (button inside FaizHesaplayici).

- [ ] **Step 1: Add data-tur to the FAİZ TÜR select**

Find (around line 82):
```tsx
<select value={tur} onChange={e => setTur(e.target.value)} style={{ ...INP, height: "2.3rem" }}>
```

Change to:
```tsx
<select data-tur="ekonomi-tur" value={tur} onChange={e => setTur(e.target.value)} style={{ ...INP, height: "2.3rem" }}>
```

- [ ] **Step 2: Add data-tur to the Hesapla button**

Find (around line 90):
```tsx
<button onClick={hesapla} disabled={yukleniyor || !anapara || !baslangic || !bitis} style={{ ...BTN, opacity: yukleniyor || !anapara ? 0.5 : 1, cursor: yukleniyor || !anapara ? "not-allowed" : "pointer", width: "fit-content" }}>
```

Change to:
```tsx
<button data-tur="ekonomi-hesapla" onClick={hesapla} disabled={yukleniyor || !anapara || !baslangic || !bitis} style={{ ...BTN, opacity: yukleniyor || !anapara ? 0.5 : 1, cursor: yukleniyor || !anapara ? "not-allowed" : "pointer", width: "fit-content" }}>
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/EkonomiSekmesi.tsx
git commit -m "feat: EkonomiSekmesi — data-tur (ekonomi-tur/ekonomi-hesapla)"
```

---

### Task 8: Add `data-tur` to IctihatSekmesi.tsx

**Files:**
- Modify: `desktop/src/IctihatSekmesi.tsx`

Target: `ictihat-ara` — the main search input (line 551), visible when `mod === "metin"` (default).

- [ ] **Step 1: Add data-tur to the search input**

Find (around line 551):
```tsx
<input style={INP} value={sorgu} onChange={e => setSorgu(e.target.value)} onKeyDown={handleKeyDown} placeholder='Örn: "kıdem tazminatı zamanaşımı"' />
```

Change to:
```tsx
<input data-tur="ictihat-ara" style={INP} value={sorgu} onChange={e => setSorgu(e.target.value)} onKeyDown={handleKeyDown} placeholder='Örn: "kıdem tazminatı zamanaşımı"' />
```

- [ ] **Step 2: Commit**

```bash
git add desktop/src/IctihatSekmesi.tsx
git commit -m "feat: IctihatSekmesi — data-tur (ictihat-ara)"
```

---

### Task 9: Add `data-tur` to DavaKasasiSekmesi.tsx

**Files:**
- Modify: `desktop/src/DavaKasasiSekmesi.tsx`

Targets:
- `kasam-koleksiyon`: "+Yeni Dava Dosyası" button (line ~243) — always visible
- `kasam-belge`: PDF upload div (line ~430) — visible only when a dava is expanded
- `kasam-sohbet`: wrapper div around BelgeSohbetPanel (line ~644) — visible only when sohbet is open

TourOverlay skips `kasam-belge` and `kasam-sohbet` gracefully if not rendered.

- [ ] **Step 1: Add data-tur to the "+Yeni Dava Dosyası" button**

Find (around line 243):
```tsx
<button
    onClick={() => setFormAcik(f => !f)}
    style={{
        padding: "0.4rem 1rem", background: formAcik ? "transparent" : "var(--gold)",
```

Change to:
```tsx
<button
    data-tur="kasam-koleksiyon"
    onClick={() => setFormAcik(f => !f)}
    style={{
        padding: "0.4rem 1rem", background: formAcik ? "transparent" : "var(--gold)",
```

- [ ] **Step 2: Add data-tur to the PDF upload div**

Find (around line 429):
```tsx
{/* PDF yükleme alanı */}
<div
    style={{
        border: "2px dashed var(--border)", borderRadius: "8px",
        padding: "1.25rem", textAlign: "center",
        marginBottom: "1rem", cursor: "pointer",
        transition: "border-color 0.15s",
    }}
    onClick={() => dosyaInputRef.current?.click()}
```

Change to:
```tsx
{/* PDF yükleme alanı */}
<div
    data-tur="kasam-belge"
    style={{
        border: "2px dashed var(--border)", borderRadius: "8px",
        padding: "1.25rem", textAlign: "center",
        marginBottom: "1rem", cursor: "pointer",
        transition: "border-color 0.15s",
    }}
    onClick={() => dosyaInputRef.current?.click()}
```

- [ ] **Step 3: Wrap BelgeSohbetPanel with data-tur div**

Find (around line 643):
```tsx
{/* B11: Sohbet paneli */}
{aktifSohbet === b.id && (
    <BelgeSohbetPanel
        davaId={dava.id}
        belge={b}
        onKapat={() => setAktifSohbet(null)}
    />
)}
```

Change to:
```tsx
{/* B11: Sohbet paneli */}
{aktifSohbet === b.id && (
    <div data-tur="kasam-sohbet">
        <BelgeSohbetPanel
            davaId={dava.id}
            belge={b}
            onKapat={() => setAktifSohbet(null)}
        />
    </div>
)}
```

- [ ] **Step 4: Commit**

```bash
git add desktop/src/DavaKasasiSekmesi.tsx
git commit -m "feat: DavaKasasiSekmesi — data-tur (kasam-koleksiyon/kasam-belge/kasam-sohbet)"
```

---

### Task 10: Add `data-tur` to FinansSekmesi.tsx

**Files:**
- Modify: `desktop/src/FinansSekmesi.tsx`

Targets: `finans-rapor` and `finans-muvekkil` on the tab navigation buttons (always visible). The `TAB` helper needs an optional `dataTur` parameter.

- [ ] **Step 1: Update TAB helper to accept optional dataTur**

Find (around line 669):
```tsx
const TAB = (id: FinansAlt, label: string) => (
    <button onClick={() => setAlt(id)} style={{
        padding: "0.55rem 1.1rem", background: "transparent", border: "none",
        borderBottom: alt === id ? "2px solid var(--gold)" : "2px solid transparent",
        color: alt === id ? "var(--gold)" : "var(--muted)",
        fontSize: "0.85rem", fontWeight: alt === id ? 600 : 400,
        cursor: "pointer", fontFamily: "Georgia, serif",
    }}>{label}</button>
);
```

Change to:
```tsx
const TAB = (id: FinansAlt, label: string, dataTur?: string) => (
    <button
        {...(dataTur ? { "data-tur": dataTur } : {})}
        onClick={() => setAlt(id)}
        style={{
            padding: "0.55rem 1.1rem", background: "transparent", border: "none",
            borderBottom: alt === id ? "2px solid var(--gold)" : "2px solid transparent",
            color: alt === id ? "var(--gold)" : "var(--muted)",
            fontSize: "0.85rem", fontWeight: alt === id ? 600 : 400,
            cursor: "pointer", fontFamily: "Georgia, serif",
        }}
    >{label}</button>
);
```

- [ ] **Step 2: Pass dataTur for Rapor and Müvekkiller tabs**

Find (around line 682):
```tsx
{TAB("rapor", "📊 Rapor")}
{TAB("muvekkiller", "👤 Müvekkiller")}
```

Change to:
```tsx
{TAB("rapor", "📊 Rapor", "finans-rapor")}
{TAB("muvekkiller", "👤 Müvekkiller", "finans-muvekkil")}
```

- [ ] **Step 3: Commit**

```bash
git add desktop/src/FinansSekmesi.tsx
git commit -m "feat: FinansSekmesi — data-tur (finans-rapor/finans-muvekkil)"
```

---

### Task 11: Add `data-tur` to AbonelikSekmesi.tsx

**Files:**
- Modify: `desktop/src/AbonelikSekmesi.tsx`

Target: `abonelik-plan` — the "Mevcut Kullanım" card div (line ~83).
Note: The spec originally used `.abonelik-plan-kart` CSS selector, but AbonelikSekmesi has zero className attributes (all inline styles). `data-tur` attribute is required here.

- [ ] **Step 1: Add data-tur to the mevcut plan card**

Find (around line 83):
```tsx
{yuklendi && bilgi && (
    <div style={{ ...KART, marginBottom: "2rem", flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
```

Change to:
```tsx
{yuklendi && bilgi && (
    <div data-tur="abonelik-plan" style={{ ...KART, marginBottom: "2rem", flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
```

- [ ] **Step 2: Commit**

```bash
git add desktop/src/AbonelikSekmesi.tsx
git commit -m "feat: AbonelikSekmesi — data-tur (abonelik-plan)"
```

---

### Task 12: Visual Verification

**Files:** None

- [ ] **Step 1: Start dev server**

```bash
cd desktop && npm run dev
```

Open http://localhost:1420 in browser. Log in.

- [ ] **Step 2: Reset localStorage and verify each tab tour**

In browser DevTools console:
```js
['dilekce','sablon','kontrol','asistan','ekonomi','ictihat','kasam','finans','abonelik']
  .forEach(k => localStorage.removeItem(`jussi_tur_${k}`));
location.reload();
```

For each of the 9 tabs, click the tab and verify:
1. Spotlight (golden border + dark overlay) appears on the first target element
2. Tooltip shows correct title (e.g., "Davacı Bilgisi") and description
3. Dot indicator shows correct step position (e.g., `● ○ ○` for step 1 of 3)
4. "İleri →" button advances to next step; spotlight moves smoothly
5. Last step shows "Tamamla ✓" — clicking closes the tour
6. Switching away and back to same tab: tour does NOT reappear

- [ ] **Step 3: Verify skip behavior**

Click "Atla" link on any step → tour closes immediately.

- [ ] **Step 4: Verify overlay-click behavior**

Click the dark overlay area (outside tooltip) → tour closes (same as Atla).

- [ ] **Step 5: Verify null-element skip for kasam/sablon**

On kasam tab: tour shows step 1 ("+Yeni Dava Dosyası" button). Steps 2 and 3 (belge/sohbet) are skipped if no dava is open — the tour completes or skips gracefully without crashing.

On sablon tab: tour shows step 1 (şablon grid). Step 2 (form) is skipped if no template is selected.
