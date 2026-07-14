# UI/UX Cilalama Batch'i — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Desktop frontend'deki görsel/UX tutarsızlıklarını gidermek — emoji'leri outline ikona çevir, birkaç sekmenin buton/tipografisini düzelt, Computable Law'ı Türkçeleştir, tutorial'ı 27 sekmeye yay.

**Architecture:** Yeni bir `desktop/src/icons.tsx` paylaşılan ikon modülü kurulur (lucide-react tabanlı `<Ikon>` sarmalayıcı + semantik renkler). Sekme dosyalarındaki emoji'ler bu bileşenle değiştirilir. Kalan görsel düzeltmeler nokta atışıdır. Tutorial `tour-config.ts` içinde genişletilir; hedef elemanlara `data-tur` anchor'ları eklenir. Backend'e dokunulmaz.

**Tech Stack:** React 19, TypeScript, Tailwind v4, Vite, Vitest. Yeni bağımlılık: `lucide-react` (KARAR — aşağıda).

---

## Karar: lucide-react

25+ kavram için outline ikon gerekiyor. Elle SVG path yazmak yerine `lucide-react`
kullanılır — outline, `currentColor`, tree-shakeable, sektör standardı. Sidebar'ın
mevcut hand-rolled `Icons`'u DEĞİŞMEZ; yalnızca sekme içleri lucide'den beslenir.
İtiraz varsa Task 1 öncesi değiştirilir (hand-rolled `ico()` setine dönülebilir).

## Dosya Yapısı

- **Create** `desktop/src/icons.tsx` — `<Ikon name size />` sarmalayıcı + isim→lucide
  eşleme + `check/x/warn` semantik renk yardımcıları. Tek sorumluluk: ikon erişimi.
- **Modify** ~26 sekme dosyası (`desktop/src/*.tsx`) — emoji → `<Ikon>`.
- **Modify** `desktop/src/PolitikaSekmesi.tsx` — alt-sekme butonları.
- **Modify** `desktop/src/EtebligatSekmesi.tsx` — tab buton boyutu.
- **Modify** `desktop/src/ArabuluculukSekmesi.tsx`, `IcraSekmesi.tsx` — birincil buton.
- **Modify** `desktop/src/ComputableLawSekmesi.tsx` — Türkçeleştirme.
- **Modify** `desktop/src/tour-config.ts` — 27 sekme tur adımları.
- **Modify** tur hedefi olan sekmeler — `data-tur` anchor ekleme.

## Genel Doğrulama Komutları

```bash
cd desktop && npm run test        # Vitest smoke testleri — kırılmamalı
```
Görsel doğrulama: tauri dev penceresi HMR ile canlı güncellenir (yeniden başlatma gerekmez).

---

## Task 1: `icons.tsx` paylaşılan ikon modülü

**Files:**
- Create: `desktop/src/icons.tsx`
- Test: `desktop/src/test/icons.test.tsx`

- [ ] **Step 1: lucide-react kur**

Run:
```bash
cd desktop && npm install lucide-react
```
Expected: `added 1 package`; `package.json`'a `lucide-react` eklenir.

- [ ] **Step 2: Failing test yaz**

`desktop/src/test/icons.test.tsx`:
```tsx
import { render } from "@testing-library/react";
import { Ikon } from "../icons";

test("Ikon bilinen bir ad için svg render eder", () => {
    const { container } = render(<Ikon name="check" />);
    expect(container.querySelector("svg")).not.toBeNull();
});

test("Ikon bilinmeyen ad için çökmez (fallback)", () => {
    // @ts-expect-error — bilinmeyen ad testi
    const { container } = render(<Ikon name="___yok___" />);
    expect(container.querySelector("svg")).not.toBeNull();
});
```

- [ ] **Step 3: Testi çalıştır, başarısız olduğunu gör**

Run: `cd desktop && npx vitest run src/test/icons.test.tsx`
Expected: FAIL — `../icons` modülü yok.

- [ ] **Step 4: `icons.tsx` yaz**

`desktop/src/icons.tsx`:
```tsx
import {
    Check, X, AlertTriangle, ArrowRight, BarChart3, Users, User, Coins,
    Wallet, ClipboardList, Target, FileText, Search, Sparkles, Scale,
    Gavel, Folder, Calendar, Pencil, Trash2, Download, Upload, Send,
    Plus, Info, Clock, Link2, Copy, MessageSquare, ShieldCheck,
    TrendingUp, BookOpen, Bell, Filter, Eye, Save, RefreshCw,
    type LucideIcon,
} from "lucide-react";

/**
 * Sekme içi ikonlar için tek erişim noktası. Sidebar'ın kendi Icons seti ayrıdır.
 * Renk currentColor'dan gelir; semantik adlar (check/x/warn) sabit renk alır.
 */
const HARITA: Record<string, LucideIcon> = {
    check: Check, x: X, warn: AlertTriangle, ok: ArrowRight,
    grafik: BarChart3, trend: TrendingUp, kisiler: Users, kisi: User,
    para: Coins, cuzdan: Wallet, liste: ClipboardList, hedef: Target,
    belge: FileText, arama: Search, ai: Sparkles, terazi: Scale,
    tokmak: Gavel, klasor: Folder, takvim: Calendar, kalem: Pencil,
    cop: Trash2, indir: Download, yukle: Upload, gonder: Send,
    ekle: Plus, bilgi: Info, saat: Clock, baglanti: Link2, kopyala: Copy,
    sohbet: MessageSquare, kalkan: ShieldCheck, kitap: BookOpen,
    zil: Bell, filtre: Filter, goz: Eye, kaydet: Save, yenile: RefreshCw,
};

const SEMANTIK_RENK: Record<string, string> = {
    check: "var(--success, #4caf50)",
    x:     "var(--danger, #e05252)",
    warn:  "var(--warning, #d6a638)",
};

export type IkonAdi = keyof typeof HARITA;

export function Ikon({
    name, size = 16, color, className, strokeWidth = 1.75,
}: {
    name: IkonAdi | string;
    size?: number;
    color?: string;
    className?: string;
    strokeWidth?: number;
}) {
    const C = HARITA[name] ?? Info;               // bilinmeyen ad → Info (çökmez)
    const renk = color ?? SEMANTIK_RENK[name];    // undefined ise currentColor
    return (
        <C
            size={size}
            color={renk}
            strokeWidth={strokeWidth}
            className={className}
            style={{ flexShrink: 0, verticalAlign: "-0.15em", display: "inline-block" }}
        />
    );
}
```

- [ ] **Step 5: Testi çalıştır, geçtiğini gör**

Run: `cd desktop && npx vitest run src/test/icons.test.tsx`
Expected: PASS (2 test).

- [ ] **Step 6: Commit**

```bash
git add desktop/package.json desktop/package-lock.json desktop/src/icons.tsx desktop/src/test/icons.test.tsx
git commit -m "feat(icons): lucide tabanlı paylaşılan Ikon modülü"
```

---

## Emoji → Ikon Eşleme Tablosu

Migration görevlerinde bu tablo kullanılır. Metin korunur, yalnızca emoji `<Ikon>` olur.

| Emoji | `name` | | Emoji | `name` |
|-------|--------|-|-------|--------|
| ✓ ✅ | `check` | | 📊 📈 | `grafik` / `trend` |
| ✗ ❌ | `x` | | 👤 | `kisi` |
| ⚠️ | `warn` | | 👥 | `kisiler` |
| → | `ok` | | 💰 | `para` |
| 📋 | `liste` | | 💳 💼 | `cuzdan` |
| 🎯 | `hedef` | | 📄 📃 | `belge` |
| 🔍 | `arama` | | ✨ 🤖 | `ai` |
| ⚖️ | `terazi` | | 🔨 | `tokmak` |
| 📁 📂 | `klasor` | | 📅 🗓️ | `takvim` |
| ✏️ | `kalem` | | 🗑️ | `cop` |
| ⬇️ | `indir` | | ⬆️ | `yukle` |
| 📤 | `gonder` | | ➕ | `ekle` |
| ℹ️ | `bilgi` | | ⏰ 🕐 | `saat` |
| 🔗 | `baglanti` | | 📎 | `kopyala` |
| 💬 | `sohbet` | | 🛡️ | `kalkan` |
| 📚 | `kitap` | | 🔔 | `zil` |
| 👁️ | `goz` | | 💾 | `kaydet` |

Tabloda olmayan bir emoji görülürse en yakın kavram seçilir; kararsız kalınırsa `bilgi`.

## Migration Deseni

Her dosyada:
1. Dosyanın en üstündeki import bloğuna ekle: `import { Ikon } from "./icons";`
2. Emoji'yi değiştir. İki tipik durum:

**Metin içi (span/buton):**
```tsx
// ÖNCE
<span style={{ color: "var(--success)", fontSize: "0.72rem" }}>✓ Var</span>
// SONRA
<span style={{ color: "var(--success)", fontSize: "0.72rem", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}><Ikon name="check" size={13} /> Var</span>
```

**Etiket string'i (ör. `TAB("rapor", "📊 Rapor")`):**
```tsx
// ÖNCE
{TAB("rapor", "📊 Rapor", "finans-rapor")}
// SONRA — etiket artık ReactNode:
{TAB("rapor", <><Ikon name="grafik" size={14} /> Rapor</>, "finans-rapor")}
```
> Eğer `TAB()` yardımcısı yalnızca `string` kabul ediyorsa, imzasını
> `label: React.ReactNode` olacak şekilde genişlet (o dosyada tek satır).

3. `cd desktop && npm run test` — kırılma yok.
4. HMR'de ilgili sekmeyi görsel kontrol et.
5. Commit.

---

## Task 2: Emoji migration — Grup 1 (yoğun dosyalar)

**Files (Modify):**
- `desktop/src/ArabuluculukKocSekmesi.tsx`
- `desktop/src/DilekceSekmesi.tsx`
- `desktop/src/DavaKasasiSekmesi.tsx`
- `desktop/src/DavaDnaSekmesi.tsx`
- `desktop/src/SablonSekmesi.tsx`

- [ ] **Step 1:** Her dosyada "Migration Deseni"ni uygula (import + emoji→`<Ikon>`).
- [ ] **Step 2:** `cd desktop && npm run test` → PASS.
- [ ] **Step 3:** HMR'de 5 sekmeyi aç, ikonlar doğru/hizalı mı bak.
- [ ] **Step 4: Commit**
```bash
git add desktop/src/ArabuluculukKocSekmesi.tsx desktop/src/DilekceSekmesi.tsx desktop/src/DavaKasasiSekmesi.tsx desktop/src/DavaDnaSekmesi.tsx desktop/src/SablonSekmesi.tsx
git commit -m "refactor(ui): emoji→Ikon göçü grup 1"
```

## Task 3: Emoji migration — Grup 2

**Files (Modify):** `UslupSekmesi.tsx`, `SkillsSekmesi.tsx`, `LegalTextRenderer.tsx`, `WhatsAppSekmesi.tsx`, `KazanmaSekmesi.tsx`, `UyapZekaSekmesi.tsx`

- [ ] **Step 1:** Migration Desenini uygula.
- [ ] **Step 2:** `cd desktop && npm run test` → PASS.
- [ ] **Step 3:** Görsel kontrol.
- [ ] **Step 4: Commit** — `git commit -m "refactor(ui): emoji→Ikon göçü grup 2"`

## Task 4: Emoji migration — Grup 3

**Files (Modify):** `EkonomiSekmesi.tsx`, `AdversarialSekmesi.tsx`, `IctihatSekmesi.tsx`, `RadarSekmesi.tsx`, `OnboardingModal.tsx`, `CeliskiSekmesi.tsx`

- [ ] **Step 1:** Migration Desenini uygula.
- [ ] **Step 2:** `cd desktop && npm run test` → PASS.
- [ ] **Step 3:** Görsel kontrol.
- [ ] **Step 4: Commit** — `git commit -m "refactor(ui): emoji→Ikon göçü grup 3"`

## Task 5: Emoji migration — Grup 4 (kalan)

**Files (Modify):** `KarsilastirmaPanel.tsx`, `BuroZekaSekmesi.tsx`, `AiYenidenYazMenu.tsx`, `TanikSorgulamaPanel.tsx`, `SozlesmeAnalizi.tsx`, `RiskTablosu.tsx`, `FinansSekmesi.tsx`, `EtebligatSekmesi.tsx` (yalnızca emoji; buton boyutu Task 8'de) ve grep ile bulunan diğer kalanlar.

- [ ] **Step 1:** Migration Desenini uygula.
- [ ] **Step 2:** Kalan emoji taraması:
```bash
cd desktop/src && grep -rloP "[\x{1F300}-\x{1FAFF}\x{2600}-\x{27BF}\x{2B00}-\x{2BFF}]" *.tsx
```
Expected: yalnızca `icons.tsx`/test veya boş.
- [ ] **Step 3:** `cd desktop && npm run test` → PASS.
- [ ] **Step 4: Commit** — `git commit -m "refactor(ui): emoji→Ikon göçü grup 4 (tamamlandı)"`

---

## Task 6: Politika alt-sekme butonları (B1)

**Files:** Modify `desktop/src/PolitikaSekmesi.tsx:205-227`

**Sorun:** Butonlar Tailwind class + tanımsız `--text-muted`/`--text-2` kullanıyor;
uygulamanın altın-vurgu tab deseniyle uyumsuz.

- [ ] **Step 1: 205-227 arasını değiştir**

```tsx
{/* Alt Sekme Tab Bar */}
<div style={{ display: "flex", gap: "0.25rem", borderBottom: "1px solid var(--border)", marginBottom: "1rem" }}>
    {([["politika", "Büro Politikaları"], ["buro", "Büro Kimliği"]] as const).map(([id, label]) => (
        <button
            key={id}
            onClick={() => setAltSekme(id)}
            style={{
                padding: "0.5rem 1rem",
                fontSize: "0.85rem",
                fontWeight: 600,
                background: "transparent",
                border: "none",
                borderBottom: altSekme === id ? "2px solid var(--gold)" : "2px solid transparent",
                color: altSekme === id ? "var(--gold)" : "var(--muted)",
                cursor: "pointer",
                transition: "color 0.15s, border-color 0.15s",
            }}
        >
            {label}
        </button>
    ))}
</div>
```

- [ ] **Step 2:** `cd desktop && npm run test` → PASS.
- [ ] **Step 3:** HMR'de Kontrol→Politika sekmesinde iki butonu kontrol et (altın alt-çizgi aktif).
- [ ] **Step 4: Commit** — `git add desktop/src/PolitikaSekmesi.tsx && git commit -m "fix(politika): alt-sekme butonlarını altın-vurgu desenine çevir"`

---

## Task 7: E-tebligat tab butonlarını büyüt (B2)

**Files:** Modify `desktop/src/EtebligatSekmesi.tsx`

- [ ] **Step 1:** Gelen/Giden/Gönder tab butonlarını render eden yeri bul:
```bash
cd desktop/src && grep -n "gelen\|giden\|gonder\|TAB(" EtebligatSekmesi.tsx | head
```
- [ ] **Step 2:** Tab butonlarının `padding` ve `fontSize` değerini büyüt. Örn.
`padding: "0.4rem 0.7rem"` → `padding: "0.6rem 1.1rem"`; `fontSize: "0.8rem"` →
`fontSize: "0.9rem"`. (Gerçek değerler dosyadaki mevcut stile göre ölçeklenir;
diğer sekmelerin tab boyutuyla tutarlı olacak şekilde.)
- [ ] **Step 3:** `cd desktop && npm run test` → PASS.
- [ ] **Step 4:** HMR'de E-tebligat sekmesinde butonların büyüdüğünü doğrula.
- [ ] **Step 5: Commit** — `git add desktop/src/EtebligatSekmesi.tsx && git commit -m "fix(etebligat): Gelen/Giden/Gönder tab butonlarını büyüt"`

---

## Task 8: Arabuluculuk & İcra birincil butonları (B3)

**Files:** Modify `desktop/src/ArabuluculukSekmesi.tsx`, `desktop/src/IcraSekmesi.tsx`

- [ ] **Step 1:** Referans birincil-buton stilini belirle. DilekceSekmesi'ndeki
"Dossier Oluştur" butonunun stilini örnek al:
```bash
cd desktop/src && grep -n "oluştur\|Oluştur\|gonder\|primary\|btn" DilekceSekmesi.tsx | head
```
- [ ] **Step 2:** ArabuluculukSekmesi "Oluştur" butonunu aynı birincil-buton
stiline getir (altın/mavi aksan, uygun padding/radius, disabled durumu). Gerekirse
başındaki emoji `<Ikon name="ai" />` olur.
- [ ] **Step 3:** IcraSekmesi "Belgeleri Oluştur" butonuna aynısını uygula.
- [ ] **Step 4:** `cd desktop && npm run test` → PASS.
- [ ] **Step 5:** HMR'de iki sekmede butonları görsel kontrol.
- [ ] **Step 6: Commit** — `git add desktop/src/ArabuluculukSekmesi.tsx desktop/src/IcraSekmesi.tsx && git commit -m "fix(ui): arabuluculuk/icra oluştur butonlarını birincil buton desenine getir"`

---

## Task 9: Computable Law Türkçeleştirme (B4)

**Files:** Modify `desktop/src/ComputableLawSekmesi.tsx`

- [ ] **Step 1:** Görünen İngilizce string'leri bul:
```bash
cd desktop/src && grep -niE "studio|library|evaluate|start|result|yes|no|node|decision|tree|save|delete|run" ComputableLawSekmesi.tsx
```
- [ ] **Step 2:** Alt-sekme etiketlerini ve kullanıcıya görünen tüm metinleri
Türkçeleştir: Studio→"Stüdyo", Library→"Kütüphane", Evaluate→"Değerlendir",
Start→"Başla", Result→"Sonuç", Yes/No→"Evet/Hayır", Save→"Kaydet",
Delete→"Sil", Run→"Çalıştır". Kod içi tip literal'leri (`AltSekme = "studio"`)
değişirse tüm referansları güncelle (tek dosya).
- [ ] **Step 3:** `cd desktop && npm run test` → PASS.
- [ ] **Step 4:** HMR'de Computable Law sekmesinde İngilizce metin kalmadığını doğrula.
- [ ] **Step 5: Commit** — `git add desktop/src/ComputableLawSekmesi.tsx && git commit -m "i18n(computable-law): arayüzü Türkçeleştir"`

---

## Task 10: Tutorial — altyapı dayanıklılığı + `data-tur` denetimi

**Files:** Modify `desktop/src/TourOverlay.tsx` (gerekirse), denetim.

- [ ] **Step 1:** TourOverlay hedef bulunamazsa ne yapıyor, incele:
```bash
cd desktop/src && grep -n "querySelector\|hedef\|getBoundingClientRect\|null" TourOverlay.tsx
```
- [ ] **Step 2:** Hedef `null` ise adım güvenle atlanmalı/merkezi intro gösterilmeli.
Eğer mevcut kod `null`'da çöküyorsa küçük bir guard ekle:
```tsx
const el = document.querySelector(adim.hedef);
if (!el) { /* sonraki adıma geç veya ekran ortasında göster */ }
```
- [ ] **Step 3:** `cd desktop && npm run test` → PASS.
- [ ] **Step 4: Commit** — `git add desktop/src/TourOverlay.tsx && git commit -m "fix(tour): eksik hedefte güvenli davranış"`

## Task 11: Tutorial — tur adımlarını 27 sekmeye yay (C)

**Files:** Modify `desktop/src/tour-config.ts` + ilgili sekmelere `data-tur` anchor.

Mevcut kapsanan (~11): dilekce, sablon, kontrol, asistan, ekonomi, ictihat, kasam,
finans, abonelik. Eklenecek/zenginleştirilecek — tüm sekme id'leri (Dashboard
`SEKMELER`'den): dilekce, ictihat, kasam, asistan, ekonomi, sablon, kontrol,
arabuluculuk, icra, radar, ceviri, video, risk, celiski, adversarial, arbkoc,
skills, kazanma, computable_law, muvekkil_portal, etebligat, buro_zeka, uyap_zeka,
dava_dna, whatsapp, finans, abonelik.

**Her sekme için prosedür (tek tek):**

- [ ] **Step 1:** Sekme bileşenini aç, 2-4 kilit eleman seç (ör. ana form alanı,
birincil buton, sonuç paneli).
- [ ] **Step 2:** O elemanlara `data-tur="<sekme>-<isim>"` ekle (yoksa).
- [ ] **Step 3:** `tour-config.ts` `TUR_ADIMLARI`'na 2-4 adım ekle. Her adım
formatı — **ne işe yarar + nasıl kullanılır + ipucu**:
```ts
arbkoc: [
    { hedef: '[data-tur="arbkoc-dava"]',   baslik: "Dava Özeti",      aciklama: "Uyuşmazlığı özetleyin. Jussi BATNA/ZOPA analizi için bunu kullanır — ne kadar net, o kadar isabetli strateji." },
    { hedef: '[data-tur="arbkoc-pozisyon"]', baslik: "Karşı Taraf Pozisyonu", aciklama: "Karşı tarafın taleplerini yazın. İpucu: bilinen alt/üst sınırları da ekleyin, müzakere aralığı daha doğru çıkar." },
    { hedef: '[data-tur="arbkoc-calistir"]', baslik: "Analizi Başlat",  aciklama: "Tıklayın; BATNA, ZOPA ve önerilen açılış teklifi üretilir. Sonuç sağ panelde adım adım belirir." },
],
```
- [ ] **Step 4:** Sekmeyi HMR'de aç, turu başlat, her adımın doğru elemanı
işaret ettiğini doğrula.
- [ ] **Step 5:** Her 4-5 sekmede bir commit:
```bash
git add desktop/src/tour-config.ts desktop/src/<DegisenSekme>.tsx
git commit -m "feat(tour): <sekmeler> için tur adımları"
```

- [ ] **Son adım:** 27 sekmenin tamamı `TUR_ADIMLARI`'nda mı, kontrol:
```bash
cd desktop/src && node -e "const t=require('fs').readFileSync('tour-config.ts','utf8'); ['dilekce','ictihat','kasam','asistan','ekonomi','sablon','kontrol','arabuluculuk','icra','radar','ceviri','video','risk','celiski','adversarial','arbkoc','skills','kazanma','computable_law','muvekkil_portal','etebligat','buro_zeka','uyap_zeka','dava_dna','whatsapp','finans','abonelik'].forEach(k=>{ if(!t.includes(k+':')) console.log('EKSİK:',k)})"
```
Expected: hiç "EKSİK" satırı yok.

---

## Son Doğrulama

- [ ] `cd desktop && npm run test` → tüm smoke testler PASS.
- [ ] Emoji taraması boş (Task 5 Step 2).
- [ ] Tutorial kapsam kontrolü boş (Task 11 son adım).
- [ ] HMR'de her sekme açılıyor, beyaz ekran/import hatası yok.
- [ ] `git log --oneline` — mantıklı, küçük commit'ler.

## Notlar

- **dev_login_stub.py + ErrorBoundary.tsx:** Bu oturumda yerel gezinme için
  eklendi; bu batch'in parçası değil ama ErrorBoundary kalıcı fayda sağlar.
  Ayrı değerlendirilir.
- **Finans/kazanma:** Bu planda yalnızca emoji göçü kapsamında dokunulur;
  "çökme" stub artefaktıdır, kod düzeltmesi gerektirmez.
