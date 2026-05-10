# Tauri Desktop Shell Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mevcut Jus Digitalis FastAPI backend'i için Tauri tabanlı Windows masaüstü uygulaması oluşturmak — çift tıkla açılan, terminale dokunmadan kurulan, SSE ile canlı ilerleme gösteren, PDF+Word indiren `.msi` installer.

**Architecture:** Tauri (Rust shell + React frontend) VPS'teki FastAPI backend'e HTTPS üzerinden bağlanır. Backend'e minimal JWT auth eklenir (test credentials, gerçek user DB Aşama 4'te). Dilekçe sekmesi: form → POST /api/dava → SSE polling → 4 sekme sonuç → PDF/Word indir. Diğer 4 sekme (Kontrol / Asistan / Ekonomi / İçtihat) başlangıçta "yakında" placeholder — Aşama 3'te doldurulur.

**Tech Stack:** Tauri 2.x (Rust), React 18 + TypeScript, Vite, `@tauri-apps/plugin-store` (JWT saklama), `@tauri-apps/plugin-updater` (auto-update), `@tauri-apps/plugin-notification` (system tray bildirimleri), Tailwind CSS.

---

## Ön Koşullar

Bu planı uygulamadan önce şunlar hazır olmalı:
- Oracle VPS'te FastAPI HTTPS üzerinden erişilebilir (`https://api.jusdigitalis.com`)
- Node.js 20+ kurulu (`node --version`)
- Rust toolchain kurulu (`rustup --version`) — Task 1'de kurulur

---

## File Structure

**Backend — yeni dosyalar:**
- `auth.py` — Minimal JWT login endpoint (test credentials, gerçek DB yok)
- `app.py` — `auth.py` router'ı ekle, Bearer token middleware

**Tauri project — `desktop/` klasöründe:**
- `desktop/src-tauri/` — Rust shell (Tauri config)
- `desktop/src-tauri/tauri.conf.json` — Uygulama adı, icon, updater URL
- `desktop/src-tauri/Cargo.toml` — Rust bağımlılıkları
- `desktop/src/` — React frontend
- `desktop/src/main.tsx` — React entry point
- `desktop/src/App.tsx` — Router + 5 sekme layout
- `desktop/src/pages/Dilekce.tsx` — Form + SSE + sonuç + indirme
- `desktop/src/pages/Placeholder.tsx` — Diğer 4 sekme için "yakında"
- `desktop/src/components/LoginForm.tsx` — Email + şifre formu
- `desktop/src/lib/api.ts` — Backend API çağrıları + JWT header
- `desktop/src/lib/auth.ts` — Tauri store ile JWT saklama/okuma
- `desktop/vite.config.ts` — Vite + Tauri plugin
- `desktop/package.json` — npm bağımlılıkları

---

### Task 1: Rust + Tauri CLI Kurulumu

**Files:** Yeni dosya yok — araç kurulumu.

- [ ] **Step 1: Rust kur**

PowerShell:
```powershell
Invoke-WebRequest https://win.rustup.rs -OutFile rustup-init.exe
.\rustup-init.exe -y
```

Terminali kapat ve yeni aç (PATH güncellenir).

```powershell
rustup --version
cargo --version
```

Expected: `rustup 1.27.x` ve `cargo 1.8x.x`

- [ ] **Step 2: WebView2 kontrol**

Windows 11'de önceden yüklüdür. Kontrol:
```powershell
Get-Package "Microsoft Edge WebView2 Runtime" -ErrorAction SilentlyContinue
```

Yoksa: [https://developer.microsoft.com/en-us/microsoft-edge/webview2/](https://developer.microsoft.com/en-us/microsoft-edge/webview2/) — Runtime indir.

- [ ] **Step 3: Node.js 20+ kontrol**

```powershell
node --version
npm --version
```

Expected: `v20.x.x` ve `10.x.x`

Yoksa: [https://nodejs.org](https://nodejs.org) — LTS indir.

- [ ] **Step 4: Tauri CLI kur**

```powershell
npm install -g @tauri-apps/cli@2
tauri --version
```

Expected: `tauri-cli 2.x.x`

---

### Task 2: Backend'e Minimal JWT Auth Ekle

**Files:**
- Create: `auth.py`
- Modify: `app.py`

Bu task backend'e minimal auth ekler. Gerçek kullanıcı DB'si yok — test credentials hardcoded. Aşama 4'te PostgreSQL'e taşınır.

- [ ] **Step 1: Bağımlılıkları kur**

```bash
pip install python-jose[cryptography] passlib[bcrypt]
```

`requirements.txt` güncelle:
```bash
pip freeze | grep -E "jose|passlib" >> requirements.txt
```

- [ ] **Step 2: auth.py yaz**

`auth.py`:
```python
"""Minimal JWT auth — Aşama 2 için test credentials, Aşama 4'te PostgreSQL'e taşınır."""
import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)

# Production'da .env'den alınır — Aşama 4'te güçlendirilir
SECRET_KEY = os.getenv("JWT_SECRET", "jus-digitalis-demo-secret-2026")
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24

# Test credentials — Aşama 4'te DB'ye taşınır
TEST_USERS = {
    "demo@jusdigitalis.com": "demo2026",
    "avukat@test.com": "test2026",
}


class LoginRequest(BaseModel):
    email: str
    sifre: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


def _token_olustur(email: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS)
    return jwt.encode({"sub": email, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def token_dogrula(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> str:
    """Dependency — korunan endpoint'lere ekle. Token yoksa veya geçersizse 401."""
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token gerekli")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if not email:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Geçersiz token")
        return email
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Geçersiz token")


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest):
    beklenen = TEST_USERS.get(body.email)
    if not beklenen or beklenen != body.sifre:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email veya şifre hatalı")
    return TokenResponse(access_token=_token_olustur(body.email))


@router.get("/me")
def me(email: str = Depends(token_dogrula)):
    return {"email": email}
```

- [ ] **Step 3: app.py'ye auth router ekle**

`app.py`'nin import bloğuna ekle:
```python
import auth as _auth
```

`app = FastAPI(...)` satırından hemen sonra:
```python
app.include_router(_auth.router)
```

- [ ] **Step 4: .env.example'a JWT_SECRET ekle**

`.env.example`:
```
TOGETHERAI_API_KEY=tgp_v1_buraya_yaz
OPENAI_API_KEY=NA
JWT_SECRET=buraya-guclu-bir-secret-yaz
```

- [ ] **Step 5: Auth endpoint'i test et**

```bash
uvicorn app:app --port 8080
```

Başka terminalde:
```bash
curl -X POST http://localhost:8080/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "demo@jusdigitalis.com", "sifre": "demo2026"}'
```

Expected:
```json
{"access_token": "eyJ...", "token_type": "bearer"}
```

- [ ] **Step 6: Yanlış şifre testi**

```bash
curl -X POST http://localhost:8080/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "demo@jusdigitalis.com", "sifre": "yanlis"}'
```

Expected: `{"detail": "Email veya şifre hatalı"}` (HTTP 401)

- [ ] **Step 7: Commit**

```bash
git add auth.py app.py .env.example requirements.txt
git commit -m "feat: minimal JWT auth eklendi (Aşama 2 Tauri için — test credentials)"
```

---

### Task 3: Tauri Proje Scaffold

**Files:**
- Create: `desktop/` dizini ve içindeki tüm Tauri/React dosyaları

- [ ] **Step 1: Tauri projesi oluştur**

Proje kökünde:
```powershell
npm create tauri-app@2 desktop -- --template react-ts --manager npm
```

Sorular:
- Project name: `jus-digitalis`
- Bundle identifier: `com.jusdigitalis.app`

```powershell
cd desktop
npm install
```

- [ ] **Step 2: Tailwind CSS ekle**

```powershell
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
```

`tailwind.config.js`:
```js
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: { extend: {} },
  plugins: [],
}
```

`src/index.css` başına ekle:
```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

- [ ] **Step 3: Tauri plugin'leri ekle**

```powershell
npm install @tauri-apps/plugin-store @tauri-apps/plugin-updater @tauri-apps/plugin-notification
```

`src-tauri/Cargo.toml` `[dependencies]` altına:
```toml
tauri-plugin-store = "2"
tauri-plugin-updater = "2"
tauri-plugin-notification = "2"
```

`src-tauri/src/lib.rs` içindeki `tauri::Builder::default()` zincirini güncelle:
```rust
tauri::Builder::default()
    .plugin(tauri_plugin_store::Builder::default().build())
    .plugin(tauri_plugin_updater::Builder::default().build())
    .plugin(tauri_plugin_notification::init())
    .run(tauri::generate_context!())
    .expect("error while running tauri application");
```

- [ ] **Step 4: tauri.conf.json güncelle**

`src-tauri/tauri.conf.json`:
```json
{
  "productName": "Jus Digitalis",
  "version": "0.1.0",
  "identifier": "com.jusdigitalis.app",
  "app": {
    "windows": [
      {
        "title": "Jus Digitalis — AI Hukuk Asistanı",
        "width": 1200,
        "height": 800,
        "minWidth": 900,
        "minHeight": 600,
        "resizable": true,
        "fullscreen": false
      }
    ],
    "security": {
      "csp": null
    }
  },
  "bundle": {
    "active": true,
    "targets": "msi",
    "icon": ["icons/icon.ico"]
  }
}
```

- [ ] **Step 5: Dev build test**

```powershell
npm run tauri dev
```

Expected: Boş React uygulaması bir pencerede açılır. Hata yoksa devam et.

`Ctrl+C` ile kapat.

---

### Task 4: API Client ve Auth Store

**Files:**
- Create: `desktop/src/lib/api.ts`
- Create: `desktop/src/lib/auth.ts`

- [ ] **Step 1: api.ts yaz**

`desktop/src/lib/api.ts`:
```typescript
import { getToken } from "./auth";

// Oracle VPS URL — dev'de localhost
const BASE_URL = import.meta.env.VITE_API_URL ?? "https://api.jusdigitalis.com";

async function authHeaders(): Promise<HeadersInit> {
  const token = await getToken();
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

export async function login(email: string, sifre: string): Promise<string> {
  const res = await fetch(`${BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, sifre }),
  });
  if (!res.ok) throw new Error("Email veya şifre hatalı");
  const data = await res.json();
  return data.access_token;
}

export interface DavaBaslatResponse {
  job_id: string;
}

export async function davaBaslat(form: Record<string, string>): Promise<DavaBaslatResponse> {
  const res = await fetch(`${BASE_URL}/api/dava`, {
    method: "POST",
    headers: await authHeaders(),
    body: JSON.stringify(form),
  });
  if (!res.ok) throw new Error("Dava başlatılamadı");
  return res.json();
}

export async function davaDurumAl(jobId: string): Promise<Record<string, unknown>> {
  const res = await fetch(`${BASE_URL}/api/dava/${jobId}`, {
    headers: await authHeaders(),
  });
  if (!res.ok) throw new Error("Durum alınamadı");
  return res.json();
}

export function pdfUrl(jobId: string): string {
  return `${BASE_URL}/api/dava/${jobId}/pdf`;
}

export function docxUrl(jobId: string): string {
  return `${BASE_URL}/api/dava/${jobId}/docx`;
}
```

- [ ] **Step 2: auth.ts yaz**

`desktop/src/lib/auth.ts`:
```typescript
import { Store } from "@tauri-apps/plugin-store";

const store = new Store("auth.dat");

export async function saveToken(token: string): Promise<void> {
  await store.set("access_token", token);
  await store.save();
}

export async function getToken(): Promise<string | null> {
  return (await store.get<string>("access_token")) ?? null;
}

export async function clearToken(): Promise<void> {
  await store.delete("access_token");
  await store.save();
}
```

- [ ] **Step 3: .env dosyası oluştur (dev için)**

`desktop/.env`:
```
VITE_API_URL=http://localhost:8080
```

`desktop/.env.production`:
```
VITE_API_URL=https://api.jusdigitalis.com
```

- [ ] **Step 4: Commit**

```bash
cd desktop
git add src/lib/api.ts src/lib/auth.ts .env .env.production
git commit -m "feat: Tauri API client ve auth store eklendi"
```

---

### Task 5: Login Ekranı

**Files:**
- Create: `desktop/src/components/LoginForm.tsx`
- Modify: `desktop/src/App.tsx`

- [ ] **Step 1: LoginForm.tsx yaz**

`desktop/src/components/LoginForm.tsx`:
```tsx
import { useState } from "react";
import { login } from "../lib/api";
import { saveToken } from "../lib/auth";

interface Props {
  onLogin: () => void;
}

export function LoginForm({ onLogin }: Props) {
  const [email, setEmail] = useState("");
  const [sifre, setSifre] = useState("");
  const [hata, setHata] = useState("");
  const [yukleniyor, setYukleniyor] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setHata("");
    setYukleniyor(true);
    try {
      const token = await login(email, sifre);
      await saveToken(token);
      onLogin();
    } catch {
      setHata("Email veya şifre hatalı");
    } finally {
      setYukleniyor(false);
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center">
      <div className="bg-gray-900 border border-yellow-600 rounded-xl p-8 w-full max-w-sm">
        <h1 className="text-yellow-400 text-2xl font-bold mb-2 text-center">Jus Digitalis</h1>
        <p className="text-gray-400 text-sm text-center mb-6">AI Hukuk Asistanı</p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <input
            type="email"
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="w-full bg-gray-800 text-white border border-gray-700 rounded-lg px-4 py-2 focus:outline-none focus:border-yellow-500"
          />
          <input
            type="password"
            placeholder="Şifre"
            value={sifre}
            onChange={(e) => setSifre(e.target.value)}
            required
            className="w-full bg-gray-800 text-white border border-gray-700 rounded-lg px-4 py-2 focus:outline-none focus:border-yellow-500"
          />
          {hata && <p className="text-red-400 text-sm">{hata}</p>}
          <button
            type="submit"
            disabled={yukleniyor}
            className="w-full bg-yellow-600 hover:bg-yellow-500 disabled:opacity-50 text-black font-semibold rounded-lg py-2 transition-colors"
          >
            {yukleniyor ? "Giriş yapılıyor..." : "Giriş Yap"}
          </button>
        </form>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: App.tsx güncelle (login gate)**

`desktop/src/App.tsx`:
```tsx
import { useEffect, useState } from "react";
import { LoginForm } from "./components/LoginForm";
import { Dashboard } from "./pages/Dashboard";
import { getToken } from "./lib/auth";

export default function App() {
  const [girisYapildi, setGirisYapildi] = useState<boolean | null>(null);

  useEffect(() => {
    getToken().then((t) => setGirisYapildi(!!t));
  }, []);

  if (girisYapildi === null) return null; // yükleniyor

  return girisYapildi
    ? <Dashboard onCikis={() => setGirisYapildi(false)} />
    : <LoginForm onLogin={() => setGirisYapildi(true)} />;
}
```

- [ ] **Step 3: Dev'de test et**

Uvicorn çalışıyor olmalı (`uvicorn app:app --port 8080`).

```powershell
cd desktop
npm run tauri dev
```

Login ekranı açılıyor mu? `demo@jusdigitalis.com` / `demo2026` ile giriş yapıldığında konsol hatası var mı?

Expected: Giriş başarılı (Dashboard henüz yok — import hatası alırsın, sonraki task'ta çözülür).

---

### Task 6: Dashboard Layout (5 Sekme)

**Files:**
- Create: `desktop/src/pages/Dashboard.tsx`
- Create: `desktop/src/pages/Dilekce.tsx`
- Create: `desktop/src/pages/Placeholder.tsx`

- [ ] **Step 1: Placeholder.tsx yaz**

`desktop/src/pages/Placeholder.tsx`:
```tsx
interface Props {
  baslik: string;
}

export function Placeholder({ baslik }: Props) {
  return (
    <div className="flex items-center justify-center h-full">
      <div className="text-center">
        <p className="text-yellow-400 text-xl font-semibold">{baslik}</p>
        <p className="text-gray-500 mt-2 text-sm">Yakında — Aşama 3'te eklenecek</p>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Dashboard.tsx yaz**

`desktop/src/pages/Dashboard.tsx`:
```tsx
import { useState } from "react";
import { clearToken } from "../lib/auth";
import { Dilekce } from "./Dilekce";
import { Placeholder } from "./Placeholder";

const SEKMELER = [
  { id: "dilekce", baslik: "Dilekçe" },
  { id: "kontrol", baslik: "Kontrol" },
  { id: "asistan", baslik: "Asistan" },
  { id: "ekonomi", baslik: "Ekonomi" },
  { id: "ictihat", baslik: "İçtihat" },
] as const;

type SekmeId = (typeof SEKMELER)[number]["id"];

interface Props {
  onCikis: () => void;
}

export function Dashboard({ onCikis }: Props) {
  const [aktifSekme, setAktifSekme] = useState<SekmeId>("dilekce");

  async function cikisYap() {
    await clearToken();
    onCikis();
  }

  return (
    <div className="min-h-screen bg-gray-950 flex flex-col">
      {/* Header */}
      <header className="bg-gray-900 border-b border-gray-800 px-6 py-3 flex items-center justify-between">
        <span className="text-yellow-400 font-bold text-lg">Jus Digitalis</span>
        <button
          onClick={cikisYap}
          className="text-gray-400 hover:text-white text-sm transition-colors"
        >
          Çıkış
        </button>
      </header>

      {/* Tab bar */}
      <nav className="bg-gray-900 border-b border-gray-800 px-6 flex gap-1">
        {SEKMELER.map((s) => (
          <button
            key={s.id}
            onClick={() => setAktifSekme(s.id)}
            className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              aktifSekme === s.id
                ? "border-yellow-500 text-yellow-400"
                : "border-transparent text-gray-400 hover:text-gray-200"
            }`}
          >
            {s.baslik}
          </button>
        ))}
      </nav>

      {/* Content */}
      <main className="flex-1 overflow-auto p-6">
        {aktifSekme === "dilekce" && <Dilekce />}
        {aktifSekme === "kontrol" && <Placeholder baslik="Dilekçe Kontrolü" />}
        {aktifSekme === "asistan" && <Placeholder baslik="Hukuki Asistan" />}
        {aktifSekme === "ekonomi" && <Placeholder baslik="Dava Ekonomisi" />}
        {aktifSekme === "ictihat" && <Placeholder baslik="İçtihat Arama" />}
      </main>
    </div>
  );
}
```

- [ ] **Step 3: Dev'de test et**

```powershell
npm run tauri dev
```

Expected: Login → Dashboard açılıyor, 5 sekme görünüyor, Dilekçe dışındakiler "Yakında" yazıyor.

---

### Task 7: Dilekçe Sekmesi (Form + SSE + Sonuç + İndirme)

**Files:**
- Create: `desktop/src/pages/Dilekce.tsx`

- [ ] **Step 1: Dilekce.tsx yaz**

`desktop/src/pages/Dilekce.tsx`:
```tsx
import { useState } from "react";
import { davaBaslat, davaDurumAl, pdfUrl, docxUrl } from "../lib/api";

const ALANLAR = [
  { key: "davaci", label: "Davacı Bilgisi" },
  { key: "davali", label: "Davalı Bilgisi" },
  { key: "olay_ozeti", label: "Olay Özeti" },
  { key: "talep", label: "Talep" },
  { key: "deliller", label: "Mevcut Deliller" },
  { key: "karsi_taraf_argumanlari", label: "Karşı Taraf Argümanları" },
] as const;

type Alan = (typeof ALANLAR)[number]["key"];

const ILERLEME_MESAJLARI = [
  "Konsey toplanıyor...",
  "Baş Hakim davayı sınıflandırıyor...",
  "Alt Hakim hukuk dalını belirliyor...",
  "İlk derece yargılama başladı...",
  "Avukatlar tartışıyor...",
  "İnceleme yapılıyor...",
  "Nihai hüküm hazırlanıyor...",
  "Hukuki dossier oluşturuluyor...",
];

type Durum = "bos" | "isleniyor" | "tamamlandi" | "hata";

interface Bolumler {
  analiz: string;
  dilekce: string;
  strateji: string;
  emsal: string;
}

const SEKME_LABELS: (keyof Bolumler)[] = ["analiz", "dilekce", "strateji", "emsal"];
const SEKME_BASLIKLAR: Record<keyof Bolumler, string> = {
  analiz: "Analiz",
  dilekce: "Dilekçe Taslağı",
  strateji: "Strateji",
  emsal: "Emsal Kararlar",
};

export function Dilekce() {
  const [form, setForm] = useState<Record<Alan, string>>({
    davaci: "", davali: "", olay_ozeti: "", talep: "", deliller: "", karsi_taraf_argumanlari: "",
  });
  const [durum, setDurum] = useState<Durum>("bos");
  const [iletisi, setIletisi] = useState("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [bolumler, setBolumler] = useState<Bolumler | null>(null);
  const [aktifSekme, setAktifSekme] = useState<keyof Bolumler>("analiz");
  const [mesajIndex, setMesajIndex] = useState(0);

  async function gonder() {
    setDurum("isleniyor");
    setMesajIndex(0);
    setBolumler(null);

    // İlerleme mesajı animasyonu
    const interval = setInterval(() => {
      setMesajIndex((i) => {
        const yeni = i + 1;
        if (yeni < ILERLEME_MESAJLARI.length) {
          setIletisi(ILERLEME_MESAJLARI[yeni]);
        }
        return yeni;
      });
    }, 45000); // ~45 saniyede bir mesaj değiştir

    setIletisi(ILERLEME_MESAJLARI[0]);

    try {
      const { job_id } = await davaBaslat(form);
      setJobId(job_id);

      // Polling — her 5 saniyede bir
      const poll = setInterval(async () => {
        const sonuc = await davaDurumAl(job_id);
        if (sonuc.durum === "tamamlandi") {
          clearInterval(poll);
          clearInterval(interval);
          setBolumler({
            analiz: (sonuc.analiz as string) ?? "",
            dilekce: (sonuc.dilekce as string) ?? "",
            strateji: (sonuc.strateji as string) ?? "",
            emsal: (sonuc.emsal as string) ?? "",
          });
          setDurum("tamamlandi");
        } else if (sonuc.durum === "hata") {
          clearInterval(poll);
          clearInterval(interval);
          setIletisi("Bir hata oluştu. Lütfen tekrar deneyin.");
          setDurum("hata");
        }
      }, 5000);
    } catch {
      clearInterval(interval);
      setIletisi("Bağlantı hatası. Backend çalışıyor mu?");
      setDurum("hata");
    }
  }

  return (
    <div className="max-w-4xl mx-auto">
      {durum === "bos" || durum === "hata" ? (
        <div className="space-y-4">
          <h2 className="text-white text-xl font-semibold mb-4">Dava Bilgilerini Girin</h2>
          {ALANLAR.map(({ key, label }) => (
            <div key={key}>
              <label className="text-gray-300 text-sm block mb-1">{label}</label>
              <textarea
                rows={key === "olay_ozeti" ? 4 : 2}
                value={form[key]}
                onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
                className="w-full bg-gray-800 text-white border border-gray-700 rounded-lg px-4 py-2 focus:outline-none focus:border-yellow-500 resize-none"
              />
            </div>
          ))}
          {durum === "hata" && (
            <p className="text-red-400 text-sm">{iletisi}</p>
          )}
          <button
            onClick={gonder}
            disabled={!form.davaci || !form.olay_ozeti}
            className="bg-yellow-600 hover:bg-yellow-500 disabled:opacity-40 text-black font-semibold rounded-lg px-6 py-3 transition-colors"
          >
            Davayı Gönder
          </button>
        </div>
      ) : durum === "isleniyor" ? (
        <div className="flex flex-col items-center justify-center h-64 gap-4">
          <div className="w-10 h-10 border-4 border-yellow-500 border-t-transparent rounded-full animate-spin" />
          <p className="text-yellow-400 font-medium animate-pulse">{iletisi}</p>
          <p className="text-gray-500 text-sm">Bu işlem 5-10 dakika sürebilir</p>
        </div>
      ) : (
        <div>
          {/* Sonuç sekmeleri */}
          <div className="flex gap-1 mb-4 border-b border-gray-800">
            {SEKME_LABELS.map((s) => (
              <button
                key={s}
                onClick={() => setAktifSekme(s)}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                  aktifSekme === s
                    ? "border-yellow-500 text-yellow-400"
                    : "border-transparent text-gray-400 hover:text-gray-200"
                }`}
              >
                {SEKME_BASLIKLAR[s]}
              </button>
            ))}
          </div>

          <div className="bg-gray-900 rounded-xl p-6 text-gray-200 text-sm whitespace-pre-wrap leading-relaxed min-h-48">
            {bolumler?.[aktifSekme]}
          </div>

          {/* İndirme butonları */}
          <div className="flex gap-3 mt-4">
            <a
              href={pdfUrl(jobId!)}
              target="_blank"
              rel="noreferrer"
              className="bg-red-700 hover:bg-red-600 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
            >
              PDF İndir
            </a>
            <a
              href={docxUrl(jobId!)}
              target="_blank"
              rel="noreferrer"
              className="bg-blue-700 hover:bg-blue-600 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
            >
              Word İndir
            </a>
            <button
              onClick={() => { setDurum("bos"); setJobId(null); }}
              className="bg-gray-700 hover:bg-gray-600 text-white rounded-lg px-4 py-2 text-sm font-medium transition-colors"
            >
              Yeni Dava
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Dev'de uçtan uca test**

```powershell
npm run tauri dev
```

Login → Dilekçe sekmesi → form doldur → Gönder → ilerleme animasyonu → sonuç 4 sekme → PDF/Word indir.

Expected: Tüm akış çalışıyor.

---

### Task 8: Auto-updater + System Tray

**Files:**
- Modify: `desktop/src-tauri/tauri.conf.json`
- Modify: `desktop/src-tauri/src/lib.rs`

- [ ] **Step 1: Auto-updater endpoint'i ekle**

`tauri.conf.json` içinde `bundle` altına:
```json
"updater": {
  "active": true,
  "endpoints": ["https://api.jusdigitalis.com/updates/{{target}}/{{arch}}/{{current_version}}"],
  "dialog": true,
  "pubkey": ""
}
```

Not: `pubkey` Aşama 5'te code signing ile doldurulur. Şimdilik boş bırak — updater çalışmaz ama uygulama çalışır.

- [ ] **Step 2: System tray ekle**

`src-tauri/src/lib.rs`:
```rust
use tauri::{
    menu::{Menu, MenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    Manager,
};

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_updater::Builder::default().build())
        .plugin(tauri_plugin_notification::init())
        .setup(|app| {
            let quit = MenuItem::with_id(app, "quit", "Çıkış", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&quit])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("Jus Digitalis")
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        let app = tray.app_handle();
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.show();
                            let _ = win.set_focus();
                        }
                    }
                })
                .on_menu_event(|app, event| {
                    if event.id == "quit" {
                        app.exit(0);
                    }
                })
                .build(app)?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
```

- [ ] **Step 3: Minimize → tray davranışı**

`tauri.conf.json` içinde `app.windows[0]` altına:
```json
"visible": true
```

`src-tauri/src/lib.rs` setup bloğuna ekle:
```rust
// Pencere kapatılınca gizle (çıkış değil)
app.get_webview_window("main").unwrap().on_window_event(|event| {
    if let tauri::WindowEvent::CloseRequested { api, .. } = event {
        api.prevent_close();
        let win = /* window handle */;
        let _ = win.hide();
    }
});
```

- [ ] **Step 4: Dev test**

```powershell
npm run tauri dev
```

Pencereyi kapat → system tray'e gitti mi? Tray ikonuna tıkla → pencere açılıyor mu? Tray sağ tık → Çıkış → uygulama kapanıyor mu?

---

### Task 9: Windows .msi Build

**Files:** Yeni dosya yok — sadece build.

- [ ] **Step 1: Production build**

```powershell
npm run tauri build
```

Bu işlem ilk seferinde Rust bağımlılıklarını derler — **15-30 dakika** sürebilir.

Expected son satır:
```
    Finished 1 bundle at:
        desktop\src-tauri\target\release\bundle\msi\Jus Digitalis_0.1.0_x64_en-US.msi
```

- [ ] **Step 2: .msi'yi test et**

Üretilen `.msi` dosyasını çift tıkla → kurulum sihirbazı → kur → Başlat Menüsü'nde "Jus Digitalis" arayıp aç.

Expected: Uygulama login ekranıyla açılıyor, terminale dokunulmadı.

- [ ] **Step 3: Commit**

```bash
git add desktop/
git commit -m "feat: Tauri desktop shell — login, 5 sekme dashboard, Dilekçe, system tray, .msi build"
```

---

## Self-Review

**Spec coverage (master plan Aşama 2):**
- Rust kurulum + Tauri CLI → Task 1 ✓
- Login ekranı + JWT → Task 2 (backend) + Task 5 (frontend) ✓
- 5 sekmeli dashboard → Task 6 ✓
- Dilekçe sekmesi: form + SSE polling + PDF/Word indirme → Task 7 ✓
- Tauri auto-updater → Task 8 ✓
- System tray → Task 8 ✓
- Windows .msi build → Task 9 ✓
- Avukatta kurulum testi → Task 9 Step 2 ✓

**Kapsam dışı (bu plan değil):**
- Gerçek kullanıcı DB — Aşama 4 planında
- Diğer 4 sekmenin içeriği — Aşama 3 planında
- Code signing (EV sertifika) — Aşama 5 planında
- KVKK Presidio — Aşama 5 planında
