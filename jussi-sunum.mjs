import pptxgen from "pptxgenjs";

const prs = new pptxgen();

// ── TEMA ─────────────────────────────────────────────────────────────────────
const NAVY   = "1B2A4A";
const GOLD   = "C9A84C";
const GOLD_L = "E8CC7A";
const WHITE  = "FFFFFF";
const LGRAY  = "E8ECF2";
const MGRAY  = "6B7A99";
const DGRAY  = "2C3E5A";

prs.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in

// ── YARDIMCI FONKSİYONLAR ────────────────────────────────────────────────────
function addSlide(opts = {}) {
  const sld = prs.addSlide();
  sld.background = { color: opts.dark ? NAVY : WHITE };
  return sld;
}

function titleBox(sld, text, y = 0.4, dark = false) {
  sld.addText(text, {
    x: 0.5, y, w: 12.3, h: 0.7,
    fontSize: 28, bold: true,
    color: dark ? GOLD : NAVY,
    fontFace: "Calibri",
  });
  // altın çizgi yerine ince renkli blok — AI slop değil
  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: y + 0.75, w: 1.2, h: 0.05,
    fill: { color: GOLD },
    line: { color: GOLD },
  });
}

function bodyText(sld, lines, x, y, w, h, opts = {}) {
  const bullets = lines.map(l => ({
    text: l,
    options: { bullet: opts.bullet !== false ? { type: "bullet", code: "25AA" } : false,
               fontSize: opts.fontSize || 14, color: opts.color || DGRAY,
               breakLine: true, paraSpaceAfter: 4 }
  }));
  sld.addText(bullets, {
    x, y, w, h,
    fontFace: "Calibri",
    valign: "top",
  });
}

function statCard(sld, number, label, x, y, dark = false) {
  sld.addShape(prs.ShapeType.roundRect, {
    x, y, w: 2.8, h: 1.5,
    fill: { color: dark ? DGRAY : LGRAY },
    line: { color: dark ? GOLD : NAVY, width: 1.5 },
    rectRadius: 0.1,
  });
  sld.addText(number, {
    x, y: y + 0.15, w: 2.8, h: 0.7,
    align: "center", fontSize: 36, bold: true,
    color: GOLD, fontFace: "Calibri",
  });
  sld.addText(label, {
    x, y: y + 0.85, w: 2.8, h: 0.55,
    align: "center", fontSize: 11,
    color: dark ? LGRAY : MGRAY, fontFace: "Calibri",
  });
}

function sectionDivider(sld, number, title) {
  sld.background = { color: NAVY };
  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 0, w: 0.18, h: 7.5,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addText(number, {
    x: 0.5, y: 2.8, w: 12, h: 1,
    fontSize: 64, bold: true, color: GOLD,
    fontFace: "Calibri",
  });
  sld.addText(title, {
    x: 0.5, y: 3.8, w: 12, h: 0.8,
    fontSize: 28, color: WHITE,
    fontFace: "Calibri",
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 1 — KAPAK
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });

  // sol altın şerit
  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 0, w: 0.22, h: 7.5,
    fill: { color: GOLD }, line: { color: GOLD },
  });

  // sağ dekoratif blok
  sld.addShape(prs.ShapeType.rect, {
    x: 9.5, y: 0, w: 3.83, h: 7.5,
    fill: { color: DGRAY }, line: { color: DGRAY },
  });

  sld.addText("JUSSI", {
    x: 0.6, y: 1.8, w: 8.5, h: 1.4,
    fontSize: 72, bold: true, color: GOLD,
    fontFace: "Calibri",
  });

  sld.addText("Türk Hukukunun Otonom Yapay Zekâ Danışmanı", {
    x: 0.6, y: 3.2, w: 8.5, h: 0.6,
    fontSize: 20, color: LGRAY,
    fontFace: "Calibri",
  });

  sld.addText("Adversarial Çok-Ajan Mimari · ChromaDB RAG · yargi-mcp", {
    x: 0.6, y: 3.85, w: 8.5, h: 0.4,
    fontSize: 13, color: GOLD_L,
    fontFace: "Calibri",
  });

  sld.addShape(prs.ShapeType.rect, {
    x: 0.6, y: 4.4, w: 4, h: 0.04,
    fill: { color: GOLD }, line: { color: GOLD },
  });

  sld.addText("Mayıs 2026", {
    x: 0.6, y: 4.6, w: 4, h: 0.4,
    fontSize: 13, color: MGRAY,
    fontFace: "Calibri",
  });

  // sağ panel — özellikler
  const features = ["Dilekçe Oluşturucu", "İçtihat Arama", "Dava Kasası", "Hukuki Asistan", "Dava Ekonomisi"];
  features.forEach((f, i) => {
    sld.addText("▸  " + f, {
      x: 9.7, y: 1.8 + i * 0.7, w: 3.4, h: 0.55,
      fontSize: 14, color: i === 0 ? GOLD : LGRAY,
      fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 2 — PROBLEM
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Problem: Türk Hukuk Pratiğinde Mevcut Durum");

  const problems = [
    ["Bilgi Yükü",        "Yargıtay kararları her yıl on binlerce sayfayla büyüyor;\navukat başına düşen araştırma süresi kritik sınırı aştı."],
    ["Maliyet Barikatı",  "Lexpera aboneliği 3.000-5.000 TRY/ay;\nküçük büro ve adaylar için erişilmez."],
    ["Halüsinasyon Riski","Genel amaçlı LLM'ler Türk mevzuatını uydurur;\nhatalı atıf avukat sorumluluğuna yol açar."],
    ["KVKK Endişesi",     "Dava dosyaları üçüncü taraf AI'ya gönderilemez;\nveri anonimleştirme manuel ve hataya açık."],
  ];

  problems.forEach(([title, desc], i) => {
    const col = i % 2;
    const row = Math.floor(i / 2);
    const x = 0.5 + col * 6.4;
    const y = 1.4 + row * 2.4;

    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 6.0, h: 2.1,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 },
      rectRadius: 0.08,
    });
    sld.addText(title, {
      x: x + 0.2, y: y + 0.15, w: 5.6, h: 0.45,
      fontSize: 15, bold: true, color: NAVY, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.2, y: y + 0.6, w: 5.6, h: 1.3,
      fontSize: 12, color: DGRAY, fontFace: "Calibri",
      valign: "top",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 3 — ÇÖZÜM YAKLAŞIMI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "Çözüm: Adversarial Çok-Ajan Hukuki Akıl Yürütme", 0.4, true);

  sld.addText(
    "Tek bir yapay zekâ değil — birbirine itiraz eden birden fazla ajan.\n" +
    "İnsan hukuk sürecini taklit eden sistematik bir doğrulama döngüsü.",
    {
      x: 0.5, y: 1.35, w: 12.3, h: 0.7,
      fontSize: 14, color: LGRAY, fontFace: "Calibri",
    }
  );

  // Akış diyagramı — kutular + oklar
  const steps = [
    { label: "Baş Hakim\n(Dal Tespiti)", x: 0.4 },
    { label: "Alt Hakim\n(Alt Dal)", x: 2.9 },
    { label: "Yargılama\n2 Avukat + Hakim", x: 5.4 },
    { label: "İnceleme\n(Onayla/Boz)", x: 7.9 },
    { label: "Nihai\n(Anti-Hakim)", x: 10.4 },
  ];

  steps.forEach((s, i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: s.x, y: 2.2, w: 2.3, h: 1.3,
      fill: { color: i === 2 ? GOLD : DGRAY },
      line: { color: GOLD, width: 1.5 },
      rectRadius: 0.08,
    });
    sld.addText(s.label, {
      x: s.x, y: 2.2, w: 2.3, h: 1.3,
      align: "center", valign: "middle",
      fontSize: 12, bold: i === 2,
      color: i === 2 ? NAVY : WHITE,
      fontFace: "Calibri",
    });
    if (i < steps.length - 1) {
      sld.addShape(prs.ShapeType.rightArrow, {
        x: s.x + 2.35, y: 2.6, w: 0.5, h: 0.5,
        fill: { color: GOLD_L }, line: { color: GOLD_L },
      });
    }
  });

  // Boz döngüsü oku
  sld.addText("↺ BOZ döngüsü (max 2 kez)", {
    x: 5.0, y: 3.65, w: 5.5, h: 0.35,
    align: "center", fontSize: 11, color: GOLD_L,
    fontFace: "Calibri",
  });

  // Alt — Hukuki Dossier
  sld.addShape(prs.ShapeType.roundRect, {
    x: 2.5, y: 4.2, w: 8.3, h: 1.1,
    fill: { color: NAVY },
    line: { color: GOLD, width: 2 },
    rectRadius: 0.08,
  });
  sld.addText("📄  4 Bölümlü Hukuki Dossier: Analiz  ·  Dilekçe  ·  Strateji  ·  Emsal Kararlar", {
    x: 2.5, y: 4.2, w: 8.3, h: 1.1,
    align: "center", valign: "middle",
    fontSize: 14, bold: true, color: GOLD,
    fontFace: "Calibri",
  });

  sld.addShape(prs.ShapeType.downArrow, {
    x: 6.3, y: 3.65, w: 0.55, h: 0.55,
    fill: { color: GOLD }, line: { color: GOLD },
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 4 — RAG & GERÇEK İÇTİHAT
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Halüsinasyona Karşı: RAG + Gerçek Mahkeme Kararları");

  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: 1.4, w: 5.8, h: 5.7,
    fill: { color: LGRAY }, line: { color: NAVY, width: 1 },
  });
  sld.addText("ChromaDB Vektör Tabanı", {
    x: 0.5, y: 1.4, w: 5.8, h: 0.5,
    align: "center", fontSize: 15, bold: true,
    color: NAVY, fontFace: "Calibri",
  });
  bodyText(sld, [
    "TKHK, İş K., TMK, TTK, İİK, TCK…",
    "1.300+ sayfa mevzuat indeksli",
    "all-MiniLM-L6-v2 embedding (yerel, sıfır maliyet)",
    "Anlam bazlı arama — anahtar kelime değil",
    "Yeni PDF eklemek: klasöre koy → yeniden indeksle",
  ], 0.7, 2.0, 5.4, 4.8, { fontSize: 13 });

  sld.addShape(prs.ShapeType.rect, {
    x: 6.9, y: 1.4, w: 5.9, h: 5.7,
    fill: { color: LGRAY }, line: { color: GOLD, width: 1.5 },
  });
  sld.addText("yargi-mcp — Canlı Karar Erişimi", {
    x: 6.9, y: 1.4, w: 5.9, h: 0.5,
    align: "center", fontSize: 15, bold: true,
    color: NAVY, fontFace: "Calibri",
  });
  bodyText(sld, [
    "Yargıtay, Danıştay, UYAP Emsal",
    "Her sorgu için gerçek zamanlı arama",
    "Esas/karar no ile doğrudan erişim",
    "Geçerlilik analizi: karar bozulmuş mu?",
    "Python-driven emsal: LLM değil, kod ulaşır",
  ], 7.1, 2.0, 5.5, 4.8, { fontSize: 13, color: DGRAY });

  sld.addShape(prs.ShapeType.rect, {
    x: 6.6, y: 1.4, w: 0.05, h: 5.7,
    fill: { color: GOLD }, line: { color: GOLD },
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 5 — KVKK & HUKUKİ UYUM
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "Hukuki Uyum: KVKK, Avukatlık Kanunu, Etik", 0.4, true);

  const items = [
    ["KVKK Otomatik Anonimleştirme",
     "Her dava metni işlenmeden önce: IBAN · TC Kimlik · Telefon · E-posta · Plaka\n" +
     "sırayla maskelenir. [LABEL_01] formatı — geri dönüşümsüz."],
    ["Avukatlık K. md. 35 Uyarısı",
     "Her çıktıda zorunlu disclaimer:\n" +
     "\"Bu taslak hukuki tavsiye değildir; avukat denetimi zorunludur.\""],
    ["Onboarding Sihirbazı",
     "İlk girişte 3 adımlı KVKK aydınlatma wizardı.\n" +
     "Footer'dan her zaman erişilebilir."],
    ["Tier Bazlı Erişim Kontrolü",
     "Aylık kullanım limiti · JWT auth · Paddle HMAC-SHA256 webhook.\n" +
     "Veri PostgreSQL'de — bulut AI servisine ham metin gönderilmez."],
  ];

  items.forEach(([title, desc], i) => {
    const y = 1.4 + i * 1.42;
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y, w: 12.3, h: 1.28,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1 },
      rectRadius: 0.07,
    });
    sld.addShape(prs.ShapeType.rect, {
      x: 0.5, y, w: 0.18, h: 1.28,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(title, {
      x: 0.85, y: y + 0.1, w: 11.7, h: 0.38,
      fontSize: 14, bold: true, color: GOLD_L, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: 0.85, y: y + 0.48, w: 11.7, h: 0.7,
      fontSize: 12, color: LGRAY, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 6 — 5 MODÜL
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "5 Temel Modül");

  const modules = [
    { n: "01", t: "Dilekçe\nOluşturucu",   d: "6 alan form → 4 fazlı adversarial\npipeline → Hukuki Dossier" },
    { n: "02", t: "İçtihat\nArama",         d: "Yargıtay/Danıştay/UYAP\nGerçek zamanlı + filtreleme" },
    { n: "03", t: "Dava\nKasası",           d: "PDF yönetimi · RAG sohbet\nRisk tablosu · Kronoloji" },
    { n: "04", t: "Hukuki\nAsistan",        d: "Mevzuat bazlı serbest\nsoru-cevap (ChromaDB)" },
    { n: "05", t: "Dava\nEkonomisi",        d: "Faiz · Kıdem · Harç\nZamanaşımı alarmı · .ics" },
  ];

  modules.forEach((m, i) => {
    const x = 0.4 + i * 2.52;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y: 1.4, w: 2.3, h: 5.7,
      fill: { color: i === 0 ? NAVY : LGRAY },
      line: { color: i === 0 ? GOLD : NAVY, width: i === 0 ? 2 : 1 },
      rectRadius: 0.1,
    });
    sld.addText(m.n, {
      x, y: 1.55, w: 2.3, h: 0.55,
      align: "center", fontSize: 24, bold: true,
      color: i === 0 ? GOLD : MGRAY, fontFace: "Calibri",
    });
    sld.addText(m.t, {
      x, y: 2.2, w: 2.3, h: 0.9,
      align: "center", fontSize: 14, bold: true,
      color: i === 0 ? WHITE : NAVY, fontFace: "Calibri",
    });
    sld.addShape(prs.ShapeType.rect, {
      x: x + 0.5, y: 3.2, w: 1.3, h: 0.04,
      fill: { color: i === 0 ? GOLD : NAVY },
      line: { color: i === 0 ? GOLD : NAVY },
    });
    sld.addText(m.d, {
      x: x + 0.1, y: 3.4, w: 2.1, h: 3.4,
      align: "center", valign: "top",
      fontSize: 11, color: i === 0 ? LGRAY : DGRAY,
      fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 7 — DİLEKÇE OLUŞTURUCU DETAY
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Dilekçe Oluşturucu — Adversarial Pipeline Detayı");

  const phases = [
    ["Faz 1 · Routing",    "İki aşamalı dal tespiti:\nBaş Hakim → dal\nAlt Hakim → alt dal\nYAML hiyerarşi — kodsuz genişletilebilir"],
    ["Faz 2 · Yargılama",  "İlk Derece Hakim + 2 Avukat\nChromaDB + yargi-mcp araçlı\nKarşı görüşler sistematik üretilir"],
    ["Faz 3 · İnceleme",   "Alt Hakim değerlendirme:\nONAYLA → Faz 4'e\nBOZ → Yargılama tekrar\n(max 2 kez)"],
    ["Faz 4 · Nihai",      "Baş Hakim taslak\nAnti-Hakim itiraz\nKilitli final hüküm"],
  ];

  phases.forEach(([title, desc], i) => {
    const x = 0.4 + i * 3.15;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y: 1.4, w: 2.9, h: 5.7,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 },
      rectRadius: 0.08,
    });
    sld.addShape(prs.ShapeType.rect, {
      x, y: 1.4, w: 2.9, h: 0.7,
      fill: { color: NAVY }, line: { color: NAVY },
    });
    sld.addText(title, {
      x, y: 1.4, w: 2.9, h: 0.7,
      align: "center", valign: "middle",
      fontSize: 13, bold: true, color: GOLD,
      fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.15, y: 2.2, w: 2.6, h: 4.7,
      fontSize: 12, color: DGRAY,
      fontFace: "Calibri", valign: "top",
    });
  });

  sld.addText("Çıktı formatları: PDF · DOCX · UDF (UYAP)", {
    x: 0.5, y: 7.1, w: 12.3, h: 0.3,
    align: "center", fontSize: 12,
    color: MGRAY, fontFace: "Calibri",
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 8 — İÇTİHAT ARAMA
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "İçtihat Arama — Lexpera'ya Karşı Rekabet Avantajı", 0.4, true);

  const features = [
    ["Esas/Karar No Araması",      "Doğrudan numara ile nokta atışı — olay anlatmak gerekmez"],
    ["Hiyerarşik Filtreler",       "Mahkeme türü · Daire · Tarih aralığı birleştirilebilir"],
    ["Tıklanabilir Mevzuat",       "TMK m.2 gibi atıflar tıklanınca o madde açılır"],
    ["Dipnot Sistemi",             "Her cümleye kaynak linki → halüsinasyon kanıtlanabilir değil, kanıtlanmış"],
    ["Geçerlilik Analizi",         "Emsal karar üst mahkemece bozulmuş mu? Otomatik bayrak"],
    ["Toplu Sorgu",                "50'ye kadar esas no aynı anda → CSV export, SSE ilerleme"],
  ];

  features.forEach(([title, desc], i) => {
    const row = Math.floor(i / 2);
    const col = i % 2;
    const x = 0.5 + col * 6.4;
    const y = 1.45 + row * 1.85;

    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 6.0, h: 1.65,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1 },
      rectRadius: 0.07,
    });
    sld.addShape(prs.ShapeType.rect, {
      x, y, w: 0.15, h: 1.65,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(title, {
      x: x + 0.3, y: y + 0.12, w: 5.5, h: 0.4,
      fontSize: 14, bold: true, color: GOLD_L, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.3, y: y + 0.55, w: 5.5, h: 0.9,
      fontSize: 12, color: LGRAY, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 9 — DAVA KASASI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Dava Kasası — Büronuzun Dijital Arşivi");

  sld.addText(
    "Tek bir davaya ait onlarca PDF'i indeksleyin, sorgulayın, karşılaştırın.",
    { x: 0.5, y: 1.35, w: 12.3, h: 0.4, fontSize: 14, color: MGRAY, fontFace: "Calibri" }
  );

  const items = [
    ["Belgeyle Soru-Cevap",     "Bilirkişi raporundaki kusur oranı nedir?\n→ ChromaDB RAG, saniye içinde"],
    ["Risk Tablosu",            "Dosyadan tutarsızlık ve riskleri çıkar\n→ Sıralanabilir, filtreli"],
    ["Otomatik Kronoloji",      "Tüm belgelerden olay zaman çizelgesi\n→ Davanın omurgasını kurar"],
    ["Karşı Taraf Analizi",     "Karşı dilekçedeki zayıf noktaları tespit\n→ İtiraz taslakları üretir"],
    ["Tanık Sorgulama",         "Stratejik soru grupları + itiraz cevapları\n→ Duruşma hazırlığı"],
    ["Sözleşme Risk Analizi",   "Tek taraflı cezai şartlar, aleyhe maddeler\n→ Madde madde işaretlenir"],
  ];

  items.forEach(([title, desc], i) => {
    const col = i % 3;
    const row = Math.floor(i / 3);
    const x = 0.4 + col * 4.3;
    const y = 1.85 + row * 2.7;

    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 4.0, h: 2.45,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 },
      rectRadius: 0.08,
    });
    sld.addText(title, {
      x: x + 0.15, y: y + 0.12, w: 3.7, h: 0.45,
      fontSize: 13, bold: true, color: NAVY, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.15, y: y + 0.6, w: 3.7, h: 1.7,
      fontSize: 11.5, color: DGRAY, fontFace: "Calibri", valign: "top",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 10 — MİMARİ
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "Teknik Mimari", 0.4, true);

  // Sol kolon — Backend
  sld.addText("Backend", {
    x: 0.5, y: 1.35, w: 5.5, h: 0.4,
    fontSize: 16, bold: true, color: GOLD, fontFace: "Calibri",
  });
  const backend = [
    "FastAPI + ARQ + Redis job queue",
    "CrewAI çok-ajan framework",
    "Together AI Llama-3.3-70B (serverless)",
    "ChromaDB vektör tabanı (yerel)",
    "yargi-mcp STDIO entegrasyonu",
    "PostgreSQL — kullanıcı + abonelik DB",
  ];
  bodyText(sld, backend, 0.5, 1.8, 5.5, 4.5, { color: LGRAY, fontSize: 13 });

  // Orta — ayraç
  sld.addShape(prs.ShapeType.rect, {
    x: 6.4, y: 1.3, w: 0.05, h: 5.8,
    fill: { color: GOLD }, line: { color: GOLD },
  });

  // Sağ kolon — Frontend & Platform
  sld.addText("Frontend & Platform", {
    x: 6.7, y: 1.35, w: 6.0, h: 0.4,
    fontSize: 16, bold: true, color: GOLD, fontFace: "Calibri",
  });
  const frontend = [
    "Tauri v2 + React 19 + Tailwind v4 (Desktop)",
    "Windows .msi + NSIS installer",
    "Flutter 3 (iOS + Android)",
    "Docker + Nginx + SSL (VPS — api.jussi.tr)",
    "Paddle webhook + JWT auth",
    "UYAP Chrome Extension (Manifest V3)",
  ];
  bodyText(sld, frontend, 6.7, 1.8, 6.0, 4.5, { color: LGRAY, fontSize: 13 });

  sld.addText("LLM Stratejisi: Yalnızca Together AI serverless — tam maliyet kontrolü · sıfır vendor lock-in", {
    x: 0.5, y: 7.05, w: 12.3, h: 0.35,
    align: "center", fontSize: 11, color: GOLD_L, fontFace: "Calibri",
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 11 — HEDEF KULLANICI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Hedef Kullanıcı — \"Emre\"");

  // Sol — persona
  sld.addShape(prs.ShapeType.roundRect, {
    x: 0.5, y: 1.4, w: 5.5, h: 5.7,
    fill: { color: NAVY }, line: { color: NAVY },
    rectRadius: 0.1,
  });

  const persona = [
    "Solo avukat, 34 yaşında, Ankara",
    "İş ve Ticaret Hukuku",
    "Aylık 40-60 dava dosyası",
    "Lexpera: ~3.000 TRY/ay",
    "ChatGPT Plus: ~1.050 TRY/ay",
    "Toplam: ~4.050 TRY/ay",
  ];

  sld.addText("Persona", {
    x: 0.5, y: 1.4, w: 5.5, h: 0.55,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: GOLD, fontFace: "Calibri",
  });

  persona.forEach((item, i) => {
    sld.addText(item, {
      x: 0.8, y: 2.1 + i * 0.72, w: 4.9, h: 0.55,
      fontSize: 13.5, color: i < 3 ? WHITE : GOLD_L,
      fontFace: "Calibri", bold: i >= 3,
    });
  });

  // Sağ — değer önerisi
  sld.addText("Jussi ile:", {
    x: 6.5, y: 1.5, w: 6.3, h: 0.5,
    fontSize: 18, bold: true, color: NAVY, fontFace: "Calibri",
  });

  const value = [
    ["Solo Pro", "1.500 TRY/ay", "2.550 TRY tasarruf"],
    ["Büro Standard", "4.500 TRY/ay", "300 dava/ay limit"],
    ["Büro Pro", "6.000 TRY/ay", "Sınırsız + tam özellik"],
  ];

  value.forEach(([tier, price, note], i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: 6.5, y: 2.1 + i * 1.6, w: 6.3, h: 1.4,
      fill: { color: i === 0 ? LGRAY : WHITE },
      line: { color: i === 0 ? GOLD : NAVY, width: i === 0 ? 2 : 1 },
      rectRadius: 0.08,
    });
    sld.addText(tier, {
      x: 6.7, y: 2.2 + i * 1.6, w: 3, h: 0.45,
      fontSize: 15, bold: true, color: NAVY, fontFace: "Calibri",
    });
    sld.addText(price, {
      x: 6.7, y: 2.65 + i * 1.6, w: 3, h: 0.45,
      fontSize: 20, bold: true, color: i === 0 ? GOLD : NAVY,
      fontFace: "Calibri",
    });
    sld.addText(note, {
      x: 9.9, y: 2.35 + i * 1.6, w: 2.7, h: 0.75,
      align: "right", fontSize: 12, color: MGRAY,
      fontFace: "Calibri",
    });
  });

  sld.addText("Stajyer tieri ücretsiz — 5 dava/ay · Gerçek dava ile deneme imkânı", {
    x: 6.5, y: 7.0, w: 6.3, h: 0.35,
    fontSize: 11, color: MGRAY, fontFace: "Calibri",
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 12 — PLATFORM EKOSİSTEMİ
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "Platform Ekosistemi", 0.4, true);

  const platforms = [
    { t: "Web API",         d: "api.jussi.tr\nFastAPI · Docker · SSL\nHer cihazdan erişim", icon: "🌐" },
    { t: "Masaüstü",        d: "Windows .msi\nTauri v2 + React 19\nOffline-first çalışır", icon: "🖥️" },
    { t: "Mobil",           d: "iOS + Android\nFlutter 3\nFCM push bildirim", icon: "📱" },
    { t: "UYAP Extension",  d: "Chrome Manifest V3\nUYAP'tan tek tıkla aktar\nOtomatik form doldurma", icon: "🔌" },
  ];

  platforms.forEach((p, i) => {
    const x = 0.5 + i * 3.1;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y: 1.5, w: 2.8, h: 5.6,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1.5 },
      rectRadius: 0.1,
    });
    sld.addText(p.icon, {
      x, y: 1.7, w: 2.8, h: 0.8,
      align: "center", fontSize: 32, fontFace: "Calibri",
    });
    sld.addText(p.t, {
      x, y: 2.6, w: 2.8, h: 0.5,
      align: "center", fontSize: 15, bold: true,
      color: GOLD, fontFace: "Calibri",
    });
    sld.addShape(prs.ShapeType.rect, {
      x: x + 0.6, y: 3.2, w: 1.6, h: 0.04,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(p.d, {
      x: x + 0.1, y: 3.35, w: 2.6, h: 3.5,
      align: "center", valign: "top",
      fontSize: 12, color: LGRAY,
      fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 13 — RAKAMLAR
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Mevcut Durum — Temel Rakamlar");

  const stats = [
    ["64/64",   "Backend testi\ngeçti"],
    ["10/10",   "Flutter\nbirim testi"],
    ["1.311",   "Mevzuat\nsayfası indeksli"],
    ["5.472",   "ChromaDB\nchunk"],
    ["42",      "Chrome Ext.\ntest senaryosu"],
    ["5 Aşama", "Master Plan\nv3 yol haritası"],
  ];

  stats.forEach((s, i) => {
    const col = i % 3;
    const row = Math.floor(i / 3);
    statCard(sld, s[0], s[1], 0.5 + col * 4.15, 1.5 + row * 2.7);
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 14 — YOL HARİTASI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "5 Aşamalı Yol Haritası", 0.4, true);

  const phases = [
    { n: "Aşama 0", t: "Bug Fix &\nStack Migration", status: "✅", color: GOLD },
    { n: "Aşama 1", t: "VPS Deployment\n& İlk Kullanıcı", status: "✅", color: GOLD },
    { n: "Aşama 2", t: "Tauri Desktop\nShell", status: "✅", color: GOLD },
    { n: "Aşama 3", t: "4 Modül\nEkleme", status: "✅", color: GOLD },
    { n: "Aşama 4", t: "Abonelik\n& Production Auth", status: "✅", color: GOLD },
    { n: "Aşama 5", t: "Hukuki Uyum\n& Lansman", status: "🔄", color: GOLD_L },
  ];

  phases.forEach((p, i) => {
    const x = 0.4 + (i % 3) * 4.2;
    const y = 1.5 + Math.floor(i / 3) * 2.9;

    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 3.9, h: 2.5,
      fill: { color: DGRAY },
      line: { color: p.status === "✅" ? GOLD : GOLD_L, width: p.status === "✅" ? 2 : 1 },
      rectRadius: 0.09,
    });
    sld.addText(p.status + "  " + p.n, {
      x: x + 0.15, y: y + 0.15, w: 3.6, h: 0.45,
      fontSize: 13, bold: true, color: p.color, fontFace: "Calibri",
    });
    sld.addText(p.t, {
      x: x + 0.15, y: y + 0.65, w: 3.6, h: 1.65,
      fontSize: 13, color: LGRAY, fontFace: "Calibri", valign: "top",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 15 — YAPAY ZEKÂ'NIN SINIRI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Yapay Zekânın Sınırı: Avukat Neden Hâlâ Merkezde?");

  sld.addText(
    "Jussi bir avukat rakibi değil — avukat çarpanıdır.",
    { x: 0.5, y: 1.35, w: 12.3, h: 0.5, fontSize: 16, bold: true, color: NAVY, fontFace: "Calibri" }
  );

  const left = [
    "Araştırma & taslak otomasyonu",
    "İçtihat tarama (saniyeler içinde)",
    "Rutin hesaplamalar (faiz, harç)",
    "Belge indeksleme & sorgulama",
    "KVKK anonimleştirme",
  ];
  const right = [
    "Hukuki strateji kararı",
    "Müvekkil güveni & ilişkisi",
    "Mahkeme savunuculuğu",
    "Etik takdir & mesleki sorumluluk",
    "Nihai imza & hukuki sorumluluk",
  ];

  sld.addShape(prs.ShapeType.roundRect, {
    x: 0.5, y: 1.95, w: 5.8, h: 5.1,
    fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.08,
  });
  sld.addText("Jussi Üstlenir", {
    x: 0.5, y: 1.95, w: 5.8, h: 0.5,
    align: "center", fontSize: 14, bold: true, color: NAVY, fontFace: "Calibri",
  });
  bodyText(sld, left, 0.7, 2.55, 5.4, 4.3, { fontSize: 13 });

  sld.addShape(prs.ShapeType.roundRect, {
    x: 7.0, y: 1.95, w: 5.8, h: 5.1,
    fill: { color: NAVY }, line: { color: GOLD, width: 2 }, rectRadius: 0.08,
  });
  sld.addText("Avukat Karar Verir", {
    x: 7.0, y: 1.95, w: 5.8, h: 0.5,
    align: "center", fontSize: 14, bold: true, color: GOLD, fontFace: "Calibri",
  });
  bodyText(sld, right, 7.2, 2.55, 5.4, 4.3, { fontSize: 13, color: LGRAY });

  sld.addShape(prs.ShapeType.leftRightArrow, {
    x: 6.0, y: 3.8, w: 0.9, h: 0.9,
    fill: { color: GOLD }, line: { color: GOLD },
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 16 — AKADEMİK BOYUT
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });
  titleBox(sld, "Akademik & Araştırma Boyutu", 0.4, true);

  const topics = [
    ["Adversarial Hukuki Akıl Yürütme",
     "Çok-ajan adversarial mimari, insan tartışma sürecini taklit eder.\n" +
     "\"Anti-Hakim\" konsepti: zıt pozisyon zorunluluğu → kalite güvencesi."],
    ["Hallucination Azaltma — Türkçe Hukukta",
     "RAG + gerçek karar erişimi kombinasyonu.\n" +
     "Python-driven emsal: LLM çıktısı değil, doğrulanmış kaynak."],
    ["Otomatik Mevzuat Yönlendirme",
     "YAML hiyerarşi + iki aşamalı LLM routing → dal + alt dal tespiti.\n" +
     "Yeni hukuk dalı: yalnızca YAML düzenleme, sıfır Python değişikliği."],
    ["KVKK Uyumlu AI Boru Hattı",
     "Regex tabanlı PII maskesi: 5 tip, sıralı, geri dönüşümsüz.\n" +
     "Ham metin hiçbir üçüncü taraf servise ulaşmaz."],
  ];

  topics.forEach(([title, desc], i) => {
    const y = 1.5 + i * 1.45;
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y, w: 12.3, h: 1.3,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1 }, rectRadius: 0.07,
    });
    sld.addShape(prs.ShapeType.rect, {
      x: 0.5, y, w: 0.18, h: 1.3,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(title, {
      x: 0.85, y: y + 0.08, w: 11.7, h: 0.4,
      fontSize: 14, bold: true, color: GOLD_L, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: 0.85, y: y + 0.5, w: 11.7, h: 0.68,
      fontSize: 12, color: LGRAY, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 17 — AÇIK SORULAR
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Açık Sorular & Tartışma Noktaları");

  const questions = [
    "Adversarial ajan yapısı gerçekten hukuki kaliteyi artırıyor mu?\n→ Kontrollü deney tasarımı nasıl olmalı?",
    "\"Anti-Hakim\" itirazı ne ölçüde insan hakem sürecini taklit ediyor?\n→ Bilişsel fark analizi gerekli mi?",
    "Türk mahkeme kararlarında RAG hassasiyeti yeterli mi?\n→ Domain-specific fine-tuning alternatifi?",
    "Avukatlık meslek kuralları kapsamında üretilen dilekçe taslağının hukuki statüsü nedir?\n→ Sorumluluk sınırı nerede?",
  ];

  questions.forEach((q, i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y: 1.4 + i * 1.5, w: 12.3, h: 1.35,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.08,
    });
    sld.addText(`${i + 1}`, {
      x: 0.5, y: 1.4 + i * 1.5, w: 0.75, h: 1.35,
      align: "center", valign: "middle",
      fontSize: 22, bold: true, color: GOLD, fontFace: "Calibri",
    });
    sld.addText(q, {
      x: 1.35, y: 1.5 + i * 1.5, w: 11.2, h: 1.15,
      fontSize: 13, color: DGRAY, fontFace: "Calibri", valign: "middle",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 18 — KAPANIŞ
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide({ dark: true });

  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 0, w: 0.22, h: 7.5,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 6.8, w: 13.33, h: 0.7,
    fill: { color: DGRAY }, line: { color: DGRAY },
  });

  sld.addText("Jussi", {
    x: 0.6, y: 1.5, w: 9, h: 1.2,
    fontSize: 56, bold: true, color: GOLD, fontFace: "Calibri",
  });
  sld.addText("Türk hukukçusunun yapay zekâ ortağı.", {
    x: 0.6, y: 2.8, w: 10, h: 0.7,
    fontSize: 22, color: WHITE, fontFace: "Calibri",
  });
  sld.addText(
    "Tek bir yapay zekâ değil —\nbirbirine itiraz eden, KVKK'ya uygun, gerçek içtihata dayanan\nbir hukuki akıl yürütme sistemi.",
    {
      x: 0.6, y: 3.65, w: 10, h: 1.4,
      fontSize: 15, color: LGRAY, fontFace: "Calibri",
    }
  );

  sld.addText("api.jussi.tr", {
    x: 0.6, y: 5.3, w: 5, h: 0.45,
    fontSize: 16, bold: true, color: GOLD, fontFace: "Calibri",
  });
  sld.addText("Bu taslak hukuki tavsiye değildir; avukat denetimi zorunludur.", {
    x: 0.6, y: 6.85, w: 12, h: 0.35,
    fontSize: 10, color: MGRAY, fontFace: "Calibri",
  });
}

// ── KAYDET ──────────────────────────────────────────────────────────────────
await prs.writeFile({ fileName: "jussi-sunum.pptx" });
console.log("✅  jussi-sunum.pptx oluşturuldu.");
