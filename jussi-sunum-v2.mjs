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
const RED    = "C0392B";
const GREEN  = "1E7E34";

prs.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in

// ── YARDIMCI ─────────────────────────────────────────────────────────────────
function addSlide(dark = false) {
  const sld = prs.addSlide();
  sld.background = { color: dark ? NAVY : WHITE };
  return sld;
}

/** Slide title — 40pt bold, altın vurgu çizgisi YOK (AI slop) */
function titleBox(sld, text, dark = false) {
  sld.addText(text, {
    x: 0.5, y: 0.28, w: 12.3, h: 0.75,
    fontSize: 40, bold: true,
    color: dark ? GOLD : NAVY,
    fontFace: "Calibri",
    valign: "middle",
  });
  // İnce sol border — accent, çizgi değil
  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: 1.12, w: 12.3, h: 0.025,
    fill: { color: dark ? DGRAY : LGRAY },
    line: { color: dark ? DGRAY : LGRAY },
  });
}

function footnote(sld, text, dark = false) {
  sld.addText(text, {
    x: 0.5, y: 7.25, w: 12.3, h: 0.2,
    fontSize: 8, italic: true,
    color: dark ? MGRAY : MGRAY,
    fontFace: "Calibri",
  });
}

function statCard(sld, number, label, x, y, dark = false) {
  sld.addShape(prs.ShapeType.roundRect, {
    x, y, w: 2.9, h: 1.6,
    fill: { color: dark ? DGRAY : LGRAY },
    line: { color: dark ? GOLD : NAVY, width: 1.5 },
    rectRadius: 0.1,
  });
  sld.addText(number, {
    x, y: y + 0.12, w: 2.9, h: 0.82,
    align: "center", fontSize: 40, bold: true,
    color: GOLD, fontFace: "Calibri",
  });
  sld.addText(label, {
    x, y: y + 0.95, w: 2.9, h: 0.55,
    align: "center", fontSize: 11,
    color: dark ? LGRAY : MGRAY, fontFace: "Calibri",
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 1 — KAPAK
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);

  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 0, w: 0.22, h: 7.5,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 9.5, y: 0, w: 3.83, h: 7.5,
    fill: { color: DGRAY }, line: { color: DGRAY },
  });

  sld.addText("JUSSI", {
    x: 0.6, y: 1.5, w: 8.5, h: 1.6,
    fontSize: 80, bold: true, color: GOLD, fontFace: "Calibri",
  });
  sld.addText("Türk Hukukunun Otonom Yapay Zekâ Danışmanı", {
    x: 0.6, y: 3.2, w: 8.5, h: 0.65,
    fontSize: 21, color: LGRAY, fontFace: "Calibri",
  });
  sld.addText("Adversarial Çok-Ajan Mimari  ·  ChromaDB RAG  ·  yargi-mcp  ·  KVKK Uyumlu", {
    x: 0.6, y: 3.95, w: 8.5, h: 0.4,
    fontSize: 12, color: GOLD_L, fontFace: "Calibri",
  });
  sld.addText("Mayıs 2026", {
    x: 0.6, y: 4.55, w: 4, h: 0.38,
    fontSize: 13, color: MGRAY, fontFace: "Calibri",
  });

  const features = [
    "01  Dilekçe Oluşturucu",
    "02  İçtihat Arama",
    "03  Dava Kasası",
    "04  Hukuki Asistan",
    "05  Dava Ekonomisi",
  ];
  features.forEach((f, i) => {
    const isFirst = i === 0;
    sld.addText(f, {
      x: 9.65, y: 1.8 + i * 0.72, w: 3.4, h: 0.6,
      fontSize: 14, color: isFirst ? GOLD : LGRAY,
      bold: isFirst, fontFace: "Calibri",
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
    ["Bilgi Yükü",        "Yargıtay kararları her yıl on binlerce sayfayla büyüyor; avukat başına\ndüşen araştırma süresi kritik sınırı aştı."],
    ["Maliyet Barikatı",  "Lexpera ~3.000–5.000 TRY/ay; küçük büro ve adaylar için\nerişilmez. ChatGPT ek ~1.050 TRY/ay."],
    ["Halüsinasyon Riski","Genel amaçlı LLM'ler Türk mevzuatını uydurur; hatalı atıf\navukat sorumluluğuna yol açar."],
    ["KVKK Endişesi",     "Dava dosyaları üçüncü taraf AI servislerine gönderilemez;\nveri anonimleştirme manuel ve hataya açık."],
  ];

  problems.forEach(([title, desc], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.5 + col * 6.4, y = 1.4 + row * 2.55;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 6.0, h: 2.3,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.08,
    });
    sld.addShape(prs.ShapeType.rect, {
      x, y, w: 0.18, h: 2.3,
      fill: { color: NAVY }, line: { color: NAVY },
    });
    sld.addText(title, {
      x: x + 0.3, y: y + 0.15, w: 5.5, h: 0.45,
      fontSize: 16, bold: true, color: NAVY, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.3, y: y + 0.65, w: 5.5, h: 1.45,
      fontSize: 13, color: DGRAY, fontFace: "Calibri", valign: "top",
    });
  });

  footnote(sld, "Kaynak: Türkiye Barolar Birliği 2024 raporu; piyasa fiyat araştırması Mayıs 2026.");
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 3 — ÇÖZÜM
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);
  titleBox(sld, "Çözüm: Adversarial Çok-Ajan Hukuki Akıl Yürütme", true);

  sld.addText(
    "Tek bir yapay zekâ değil — birbirine itiraz eden beş ajan. İnsan hukuk sürecini taklit eden sistematik doğrulama döngüsü.",
    { x: 0.5, y: 1.2, w: 12.3, h: 0.45, fontSize: 14, color: LGRAY, fontFace: "Calibri" }
  );

  const steps = [
    { label: "Baş Hakim\nDal Tespiti", x: 0.35 },
    { label: "Alt Hakim\nAlt Dal", x: 2.8 },
    { label: "Yargılama\n2 Avukat + Hakim", x: 5.25 },
    { label: "İnceleme\nOnayla / Boz", x: 7.7 },
    { label: "Nihai\nAnti-Hakim", x: 10.15 },
  ];
  steps.forEach((s, i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: s.x, y: 1.85, w: 2.3, h: 1.4,
      fill: { color: i === 2 ? GOLD : DGRAY },
      line: { color: GOLD, width: i === 2 ? 2 : 1 }, rectRadius: 0.08,
    });
    sld.addText(s.label, {
      x: s.x, y: 1.85, w: 2.3, h: 1.4,
      align: "center", valign: "middle",
      fontSize: 12, bold: i === 2,
      color: i === 2 ? NAVY : WHITE, fontFace: "Calibri",
    });
    if (i < steps.length - 1) {
      sld.addShape(prs.ShapeType.rightArrow, {
        x: s.x + 2.35, y: 2.28, w: 0.42, h: 0.55,
        fill: { color: GOLD_L }, line: { color: GOLD_L },
      });
    }
  });

  sld.addShape(prs.ShapeType.bentArrow, {
    x: 7.45, y: 3.35, w: 2.85, h: 0.85,
    fill: { color: MGRAY }, line: { color: MGRAY },
  });
  sld.addText("↺ BOZ döngüsü (max 2 kez)", {
    x: 4.8, y: 3.4, w: 5.5, h: 0.35,
    align: "center", fontSize: 11, color: GOLD_L, fontFace: "Calibri",
  });

  // Hukuki Dossier çıktısı
  sld.addShape(prs.ShapeType.downArrow, {
    x: 6.2, y: 3.82, w: 0.6, h: 0.5,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addShape(prs.ShapeType.roundRect, {
    x: 2.3, y: 4.42, w: 8.7, h: 1.2,
    fill: { color: DGRAY }, line: { color: GOLD, width: 2 }, rectRadius: 0.08,
  });
  sld.addText([
    { text: "4 Bölümlü Hukuki Dossier:  ", options: { bold: false, color: LGRAY } },
    { text: "Hukuki Analiz", options: { bold: true, color: GOLD } },
    { text: "  ·  ", options: { color: LGRAY } },
    { text: "Dilekçe Taslağı", options: { bold: true, color: GOLD } },
    { text: "  ·  ", options: { color: LGRAY } },
    { text: "Dava Stratejisi", options: { bold: true, color: GOLD } },
    { text: "  ·  ", options: { color: LGRAY } },
    { text: "Emsal Kararlar", options: { bold: true, color: GOLD } },
  ], { x: 2.3, y: 4.42, w: 8.7, h: 1.2, align: "center", valign: "middle", fontSize: 15, fontFace: "Calibri" });

  // RAG + MCP bilgisi
  const tools = ["ChromaDB RAG — 1.311 sayfa mevzuat", "yargi-mcp — Canlı Yargıtay/UYAP kararları"];
  tools.forEach((t, i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5 + i * 6.7, y: 5.85, w: 6.2, h: 0.55,
      fill: { color: NAVY }, line: { color: MGRAY, width: 1 }, rectRadius: 0.05,
    });
    sld.addText("✓  " + t, {
      x: 0.5 + i * 6.7, y: 5.85, w: 6.2, h: 0.55,
      align: "center", valign: "middle", fontSize: 12, color: GOLD_L, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 4 — KVKK & HUKUKİ UYUM
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);
  titleBox(sld, "Hukuki Uyum: KVKK, Avukatlık Kanunu, Etik", true);

  const items = [
    ["KVKK Otomatik Anonimleştirme",
     "Her dava metni işlenmeden önce sıralı PII maskesi uygulanır: IBAN · TC Kimlik · Telefon · E-posta · Plaka\n[LABEL_01] formatında — geri dönüşümsüz, doğrulanabilir."],
    ["Avukatlık K. md. 35 Uyarısı",
     "Her çıktıda zorunlu yasal uyarı: \"Bu taslak hukuki tavsiye değildir; avukat denetimi zorunludur.\"\nPDF, DOCX ve frontend'de sabit görünür."],
    ["Şeffaf Onboarding Wizardı",
     "İlk girişte 3 adımlı KVKK aydınlatma akışı. Footer'dan her zaman erişilebilir.\nAvukatlık K. md. 35 uyarısı onboarding'in ayrılmaz parçası."],
    ["Katmanlı Erişim & Veri Güvenliği",
     "JWT auth · Aylık kullanım limiti · Paddle HMAC-SHA256 webhook imzası.\nHam metin hiçbir üçüncü taraf bulut AI servisine iletilmez — tüm LLM çağrıları Together AI serverless."],
  ];

  items.forEach(([title, desc], i) => {
    const y = 1.35 + i * 1.48;
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y, w: 12.3, h: 1.33,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1 }, rectRadius: 0.07,
    });
    sld.addShape(prs.ShapeType.rect, {
      x: 0.5, y, w: 0.2, h: 1.33,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(title, {
      x: 0.85, y: y + 0.1, w: 11.7, h: 0.4,
      fontSize: 15, bold: true, color: GOLD_L, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: 0.85, y: y + 0.52, w: 11.7, h: 0.73,
      fontSize: 12, color: LGRAY, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 5 — 5 MODÜL
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "5 Temel Modül");

  const modules = [
    { n: "01", t: "Dilekçe\nOluşturucu",  d: "6 alan form → adversarial\npipeline → Hukuki Dossier\n\nPDF · DOCX · UDF (UYAP)" },
    { n: "02", t: "İçtihat\nArama",        d: "Yargıtay / Danıştay / UYAP\nGerçek zamanlı + filtreler\n\nDipnot & halüsinasyon filtresi" },
    { n: "03", t: "Dava\nKasası",          d: "PDF yönetimi + RAG sohbet\nRisk tablosu · Kronoloji\n\nKarşı taraf & tanık analizi" },
    { n: "04", t: "Hukuki\nAsistan",       d: "ChromaDB RAG + Llama\nSerbest soru-cevap\n\nMevzuat bazlı kaynaklı yanıt" },
    { n: "05", t: "Dava\nEkonomisi",       d: "Faiz · Kıdem · Harç hesaplama\nZamanaşımı alarmı + .ics\n\nTR↔EN hukuki tercüme" },
  ];

  modules.forEach((m, i) => {
    const x = 0.38 + i * 2.52;
    const isFirst = i === 0;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y: 1.35, w: 2.32, h: 5.95,
      fill: { color: isFirst ? NAVY : LGRAY },
      line: { color: isFirst ? GOLD : NAVY, width: isFirst ? 2 : 1 }, rectRadius: 0.1,
    });
    sld.addText(m.n, {
      x, y: 1.5, w: 2.32, h: 0.55,
      align: "center", fontSize: 26, bold: true,
      color: isFirst ? GOLD : MGRAY, fontFace: "Calibri",
    });
    sld.addText(m.t, {
      x, y: 2.12, w: 2.32, h: 0.9,
      align: "center", fontSize: 15, bold: true,
      color: isFirst ? WHITE : NAVY, fontFace: "Calibri",
    });
    sld.addShape(prs.ShapeType.rect, {
      x: x + 0.5, y: 3.1, w: 1.32, h: 0.04,
      fill: { color: isFirst ? GOLD : NAVY }, line: { color: isFirst ? GOLD : NAVY },
    });
    sld.addText(m.d, {
      x: x + 0.1, y: 3.22, w: 2.12, h: 3.9,
      align: "center", valign: "top",
      fontSize: 11, color: isFirst ? LGRAY : DGRAY,
      fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 6 — ADVERSARİAL PIPELINE DETAY
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Dilekçe Oluşturucu — Adversarial Pipeline Detayı");

  const phases = [
    ["Faz 1\nRouting",     "✓  İki aşamalı dal tespiti\n✓  Baş Hakim → dal\n✓  Alt Hakim → alt dal\n✓  YAML config — kodsuz\n    genişletilebilir"],
    ["Faz 2\nYargılama",   "✓  İlk Derece Hakim\n✓  Avukat A (davacı)\n✓  Avukat B (davalı)\n✓  ChromaDB araçlı\n✓  yargi-mcp araçlı"],
    ["Faz 3\nİnceleme",    "✓  Alt Hakim değerlendirir\n\nONAYLA → Faz 4'e geç\n\nBOZ → Yargılama tekrar\n    (max 2 kez)"],
    ["Faz 4\nNihai",       "✓  Baş Hakim taslak\n✓  Anti-Hakim itiraz\n✓  Kilitli final hüküm\n✓  ChromaDB + yargi-mcp\n    emsal doğrulama"],
  ];

  phases.forEach(([title, desc], i) => {
    const x = 0.38 + i * 3.15;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y: 1.35, w: 2.95, h: 5.95,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.08,
    });
    sld.addShape(prs.ShapeType.rect, {
      x, y: 1.35, w: 2.95, h: 0.72,
      fill: { color: NAVY }, line: { color: NAVY },
    });
    sld.addText(title, {
      x, y: 1.35, w: 2.95, h: 0.72,
      align: "center", valign: "middle",
      fontSize: 14, bold: true, color: GOLD, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.15, y: 2.16, w: 2.65, h: 4.9,
      fontSize: 12.5, color: DGRAY, fontFace: "Calibri", valign: "top",
    });
  });

  footnote(sld, "Çıktı: PDF · DOCX · UDF (UYAP). KVKK anonimleştirme pipeline girişinden önce uygulanır.");
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 7 — RAG & EMSAL
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Halüsinasyona Karşı: RAG + Canlı Mahkeme Kararları");

  // Sol — ChromaDB
  sld.addShape(prs.ShapeType.roundRect, {
    x: 0.5, y: 1.35, w: 5.9, h: 5.95,
    fill: { color: LGRAY }, line: { color: NAVY, width: 1.5 }, rectRadius: 0.08,
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: 1.35, w: 5.9, h: 0.6,
    fill: { color: NAVY }, line: { color: NAVY },
  });
  sld.addText("ChromaDB Vektör Tabanı", {
    x: 0.5, y: 1.35, w: 5.9, h: 0.6,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: WHITE, fontFace: "Calibri",
  });
  const ragItems = [
    "✓  TKHK, İş K., TMK, TTK, İİK, TCK…",
    "✓  1.311 sayfa mevzuat, 5.472 chunk",
    "✓  all-MiniLM-L6-v2 embedding — yerel",
    "✓  Anlam bazlı arama (kelime değil)",
    "✓  Yeni PDF: klasöre koy → yeniden\n    indeksle",
    "✓  Sıfır dış API maliyeti",
  ];
  ragItems.forEach((item, i) => {
    sld.addText(item, {
      x: 0.7, y: 2.1 + i * 0.78, w: 5.5, h: 0.68,
      fontSize: 13, color: DGRAY, fontFace: "Calibri",
    });
  });

  // Ayraç
  sld.addShape(prs.ShapeType.rect, {
    x: 6.65, y: 1.35, w: 0.05, h: 5.95,
    fill: { color: GOLD }, line: { color: GOLD },
  });

  // Sağ — yargi-mcp
  sld.addShape(prs.ShapeType.roundRect, {
    x: 6.93, y: 1.35, w: 5.9, h: 5.95,
    fill: { color: LGRAY }, line: { color: GOLD, width: 1.5 }, rectRadius: 0.08,
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 6.93, y: 1.35, w: 5.9, h: 0.6,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addText("yargi-mcp — Canlı Karar Erişimi", {
    x: 6.93, y: 1.35, w: 5.9, h: 0.6,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: NAVY, fontFace: "Calibri",
  });
  const mcpItems = [
    "✓  Yargıtay · Danıştay · UYAP Emsal",
    "✓  Gerçek zamanlı STDIO bağlantısı",
    "✓  Esas/karar no ile doğrudan arama",
    "✓  Geçerlilik analizi: karar bozulmuş\n    mu? Otomatik bayrak",
    "✓  Python-driven emsal arama:\n    LLM çıktısı değil, kod doğrular",
    "✓  Bağlantı kesilirse: ChromaDB\n    fallback otomatik devreye girer",
  ];
  mcpItems.forEach((item, i) => {
    sld.addText(item, {
      x: 7.13, y: 2.1 + i * 0.78, w: 5.5, h: 0.68,
      fontSize: 13, color: DGRAY, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 8 — REKABETÇİ TABLO (gerçek tablo objesi)
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Rekabet Analizi — Lexpera & ChatGPT'ye Karşı");

  sld.addTable(
    [
      // Header
      [
        { text: "Özellik",          options: { bold: true, color: WHITE, fill: NAVY, align: "left"   } },
        { text: "Lexpera",          options: { bold: true, color: WHITE, fill: NAVY, align: "center" } },
        { text: "ChatGPT / GPT-4",  options: { bold: true, color: WHITE, fill: NAVY, align: "center" } },
        { text: "Jussi",            options: { bold: true, color: NAVY,  fill: GOLD, align: "center" } },
      ],
      [
        { text: "Türk mevzuatı (güncel)",             options: { align: "left"   } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
        { text: "~",  options: { align: "center", color: MGRAY } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "Gerçek Yargıtay kararı entegrasyonu", options: { align: "left" } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "Adversarial doğrulama (Anti-Hakim)", options: { align: "left" } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "KVKK otomatik anonimleştirme",       options: { align: "left" } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "Dilekçe + Strateji + Emsal tek akış",options: { align: "left" } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "~",  options: { align: "center", color: MGRAY } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "Dava Kasası (belge RAG)",             options: { align: "left" } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "~",  options: { align: "center", color: MGRAY } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "UDF (UYAP) export",                  options: { align: "left" } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✗",  options: { align: "center", bold: true, color: RED   } },
        { text: "✓",  options: { align: "center", bold: true, color: GREEN } },
      ],
      [
        { text: "Aylık maliyet (avukat/ay)",           options: { bold: true, align: "left" } },
        { text: "3.000–5.000 TRY",  options: { align: "center", bold: true, color: RED   } },
        { text: "~1.050 TRY",       options: { align: "center", color: MGRAY } },
        { text: "1.500 TRY (Solo)",options: { align: "center", bold: true, color: GREEN, fill: "EAF7EE" } },
      ],
    ],
    {
      x: 0.5, y: 1.35, w: 12.3, h: 5.8,
      fontSize: 13, fontFace: "Calibri",
      colW: [5.0, 2.4, 2.4, 2.4],
      rowH: [0.55, 0.62, 0.62, 0.62, 0.62, 0.62, 0.62, 0.62, 0.7],
      border: { pt: 0.5, color: LGRAY },
    }
  );

  footnote(sld, "✓ = Tam destek  ·  ~ = Kısmi / manuel  ·  ✗ = Yok.  Fiyatlar Mayıs 2026 itibarıyla.");
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 9 — HEDEF KULLANICI & FİYATLANDIRMA
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Hedef Kullanıcı ve Fiyatlandırma");

  // Sol — Persona
  sld.addShape(prs.ShapeType.roundRect, {
    x: 0.5, y: 1.35, w: 5.5, h: 5.95,
    fill: { color: NAVY }, line: { color: NAVY }, rectRadius: 0.1,
  });
  sld.addText("Persona — \"Emre\"", {
    x: 0.5, y: 1.35, w: 5.5, h: 0.6,
    align: "center", valign: "middle",
    fontSize: 17, bold: true, color: GOLD, fontFace: "Calibri",
  });
  const persona = [
    ["Solo avukat, 34 yaş, Ankara",  WHITE],
    ["İş ve Ticaret Hukuku",          WHITE],
    ["40–60 dava dosyası/ay",         WHITE],
    ["Lexpera: ~3.000–5.000 TRY/ay", GOLD_L],
    ["ChatGPT: ~1.050 TRY/ay",        GOLD_L],
    ["Toplam harcama: ~4.050 TRY/ay", GOLD],
    ["Jussi Solo Pro: 1.500 TRY/ay",  GREEN],
    ["Tasarruf: ~2.550 TRY/ay",       GREEN],
  ];
  persona.forEach(([text, color], i) => {
    sld.addText((i < 3 ? "• " : i < 5 ? "× " : "→ ") + text, {
      x: 0.7, y: 2.1 + i * 0.72, w: 5.1, h: 0.62,
      fontSize: 13.5, color, fontFace: "Calibri",
    });
  });

  // Sağ — Tier tablosu
  sld.addTable(
    [
      [
        { text: "Tier",           options: { bold: true, color: WHITE, fill: NAVY, align: "center" } },
        { text: "Fiyat/ay",       options: { bold: true, color: WHITE, fill: NAVY, align: "center" } },
        { text: "Dava Limiti",    options: { bold: true, color: WHITE, fill: NAVY, align: "center" } },
        { text: "Hedef",          options: { bold: true, color: WHITE, fill: NAVY, align: "center" } },
      ],
      [
        { text: "Stajyer",        options: { bold: true, align: "center" } },
        { text: "Ücretsiz",       options: { align: "center", color: GREEN, bold: true } },
        { text: "5 / ay",         options: { align: "center" } },
        { text: "Öğrenci / aday", options: { align: "center", color: MGRAY } },
      ],
      [
        { text: "Solo Pro",       options: { bold: true, align: "center", fill: "EAF7EE" } },
        { text: "1.500 TRY",      options: { align: "center", bold: true, color: GREEN, fill: "EAF7EE" } },
        { text: "150 / ay",       options: { align: "center", fill: "EAF7EE" } },
        { text: "Solo avukat",    options: { align: "center", color: DGRAY, fill: "EAF7EE" } },
      ],
      [
        { text: "Büro Standard",  options: { bold: true, align: "center" } },
        { text: "4.500 TRY",      options: { align: "center", bold: true } },
        { text: "300 / ay",       options: { align: "center" } },
        { text: "Küçük büro",     options: { align: "center", color: MGRAY } },
      ],
      [
        { text: "Büro Pro",       options: { bold: true, align: "center" } },
        { text: "6.000 TRY",      options: { align: "center", bold: true } },
        { text: "Sınırsız",       options: { align: "center" } },
        { text: "Büyük büro",     options: { align: "center", color: MGRAY } },
      ],
    ],
    {
      x: 6.3, y: 1.35, w: 6.5, h: 3.5,
      fontSize: 13, fontFace: "Calibri",
      colW: [1.8, 1.7, 1.5, 1.5],
      rowH: [0.6, 0.62, 0.62, 0.62, 0.62],
      border: { pt: 0.5, color: LGRAY },
    }
  );

  // Platform kartları
  const platforms = ["🌐 api.jussi.tr", "🖥️ Windows .msi", "📱 iOS + Android", "🔌 UYAP Extension"];
  platforms.forEach((p, i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: 6.3 + i * 1.63, y: 5.1, w: 1.53, h: 1.05,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.07,
    });
    sld.addText(p, {
      x: 6.3 + i * 1.63, y: 5.1, w: 1.53, h: 1.05,
      align: "center", valign: "middle", fontSize: 11, color: NAVY, fontFace: "Calibri",
    });
  });

  footnote(sld, "Fiyatlar Mayıs 2026. Paddle entegrasyonu ile HMAC-SHA256 imzalı webhook.");
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 10 — DAVA KASASI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);
  titleBox(sld, "Dava Kasası — Büronuzun Dijital Arşivi", true);

  sld.addText("Tek bir davaya ait onlarca PDF'i indeksleyin, sorgulayın, karşılaştırın.", {
    x: 0.5, y: 1.2, w: 12.3, h: 0.38,
    fontSize: 14, color: LGRAY, fontFace: "Calibri",
  });

  const items = [
    ["Belgeyle Soru-Cevap",     "\"Bilirkişi raporunda kusur oranı kime verilmiş?\"\n→ ChromaDB RAG, saniye içinde yanıt"],
    ["Risk Tablosu",            "Dosyadan tutarsızlık ve riskler çıkarılır\n→ Sıralanabilir, filtreli tablo"],
    ["Otomatik Kronoloji",      "Tüm belgelerden zaman çizelgesi\n→ Davanın omurgasını kurar"],
    ["Karşı Taraf Analizi",     "Karşı dilekçedeki zayıf noktalar\n→ İtiraz taslakları otomatik üretilir"],
    ["Tanık Sorgulama",         "Stratejik soru grupları + itirazlara yanıt\n→ Duruşma hazırlığı için"],
    ["Sözleşme Risk Analizi",   "Tek taraflı cezai şartlar, aleyhe maddeler\n→ Madde madde işaretleme"],
  ];

  items.forEach(([title, desc], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.4 + col * 4.3, y = 1.75 + row * 2.65;
    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 4.0, h: 2.45,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1 }, rectRadius: 0.08,
    });
    sld.addShape(prs.ShapeType.rect, {
      x, y, w: 0.15, h: 2.45,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(title, {
      x: x + 0.25, y: y + 0.12, w: 3.6, h: 0.42,
      fontSize: 14, bold: true, color: GOLD_L, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: x + 0.25, y: y + 0.58, w: 3.6, h: 1.75,
      fontSize: 12, color: LGRAY, fontFace: "Calibri", valign: "top",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 11 — TEKNİK MİMARİ
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Teknik Mimari");

  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: 1.35, w: 5.9, h: 5.95,
    fill: { color: LGRAY }, line: { color: NAVY, width: 1 },
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: 1.35, w: 5.9, h: 0.55,
    fill: { color: NAVY }, line: { color: NAVY },
  });
  sld.addText("Backend", {
    x: 0.5, y: 1.35, w: 5.9, h: 0.55,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: WHITE, fontFace: "Calibri",
  });
  const backend = [
    "✓  FastAPI + ARQ + Redis job queue",
    "✓  CrewAI çok-ajan framework",
    "✓  Together AI Llama-3.3-70B (serverless)",
    "✓  ChromaDB vektör tabanı (yerel)",
    "✓  yargi-mcp STDIO entegrasyonu",
    "✓  PostgreSQL — kullanıcı + abonelik",
    "✓  Paddle webhook — HMAC-SHA256",
    "✓  SSE gerçek zamanlı ilerleme akışı",
  ];
  backend.forEach((b, i) => {
    sld.addText(b, {
      x: 0.7, y: 2.05 + i * 0.7, w: 5.5, h: 0.62,
      fontSize: 13, color: DGRAY, fontFace: "Calibri",
    });
  });

  sld.addShape(prs.ShapeType.rect, {
    x: 6.63, y: 1.35, w: 0.05, h: 5.95,
    fill: { color: GOLD }, line: { color: GOLD },
  });

  sld.addShape(prs.ShapeType.rect, {
    x: 6.93, y: 1.35, w: 5.9, h: 5.95,
    fill: { color: LGRAY }, line: { color: GOLD, width: 1.5 },
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 6.93, y: 1.35, w: 5.9, h: 0.55,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addText("Frontend & Platform", {
    x: 6.93, y: 1.35, w: 5.9, h: 0.55,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: NAVY, fontFace: "Calibri",
  });
  const frontend = [
    "✓  Tauri v2 + React 19 + Tailwind v4",
    "✓  Windows .msi + NSIS installer",
    "✓  Flutter 3 — iOS + Android + FCM",
    "✓  Chrome Extension — Manifest V3",
    "✓  Docker + Nginx + SSL (api.jussi.tr)",
    "✓  Dark/light mode + guided tour (17 adım)",
    "✓  UDF (UYAP) XML export",
    "✓  Büro Finans modülü (SQLite)",
  ];
  frontend.forEach((f, i) => {
    sld.addText(f, {
      x: 7.13, y: 2.05 + i * 0.7, w: 5.5, h: 0.62,
      fontSize: 13, color: DGRAY, fontFace: "Calibri",
    });
  });

  footnote(sld, "LLM: Together AI serverless (Llama-3.3-70B) — tam maliyet kontrolü, sıfır vendor lock-in. OPENAI_API_KEY=NA dummy (LiteLLM startup).");
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 12 — TEMEL RAKAMLAR
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);
  titleBox(sld, "Mevcut Durum — Temel Rakamlar", true);

  const stats = [
    ["64/64",   "Backend testi\ngeçti (pytest)"],
    ["10/10",   "Flutter birim\ntesti geçti"],
    ["42",      "Chrome Ext.\ntest senaryosu"],
    ["1.311",   "Mevzuat sayfası\nindeksli"],
    ["5.472",   "ChromaDB\nchunk sayısı"],
    ["5 Aşama","Master Plan v3\nyol haritası"],
  ];

  stats.forEach((s, i) => {
    const col = i % 3, row = Math.floor(i / 3);
    statCard(sld, s[0], s[1], 0.5 + col * 4.15, 1.4 + row * 2.6, true);
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 13 — YOL HARİTASI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "5 Aşamalı Yol Haritası — Master Plan v3");

  const phases = [
    { n: "Aşama 0", t: "Bug Fix & Stack Migration",       s: "✅  Tamamlandı", sub: "pytest 13/13 · PDF 4 bölüm · Word export"   },
    { n: "Aşama 1", t: "VPS Deployment & İlk Kullanıcı", s: "✅  Tamamlandı", sub: "api.jussi.tr canlı · KVKK · ARQ+Redis · SSE" },
    { n: "Aşama 2", t: "Tauri Desktop Shell",             s: "✅  Tamamlandı", sub: ".msi build · 7 sekme · system tray"          },
    { n: "Aşama 3", t: "4 Modül Ekleme",                  s: "✅  Tamamlandı", sub: "İçtihat + Kasası + Asistan + Ekonomi + Kontrol"},
    { n: "Aşama 4", t: "Abonelik & Production Auth",      s: "✅  Tamamlandı", sub: "PostgreSQL · Paddle webhook · 4 tier · 429"  },
    { n: "Aşama 5", t: "Hukuki Uyum & Lansman",           s: "🔄  Devam",      sub: "Windows imzalama · ilk 10 ödeme yapan kullanıcı"},
  ];

  phases.forEach((p, i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.4 + col * 4.25, y = 1.35 + row * 2.9;
    const done = p.s.startsWith("✅");
    sld.addShape(prs.ShapeType.roundRect, {
      x, y, w: 4.0, h: 2.65,
      fill: { color: done ? LGRAY : WHITE },
      line: { color: done ? NAVY : GOLD, width: done ? 1 : 2 }, rectRadius: 0.09,
    });
    sld.addShape(prs.ShapeType.rect, {
      x, y, w: 0.18, h: 2.65,
      fill: { color: done ? NAVY : GOLD }, line: { color: done ? NAVY : GOLD },
    });
    sld.addText(p.n, {
      x: x + 0.28, y: y + 0.1, w: 3.55, h: 0.38,
      fontSize: 13, bold: true, color: done ? MGRAY : GOLD, fontFace: "Calibri",
    });
    sld.addText(p.t, {
      x: x + 0.28, y: y + 0.48, w: 3.55, h: 0.55,
      fontSize: 14, bold: true, color: NAVY, fontFace: "Calibri",
    });
    sld.addText(p.s, {
      x: x + 0.28, y: y + 1.05, w: 3.55, h: 0.38,
      fontSize: 13, bold: true, color: done ? GREEN : GOLD, fontFace: "Calibri",
    });
    sld.addText(p.sub, {
      x: x + 0.28, y: y + 1.45, w: 3.55, h: 1.1,
      fontSize: 11, color: MGRAY, fontFace: "Calibri", valign: "top",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 14 — YAPAY ZEKÂNIN SINIRI
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Yapay Zekânın Sınırı: Avukat Neden Hâlâ Merkezde?");

  sld.addText("Jussi bir avukat rakibi değil — avukat çarpanıdır.", {
    x: 0.5, y: 1.3, w: 12.3, h: 0.45,
    fontSize: 17, bold: true, color: NAVY, fontFace: "Calibri",
  });

  sld.addShape(prs.ShapeType.roundRect, {
    x: 0.5, y: 1.9, w: 5.9, h: 5.3,
    fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.08,
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 0.5, y: 1.9, w: 5.9, h: 0.55,
    fill: { color: NAVY }, line: { color: NAVY },
  });
  sld.addText("Jussi Üstlenir", {
    x: 0.5, y: 1.9, w: 5.9, h: 0.55,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: WHITE, fontFace: "Calibri",
  });
  const jussiDoes = [
    "✓  İçtihat araştırması (saniyeler)",
    "✓  Dilekçe taslağı üretimi",
    "✓  Rutin hesaplamalar (faiz, harç)",
    "✓  Belge indeksleme & sorgulama",
    "✓  KVKK anonimleştirme",
    "✓  Strateji alternatifleri sunma",
  ];
  jussiDoes.forEach((item, i) => {
    sld.addText(item, {
      x: 0.7, y: 2.58 + i * 0.72, w: 5.5, h: 0.62,
      fontSize: 13, color: DGRAY, fontFace: "Calibri",
    });
  });

  sld.addShape(prs.ShapeType.leftRightArrow, {
    x: 6.55, y: 4.05, w: 0.85, h: 0.85,
    fill: { color: GOLD }, line: { color: GOLD },
  });

  sld.addShape(prs.ShapeType.roundRect, {
    x: 7.0, y: 1.9, w: 5.9, h: 5.3,
    fill: { color: NAVY }, line: { color: GOLD, width: 2 }, rectRadius: 0.08,
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 7.0, y: 1.9, w: 5.9, h: 0.55,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addText("Avukat Karar Verir", {
    x: 7.0, y: 1.9, w: 5.9, h: 0.55,
    align: "center", valign: "middle",
    fontSize: 16, bold: true, color: NAVY, fontFace: "Calibri",
  });
  const lawyerDoes = [
    "✓  Hukuki strateji kararı",
    "✓  Müvekkil güveni & ilişkisi",
    "✓  Mahkeme savunuculuğu",
    "✓  Etik takdir & meslek sorumluluğu",
    "✓  Nihai imza & hukuki sorumluluk",
    "✓  Karşı tarafla müzakere",
  ];
  lawyerDoes.forEach((item, i) => {
    sld.addText(item, {
      x: 7.2, y: 2.58 + i * 0.72, w: 5.5, h: 0.62,
      fontSize: 13, color: LGRAY, fontFace: "Calibri",
    });
  });

  footnote(sld, "Her Jussi çıktısında sabit uyarı: \"Bu taslak hukuki tavsiye değildir; avukat denetimi zorunludur.\"");
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 15 — AKADEMİK BOYUT
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);
  titleBox(sld, "Akademik & Araştırma Boyutu", true);

  const topics = [
    ["Adversarial Hukuki Akıl Yürütme",
     "Çok-ajan adversarial mimari, insan tartışma sürecini taklit eder. \"Anti-Hakim\" konsepti:\n" +
     "zıt pozisyon zorunluluğu → kalite güvencesi. LLM Council benzeri yaklaşımın hukuk domaininde uygulaması."],
    ["Halüsinasyon Azaltma — Türkçe Hukukta",
     "RAG + gerçek karar erişimi kombinasyonu. Python-driven emsal: LLM çıktısı değil, doğrulanmış kaynak.\n" +
     "Domain-specific embedding (all-MiniLM-L6-v2) ile Türkçe mevzuat anlam araması."],
    ["Otomatik Mevzuat Yönlendirme",
     "YAML hiyerarşi + iki aşamalı LLM routing → dal + alt dal tespiti. Config-driven mimari:\n" +
     "yeni hukuk dalı eklemek için sıfır Python değişikliği. _normalize_anahtar() ile kirlenmiş LLM çıktısı temizleme."],
    ["KVKK Uyumlu AI Boru Hattı",
     "Regex tabanlı sıralı PII maskesi (5 tip). Ham metin üçüncü taraf servisine iletilmez.\n" +
     "Geri dönüşümsüz anonimleştirme → AI işlem çıktısı kişisel veri içermez."],
  ];

  topics.forEach(([title, desc], i) => {
    const y = 1.38 + i * 1.5;
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y, w: 12.3, h: 1.35,
      fill: { color: DGRAY }, line: { color: GOLD, width: 1 }, rectRadius: 0.07,
    });
    sld.addShape(prs.ShapeType.rect, {
      x: 0.5, y, w: 0.2, h: 1.35,
      fill: { color: GOLD }, line: { color: GOLD },
    });
    sld.addText(title, {
      x: 0.85, y: y + 0.1, w: 11.7, h: 0.4,
      fontSize: 15, bold: true, color: GOLD_L, fontFace: "Calibri",
    });
    sld.addText(desc, {
      x: 0.85, y: y + 0.52, w: 11.7, h: 0.73,
      fontSize: 12, color: LGRAY, fontFace: "Calibri",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 16 — AÇIK SORULAR
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide();
  titleBox(sld, "Açık Sorular & Tartışma Noktaları");

  const questions = [
    ["Metodoloji",       "Adversarial ajan yapısı gerçekten hukuki kaliteyi artırıyor mu?\nKontrollü deney tasarımı nasıl olmalı — insan avukat kıyaslaması?"],
    ["Bilişsel Mimari",  "\"Anti-Hakim\" itirazı ne ölçüde insan hakem sürecini taklit ediyor?\nBilişsel fark analizi ve LLM Council literatürüyle kıyaslama?"],
    ["NLP Hassasiyeti",  "Türk mahkeme kararlarında RAG hassasiyeti yeterli mi?\nDomain-specific fine-tuning Llama-3.3-70B'ye karşı nasıl konumlanır?"],
    ["Mesleki Etik",     "Avukatlık meslek kuralları kapsamında üretilen dilekçe taslağının hukuki statüsü?\nSorumluluk sınırı, açıklama yükümlülüğü, mesleki sigorta boyutu?"],
  ];

  questions.forEach(([cat, q], i) => {
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y: 1.4 + i * 1.5, w: 12.3, h: 1.35,
      fill: { color: LGRAY }, line: { color: NAVY, width: 1 }, rectRadius: 0.08,
    });
    sld.addShape(prs.ShapeType.roundRect, {
      x: 0.5, y: 1.4 + i * 1.5, w: 1.6, h: 1.35,
      fill: { color: NAVY }, line: { color: NAVY }, rectRadius: 0.08,
    });
    sld.addText(`${i + 1}.\n${cat}`, {
      x: 0.5, y: 1.4 + i * 1.5, w: 1.6, h: 1.35,
      align: "center", valign: "middle",
      fontSize: 13, bold: true, color: GOLD, fontFace: "Calibri",
    });
    sld.addText(q, {
      x: 2.25, y: 1.5 + i * 1.5, w: 10.4, h: 1.15,
      fontSize: 13, color: DGRAY, fontFace: "Calibri", valign: "middle",
    });
  });
}

// ════════════════════════════════════════════════════════════════════════════
// SLAYT 17 — SONUÇ
// ════════════════════════════════════════════════════════════════════════════
{
  const sld = addSlide(true);

  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 0, w: 0.22, h: 7.5,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addShape(prs.ShapeType.rect, {
    x: 0, y: 6.8, w: 13.33, h: 0.7,
    fill: { color: DGRAY }, line: { color: DGRAY },
  });

  sld.addText("Jussi", {
    x: 0.6, y: 1.2, w: 10, h: 1.4,
    fontSize: 64, bold: true, color: GOLD, fontFace: "Calibri",
  });
  sld.addText("Türk hukukçusunun yapay zekâ ortağı.", {
    x: 0.6, y: 2.7, w: 11.5, h: 0.7,
    fontSize: 24, color: WHITE, fontFace: "Calibri",
  });
  sld.addText(
    "Tek bir yapay zekâ değil —\nbirbirine itiraz eden, KVKK'ya uygun, gerçek içtihata dayanan\nbir adversarial hukuki akıl yürütme sistemi.",
    { x: 0.6, y: 3.55, w: 10.5, h: 1.5, fontSize: 16, color: LGRAY, fontFace: "Calibri" }
  );

  sld.addShape(prs.ShapeType.rect, {
    x: 0.6, y: 5.2, w: 5, h: 0.04,
    fill: { color: GOLD }, line: { color: GOLD },
  });
  sld.addText("api.jussi.tr", {
    x: 0.6, y: 5.35, w: 5, h: 0.5,
    fontSize: 18, bold: true, color: GOLD, fontFace: "Calibri",
  });
  sld.addText("Bu taslak hukuki tavsiye değildir; avukat denetimi zorunludur.", {
    x: 0.5, y: 6.85, w: 12.3, h: 0.3,
    fontSize: 9, color: MGRAY, fontFace: "Calibri", align: "center",
  });
}

// ── KAYDET ──────────────────────────────────────────────────────────────────
await prs.writeFile({ fileName: "jussi-sunum-v2.pptx" });
console.log("✅  jussi-sunum-v2.pptx oluşturuldu.");
