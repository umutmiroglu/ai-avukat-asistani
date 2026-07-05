# Landing "Kitap" Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** jussi.tr landing'ini 12 sayfalık "görünmez kitap"a dönüştürmek — scroll her sahneyi soldan ciltli 3D sayfa dönüşüyle çevirir; 27 modül 5 tematik bölümde anlatılır.

**Architecture:** Tek dosya (`landing/index.html`), sıfır bağımlılık. Eski sabit-piksel crossfade motoru silinir; yerine `PAGES` config dizisi + `scrollY → {idx, turn}` saf fonksiyonu + rAF `render()` gelir. Sayfalar `position:fixed` katmanlar; dönüş scroll'a scrub'lı bağlı.

**Tech Stack:** Vanilla HTML/CSS/JS. Doğrulama: node (saf fonksiyon testi) + headless Chrome ekran görüntüsü.

**Spec:** `docs/superpowers/specs/2026-07-05-landing-kitap-redesign-design.md`

**Önemli bağlam (mevcut dosya):**
- `landing/index.html` ~1475 satır; CSS 12–660, HTML 661–1044, JS 1045–1475 civarı (satırlar kaydıkça **id ile ara**, satır numarasına güvenme).
- Mevcut sahneler: `#hero #pain #features #how #pricing #faq #cta` (class `scene`).
- Korunacak JS: `$()`, `prog()`, `ease3()`, `ease4()`, `revealOnce()`, `initPreloader`, `initCanvas`, `initCursor`, `initMagnetic`, `easeScroll`, mobil menü, `toggleFaq`.
- Silinecek JS: `startScrollEngine()`, `update()`, `setFeature()`, `prevFeatIdx` ve features carousel'e özgü her şey.
- Palet Daylight Counsel token'ları (`--navy-1` artık kâğıt `#F6F6F2`, `--gold` artık çelik `#566B82` — rol adları eski, değerler yeni; **yeni kod bu var'ları kullanır**, yeni hex ekleme).

---

### Task 1: Scroll matematiği — saf fonksiyon + test

**Files:**
- Test (geçici): `landing/_pagestate.test.mjs` (Task sonunda silinir)
- Modify: `landing/index.html` (JS bölümünün başına, `$()` tanımından sonra)

- [ ] **Step 1: Failing test dosyasını yaz**

```js
// landing/_pagestate.test.mjs
import { strict as assert } from "node:assert";
import { pageState, docHeight } from "./_pagestate.mjs";

const vh = 1000, N = 12, TURN = 1.4; // unit = 1400

assert.deepEqual(pageState(0, vh, N),    { idx: 0, turn: 0 });
assert.deepEqual(pageState(700, vh, N),  { idx: 0, turn: 0.5 });
assert.deepEqual(pageState(1400, vh, N), { idx: 1, turn: 0 });
assert.deepEqual(pageState(3290, vh, N), { idx: 2, turn: 0.35 });
// son sayfa: asla idx N-1'i geçme, turn 0'da sabitlen
assert.deepEqual(pageState(999999, vh, N), { idx: N - 1, turn: 0 });
// negatif scroll (bounce) güvenliği
assert.deepEqual(pageState(-50, vh, N), { idx: 0, turn: 0 });
// belge yüksekliği: (N-1) dönüş + son sayfa için 1 vh
assert.equal(docHeight(vh, N), 1400 * (N - 1) + 1000);
console.log("pageState: tüm testler geçti");
```

- [ ] **Step 2: Testi çalıştır, FAIL doğrula**

Run: `cd landing && node _pagestate.test.mjs`
Expected: FAIL — `Cannot find module '_pagestate.mjs'`

- [ ] **Step 3: Fonksiyonu yaz**

```js
// landing/_pagestate.mjs
export const TURN_VH = 1.4;

export function pageState(scrollY, vh, pageCount) {
  const unit = vh * TURN_VH;
  const raw = Math.max(0, Math.min(scrollY / unit, pageCount - 1));
  const idx = Math.min(Math.floor(raw), pageCount - 1);
  return { idx, turn: idx === pageCount - 1 ? 0 : raw - idx };
}

export function docHeight(vh, pageCount) {
  return vh * TURN_VH * (pageCount - 1) + vh;
}
```

- [ ] **Step 4: Testi çalıştır, PASS doğrula**

Run: `cd landing && node _pagestate.test.mjs`
Expected: `pageState: tüm testler geçti`

- [ ] **Step 5: Fonksiyonları index.html'e taşı**

`landing/index.html` içinde `const $ = id => document.getElementById(id);` satırını bul, hemen altına ekle (export'suz):

```js
/* ── Kitap motoru: saf matematik ── */
const TURN_VH = 1.4;
function pageState(scrollY, vh, pageCount) {
  const unit = vh * TURN_VH;
  const raw = Math.max(0, Math.min(scrollY / unit, pageCount - 1));
  const idx = Math.min(Math.floor(raw), pageCount - 1);
  return { idx, turn: idx === pageCount - 1 ? 0 : raw - idx };
}
function docHeight(vh, pageCount) {
  return vh * TURN_VH * (pageCount - 1) + vh;
}
```

- [ ] **Step 6: Geçici test dosyalarını sil ve commit**

```bash
rm landing/_pagestate.mjs landing/_pagestate.test.mjs
git add landing/index.html
git commit -m "feat(landing): kitap motoru saf matematik — pageState/docHeight"
```

---

### Task 2: Sayfa katman sistemi — CSS

**Files:**
- Modify: `landing/index.html` — `<style>` bloğu sonuna (login/`.scene` stillerinden sonra) yeni bölüm; eski `.scene` kuralları Task 4'te ölür ama şimdilik dokunma.

- [ ] **Step 1: Kitap CSS'ini ekle**

`</style>` kapanışından hemen önce ekle:

```css
/* ═══════ KİTAP — sayfa katman sistemi ═══════ */
#kitap { position: relative; }
@media (min-width: 769px) {
  body.kitap-aktif { perspective: 1800px; }
  .sayfa {
    position: fixed; inset: 0;
    transform-origin: left center;
    transform-style: preserve-3d;
  }
  .sayfa.uzak { visibility: hidden; }
}
.sayfa-on, .sayfa-arka {
  position: absolute; inset: 0;
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
}
.sayfa-on {
  background: var(--navy-1);
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  padding: 90px 7vw 60px;
  overflow: hidden;
}
.sayfa-arka {
  transform: rotateY(180deg);
  background:
    linear-gradient(105deg, rgba(33,39,46,0.05), transparent 30%),
    var(--navy);
}
/* dönüş bükülme gölgesi — JS --turn set eder (0..1) */
.sayfa::after {
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(100deg, transparent 40%, rgba(33,39,46,0.28) 100%);
  opacity: calc(var(--turn, 0) * 1.2);
  transition: none;
}
.sayfa.donuyor {
  box-shadow: 14px 8px 44px rgba(16,24,40,0.22);
  will-change: transform;
}
/* alttaki sayfanın aydınlanması */
.sayfa.altta .sayfa-on { opacity: calc(0.92 + var(--aydinlanma, 0) * 0.08); }

/* sayfa altı numarası */
.sayfa-no {
  position: absolute; bottom: 22px; left: 50%; transform: translateX(-50%);
  font-family: var(--serif); font-style: italic; font-size: 12px;
  color: var(--muted); letter-spacing: 0.15em;
}

/* sayfa göstergesi (progress bar'ın yerine) */
#sayfa-gosterge {
  position: fixed; right: 26px; bottom: 24px; z-index: 500;
  display: flex; align-items: center; gap: 10px;
  font-family: var(--serif); font-size: 12px; color: var(--muted);
  letter-spacing: 0.12em;
}
#sayfa-gosterge .cizgi {
  width: 60px; height: 1px; background: var(--muted); opacity: 0.4;
  position: relative; overflow: visible;
}
#sayfa-gosterge .cizgi i {
  position: absolute; left: 0; top: -1px; height: 3px; background: var(--gold);
  width: calc(var(--oran, 0) * 100%);
}
```

- [ ] **Step 2: Görsel sanity — headless screenshot**

Run (Git Bash):
```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --window-size=1440,900 --virtual-time-budget=8000 \
  --screenshot=/tmp/kitap-css.png "file:///C:/Users/umutm/ai-avukat-asistan%C4%B1/landing/index.html"
```
Expected: mevcut site bozulmadan render olur (yeni CSS henüz hiçbir elemana değmiyor). Screenshot'ı Read ile kontrol et.

- [ ] **Step 3: Commit**

```bash
git add landing/index.html
git commit -m "feat(landing): kitap sayfa katman CSS sistemi"
```

---

### Task 3: HTML yeniden yapılandırma — 12 sayfa

**Files:**
- Modify: `landing/index.html` — `<section>` blokları. Mevcut sahne içerikleri korunur, `.sayfa-on` içine sarılır; `#features` carousel'i tamamen silinir, yerine İçindekiler + 5 bölüm sayfası gelir.

**Sayfa iskeleti kalıbı (hepsi bunu izler):**

```html
<section class="sayfa" id="pg-KIMLIK" data-no="N">
  <div class="sayfa-arka" aria-hidden="true"></div>
  <div class="sayfa-on">
    <!-- içerik -->
    <div class="sayfa-no">— N —</div>
  </div>
</section>
```

- [ ] **Step 1: Tüm sayfaları `#kitap` sarmalayıcısına al**

`<section id="hero" ...>` başlangıcından `#cta` kapanışına kadarki bölümü `<div id="kitap"> ... </div>` içine al.

- [ ] **Step 2: Mevcut 6 sahneyi sayfa kalıbına dönüştür**

Her biri için aynı işlem — örnek `#hero` (diğerlerine birebir uygula):

Eski:
```html
<section id="hero" class="scene">
  <canvas id="hero-canvas"></canvas>
  ... mevcut içerik ...
</section>
```
Yeni:
```html
<section class="sayfa" id="pg-kapak" data-no="1">
  <div class="sayfa-arka" aria-hidden="true"></div>
  <div class="sayfa-on">
    <canvas id="hero-canvas"></canvas>
    ... mevcut içerik AYNEN ...
    <div class="sayfa-no">— 1 —</div>
  </div>
</section>
```

Dönüşüm tablosu (`id` → yeni `id`, `data-no`):
| eski | yeni | no |
|------|------|----|
| `#hero` | `#pg-kapak` | 1 |
| `#pain` | `#pg-sorun` | 2 |
| `#features` | **SİL** (Step 3-4 yenisini ekler) | — |
| `#how` | `#pg-nasil` | 9 |
| `#pricing` | `#pg-fiyat` | 10 |
| `#faq` | `#pg-sss` | 11 |
| `#cta` | `#pg-kapanis` | 12 |

Eski `class="scene"` ve `style=""` inline kalıntıları bu section'lardan kaldır. İç `position:absolute` düzen div'leri (`.pain-inner` vb.) `.sayfa-on` içinde aynen çalışır (`.sayfa-on` zaten `inset:0` konumlu kapsayıcı) — dokunma.

- [ ] **Step 3: İçindekiler sayfasını ekle** (`#pg-sorun`'dan hemen sonra)

```html
<section class="sayfa" id="pg-icindekiler" data-no="3">
  <div class="sayfa-arka" aria-hidden="true"></div>
  <div class="sayfa-on">
    <div class="ic-label">— İÇİNDEKİLER —</div>
    <h2 class="ic-baslik">Beş bölümde Jussi</h2>
    <nav class="ic-liste" aria-label="Bölümler">
      <a href="#" class="ic-satir" data-hedef="3"><span class="ic-roma">I</span><span class="ic-ad">Dava Hazırlığı</span><span class="ic-nokta"></span><span class="ic-syf">4</span></a>
      <a href="#" class="ic-satir" data-hedef="4"><span class="ic-roma">II</span><span class="ic-ad">İçtihat &amp; Araştırma</span><span class="ic-nokta"></span><span class="ic-syf">5</span></a>
      <a href="#" class="ic-satir" data-hedef="5"><span class="ic-roma">III</span><span class="ic-ad">Dava Yönetimi</span><span class="ic-nokta"></span><span class="ic-syf">6</span></a>
      <a href="#" class="ic-satir" data-hedef="6"><span class="ic-roma">IV</span><span class="ic-ad">Büro &amp; Müvekkil</span><span class="ic-nokta"></span><span class="ic-syf">7</span></a>
      <a href="#" class="ic-satir" data-hedef="7"><span class="ic-roma">V</span><span class="ic-ad">Takip &amp; Tahsilat</span><span class="ic-nokta"></span><span class="ic-syf">8</span></a>
    </nav>
    <div class="ic-stat">
      <span><b data-sayac="10463">0</b> içtihat</span><i>·</i>
      <span><b data-sayac="27">0</b> modül</span><i>·</i>
      <span><b data-sayac="8">0</b> hukuk dalı</span>
    </div>
    <div class="sayfa-no">— 3 —</div>
  </div>
</section>
```

- [ ] **Step 4: 5 bölüm sayfasını ekle** (İçindekiler'den sonra, sırayla)

Ortak kalıp — Bölüm I örneği (diğer 4'ü aynı yapı, içerik tablodan):

```html
<section class="sayfa" id="pg-bolum1" data-no="4">
  <div class="sayfa-arka" aria-hidden="true"></div>
  <div class="sayfa-on">
    <div class="bolum-ic">
      <div class="bolum-sol">
        <div class="bolum-roma">I</div>
        <h2 class="bolum-baslik">Dava Hazırlığı</h2>
        <p class="bolum-ozet">Altı alanlık formdan dört bölümlü Hukuki Dossier'e: analiz, dilekçe taslağı, strateji, emsal.</p>
        <ul class="modul-liste">
          <li>Dilekçe Stüdyosu</li>
          <li>Parametrik Şablonlar</li>
          <li>HMK Usul Kontrolü</li>
          <li>Üslup DNA'sı</li>
          <li>Adversarial Simülatör</li>
          <li>Kazanma Olasılığı</li>
        </ul>
      </div>
      <div class="bolum-sag"><div class="vinyet" id="vin-1"></div></div>
    </div>
    <div class="sayfa-no">— 4 —</div>
  </div>
</section>
```

Diğer bölümlerin içerikleri:

| id / no | Roma | Başlık | Özet | Modüller |
|---------|------|--------|------|----------|
| `pg-bolum2` / 5 | II | İçtihat &amp; Araştırma | Yargıtay ve Danıştay'dan güncel mevzuata: arama, doğrulama, atıf — halüsinasyon filtresiyle. | İçtihat Motoru · Hukuki Asistan · Mevzuat Radarı · Etki Analizi · Computable Law · Hukuki Çeviri |
| `pg-bolum3` / 6 | III | Dava Yönetimi | Dosyanız tek kasada: belgelerinizle sohbet edin, çelişkileri ve karşı tarafın zayıflıklarını görün. | Dava Kasası &amp; Belge RAG · Otomatik Kronoloji · Çelişki Tespiti · Karşı Taraf Analizi · Dava DNA · Sözleşme Risk Skoru · E-Tebligat · UYAP Zekâsı |
| `pg-bolum4` / 7 | IV | Büro &amp; Müvekkil | Büronun nabzı tek panelde; müvekkil iletişimi portaldan WhatsApp'a otomatik. | Büro Finansı · Büro Zekâ Paneli · Müvekkil Portalı · WhatsApp AI · Video Konferans · Beceri Sistemi |
| `pg-bolum5` / 8 | V | Takip &amp; Tahsilat | İİK md.58 takip talebinden BATNA stratejisine — alacağın peşini AI bırakmaz. | İcra Takip Üreteci · Arabuluculuk Asistanı · Arabuluculuk Koçu (BATNA) · Hukuki Hesaplamalar |

(`modul-liste` maddeleri `·` ile ayrılmış listedeki her öğe için bir `<li>`.)

- [ ] **Step 5: İçindekiler + bölüm sayfası CSS'i ekle** (`</style>` öncesine)

```css
/* ── İçindekiler ── */
.ic-label { font-size: 10px; letter-spacing: 0.3em; color: var(--silver-2); margin-bottom: 18px; }
.ic-baslik { font-family: var(--serif); font-size: clamp(34px, 4.5vw, 54px); font-weight: 400; color: var(--cream); margin-bottom: 44px; }
.ic-liste { width: min(560px, 86vw); display: flex; flex-direction: column; gap: 4px; }
.ic-satir {
  display: flex; align-items: baseline; gap: 14px; padding: 13px 10px;
  text-decoration: none; border-radius: 6px; transition: background 0.2s;
}
.ic-satir:hover { background: rgba(86,107,130,0.07); text-decoration: none; }
.ic-roma { font-family: var(--serif); font-style: italic; width: 30px; color: var(--gold); font-size: 17px; }
.ic-ad { font-size: 16px; color: var(--cream); font-weight: 500; }
.ic-nokta { flex: 1; border-bottom: 1px dotted rgba(33,39,46,0.25); transform: translateY(-4px); }
.ic-syf { font-family: var(--serif); font-style: italic; color: var(--muted); font-size: 14px; }
.ic-stat { display: flex; gap: 14px; margin-top: 46px; font-size: 13px; color: var(--muted); align-items: baseline; }
.ic-stat b { color: var(--gold); font-family: var(--serif); font-size: 19px; font-weight: 600; }
.ic-stat i { opacity: 0.4; }

/* ── Bölüm sayfaları ── */
.bolum-ic { display: grid; grid-template-columns: 1fr 0.85fr; gap: 5vw; align-items: center; width: min(1080px, 88vw); }
.bolum-roma {
  font-family: var(--serif); font-style: italic; font-size: clamp(64px, 9vw, 120px);
  color: var(--gold); line-height: 1; opacity: 0.9;
}
.bolum-baslik { font-family: var(--serif); font-size: clamp(30px, 3.6vw, 46px); font-weight: 400; color: var(--cream); margin: 10px 0 14px; }
.bolum-ozet { font-size: 15px; color: var(--silver); line-height: 1.65; margin-bottom: 26px; max-width: 46ch; }
.modul-liste { list-style: none; display: flex; flex-wrap: wrap; gap: 8px; }
.modul-liste li {
  position: relative; font-size: 12.5px; color: var(--silver-2);
  border: 1px solid rgba(33,39,46,0.14); background: var(--navy-2);
  padding: 7px 13px; border-radius: 6px; overflow: hidden;
  transition: border-color 0.2s, color 0.2s;
}
.modul-liste li:hover { border-color: var(--gold); color: var(--cream); }
/* hover köşe kıvrımı */
.modul-liste li::after {
  content: ""; position: absolute; top: 0; right: 0;
  border: 0 solid transparent; border-top-color: rgba(86,107,130,0.28);
  transition: border-width 0.18s ease;
}
.modul-liste li:hover::after { border-width: 0 0 16px 16px; border-top-color: var(--gold); }
.bolum-sag { display: flex; justify-content: center; }
@media (max-width: 900px) { .bolum-ic { grid-template-columns: 1fr; } .bolum-sag { display: none; } }
```

- [ ] **Step 6: Nav linklerini güncelle**

`.nav-links` içindeki `<a>` etiketlerini bul; `href`/`data-scroll` hedeflerini şu sayfa indekslerine bağla (Task 4 motoru `data-sayfa-hedef` okuyacak):

```html
<ul class="nav-links">
  <li><a href="#" data-sayfa-hedef="1">Sorun</a></li>
  <li><a href="#" data-sayfa-hedef="2">İçindekiler</a></li>
  <li><a href="#" data-sayfa-hedef="8">Nasıl Çalışır</a></li>
  <li><a href="#" data-sayfa-hedef="9">Fiyat</a></li>
  <li><a href="#" data-sayfa-hedef="10">SSS</a></li>
</ul>
```
Mobil menüdeki aynı linkleri de aynı şekilde güncelle. Hero'daki "Nasıl Çalışır? ↓" ghost butonuna `data-sayfa-hedef="8"` ver.

- [ ] **Step 7: Metin güncellemeleri**

- Sitede geçen tüm `19+ modül` → `27 modül` (meta description dâhil).
- `#pg-fiyat` kartlarındaki dava limitlerini doğrula/güncelle: Stajyer 5 · Solo Pro 150 · Büro Standard 300 · Büro Pro sınırsız (fiyatlara dokunma).
- Eski `#progress-bar` div'ini sil; `<body>` sonuna ekle:
```html
<div id="sayfa-gosterge" aria-hidden="true"><span class="cizgi"><i></i></span><span id="sg-metin">1 / 12</span></div>
```

- [ ] **Step 8: Görsel kontrol + commit**

Headless screenshot al (Task 2 Step 2 komutu, çıktı `/tmp/kitap-html.png`). Bu aşamada eski motor hâlâ `.scene` aradığı için sahne animasyonları ölü olabilir — beklenen; sadece markup'ın render olduğunu doğrula (sayfalar alt alta statik görünür).

```bash
git add landing/index.html
git commit -m "feat(landing): 12 sayfalık kitap HTML yapısı — İçindekiler + 5 bölüm"
```

---

### Task 4: Kitap motoru — JS

**Files:**
- Modify: `landing/index.html` — JS bloğu. `startScrollEngine()`, `update()`, `setFeature()`, `prevFeatIdx` tanımlarını ve çağrılarını **tamamen sil**; yerine aşağıdaki motor gelir. Eski `.scene`/`#hero`-id'li CSS kurallarından artık eşleşmeyenleri de sil (`#hero{...}`, `#pain{background...}` gibi — içerik-içi sınıflar kalır).

- [ ] **Step 1: Motoru ekle** (Task 1'deki saf fonksiyonların altına)

```js
/* ── Kitap motoru ── */
const SAYFALAR = Array.from(document.querySelectorAll('.sayfa'));
const N_SAYFA = SAYFALAR.length; // 12
let scrollY = 0, rafId = null, oncekiIdx = -1;
const masaustu = () => window.innerWidth > 768;
const azHareket = window.matchMedia('(prefers-reduced-motion: reduce)');

function boyutla() {
  if (!masaustu()) { document.body.style.height = ''; document.body.classList.remove('kitap-aktif'); return; }
  document.body.classList.add('kitap-aktif');
  document.body.style.height = docHeight(window.innerHeight, N_SAYFA) + 'px';
}

function render() {
  rafId = null;
  if (!masaustu()) return;
  const { idx, turn } = pageState(scrollY, window.innerHeight, N_SAYFA);
  const t = azHareket.matches ? (turn >= 0.5 ? 1 : 0) : turn;

  SAYFALAR.forEach((el, i) => {
    const uzak = i < idx - 1 || i > idx + 1;
    el.classList.toggle('uzak', uzak);
    el.setAttribute('aria-hidden', i !== idx && i !== idx + 1 ? 'true' : 'false');
    el.inert = uzak; // uzak, aktif ve komşular için her zaman false — koşulsuz ata
    el.style.zIndex = N_SAYFA - i;

    if (uzak) { el.style.transform = ''; el.classList.remove('donuyor', 'altta'); return; }

    if (i < idx) {                       // tam çevrilmiş komşu
      el.style.transform = 'rotateY(-170deg)';
      el.classList.remove('donuyor', 'altta');
      el.style.setProperty('--turn', 1);
    } else if (i === idx) {              // dönen sayfa
      el.style.transform = `rotateY(${-170 * t}deg)`;
      el.classList.toggle('donuyor', t > 0.01);
      el.classList.remove('altta');
      el.style.setProperty('--turn', t);
    } else {                             // alttaki sayfa
      el.style.transform = '';
      el.classList.remove('donuyor');
      el.classList.add('altta');
      el.style.setProperty('--aydinlanma', t);
      el.style.setProperty('--turn', 0);
    }
  });

  // sayfa açılış reveal'ı (tek seferlik)
  const acikIdx = turn > 0.98 ? idx + 1 : idx;
  if (acikIdx !== oncekiIdx) {
    oncekiIdx = acikIdx;
    const s = SAYFALAR[acikIdx];
    if (s && !s.classList.contains('acildi')) {
      s.classList.add('acildi');
      s.querySelectorAll('[data-sayac]').forEach(sayacBaslat);
    }
  }

  // gösterge
  const g = document.getElementById('sayfa-gosterge');
  if (g) {
    g.querySelector('.cizgi').style.setProperty('--oran', (idx + t) / (N_SAYFA - 1));
    document.getElementById('sg-metin').textContent = `${Math.min(idx + 1 + (t > 0.5 ? 1 : 0), N_SAYFA)} / ${N_SAYFA}`;
  }
  if (window._drawParticles) window._drawParticles(idx === 0 ? 1 - t : 0);
}

function sayfayaGit(hedefIdx) {
  const unit = window.innerHeight * TURN_VH;
  easeScroll(Math.min(hedefIdx, N_SAYFA - 1) * unit, 900 + Math.abs(hedefIdx * unit - scrollY) * 0.08);
}

function kitapBaslat() {
  boyutla();
  window.addEventListener('scroll', () => {
    scrollY = window.scrollY;
    if (!rafId) rafId = requestAnimationFrame(render);
  }, { passive: true });
  window.addEventListener('resize', () => { boyutla(); render(); });

  document.querySelectorAll('[data-sayfa-hedef]').forEach(a =>
    a.addEventListener('click', e => { e.preventDefault(); closeMobileMenu(); sayfayaGit(+a.dataset.sayfaHedef); }));
  document.querySelectorAll('.ic-satir').forEach(a =>
    a.addEventListener('click', e => { e.preventDefault(); sayfayaGit(+a.dataset.hedef + 0); }));

  window.addEventListener('keydown', e => {
    if (!masaustu()) return;
    const { idx } = pageState(window.scrollY, window.innerHeight, N_SAYFA);
    if (e.key === 'PageDown' || e.key === 'ArrowDown' || e.key === 'ArrowRight') { e.preventDefault(); sayfayaGit(idx + 1); }
    if (e.key === 'PageUp'   || e.key === 'ArrowUp'   || e.key === 'ArrowLeft')  { e.preventDefault(); sayfayaGit(Math.max(0, idx - 1)); }
  });

  // mobil: sayfalar akışta — reveal'ları IntersectionObserver ile
  if (!masaustu()) {
    const io = new IntersectionObserver(girisler => girisler.forEach(g => {
      if (g.isIntersecting) { g.target.classList.add('acildi'); g.target.querySelectorAll('[data-sayac]').forEach(sayacBaslat); io.unobserve(g.target); }
    }), { threshold: 0.3 });
    SAYFALAR.forEach(s => io.observe(s));
  }

  scrollY = window.scrollY;
  render();
}
```

Ve preloader bitişinde eski `startScrollEngine()` çağrısını `kitapBaslat()` ile değiştir. `data-hedef` değerleri İçindekiler'de sayfa indeksi (0-tabanlı) olarak yazılmıştı: `pg-bolum1` = indeks 3 → `data-hedef="3"` ✓ (Task 3 Step 3'teki değerler indeks olarak doğru).

- [ ] **Step 2: Sayfa-yerel reveal CSS'i ekle** (`</style>` öncesi)

```css
/* sayfa açılış reveal'ları */
.sayfa .rv { opacity: 0; transform: translateY(18px); transition: opacity 0.7s var(--expo), transform 0.7s var(--expo); }
.sayfa.acildi .rv { opacity: 1; transform: none; }
.sayfa.acildi .rv:nth-child(2) { transition-delay: 0.1s; }
.sayfa.acildi .rv:nth-child(3) { transition-delay: 0.2s; }
.sayfa.acildi .rv:nth-child(4) { transition-delay: 0.3s; }
.sayfa.acildi .rv:nth-child(5) { transition-delay: 0.4s; }
@media (prefers-reduced-motion: reduce) {
  .sayfa .rv { transition: none; }
  .sayfa { transition: none !important; }
}
/* kapak istisnası: sayfa 1 yüklenişte açık */
```

Bölüm sayfalarında `.bolum-roma`, `.bolum-baslik`, `.bolum-ozet`, `.modul-liste`, `.vinyet` elemanlarına `class="rv"` ekle (`class="bolum-roma rv"` gibi). İçindekiler'de `.ic-baslik`, `.ic-liste`, `.ic-stat`'a ekle. Kapak sayfasının mevcut `.in`-tabanlı hero animasyonları preloader'la tetikleniyor — onlara dokunma; ayrıca `kitapBaslat()` sonunda `SAYFALAR[0].classList.add('acildi')` çağır.

Eski `update()` silindiği için ölen id-referanslarını temizle: `revealOnce` çağrıları artık yalnız hero'da; `pain`/`how`/`faq`/`cta` içindeki `id="pain-label"` gibi reveal id'leri kalabilir ama animasyonları `.rv` sınıfına taşı (id başına `class="rv"` ekle, eski `opacity:0`-başlangıçlı scene CSS'lerini sil — aksi hâlde içerik görünmez kalır). **Kontrol komutu:** `grep -n "opacity:0" landing/index.html` — kalan her kural ya `.rv` ya hero `.in` sistemine ait olmalı.

- [ ] **Step 3: Mürekkep-dolma efekti (bölüm numaraları)**

```css
.bolum-roma.rv { letter-spacing: 0.1em; }
.sayfa.acildi .bolum-roma.rv { letter-spacing: 0; transition: opacity 0.9s var(--expo), transform 0.9s var(--expo), letter-spacing 0.9s var(--expo); }
```

- [ ] **Step 4: Sayaç fonksiyonu** (motorun üstüne)

```js
function sayacBaslat(el) {
  if (el.dataset.sayacBitti) return;
  el.dataset.sayacBitti = "1";
  const hedef = +el.dataset.sayac, sure = 600, t0 = performance.now();
  (function adim(t) {
    const p = Math.min((t - t0) / sure, 1), e = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(hedef * e).toLocaleString('tr-TR');
    if (p < 1) requestAnimationFrame(adim);
  })(t0);
}
```

Sorun sayfasındaki "4.050" geçen metni bul, sayıyı `<b data-sayac="4050">0</b>` ile değiştir (₺/TL eki metinde kalır).

- [ ] **Step 5: Doğrula**

```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --window-size=1440,900 --virtual-time-budget=10000 \
  --screenshot=/tmp/kitap-motor.png "file:///C:/Users/umutm/ai-avukat-asistan%C4%B1/landing/index.html"
```
Expected: kapak görünür, konsolda hata yok. Konsol kontrolü:
```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --virtual-time-budget=10000 --dump-dom "file:///C:/Users/umutm/ai-avukat-asistan%C4%B1/landing/index.html" \
  | grep -c 'class="sayfa'
```
Expected: `12`

- [ ] **Step 6: Commit**

```bash
git add landing/index.html
git commit -m "feat(landing): scrub'lı 3D sayfa dönüş motoru — eski crossfade motoru silindi"
```

---

### Task 5: Vinyetler

**Files:**
- Modify: `landing/index.html` — `#vin-1`..`#vin-5` içleri (HTML) + CSS. Tümü CSS-çizimi; animasyonlar yalnız `.sayfa.acildi` altında oynar (ölçülülük: bölüm başına 1 vinyet, tek seferlik his — animasyonlar kısa, `forwards`).

- [ ] **Step 1: Ortak vinyet çerçevesi CSS**

```css
.vinyet {
  width: min(340px, 30vw); aspect-ratio: 4/3;
  background: var(--navy-2); border: 1px solid rgba(33,39,46,0.14);
  border-radius: 10px; box-shadow: 0 10px 34px rgba(16,24,40,0.10);
  position: relative; overflow: hidden; padding: 34px 16px 16px;
}
.vinyet::before { /* pencere başlık çubuğu */
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 22px;
  background: var(--navy); border-bottom: 1px solid rgba(33,39,46,0.10);
}
.vinyet::after { /* trafik ışıkları */
  content: ""; position: absolute; top: 8px; left: 10px; width: 6px; height: 6px;
  border-radius: 50%; color: rgba(33,39,46,0.2);
  box-shadow: 0 0 0 3px transparent, 10px 0 0 0 currentColor, 20px 0 0 0 currentColor, 0 0 0 0 currentColor;
  background: currentColor;
}
.v-satir { height: 7px; border-radius: 4px; background: rgba(86,107,130,0.18); margin-bottom: 8px; width: 0; }
.acildi .v-satir { animation: v-yaz 0.5s var(--expo) forwards; }
.acildi .v-satir:nth-child(2) { animation-delay: 0.25s; } .acildi .v-satir:nth-child(3) { animation-delay: 0.5s; }
.acildi .v-satir:nth-child(4) { animation-delay: 0.75s; } .acildi .v-satir:nth-child(5) { animation-delay: 1s; }
@keyframes v-yaz { to { width: var(--w, 80%); } }
.v-kart { border: 1px solid rgba(33,39,46,0.12); background: var(--navy-1); border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; opacity: 0; transform: translateY(8px); }
.acildi .v-kart { animation: v-gir 0.45s var(--expo) forwards; }
.acildi .v-kart:nth-child(2) { animation-delay: 0.3s; } .acildi .v-kart:nth-child(3) { animation-delay: 0.6s; }
@keyframes v-gir { to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: reduce) { .acildi .v-satir, .acildi .v-kart { animation-duration: 0.01s; } }
```

- [ ] **Step 2: Beş vinyetin içi**

```html
<!-- vin-1: Dilekçe Stüdyosu — yazılan dossier -->
<div class="vinyet rv" id="vin-1">
  <div class="v-sekmeler"><i class="aktif">Analiz</i><i>Dilekçe</i><i>Strateji</i><i>Emsal</i></div>
  <div class="v-satir" style="--w:92%"></div><div class="v-satir" style="--w:78%"></div>
  <div class="v-satir" style="--w:85%"></div><div class="v-satir" style="--w:60%"></div>
</div>

<!-- vin-2: İçtihat arama — sorgu + kararlar -->
<div class="vinyet rv" id="vin-2">
  <div class="v-arama">yargıtay 9. hd kıdem tazminatı</div>
  <div class="v-kart"><b>2024/1874 E.</b> — onama</div>
  <div class="v-kart"><b>2023/905 K.</b> — bozma</div>
  <div class="v-kart"><b>2023/4411 E.</b> — onama</div>
</div>

<!-- vin-3: Kronoloji -->
<div class="vinyet rv" id="vin-3">
  <div class="v-zaman"><i></i><i></i><i></i><i></i><span class="v-cizgi"></span></div>
  <div class="v-satir" style="--w:70%"></div><div class="v-satir" style="--w:55%"></div>
</div>

<!-- vin-4: Büro Zekâ — bar grafik + WhatsApp balonu -->
<div class="vinyet rv" id="vin-4">
  <div class="v-barlar"><i style="--h:40%"></i><i style="--h:65%"></i><i style="--h:52%"></i><i style="--h:88%"></i></div>
  <div class="v-balon">Duruşma yarın 09:30 — hatırlatayım mı?</div>
</div>

<!-- vin-5: İcra hesabı — artan tutar -->
<div class="vinyet rv" id="vin-5">
  <div class="v-satir" style="--w:65%"></div><div class="v-satir" style="--w:50%"></div>
  <div class="v-tutar">₺<b data-sayac="187450">0</b></div>
</div>
```

```css
.v-sekmeler { display: flex; gap: 6px; margin-bottom: 12px; }
.v-sekmeler i { font-style: normal; font-size: 9px; padding: 3px 8px; border-radius: 4px; color: var(--muted); border: 1px solid transparent; }
.v-sekmeler i.aktif { color: var(--gold); border-color: rgba(86,107,130,0.3); background: rgba(86,107,130,0.07); }
.v-arama { font-size: 10px; color: var(--silver-2); border: 1px solid rgba(33,39,46,0.14); border-radius: 5px; padding: 6px 9px; margin-bottom: 10px; background: var(--navy-1); }
.v-kart { font-size: 9.5px; color: var(--muted); } .v-kart b { color: var(--silver-2); font-weight: 600; }
.v-zaman { position: relative; height: 34px; margin: 14px 4px 16px; }
.v-cizgi { position: absolute; left: 0; top: 50%; height: 1px; background: var(--gold); width: 0; }
.acildi .v-cizgi { animation: v-yaz 1s var(--expo) 0.2s forwards; --w: 100%; }
.v-zaman i { position: absolute; top: 50%; width: 7px; height: 7px; border-radius: 50%; background: var(--gold); transform: translate(-50%,-50%) scale(0); }
.v-zaman i:nth-child(1){left:8%} .v-zaman i:nth-child(2){left:38%} .v-zaman i:nth-child(3){left:66%} .v-zaman i:nth-child(4){left:92%}
.acildi .v-zaman i { animation: v-nokta 0.3s var(--expo) forwards; }
.acildi .v-zaman i:nth-child(1){animation-delay:0.3s} .acildi .v-zaman i:nth-child(2){animation-delay:0.55s}
.acildi .v-zaman i:nth-child(3){animation-delay:0.8s} .acildi .v-zaman i:nth-child(4){animation-delay:1.05s}
@keyframes v-nokta { to { transform: translate(-50%,-50%) scale(1); } }
.v-barlar { display: flex; align-items: flex-end; gap: 8px; height: 70px; margin-bottom: 12px; }
.v-barlar i { flex: 1; background: linear-gradient(var(--gold-pale), var(--gold)); border-radius: 3px 3px 0 0; height: 0; }
.acildi .v-barlar i { animation: v-bar 0.6s var(--expo) forwards; }
.acildi .v-barlar i:nth-child(2){animation-delay:0.15s} .acildi .v-barlar i:nth-child(3){animation-delay:0.3s} .acildi .v-barlar i:nth-child(4){animation-delay:0.45s}
@keyframes v-bar { to { height: var(--h, 50%); } }
.v-balon { font-size: 9.5px; color: var(--cream); background: rgba(86,107,130,0.14); border-radius: 10px 10px 10px 3px; padding: 7px 10px; max-width: 80%; }
.v-tutar { font-family: var(--serif); font-size: 26px; color: var(--gold); margin-top: 10px; }
.v-tutar b { font-weight: 600; }
```

- [ ] **Step 3: Doğrula + commit**

Headless screenshot: `*{transition:none;animation:none}` enjekte edilmiş kopya ile bölüm sayfasına scroll'lanmış görüntü almak headless'ta zor; bunun yerine DOM kontrolü:

```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --virtual-time-budget=10000 --dump-dom "file:///C:/Users/umutm/ai-avukat-asistan%C4%B1/landing/index.html" \
  | grep -o 'id="vin-[0-9]"' | sort -u
```
Expected: `vin-1`..`vin-5` beş satır.

```bash
git add landing/index.html
git commit -m "feat(landing): 5 bölüm vinyeti — CSS-çizimi mini arayüzler"
```

---

### Task 6: SEO meta + son erişilebilirlik detayları

**Files:**
- Modify: `landing/index.html` — `<head>`

- [ ] **Step 1: OG/SEO meta ekle** (`<meta name="description">` altına)

```html
<meta property="og:title" content="Jussi — Türk Hukuku için Yapay Zeka Danışmanı">
<meta property="og:description" content="27 modül, 8 hukuk dalı, 10.463 içtihat. Dakikalar içinde kapsamlı Dava Analiz Raporu.">
<meta property="og:type" content="website">
<meta property="og:url" content="https://jussi.tr">
<meta property="og:image" content="https://jussi.tr/logo.svg">
<meta name="twitter:card" content="summary">
```

- [ ] **Step 2: Mobil düzen kontrolü**

390×844 headless screenshot al:
```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --window-size=390,844 --virtual-time-budget=10000 \
  --screenshot=/tmp/kitap-mobil.png "file:///C:/Users/umutm/ai-avukat-asistan%C4%B1/landing/index.html"
```
Expected: sayfalar dikey akışta, dönüş yok, içerik okunaklı. Sorun varsa `@media (max-width:768px)` altında `.sayfa-on { position: relative; min-height: auto; padding: 70px 6vw; }` ayarı ekle.

- [ ] **Step 3: Commit**

```bash
git add landing/index.html
git commit -m "feat(landing): OG meta + mobil akış düzeltmeleri"
```

---

### Task 7: Son doğrulama + temizlik

- [ ] **Step 1: Ölü kod taraması**

```bash
grep -n "scene\|setFeature\|prevFeatIdx\|progress-bar\|feat-label\|maxS" landing/index.html
```
Expected: hiçbir eşleşme (ya da yalnız yorum satırı — onları da sil).

- [ ] **Step 2: Üç viewport ekran görüntüsü**

`*{transition:none!important;animation:none!important}` eklenmiş geçici kopya oluştur (scratchpad'e), üç boyutta çek: 1440×900, 1024×768, 390×844. Üçünü de Read ile incele: kapak düzgün, tipografi taşmıyor, gösterge görünür.

- [ ] **Step 3: Scrub smoke testi (dump-dom ile durum kontrolü)**

```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --virtual-time-budget=12000 --dump-dom "file:///C:/Users/umutm/ai-avukat-asistan%C4%B1/landing/index.html" \
  | grep -oE 'body class="[^"]*"|style="height: [0-9]+px'
```
Expected: `kitap-aktif` sınıfı ve `height: 14760px` (900px viewport'ta: 1260×11+900). Headless viewport farklıysa değer orantılı değişir — formülle doğrula.

- [ ] **Step 4: Kullanıcıyla canlı kontrol**

Kullanıcıya söyle: `landing/index.html`'i tarayıcıda aç (veya `npx serve landing`), scroll'la sayfa dönüşünü hisset. Onay bekle — his ayarı gerekirse `TURN_VH` (hız) ve `rotateY -170` (açı) tek noktadan oynanır.

- [ ] **Step 5: Final commit**

```bash
git add landing/index.html
git commit -m "feat(landing): kitap redesign tamam — 12 sayfa, scrub dönüş, vinyetler"
```
