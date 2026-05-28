# Jussi Maskot Karakterler — Tasarım Dokümanı

**Tarih:** 2026-05-27  
**Durum:** Onaylandı  

---

## Özet

Jussi uygulamasına iki pixel art maskot karakter ekleniyor: **Kutup Ayısı Asistan** (ciddi/otoriter) ve **Koala Asistan** (neşeli/sıcak). Kullanıcı başta karakterini seçer; seçilen karakter uygulamanın 5 farklı konumunda sprite sheet animasyonlarıyla görünür.

---

## Karakter Spesifikasyonları

### Kutup Ayısı Asistan
- **Görünüm:** Beyaz/krem tüylü, gözlüklü, siyah yargı cüppesi, kırmızı kravat, elinde tokmak veya kitap
- **Kişilik:** Otoriter, kıdemli, sakin — resmi Türkçe ton, yavaş ve ağırbaşlı animasyonlar
- **Hedef kitle:** Kıdemli avukatlar

### Koala Asistan
- **Görünüm:** Gri tüylü, büyük kulaklar, siyah cüppe, mavi papyon, elinde evrak çantası veya kalem
- **Kişilik:** Enerjik, sıcak, teşvik edici — samimi Türkçe ton, hızlı ve zıpkın animasyonlar
- **Hedef kitle:** Stajyer/genç avukatlar

### Ortak Pixel Art Stili
- Çözünürlük: 64×64 px/kare
- Sprite sheet: 256×64 px (4 kare yan yana)
- Arkaplan: Şeffaf PNG (alpha)
- Stil: Siyah outline, maks 16 renk, sevimli oranlar (büyük baş/gözler)

---

## Sprite Sheet Listesi (14 dosya)

| # | Animasyon | bear dosyası | koala dosyası | Kullanım yeri |
|---|-----------|-------------|---------------|---------------|
| 1 | Koşma | bear-run.png | koala-run.png | Yükleme / pipeline |
| 2 | Laptop çalışma | bear-work.png | koala-work.png | Boş ekran / karşılama |
| 3 | Düşünme / Okuma | bear-think.png | koala-think.png | Sohbet — AI yanıtlıyor |
| 4 | Sevinç / Kutlama | bear-celebrate.png | koala-celebrate.png | Başarılı sonuç |
| 5 | El sallama | bear-wave.png | koala-wave.png | Sidebar köşe / ilk açılış |
| 6 | Konuşma balonu | bear-talk.png | koala-talk.png | Onboarding turu adımları |
| 7 | Idle / Bekleme | bear-idle.png | koala-idle.png | Köşe maskot — pasif |

Dosyalar `desktop/public/mascot/` dizinine yerleştirilir.

### CSS Oynatma Mantığı
```css
.maskot-run {
  background-image: url('bear-run.png');
  width: 64px; height: 64px;
  animation: play 0.6s steps(4) infinite;
}
@keyframes play {
  from { background-position: 0px }
  to   { background-position: -256px }
}
```

---

## Uygulama İçi Entegrasyon

### 1. Yükleme Animasyonu
- **Animasyon:** `*-run.png`
- **Dosya:** `Dashboard.tsx` — mevcut spinner'ın yerine
- **Tetikleyici:** Job başladığında göster, sonuç gelince gizle
- **Boyut:** `scale(2)` ile 128px görünür

### 2. Sohbet Ekranı
- **Animasyon:** `*-think.png` (fetch devam ederken) → `*-talk.png` (yanıt gelince)
- **Dosya:** `AsistanSekmesi.tsx`
- **Boyut:** 48px (`scale(0.75)`)

### 3. Modül Banner
- **Animasyon:** `*-wave.png` (1×) → `*-idle.png`
- **Dosya:** `BannerContext.tsx` — banner sağ tarafı
- **Boyut:** 64px

### 4. Sidebar Köşe Maskotu
- **Animasyon:** `*-idle.png` (varsayılan) → `*-wave.png` (hover)
- **Dosya:** `Dashboard.tsx` — `position: fixed, bottom: 16px`
- **Tıklama:** Tooltip açar
- **Boyut:** 48px

### 5. Onboarding Turu
- **Animasyon:** `*-talk.png`
- **Dosya:** `TourOverlay.tsx` — spotlight yanında
- **Boyut:** 80px

---

## Karakter Seçim Sistemi

- **İlk seçim:** `OnboardingModal.tsx`'e 4. adım eklenir — `*-wave.png` oynarken kullanıcı tıklar
- **Sonradan değiştirme:** Profil/Ayarlar sayfasına "Asistan Karakteri" toggle eklenir
- **State:** `localStorage('jussi_mascot')` → `'bear'` veya `'koala'`
- **Context:** Yeni `MascotContext.tsx` — `useMascot()` hook, tüm bileşenler doğru sprite'ı okur

---

## NanoBanana Üretim Prompt'ları

### Temel şablon (her prompta başa ekle)
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited color palette (16 colors max), cute chibi proportions (large head, small body), no background scenery
```

### bear-run.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, holding a brown briefcase, running animation sequence: [frame1: standing, right leg forward] [frame2: mid-stride, both feet off ground, briefcase swinging forward] [frame3: left leg forward, briefcase swinging back] [frame4: mid-stride opposite side], side view, white/cream fur, determined expression
```

### bear-work.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, sitting at a small desk with laptop, work animation: [frame1: closed laptop on desk, bear looking forward] [frame2: bear opening laptop lid] [frame3: laptop open, screen glowing blue, bear leaning in] [frame4: paws on keyboard, typing, screen bright], front view, white/cream fur, focused expression
```

### bear-think.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, thinking animation: [frame1: standing, one paw on chin, looking up-left] [frame2: small question mark bubble appears above head] [frame3: question mark bubble grows bigger, eyes squinted] [frame4: paw raised with small lightbulb pixel, eyes wide], front view, white/cream fur, thoughtful expression
```

### bear-celebrate.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, celebration animation: [frame1: standing normal, small smile] [frame2: both arms raised up, big grin, small stars appear] [frame3: jumping slightly, arms still up, more stars] [frame4: landed, arms wide open, stars and sparkles around], front view, white/cream fur, joyful expression
```

### bear-wave.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, waving animation: [frame1: standing, right arm at side, neutral face] [frame2: right arm raised to shoulder height, slight smile] [frame3: right arm raised high, big smile, slight body lean] [frame4: arm at mid-height coming down, friendly smile], front view, white/cream fur
```

### bear-talk.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, talking animation: [frame1: mouth closed, small speech bubble outline appears upper-right] [frame2: mouth slightly open, speech bubble with one dot] [frame3: mouth open wide, speech bubble with three dots ...] [frame4: mouth half open, speech bubble with lines representing text], front view, white/cream fur, authoritative speaking expression
```

### bear-idle.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi polar bear wearing black judge robe and red tie, glasses, idle breathing animation: [frame1: standing straight, normal height] [frame2: body very slightly taller, chest expanded, eyes normal] [frame3: body at max slight height, eyes slightly closed, breathing in] [frame4: body back to normal, eyes fully open, exhale], front view, white/cream fur, calm resting expression, very subtle movement
```

### koala-run.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, holding a brown briefcase, running animation sequence: [frame1: standing, right leg forward] [frame2: mid-stride, both feet off ground, briefcase swinging forward] [frame3: left leg forward, briefcase swinging back] [frame4: mid-stride opposite side], side view, grey fur, big round eyes, energetic happy expression
```

### koala-work.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, sitting at a small desk with laptop, work animation: [frame1: closed laptop on desk, koala looking forward with big smile] [frame2: koala opening laptop lid eagerly] [frame3: laptop open, screen glowing blue, koala leaning forward excitedly] [frame4: paws on keyboard, typing fast, screen bright, happy expression], front view, grey fur
```

### koala-think.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, thinking animation: [frame1: one paw on chin, tilted head, curious expression] [frame2: question mark bubble appears, eyes wide and sparkly] [frame3: question mark bubble bigger, other paw raised] [frame4: lightbulb pixel appears, big excited smile, eyes shining], front view, grey fur, enthusiastic expression
```

### koala-celebrate.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, celebration animation: [frame1: standing, big grin already] [frame2: jumping up high, both arms raised, stars exploding around] [frame3: at peak jump, confetti pixels, huge smile, sparkles] [frame4: landed with small bounce, arms still up, heart pixel above head], front view, grey fur, maximum joy expression
```

### koala-wave.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, waving animation: [frame1: standing, big smile, right arm at side] [frame2: right arm swings up fast, body leans slightly, huge grin] [frame3: arm at highest point, whole body slightly bouncing, teeth showing smile] [frame4: arm swinging back down, still smiling, small bounce], front view, grey fur, welcoming expression
```

### koala-talk.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, talking animation: [frame1: mouth closed, friendly smile, small speech bubble outline upper-right] [frame2: mouth open, eyes bright, speech bubble with exclamation !] [frame3: mouth wide open talking, speech bubble with lines of text, one paw gesturing] [frame4: mouth half closed, nodding slightly, speech bubble with heart pixel], front view, grey fur, warm friendly expression
```

### koala-idle.png
```
pixel art sprite sheet, 4 frames horizontal, each frame 64x64 pixels, total size 256x64, transparent background, black outline, limited 16 color palette, cute chibi koala wearing black lawyer robe and blue bow tie, large round ears, idle breathing animation: [frame1: standing, gentle smile, normal height] [frame2: body very slightly taller, eyes happy-closed slightly] [frame3: max slight height, ears perk up a tiny bit, soft smile] [frame4: back to normal height, eyes open, tail (if visible) sways once], front view, grey fur, peaceful resting expression, very subtle cute movement
```

---

## Dosya Yapısı

```
desktop/
  public/
    mascot/
      bear-run.png
      bear-work.png
      bear-think.png
      bear-celebrate.png
      bear-wave.png
      bear-talk.png
      bear-idle.png
      koala-run.png
      koala-work.png
      koala-think.png
      koala-celebrate.png
      koala-wave.png
      koala-talk.png
      koala-idle.png
  src/
    MascotContext.tsx       ← yeni
    components/
      MascotSprite.tsx      ← yeni, yeniden kullanılabilir bileşen
    OnboardingModal.tsx     ← 4. adım eklenir
    Dashboard.tsx           ← sidebar köşe + yükleme
    BannerContext.tsx       ← banner entegrasyonu
    AsistanSekmesi.tsx      ← sohbet entegrasyonu
    TourOverlay.tsx         ← onboarding entegrasyonu
```
