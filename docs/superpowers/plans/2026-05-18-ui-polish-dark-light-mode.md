# UI Polish + Dark/Light Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dark/light mode tema altyapısı ekle, sekme barına ikon+kayıyan gösterge getir, kalıcı modül başlığı ekle ve modül geçişlerine animasyon ver.

**Architecture:** CSS değişken tokenları iki tema haline getirilir; `ThemeContext.tsx` ile localStorage kalıcılığı sağlanır; `Dashboard.tsx`'te `useRef`+`useEffect` ile kayıyan tab göstergesi, kalıcı modül başlığı ve `className="modul-gecis"` animasyonu uygulanır.

**Tech Stack:** React 19, Tauri v2, TypeScript, CSS Variables (Tailwind v4 ile birlikte)

**Spec:** `docs/superpowers/specs/2026-05-18-ui-polish-dark-light-mode-design.md`

---

## Dosya Haritası

| Dosya | İşlem | Sorumluluk |
|---|---|---|
| `desktop/src/index.css` | Modify | Light theme tokens, utility class'lar, modul-gecis animasyonu, eski animasyon kaldır |
| `desktop/src/ThemeContext.tsx` | **Create** | Theme context, useTheme hook, localStorage kalıcılığı |
| `desktop/src/App.tsx` | Modify | ThemeProvider'ı en dışa ekle |
| `desktop/src/Dashboard.tsx` | Modify | Toggle butonu, ikonlu tab'lar, kayıyan gösterge, kalıcı modül başlığı, ModulBanner kaldır |

---

## Task 1: index.css — Tema Tokenları ve Utility Class'lar

**Files:**
- Modify: `desktop/src/index.css`

- [ ] **Step 1: Mevcut `index.css` dosyasını oku ve tüm içeriğini aşağıdakiyle değiştir**

`desktop/src/index.css` dosyasının yeni tam içeriği:

```css
@import "tailwindcss";

/* ── Dark theme (varsayılan) ─────────────────────────────────────────────── */
:root {
  --bg:           #0f1117;
  --surface:      #1a1d27;
  --surface-hover:#222536;
  --border:       #2a2d3a;
  --gold:         #c9a84c;
  --gold-hover:   #e0bf6a;
  --text:         #e8e6e1;
  --muted:        #888;
  --shadow:       0 1px 3px rgba(0,0,0,0.4);
}

/* ── Light theme ─────────────────────────────────────────────────────────── */
[data-theme="light"] {
  --bg:           #f5f4f0;
  --surface:      #ffffff;
  --surface-hover:#f0efe9;
  --border:       #e2e0d8;
  --gold:         #9c7a28;
  --gold-hover:   #b8912e;
  --text:         #1a1a1a;
  --muted:        #6b6b6b;
  --shadow:       0 1px 3px rgba(0,0,0,0.12);
}

/* ── Reset ───────────────────────────────────────────────────────────────── */
* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  background: var(--bg);
  color: var(--text);
  font-family: 'Georgia', serif;
  min-height: 100vh;
}

/* ── Focus ring ──────────────────────────────────────────────────────────── */
input:focus,
textarea:focus,
select:focus {
  border-color: var(--gold) !important;
  box-shadow: 0 0 0 2px rgba(201,168,76,0.15);
  outline: none;
}

/* ── Buton yardımcı sınıfları ────────────────────────────────────────────── */
.btn-primary {
  background: var(--gold);
  color: #0f1117;
  border: none;
  border-radius: 6px;
  padding: 0.65rem 1.25rem;
  font-weight: 600;
  cursor: pointer;
  font-family: Georgia, serif;
  transition: background 0.15s;
}
.btn-primary:hover { background: var(--gold-hover); }
.btn-primary:disabled {
  background: var(--border);
  color: var(--muted);
  cursor: not-allowed;
}

.btn-ghost {
  background: transparent;
  border: 1px solid var(--border);
  color: var(--muted);
  border-radius: 6px;
  padding: 0.5rem 1rem;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}
.btn-ghost:hover {
  border-color: var(--gold);
  color: var(--text);
}

.btn-danger {
  background: transparent;
  border: 1px solid #6b2020;
  color: #f08080;
  border-radius: 6px;
  padding: 0.5rem 1rem;
  cursor: pointer;
  transition: background 0.15s;
}
.btn-danger:hover { background: #3a1515; }

/* ── Kart yardımcı sınıfı ────────────────────────────────────────────────── */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  box-shadow: var(--shadow);
}

/* ── Modül geçiş animasyonu ──────────────────────────────────────────────── */
@keyframes modulGecis {
  from { opacity: 0; transform: translateY(4px); }
  to   { opacity: 1; transform: translateY(0);   }
}

.modul-gecis {
  animation: modulGecis 120ms ease forwards;
}
```

- [ ] **Step 2: Dev server'ı başlat ve dark tema hâlâ doğru görünüyor mu kontrol et**

```bash
cd desktop && npm run dev
```

Tarayıcıda `http://localhost:1420` (veya Tauri dev window) açıkken: arka plan koyu, altın renkli vurgular mevcut, hiçbir beyaz flash yok.

- [ ] **Step 3: Commit**

```bash
cd desktop && git add src/index.css && git commit -m "feat: CSS token sistemi dark/light tema + utility class'lar"
```

---

## Task 2: ThemeContext.tsx — Tema Context'i Oluştur

**Files:**
- Create: `desktop/src/ThemeContext.tsx`

- [ ] **Step 1: Dosyayı oluştur**

`desktop/src/ThemeContext.tsx`:

```tsx
import { createContext, useContext, useEffect, useState, ReactNode } from "react";

type Theme = "dark" | "light";

interface ThemeContextType {
    theme:       Theme;
    toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextType | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
    const [theme, setTheme] = useState<Theme>(() => {
        return (localStorage.getItem("jussi_theme") as Theme) ?? "dark";
    });

    useEffect(() => {
        if (theme === "light") {
            document.documentElement.dataset.theme = "light";
        } else {
            delete document.documentElement.dataset.theme;
        }
        localStorage.setItem("jussi_theme", theme);
    }, [theme]);

    function toggleTheme() {
        setTheme(t => (t === "dark" ? "light" : "dark"));
    }

    return (
        <ThemeContext.Provider value={{ theme, toggleTheme }}>
            {children}
        </ThemeContext.Provider>
    );
}

export function useTheme(): ThemeContextType {
    const ctx = useContext(ThemeContext);
    if (!ctx) throw new Error("useTheme, ThemeProvider içinde kullanılmalı.");
    return ctx;
}
```

- [ ] **Step 2: TypeScript derleme hatası yok mu kontrol et**

```bash
cd desktop && npx tsc --noEmit
```

Beklenen: hata yok (ya da sadece başka dosyalardan önceden var olan hatalar).

- [ ] **Step 3: Commit**

```bash
cd desktop && git add src/ThemeContext.tsx && git commit -m "feat: ThemeContext — dark/light mod + localStorage kalıcılığı"
```

---

## Task 3: App.tsx — ThemeProvider Sarmalı

**Files:**
- Modify: `desktop/src/App.tsx`

- [ ] **Step 1: App.tsx'i güncelle**

`desktop/src/App.tsx` dosyasının yeni tam içeriği:

```tsx
import { MemoryRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext";
import { ThemeProvider } from "./ThemeContext";
import LoginPage  from "./LoginPage";
import Dashboard  from "./Dashboard";
import type { ReactNode } from "react";

function ProtectedRoute({ children }: { children: ReactNode }) {
    const { isAuthenticated } = useAuth();
    return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
}

function AppRoutes() {
    const { isAuthenticated } = useAuth();
    return (
        <Routes>
            <Route
                path="/login"
                element={isAuthenticated ? <Navigate to="/" replace /> : <LoginPage />}
            />
            <Route
                path="/"
                element={
                    <ProtectedRoute>
                        <Dashboard />
                    </ProtectedRoute>
                }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
    );
}

export default function App() {
    return (
        <ThemeProvider>
            <AuthProvider>
                <MemoryRouter initialEntries={["/"]}>
                    <AppRoutes />
                </MemoryRouter>
            </AuthProvider>
        </ThemeProvider>
    );
}
```

- [ ] **Step 2: TypeScript derleme hatası yok mu kontrol et**

```bash
cd desktop && npx tsc --noEmit
```

- [ ] **Step 3: Commit**

```bash
cd desktop && git add src/App.tsx && git commit -m "feat: ThemeProvider App kökünü sarıyor"
```

---

## Task 4: Dashboard.tsx — Header'a Tema Toggle Butonu

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Step 1: Import satırını güncelle**

`Dashboard.tsx`'in ilk 5 satırını değiştir:

```tsx
import { useState, useRef, useEffect } from "react";
import { useAuth } from "./AuthContext";
import { useTheme } from "./ThemeContext";
import OnboardingModal, { onboardingDone } from "./OnboardingModal";
```

- [ ] **Step 2: Dashboard fonksiyonuna useTheme ekle**

`Dashboard()` fonksiyonu içindeki ilk satırlara (mevcut `const { username, tier, logout } = useAuth();` satırından sonra):

```tsx
const { theme, toggleTheme } = useTheme();
```

- [ ] **Step 3: Header'a toggle butonu ekle**

`Dashboard.tsx`'teki header bölümünde, `<div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>` içine, mevcut Çıkış butonundan önce şu butonu ekle:

```tsx
<button
    onClick={toggleTheme}
    title={theme === "dark" ? "Açık temaya geç" : "Koyu temaya geç"}
    style={{
        background:   "transparent",
        border:       "1px solid var(--border)",
        borderRadius: "5px",
        color:        "var(--muted)",
        fontSize:     "1rem",
        cursor:       "pointer",
        padding:      "0.25rem 0.5rem",
        lineHeight:   1,
    }}
    onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
    onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border)")}
>
    {theme === "dark" ? "☀" : "☾"}
</button>
```

- [ ] **Step 4: Toggle'ı test et**

Dev window'da toggle butonuna tıkla: arka plan açık bej tonuna dönmeli, tekrar tıklayınca koyu temaya dönmeli. Sayfayı yenile — tema korunuyor mu kontrol et.

- [ ] **Step 5: Commit**

```bash
cd desktop && git add src/Dashboard.tsx && git commit -m "feat: header'a dark/light mode toggle butonu"
```

---

## Task 5: Dashboard.tsx — İkonlu Tab Barı + Kayıyan Gösterge

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Step 1: State ve ref ekle**

`Dashboard()` fonksiyonu içine, mevcut `useState` satırlarından sonra şunu ekle:

```tsx
const tabRefs  = useRef<(HTMLButtonElement | null)[]>([]);
const [indicator, setIndicator] = useState({ left: 0, width: 0 });

useEffect(() => {
    const idx = SEKMELER.findIndex(s => s.id === aktifSekme);
    const el  = tabRefs.current[idx];
    if (el) setIndicator({ left: el.offsetLeft, width: el.offsetWidth });
}, [aktifSekme]);
```

- [ ] **Step 2: Nav bloğunu yeni versiyonla değiştir**

Mevcut `<nav ...>` bloğunun tamamını şununla değiştir:

```tsx
{/* Sekme barı */}
<nav style={{
    background:   "var(--surface)",
    borderBottom: "1px solid var(--border)",
    display:      "flex",
    padding:      "0 1.5rem",
    position:     "relative",
    overflowX:    "auto",
}}>
    {SEKMELER.map(({ id, label, ikon }, i) => (
        <button
            key={id}
            ref={el => { tabRefs.current[i] = el; }}
            onClick={() => setAktifSekme(id)}
            style={{
                padding:    "0.75rem 1.1rem",
                background: "transparent",
                border:     "none",
                display:    "flex",
                alignItems: "center",
                gap:        "0.375rem",
                color:      aktifSekme === id ? "var(--gold)" : "var(--muted)",
                fontSize:   "0.875rem",
                fontWeight: aktifSekme === id ? 600 : 400,
                cursor:     "pointer",
                fontFamily: "Georgia, serif",
                transition: "color 0.15s",
                whiteSpace: "nowrap",
                flexShrink: 0,
            }}
        >
            <span style={{ fontSize: "0.95rem" }}>{ikon}</span>
            <span>{label}</span>
        </button>
    ))}
    {/* Kayıyan gösterge */}
    <div style={{
        position:   "absolute",
        bottom:     0,
        left:       indicator.left,
        width:      indicator.width,
        height:     "2px",
        background: "var(--gold)",
        transition: "left 200ms ease, width 200ms ease",
        pointerEvents: "none",
    }} />
</nav>
```

- [ ] **Step 3: Tüm 9 sekmeye tıkla ve göstergenin doğru kaydığını doğrula**

Her sekme butonuna tıkla: altın çizgi yeni sekmeye animasyonla kaymalı. İlk açılışta Dilekçe sekmesi aktif ve çizgi doğru konumda olmalı.

- [ ] **Step 4: Commit**

```bash
cd desktop && git add src/Dashboard.tsx && git commit -m "feat: ikonlu tab barı ve kayıyan gold gösterge"
```

---

## Task 6: Dashboard.tsx — Kalıcı Modül Başlığı + Geçiş Animasyonu

**Files:**
- Modify: `desktop/src/Dashboard.tsx`

- [ ] **Step 1: ModulBanner bileşenini ve kullanımını kaldır**

`Dashboard.tsx`'ten şu iki şeyi sil:

1. `function ModulBanner(...)` bileşeninin tamamı (satır 34–65 civarı)
2. `<main>` içindeki `<ModulBanner key={aktifSekme} ... />` çağrısı

- [ ] **Step 2: Main bloğunu yeni versiyonla değiştir**

Mevcut `<main ...>` bloğunun tamamını şununla değiştir:

```tsx
{/* İçerik */}
<main style={{ flex: 1, overflow: "hidden", display: "flex", flexDirection: "column" }}>

    {/* Kalıcı modül başlığı */}
    <div style={{
        display:      "flex",
        alignItems:   "center",
        gap:          "0.625rem",
        padding:      "0.75rem 1.5rem",
        borderBottom: "1px solid var(--border)",
        background:   "var(--surface)",
        flexShrink:   0,
    }}>
        <span style={{ fontSize: "1.1rem" }}>{aktifSekmeObj.ikon}</span>
        <div>
            <div style={{
                fontSize:      "0.875rem",
                fontWeight:    600,
                color:         "var(--gold)",
                fontFamily:    "Georgia, serif",
                letterSpacing: "0.03em",
            }}>{aktifSekmeObj.label}</div>
            <div style={{
                fontSize:  "0.7rem",
                color:     "var(--muted)",
                marginTop: "1px",
            }}>{aktifSekmeObj.aciklama}</div>
        </div>
    </div>

    {/* Modül içeriği — key değişince animasyon tetiklenir */}
    <div
        key={aktifSekme}
        className="modul-gecis"
        style={{ flex: 1, padding: "1.5rem", overflow: "auto" }}
    >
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

- [ ] **Step 3: TypeScript derleme hatası yok mu kontrol et**

```bash
cd desktop && npx tsc --noEmit
```

- [ ] **Step 4: Sekme geçişlerini test et**

Her sekmeye tıkla: içerik 120ms içinde `opacity 0 → 1` + hafif `translateY(4px → 0)` animasyonuyla gelmeli. Modül başlığındaki ikon ve isim her sekme değişiminde güncellenmeli.

- [ ] **Step 5: Light mode'da tüm sekmeler okunabilir mi kontrol et**

Toggle'a tıkla → light mod aktif → tüm 9 sekmeye göz at: metin, border, altın renk hepsi okunabilir görünmeli.

- [ ] **Step 6: Commit**

```bash
cd desktop && git add src/Dashboard.tsx && git commit -m "feat: kalıcı modül başlığı, geçiş animasyonu, ModulBanner kaldırıldı"
```

---

## Sonraki Adım

Tüm tasklar tamamlandığında `index.css`'te `@keyframes modulBannerSlide` tanımı kalmadığını doğrula (Task 1'de silinmişti). Son durum:

```bash
grep -n "modulBanner" desktop/src/index.css desktop/src/Dashboard.tsx
```

Beklenen: hiçbir eşleşme yok.
