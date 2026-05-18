# Modül Giriş Animasyonu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Her sekme geçişinde `Dashboard.tsx`'in üstünde 3 saniyelik altın karşılama bandı göster.

**Architecture:** `SEKMELER` dizisine `ikon` ve `aciklama` metadata eklenir; `ModulBanner` adlı inline bileşen bu veriyi alır ve CSS `@keyframes` ile animasyonlu şerit render eder. `key={aktifSekme}` prop'u React'i her geçişte yeniden mount etmeye zorlar — JS gerekmez, animasyon otomatik yeniden oynar.

**Tech Stack:** React 19, TypeScript, Tauri v2, inline style (Jussi projesinde Tailwind class'ları yerine inline style kullanılıyor)

---

## Etkilenen Dosyalar

| Dosya | Değişiklik |
|-------|-----------|
| `desktop/src/Dashboard.tsx` | SEKMELER genişletilir, ModulBanner eklenir, `<main>` içine render edilir |

Başka hiçbir dosya değişmez.

---

### Task 1: SEKMELER dizisine ikon ve aciklama ekle

**Files:**
- Modify: `desktop/src/Dashboard.tsx:18-28`

- [ ] **Adım 1: SEKMELER sabitini güncelle**

`desktop/src/Dashboard.tsx` dosyasındaki mevcut `SEKMELER` sabitini aşağıdaki ile değiştir:

```ts
const SEKMELER = [
    { id: "dilekce",  label: "Dilekçe",  ikon: "📝", aciklama: "Adversarial AI ile 4 fazlı hukuki dossier üretin"              },
    { id: "sablon",   label: "Şablon",   ikon: "📋", aciklama: "Hazır şablonlardan parametrik belge ve sözleşme üretin"          },
    { id: "kontrol",  label: "Kontrol",  ikon: "🔍", aciklama: "HMK prosedürel denetim ve Anti-Hakim stratejik analizi"          },
    { id: "asistan",  label: "Asistan",  ikon: "💬", aciklama: "Mevzuat bazlı RAG sohbet — sorularınızı doğrudan sorun"          },
    { id: "ekonomi",  label: "Ekonomi",  ikon: "📊", aciklama: "Yasal faiz, kıdem, harç hesaplama ve zamanaşımı takibi"          },
    { id: "ictihat",  label: "İçtihat",  ikon: "⚖️",  aciklama: "Yargıtay · Danıştay · UYAP Emsal — karar no ile doğrudan arama" },
    { id: "kasam",    label: "Kasam",    ikon: "🗂️",  aciklama: "Dava dosyalarınızı yönetin, belgelerle soru sorun"               },
    { id: "finans",   label: "Finans",   ikon: "💰", aciklama: "Müvekkil, gelir ve gider takibi ile büro finansını yönetin"      },
    { id: "abonelik", label: "Abonelik", ikon: "👤", aciklama: "Plan detayları ve aylık kullanım istatistikleriniz"              },
] as const;
```

`SekmeId` tipi `(typeof SEKMELER)[number]["id"]` ile türetildiğinden otomatik güncellenir — ayrıca dokunmaya gerek yok.

- [ ] **Adım 2: TypeScript derleme hatası olmadığını doğrula**

```bash
cd /Users/asliozdemir/ai-avukat-asistani/desktop && npx tsc --noEmit
```

Beklenen: Hata yok (veya mevcut hata sayısı değişmemiş).

---

### Task 2: ModulBanner bileşenini ve CSS animasyonunu ekle

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Adım 1: `@keyframes` kuralını `index.css`'e ekle**

`desktop/src/index.css` dosyasının sonuna ekle:

```css
@keyframes modulBannerSlide {
  0%   { max-height: 0;    opacity: 0; padding-top: 0;    padding-bottom: 0;    }
  15%  { max-height: 60px; opacity: 1; padding-top: 8px;  padding-bottom: 8px;  }
  70%  { max-height: 60px; opacity: 1; }
  100% { max-height: 0;    opacity: 0; padding-top: 0;    padding-bottom: 0;    }
}
```

- [ ] **Adım 2: `ModulBanner` bileşenini Dashboard.tsx'e ekle**

`KontrolHub` fonksiyonunun hemen **üstüne** (satır 34 civarı) şunu ekle:

```tsx
function ModulBanner({ ikon, ad, aciklama }: { ikon: string; ad: string; aciklama: string }) {
    return (
        <div style={{
            background:    "linear-gradient(90deg, #c9a84c18, #c9a84c06)",
            borderBottom:  "1px solid #c9a84c44",
            padding:       "0 1.5rem",
            display:       "flex",
            alignItems:    "center",
            gap:           "0.75rem",
            overflow:      "hidden",
            animation:     "modulBannerSlide 3s ease forwards",
            marginBottom:  "0",
        }}>
            <span style={{ fontSize: "1.2rem", flexShrink: 0 }}>{ikon}</span>
            <div>
                <div style={{
                    fontSize:      "0.8125rem",
                    color:         "var(--gold)",
                    fontWeight:    600,
                    letterSpacing: "0.04em",
                    fontFamily:    "Georgia, serif",
                }}>{ad}</div>
                <div style={{
                    fontSize:   "0.625rem",
                    color:      "#aaa",
                    marginTop:  "1px",
                    lineHeight: 1.4,
                }}>{aciklama}</div>
            </div>
        </div>
    );
}
```

- [ ] **Adım 3: TypeScript derleme hatası olmadığını doğrula**

```bash
cd /Users/asliozdemir/ai-avukat-asistani/desktop && npx tsc --noEmit
```

Beklenen: Hata yok.

---

### Task 3: `<main>` içine ModulBanner'ı render et

**Files:**
- Modify: `desktop/src/Dashboard.tsx` — `Dashboard` fonksiyonu içindeki `<main>` bloğu

- [ ] **Adım 1: `aktifSekmeObj` değişkenini `Dashboard` fonksiyonuna ekle**

`Dashboard` fonksiyonu içinde `aktifSekme` state'inin hemen altına ekle:

```ts
const aktifSekmeObj = SEKMELER.find(s => s.id === aktifSekme)!;
```

- [ ] **Adım 2: `<main>` bloğunu güncelle**

Mevcut `<main>` bloğunu bul:

```tsx
<main style={{ flex: 1, overflow: "auto", padding: "1.5rem" }}>
    {aktifSekme === "dilekce"  && <DilekceSekmesi />}
```

Şununla değiştir (`padding` üstten kaldırılır, bant kenara dayalı olsun; alt kısma padding korunur):

```tsx
<main style={{ flex: 1, overflow: "auto", display: "flex", flexDirection: "column" }}>
    <ModulBanner
        key={aktifSekme}
        ikon={aktifSekmeObj.ikon}
        ad={aktifSekmeObj.label}
        aciklama={aktifSekmeObj.aciklama}
    />
    <div style={{ flex: 1, padding: "1.5rem", overflow: "auto" }}>
        {aktifSekme === "dilekce"  && <DilekceSekmesi />}
        {aktifSekme === "sablon"   && <SablonSekmesi />}
        {aktifSekme === "kontrol"  && <KontrolHub />}
        {aktifSekme === "asistan"  && <AsistanSekmesi />}
        {aktifSekme === "ekonomi"  && <EkonomiSekmesi />}
        {aktifSekme === "ictihat"  && <IctihatSekmesi />}
        {aktifSekme === "kasam"    && <DavaKasasiSekmesi />}
        {aktifSekme === "finans"   && <FinansSekmesi />}
        {aktifSekme === "abonelik" && <AbonelikSekmesi />}
    </div>
</main>
```

`key={aktifSekme}` sayesinde her sekme değişiminde React `ModulBanner`'ı yeniden mount eder → CSS animasyonu her seferinde sıfırdan oynar.

- [ ] **Adım 3: TypeScript derleme hatası olmadığını doğrula**

```bash
cd /Users/asliozdemir/ai-avukat-asistani/desktop && npx tsc --noEmit
```

Beklenen: Hata yok.

---

### Task 4: Görsel doğrulama ve commit

**Files:**
- Verify: `desktop/src/Dashboard.tsx`, `desktop/src/index.css`

- [ ] **Adım 1: Dev sunucusunu başlat**

```bash
cd /Users/asliozdemir/ai-avukat-asistani/desktop && npm run dev
```

Tarayıcıda `http://localhost:1420` aç.

- [ ] **Adım 2: Görsel kontrol listesi**

Sırayla her sekmeye tıkla ve şunları doğrula:

| Kontrol | Beklenen |
|---------|----------|
| Sekmeye tıklanınca | Üstte ince altın şerit belirir |
| Şeridin içeriği | Sol: ikon, sağ: modül adı (altın, kalın) + açıklama (gri, küçük) |
| Animasyon süresi | ~3 saniye sonra kapanır |
| İçerik (form, liste vb.) | Bant açıkken de görünür, kaymaz |
| Tekrar tıklama | Aynı sekmeye tekrar tıklayınca animasyon yeniden oynar |
| 9 sekmenin tamamı | Her birinde doğru ikon ve açıklama çıkar |

- [ ] **Adım 3: Commit**

```bash
cd /Users/asliozdemir/ai-avukat-asistani && \
git add desktop/src/Dashboard.tsx desktop/src/index.css && \
git commit -m "$(cat <<'EOF'
feat: modül giriş animasyonu — altın karşılama bandı

Her sekme geçişinde üstte 3 saniyelik altın gradient bant açılır.
Dashboard.tsx SEKMELER dizisine ikon+aciklama eklendi, ModulBanner
bileşeni ve CSS @keyframes ile implement edildi.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
EOF
)"
```
