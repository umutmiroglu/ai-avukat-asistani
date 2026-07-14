# crews/dilekce.py
"""
Hukuki Dossier Crew.
Girdi : dava_metni (str) + nihai_karar (str)
Cikis : 4 bolumlü Hukuki Dossier (str)

Bolumler:
  ## BÖLÜM 1 — ANALİZ RAPORU
  ## BÖLÜM 2 — DİLEKÇE TASLAĞI
  ## BÖLÜM 3 — DAVA STRATEJİSİ
  ## BÖLÜM 4 — EMSAL KARARLAR   ← LLM DEĞİL, Python üretir; sıfır halüsinasyon
"""
import io
import json
import re
from textwrap import dedent

# ─────────────────────────────────────────────────────────────────────────────
# Atıf Haritası — Harvey tarzı cümle bazlı kaynak izlenebilirliği
# ─────────────────────────────────────────────────────────────────────────────

_ATIF_PAT = re.compile(r'([^.!?\n]+[.!?]?)\s*\[([^\]]+)\]')


def atif_haritasi_cikar(metin: str) -> dict:
    """
    LLM çıktısındaki [Kaynak N, s.X] marker'larını parse eder.
    Döndürür: {atıf_etiketi: önceki_cümle} eşleşme sözlüğü.

    Örnek girdi: "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47]"
    Örnek çıktı: {"Kaynak 1, s.47": "Tüketici iade hakkına sahiptir."}
    """
    harita: dict = {}
    for m in _ATIF_PAT.finditer(metin):
        cumle  = m.group(1).strip()
        etiket = m.group(2).strip()
        if cumle:
            harita[etiket] = cumle
    return harita
from crewai import Agent, Crew, Process, Task
from crews.common import bekle as _bekle, yargi_mcp_baglanti as _yargi_mcp_baglanti, ARAC_GUVENLIK_KURALI
# llm_yazim: araçsız yazım görevleri için güçlü model (hibrit strateji).
# Mevzuat araması emsal gibi Python'da ÖNCEDEN yapılır; agent araç çağırmaz.
from crews.llms import llm_yazim
from crews.tools import MevzuatAramaAraci

DISCLAIMER = (
    "Bu içerik yapay zeka tarafından üretilmiş bir taslaktır ve hukuki tavsiye "
    "niteliği taşımamaktadır. Mahkemeye sunulmadan önce bir avukat tarafından "
    "incelenmesi ve onaylanması zorunludur."
)


def dossier_to_docx(dossier_text: str) -> bytes:
    """
    Dossier metnini Word (.docx) formatına dönüştürür.
    Geçici dosya oluşturmaz; bytes olarak döndürür.
    """
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Ana başlık
    baslik = doc.add_heading("JUSSİ — HUKUKİ DOSYA", level=1)
    baslik.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Dossier'i bölümlere ayır: "## BÖLÜM N — BAŞLIK\nİçerik"
    parcalar = re.split(r"(## BÖLÜM \d+ —[^\n]*)", dossier_text)
    # parcalar: ['', '## BÖLÜM 1 — ANALİZ RAPORU', 'içerik', '## BÖLÜM 2 — ...', ...]

    i = 0
    bolum_eklendi = False
    while i < len(parcalar):
        parca = parcalar[i].strip()
        if re.match(r"## BÖLÜM \d+ —", parca):
            # Başlığı temizle: "## BÖLÜM 1 — ANALİZ RAPORU" → "BÖLÜM 1 — ANALİZ RAPORU"
            temiz_baslik = parca.lstrip("#").strip()
            doc.add_heading(temiz_baslik, level=2)
            bolum_eklendi = True
            # Bir sonraki parça bu bölümün içeriği
            if i + 1 < len(parcalar):
                icerik = parcalar[i + 1].strip()
                if icerik:
                    for satir in icerik.split("\n"):
                        satir = satir.strip()
                        if satir:
                            doc.add_paragraph(satir)
                i += 2
            else:
                i += 1
        else:
            # Bölüm başlığı olmayan metin (nadir — bölüm yoksa tamamı buraya gelir)
            if parca and not bolum_eklendi:
                doc.add_paragraph(parca)
            i += 1

    # Disclaimer
    doc.add_paragraph("")
    dis = doc.add_paragraph(DISCLAIMER)
    dis.runs[0].italic = True
    dis.runs[0].font.color.rgb = RGBColor(0x88, 0x88, 0x88)
    dis.runs[0].font.size = Pt(9)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()



def _alan_degerini_al(dava_metni: str, etiket: str) -> str:
    """'ETİKET: değer' formatındaki form alanının değerini döndürür."""
    pat = re.compile(
        r'(?:^|\n)' + re.escape(etiket) + r'\s*[:\-]?\s*(.+?)(?=\n[A-ZÇĞİÖŞÜ]{3}|\Z)',
        re.IGNORECASE | re.DOTALL,
    )
    m = pat.search(dava_metni)
    return m.group(1).strip()[:300] if m else ""


# Dal → uygun Yargıtay daireleri (boş küme = filtre yok).
# İlk elemanlar aynı zamanda dal-anahtar sorgusudur.
# ticaret / idare_hukuku / usul_hukuku bilinçli kapsam dışı — genel
# "Ceza-değil" varsayımına düşerler (_daire_uygun'daki cfg is None dalı).
_DAL_EMSAL = {
    "is_hukuku": {
        "sorgu": "işe iade geçersiz fesih kıdem tazminatı",
        "daireler": ("9. Hukuk", "22. Hukuk", "Hukuk Genel Kurulu"),
    },
    "tuketici": {
        "sorgu": "ayıplı mal tüketici bedel iadesi",
        "daireler": ("3. Hukuk", "13. Hukuk", "Hukuk Genel Kurulu"),
    },
    "aile_hukuku": {
        "sorgu": "boşanma tazminat nafaka kusur",
        "daireler": ("2. Hukuk", "Hukuk Genel Kurulu"),
    },
    "borclar_hukuku": {
        "sorgu": "sözleşmeye aykırılık tazminat temerrüt",
        "daireler": ("3. Hukuk", "11. Hukuk", "15. Hukuk", "Hukuk Genel Kurulu"),
    },
    "icra_hukuku": {
        "sorgu": "icra takibi itiraz iptal",
        "daireler": ("12. Hukuk", "Hukuk Genel Kurulu"),
    },
    "ceza_hukuku": {
        "sorgu": "kasıt taksir ceza",
        "daireler": ("Ceza",),  # tüm ceza daireleri + Ceza GK
    },
}

_TARIH_PAT = re.compile(r"^\d{2}\.\d{2}\.(19|20)\d{2}$")


def _tarih_dogrula(tarih: str) -> str:
    """Bedesten bazen bozuk yıl döndürüyor (örn. 21.09.6006) — geçersizse '—'."""
    t = (tarih or "").strip()
    return t if _TARIH_PAT.match(t) else "—"


def _daire_uygun(daire: str, dal: str) -> bool:
    """Dal için uygun Yargıtay dairesi mi? Dal tanımsızsa yalnız Ceza'yı ele."""
    d = (daire or "")
    cfg = _DAL_EMSAL.get(dal)
    if cfg is None:
        return "Ceza" not in d  # hukuk davası varsayımı
    if dal == "ceza_hukuku":
        return "Ceza" in d
    # \b sınırlı eşleşme: "3. Hukuk" anahtarı "13. Hukuk Dairesi" içinde
    # ateşlemesin (\b iki rakam arasında eşleşmez).
    return any(re.search(rf"\b{re.escape(k)}", d) for k in cfg["daireler"])


def _sorgular_olustur(dava_metni: str, nihai_karar: str, dal: str = "") -> list[str]:
    """
    Bedesten için anlamlı hukuki sorgular üretir.
    - Dava metninin ham formu (DAVACI:/DAVALI: etiketleri) değil, içerik kullanılır.
    - Nihai karardan kanun maddeleri çekilir.
    - dal verilirse, dal-anahtar sorgusu listenin başına eklenir (en isabetli sonucu verir).
    """
    # Kanun maddesi referanslarini nihai karardan çek (en güvenilir kaynak)
    madde_pat = re.compile(
        r'\b(?:(?:TKHK|TMK|TBK|TTK|HMK|CMK|İYUK|İK)\s*(?:md\.?\s*)?\d+|'
        r'(?:md\.?|madde)\s*\d+|'
        r'4857\s*sayılı(?:\s*İş\s*Kanunu)?)\b',
        re.IGNORECASE,
    )
    maddeler = list(dict.fromkeys(madde_pat.findall(nihai_karar)))

    # Dava metninden anlamlı içerik alanlarını çek (form etiketlerini atla)
    olay = _alan_degerini_al(dava_metni, "OLAY ÖZETİ")
    talep = _alan_degerini_al(dava_metni, "TALEP")

    # Etiket temizleme: dava_metni etiket içermiyorsa tamamını kullan
    if not olay:
        # Etiket satırlarını at, kalan metni al
        temiz = re.sub(
            r'^(DAVACI|DAVALI|OLAY\s*ÖZETİ|TALEP|DELİLLER|KARŞI\s*TARAF)[^\n]*\n?',
            '', dava_metni, flags=re.IGNORECASE | re.MULTILINE,
        )
        olay = re.sub(r'\s+', ' ', temiz).strip()[:200]

    sorgular = []

    # Sorgu 0 — dal-anahtar sorgusu: bedesten'de en isabetli sonucu verir,
    # bu yüzden talep'ten ÖNCE, listenin başına eklenir.
    cfg = _DAL_EMSAL.get(dal)
    if cfg:
        sorgular.append(cfg["sorgu"])

    # Sorgu 1 — en spesifik: talep (davacının tam isteği)
    if talep:
        sorgular.append(re.sub(r'\s+', ' ', talep)[:150])

    # Sorgu 2 — orta spesifik: olay özeti kısası
    if olay:
        # İlk 120 karakter yerine en anlamlı 3-8 kelimelik çekirdeği al
        kelimeler = re.findall(r'[A-ZÇĞİÖŞÜa-zçğıişöşü]{4,}', olay)
        ozet_sorgu = ' '.join(kelimeler[:8])
        if ozet_sorgu:
            sorgular.append(ozet_sorgu)

    # Sorgu 3 — geniş fallback: kanun maddeleri (her zaman bir şey döndürür ama
    # alakasız olabilir; sadece yukarıdakiler boş kalırsa ulaşılır)
    if maddeler:
        sorgular.append(" ".join(maddeler[:3]))

    # Hiç sorgu üretilemezse nihai kararın ilk cümlesini kullan
    if not sorgular:
        cumle = re.search(r'[A-ZÇĞİÖŞÜa-zçğışöşü][^.!?]{20,}[.!?]', nihai_karar)
        if cumle:
            sorgular.append(cumle.group(0)[:200])

    return list(dict.fromkeys(sorgular))[:4]


def _emsal_bolumu_olustur(
    dava_metni: str, nihai_karar: str, yargi_araclar: list, dal: str = ""
) -> tuple[str, int]:
    """
    Bedesten'den GERÇEK mahkeme kararlarini ceker, Python ile formatlar.
    LLM hic devreye girmez — sifir halusinasyon garantisi.

    Tum sorgularin sonuclari birlestirilir (ilk sonuc bulununca durmak yerine),
    dal'a uygun olmayan daireler elenir ve esasNo/kararNo bazinda tekillestirilir.

    Dondurur: ('## BÖLÜM 4 — EMSAL KARARLAR' ile baslayan string, karar_sayisi).
    """
    BASLIK = "## BÖLÜM 4 — EMSAL KARARLAR"

    if not yargi_araclar:
        return f"{BASLIK}\n\nEmsal karar servisi bu oturumda bağlantı kuramadı.", 0

    bedesten = next(
        (t for t in yargi_araclar if "bedesten" in t.name.lower()),
        None,
    )
    if bedesten is None:
        return f"{BASLIK}\n\nEmsal karar arama aracı bu oturumda kullanılamadı.", 0

    sorgular = _sorgular_olustur(dava_metni, nihai_karar, dal)
    print(f"[Emsal] {len(sorgular)} sorgu deneniyor: {sorgular}")

    kararlar, gorulen = [], set()
    for sorgu in sorgular:
        try:
            ham = bedesten._run(
                phrase=sorgu,
                court_types=["YARGITAYKARARI"],
            )
            veri = json.loads(ham)
            decisions = veri.get("decisions", [])
            print(f"[Emsal] '{sorgu[:60]}' → {len(decisions)} karar (Yargıtay filtreli)")
            for k in decisions:
                anahtar = (k.get("esasNo"), k.get("kararNo"))
                # Her iki alan da None ise dedupe atlanır — farklı kararlar
                # aynı (None, None) anahtarıyla yanlışlıkla düşmesin.
                if anahtar != (None, None) and anahtar in gorulen:
                    continue
                if not _daire_uygun(k.get("birimAdi", ""), dal):
                    continue
                if anahtar != (None, None):
                    gorulen.add(anahtar)
                kararlar.append(k)
        except Exception as e:
            print(f"[Emsal] Sorgu hatasi ('{sorgu[:60]}'): {e}")
            continue

    if not kararlar:
        return (
            f"{BASLIK}\n\n"
            "Otomatik emsal araması sonuç vermedi.\n"
            "Sorgular: " + " | ".join(f'"{s[:60]}"' for s in sorgular)
        ), 0

    kararlar = kararlar[:6]

    satirlar = [BASLIK, ""]
    for i, k in enumerate(kararlar, 1):
        karar_no  = k.get("kararNo", "—")
        esas_no   = k.get("esasNo", "—")
        daire     = k.get("birimAdi", "—")
        tarih     = _tarih_dogrula(k.get("kararTarihiStr", ""))
        tur       = k.get("itemType", {}).get("description", "Mahkeme Kararı")

        satirlar.append(f"{i}. {tur} — {daire}")
        satirlar.append(f"   Karar No : {karar_no}  |  Esas No : {esas_no}")
        satirlar.append(f"   Tarih    : {tarih}")
        satirlar.append("")

    satirlar.append(
        f"Kaynak: Bedesten (adalet.gov.tr) — {len(kararlar)} karar listelendi."
    )
    return "\n".join(satirlar), len(kararlar)


def _mevzuat_onceden_ara(
    mevzuat_araci, dava_metni: str, nihai_karar: str, dal: str = ""
) -> tuple[str, int]:
    """
    Mevzuat RAG aramasini Python'da ONCEDEN yapar (emsal bolumuyle ayni kalip).
    LLM'e hazir alinti bloku verilir; agent arac cagirmaz — boylelikle yazim
    gorevleri tool-calling gerektirmeyen guclu modelde (llm_yazim) kosabilir.

    Dondurur: (alinti_metni, basarili_sorgu_sayisi) — sayi 0 ise DB'ye ulasilamadi.
    """
    sorgular = _sorgular_olustur(dava_metni, nihai_karar, dal)
    parcalar, gorulen = [], set()
    for sorgu in sorgular[:3]:
        try:
            sonuc = mevzuat_araci._run(sorgu=sorgu)
        except Exception as hata:
            print(f"[Dilekce] Mevzuat on-arama hatasi ('{sorgu[:50]}'): {hata}")
            continue
        if sonuc and sonuc not in gorulen:
            gorulen.add(sonuc)
            parcalar.append(f"### Sorgu: {sorgu[:80]}\n{sonuc[:4000]}")
    if not parcalar:
        return (
            "(Mevzuat veritabanına bu oturumda ulaşılamadı — madde numaralarında "
            "temkinli ol, HER maddeye [model bilgisi — DOĞRULA] etiketi ekle.)",
            0,
        )
    return "\n\n".join(parcalar)[:12000], len(parcalar)


# Zorunlu arabuluculuk dava şartı olan dallar (7036 md.3, TTK 5/A, 6502 md.73/A)
_ARABULUCULUK_SART_DALLAR = frozenset({"is_hukuku", "ticaret", "tuketici"})


def _sonraki_adimlar_olustur(dal: str, nihai_karar: str) -> str:
    """
    Dossier'in sonuna eklenen 'SONRAKİ ADIMLAR' karar agacini Python uretir
    (deterministik). claude-for-legal kalibi: AI karari vermez, secenekleri
    isler — avukat secer. Secenekler Jussi'nin kendi modullerine baglanir.
    """
    from crews.nihai import _risk_tieri_cikar
    risk = _risk_tieri_cikar(nihai_karar)

    if risk["tier"] == "RED":
        risk_notu = (f"Konsey tahmini: RED (%{risk['yuzde']} kazanma ihtimali) — "
                     "dava yolu riskli görünüyor; uzlaşma seçeneklerini öne almaya değer.")
    elif risk["tier"] == "GREEN":
        risk_notu = (f"Konsey tahmini: GREEN (%{risk['yuzde']} kazanma ihtimali) — "
                     "dava yolu güçlü görünüyor.")
    elif risk["tier"] == "YELLOW":
        risk_notu = (f"Konsey tahmini: YELLOW (%{risk['yuzde']} kazanma ihtimali) — "
                     "sonuç delil ve usul yönetimine bağlı.")
    else:
        risk_notu = "Konsey risk tieri bu dosyada tespit edilemedi."

    if dal in _ARABULUCULUK_SART_DALLAR:
        arb = ("**Arabuluculuk başvurusu yapın** — bu dava türünde arabuluculuk DAVA "
               "ŞARTIDIR; başvuru olmadan açılan dava usulden reddedilir. Jussi'nin "
               "Arabuluculuk modülü başvuru formu + BATNA stratejisi üretir.")
    else:
        arb = ("**Uzlaşma seçeneklerini değerlendirin** — Arabuluculuk modülü başvuru "
               "formu ve müzakere stratejisi üretir; Arabuluculuk Koçu BATNA/ZOPA hesaplar.")

    satirlar = [
        "## BÖLÜM 5 — SONRAKİ ADIMLAR",
        "",
        f"_{risk_notu}_",
        "",
        "Karar sizindir — aşağıdakiler tavsiye değil, işlenmiş seçeneklerdir:",
        "",
        "1. **Dilekçeyi mahkemeye hazırlayın** — Bölüm 0'daki işaretli atıfları "
        "doğrulayın, Dilekçe Stüdyosu'nda düzenleyin, PDF/Word/UDF indirin.",
        f"2. {arb}",
        "3. **Argümanları sınayın** — Simülatör modülü karşı taraf itirazlarını üretir; "
        "zayıf noktaları duruşmadan önce görün.",
        "4. **İkinci görüş alın** — Kazanma Analizi modülü bağımsız olasılık tahmini verir; "
        "bu dosyadaki konsey tahminiyle karşılaştırın.",
        "5. **Eksikleri kapatın** — Bölüm 1'deki riskli noktalar için ek delil toplayın, "
        "formu güncelleyip dosyayı yeniden çalıştırın.",
        "",
        "Bir seçeneği uygulamadan önce belge bir avukat tarafından incelenmelidir.",
    ]
    return "\n".join(satirlar)


def _avukat_notu_olustur(
    govde: str, mevzuat_alinti_sayisi: int, emsal_karar_sayisi: int
) -> str:
    """
    Dossier'in tepesine eklenen 'İnceleyen Avukat Notu' blokunu Python uretir
    (deterministik — LLM'e birakilmaz). claude-for-legal 'reviewer note' kalibi:
    kaynak durumu, isaret sayilari ve guvenmeden-once adimlari TEK blokta.
    """
    dogrula = len(re.findall(r"\[DOGRULA\]", govde, re.IGNORECASE))
    model_bilgisi = len(re.findall(r"\[model bilgisi[^\]]*\]", govde, re.IGNORECASE))
    mevzuat_db = len(re.findall(r"\[Mevzuat DB\]", govde, re.IGNORECASE))

    kaynaklar = []
    if mevzuat_alinti_sayisi > 0:
        kaynaklar.append(f"Mevzuat DB ✓ ({mevzuat_alinti_sayisi} sorgu alıntısı — atıflar [Mevzuat DB] etiketli)")
    else:
        kaynaklar.append("Mevzuat DB ✗ — kanun maddeleri model bilgisinden yazıldı, TÜMÜ doğrulanmalı")
    if emsal_karar_sayisi > 0:
        kaynaklar.append(f"Bedesten ✓ ({emsal_karar_sayisi} gerçek karar — Bölüm 4 LLM üretimi değildir)")
    else:
        kaynaklar.append("Bedesten ✗ — emsal bulunamadı, Bölüm 4'te karar listesi yok")

    isaretler = []
    if dogrula:
        isaretler.append(f"{dogrula} adet [DOGRULA]")
    if model_bilgisi:
        isaretler.append(f"{model_bilgisi} adet [model bilgisi — DOĞRULA]")
    if mevzuat_db:
        isaretler.append(f"{mevzuat_db} adet [Mevzuat DB]")
    isaret_satiri = ", ".join(isaretler) if isaretler else "işaretli atıf yok"

    once = []
    if dogrula or model_bilgisi:
        once.append("işaretli madde/çıkarımları birincil kaynaktan doğrulayın (önce [model bilgisi] etiketlileri)")
    if emsal_karar_sayisi > 0:
        once.append("Bölüm 4'teki esas/karar numaralarını Bedesten'de açıp içeriğin davaya uygunluğunu kontrol edin")
    if mevzuat_alinti_sayisi == 0:
        once.append("mevzuat veritabanına ulaşılamadığı için TÜM kanun maddelerini kontrol edin")
    once.append("mahkemeye sunulmadan önce belge bir avukat tarafından incelenmelidir")

    satirlar = [
        "## BÖLÜM 0 — İNCELEYEN AVUKAT NOTU",
        "",
        "- **Kaynaklar:** " + " | ".join(kaynaklar),
        "- **İşaretler:** " + isaret_satiri,
        "- **Etiket anahtarı:** [Mevzuat DB] = veritabanı alıntısına dayanır · "
        "[model bilgisi — DOĞRULA] = modelin belleğinden, doğrulanmadı · "
        "[DOGRULA] = emin olunmayan hukuki çıkarım",
        "- **Güvenmeden önce:** " + "; ".join(once) + ".",
    ]
    return "\n".join(satirlar)


def calistir(
    dava_metni: str, nihai_karar: str, yargi_araclar: list | None = None, dal: str = ""
) -> str:
    """
    Hukuki Dossier oturumunu calistirir.
    yargi_araclar verilirse dis MCP baglantisi kullanilir; verilmezse kendi kurar.
    dal verilirse (config/hierarchy.yaml anahtari), emsal aramasi dal-bazli
    sorgu + daire filtresi uygular.
    Dondrulen deger: 4 bolumlü dossier belgesi (string).
    """
    # Büro profili — varsa uzman agent backstory'sine prefix olarak eklenir
    try:
        from moduller.buro_profil import buro_profil as _bp
        _profil_prompt = _bp.profil_sistem_prompt(
            getattr(calistir, "_aktif_kullanici", "")
        )
    except Exception:
        _profil_prompt = ""

    mevzuat_araci = MevzuatAramaAraci()

    if yargi_araclar is None:
        _mcp, yargi_araclar = _yargi_mcp_baglanti([
            "search_bedesten_unified",
            "search_emsal_detailed_decisions",
        ])
        _mcp_sahip = True
    else:
        _mcp = None
        _mcp_sahip = False

    # BÖLÜM 4 Python tarafından üretilir — LLM'e bırakılmaz
    emsal_bolumu, emsal_sayisi = _emsal_bolumu_olustur(dava_metni, nihai_karar, yargi_araclar, dal)

    # Mevzuat da Python'da önceden aranır — agent araçsız çalışır (llm_yazim)
    mevzuat_alintilari, mevzuat_sayisi = _mevzuat_onceden_ara(mevzuat_araci, dava_metni, nihai_karar, dal)

    try:
        uzman = Agent(
            role="Kıdemli Hukuk Danışmanı",
            goal=dedent("""\
                Verilen dava dosyasını ve mahkeme kararını yorumlayarak avukata
                kullanıma hazır, özlü ve özgün üç belge hazırlamak.
                KURALLAR:
                - Her bölümü yazmadan önce tüm dava metnini ve nihai kararı
                  tepeden tırnağa oku; dava türünü tespit et.
                - Kanun metnini kopyalama; madde numarasını ver, yorumunu yaz.
                - Aynı cümleyi veya fikri iki kez yazma.
                - Köşeli parantez [] bırakma; dava metnindeki gerçek ad/tarih/yer kullan.
                  (KAYNAK ETİKETLERİ bu kuralın istisnasıdır — onlar kalır.)
                - Her bölümü verilen başlıkla başlat, başka başlık ekleme.
                - Emin olmadığın her hukuki çıkarıma [DOGRULA] ekle.
                - KAYNAK ETİKETİ ZORUNLU: Bir kanun maddesine dayanan her
                  cümlenin sonuna etiket koy. Madde sana verilen MEVZUAT
                  ALINTILARI içinde geçiyorsa [Mevzuat DB]; geçmiyorsa
                  belleğinden yazıyorsun demektir — [model bilgisi — DOĞRULA].
                  Etiket kaynağı belirtir, güveni değil: ne kadar emin olursan
                  ol, alıntıda yoksa DOĞRULA etiketi koy.
            """),
            backstory=dedent(f"""\
                {_profil_prompt}
                İstanbul Barosu'na kayıtlı, tüketici ve sözleşme hukukunda
                uzmanlaşmış 20 yıllık kıdemli avukatsın. Mahkeme dilini
                yerinde kullanır, gereksiz tekrardan kaçınırsın.
                Her davada önce tüm dosyayı okur, dava türünü tespit eder,
                sonra yazmaya başlarsın.
                Sana verilen MEVZUAT ALINTILARI'ndaki madde metinlerini kullanır,
                bellekten madde metni üretmezsin.
                Hukuki çıkarımların emin olmadıklarına [DOGRULA] etiketi koyarsun.
                {ARAC_GUVENLIK_KURALI}
            """),
            verbose=True,
            allow_delegation=False,
            max_iter=8,
            llm=llm_yazim,
        )

        analiz_gorevi = Task(
            description=dedent(f"""\
                Aşağıdaki dava dosyasını ve nihai mahkeme kararını oku.
                Kanun maddelerine atıf yaparken aşağıdaki MEVZUAT ALINTILARI'nı kullan.

                DAVA METNİ:
                {dava_metni}

                NİHAİ KARAR:
                {nihai_karar}

                MEVZUAT ALINTILARI (veritabanından — bunlara dayan):
                {mevzuat_alintilari}

                Tam olarak şu başlıkla başla:
                ## BÖLÜM 1 — ANALİZ RAPORU

                ### İnceleme Protokolü (sırayı atlama)

                **Adım 1 — Bütünsel Okuma**
                Dava metnini ve nihai kararı tepeden tırnağa oku.
                Dava türünü tespit et: tazminat / alacak / is / aile / ticaret / ceza / diger.
                Dava türünü belirlemeden Adım 2'ye geçme.

                **Adım 2 — Güçlü Taraflar**
                Davacının elindeki en güçlü 3-4 hukuki argümanı listele.
                Her argüman için: hangi madde (no ile) + neden güçlü olduğu +
                hangi delille ispatlanacağı. Her argüman 4-6 cümle — yüzeysel
                geçme, maddenin olaya nasıl uygulandığını somut anlat.
                Emin olmadığın her hukuki çıkarım için [DOGRULA] ekle.

                **Adım 3 — Zayıf Taraflar ve Riskler**
                En az 3 zayıf nokta listele; her biri için karşı tarafın bunu
                nasıl kullanacağını VE alınabilecek karşı önlemi yaz (2-3 cümle).
                Spesifik ol — "belirsizlik var" değil,
                "ispat yükü X nedenle davacıda" gibi.

                **Adım 4 — Tahmini Kazanma İhtimali**
                %0-100 arası somut tahmin ver ve gerekçele (4-6 cümle).
                Hem destekleyen hem zayıflatan faktörleri say; usul riskleri
                (süre, görev/yetki, arabuluculuk şartı) varsa belirt.

                **Anti-Tekrar Kuralı**
                Bu bölümdeki her fikir yalnızca bir kez geçmeli.
            """),
            expected_output=dedent("""\
                '## BÖLÜM 1 — ANALİZ RAPORU' ile başlayan Türkçe rapor.
                4 adım başlığı da dolu; en az 3 güçlü argüman (her biri 4-6 cümle,
                madde numaralı), en az 3 riskli nokta (karşı önlemli),
                gerekçeli kazanma tahmini. Kanun metni kopyası yok, tekrar yok.
            """),
            agent=uzman,
            callback=_bekle,
        )

        dilekce_gorevi = Task(
            description=dedent(f"""\
                Analiz raporunu ve orijinal dava metnini kullanarak
                mahkemeye sunulmaya hazır resmi dilekçe taslağı yaz.

                DAVA METNİNDEKİ BİLGİLER:
                {dava_metni}

                MEVZUAT ALINTILARI (veritabanından — hukuki dayanakta bunlara dayan):
                {mevzuat_alintilari}

                Tam olarak şu başlıkla başla:
                ## BÖLÜM 2 — DİLEKÇE TASLAĞI

                ### Yazım Protokolü (sırayı atlama)

                **Adım 1 — Analiz Raporunu Oku**
                Bölüm 1'deki tespitleri oku. Aynı argümanları buraya kopyalama —
                dilekçe argümanları hukuki dil ve resmi format içinde yeniden çerçeveler.

                **Adım 2 — Dava Metninden Gerçek Bilgileri Çek**
                Davacı adı, davalı adı, tarihler, tutarlar → dava metninden al.
                Köşeli parantez [] bırakma. Bilgi yoksa "belirtilmemiş" yaz.

                **Adım 3 — Dilekçeyi Yaz**
                Resmi dilekçe formatını kullan:

                [İlgili mahkeme adı] MAHKEMESİ SAYIN BAŞKANLIĞINA

                DAVACI      : [dava metninden gerçek ad ve adres]
                VEKİLİ      : (varsa)
                DAVALI      : [dava metninden gerçek ad ve adres]
                KONU        : [tek cümle — somut talep]
                AÇIKLAMALAR : (aşağıda)

                OLGULAR:
                1. [tarihe göre sıralı olay özeti — dava metnindeki bilgileri kullan]
                2. ...
                (Bilgi elverdiği ölçüde en az 5 numaralı olgu yaz; her olgu
                tek cümleyle değil, gerekli ayrıntıyla — tarih, tutar, belge adı.)

                HUKUKİ DAYANAK:
                - [Kanun adı] [madde no]: [bu maddenin davaya nasıl uygulandığı — 2-3 cümle]
                (En az 4 kanun maddesi; her maddenin OLAYA bağlanması zorunlu,
                soyut madde özeti yeterli değil.)

                HUKUKİ DELİLLER:
                [Dava metnindeki her delili listele ve hangi olguyu ispatladığını yaz.]

                SONUÇ VE İSTEM:
                [Somut talep — iade mi, tazminat mı, ceza mı? Miktarı varsa yaz.
                Faiz, yargılama gideri ve vekalet ücreti taleplerini unutma.]

                Saygılarımla,
                [Tarih]
                [Davacı adı / Avukat adı]

                Kanun maddesini kopyalama; madde numarasını ver, davaya nasıl
                uygulandığını 1 cümleyle açıkla.
                Emin olmadığın madde numarası için [DOGRULA] ekle.
            """),
            expected_output=dedent("""\
                '## BÖLÜM 2 — DİLEKÇE TASLAĞI' ile başlayan resmi Türkçe dilekçe.
                Köşeli parantez yok, gerçek kişi adları doldurulmuş.
                En az 5 olgu, en az 4 olaya bağlanmış kanun maddesi,
                deliller listesi ve faiz/gider/vekalet içeren istem bölümü mevcut.
            """),
            agent=uzman,
            callback=_bekle,
        )

        strateji_gorevi = Task(
            description=dedent(f"""\
                Analiz raporundaki tespitleri kullanarak avukat için
                somut bir dava stratejisi yaz.

                MEVZUAT ALINTILARI (veritabanından — dayanaklarda bunlara dayan):
                {mevzuat_alintilari}

                Tam olarak şu başlıkla başla:
                ## BÖLÜM 3 — DAVA STRATEJİSİ

                ### Strateji Protokolü (sırayı atlama)

                **Adım 1 — Bölüm 1 ve 2'yi Oku**
                Analiz ve dilekçe bölümlerini oku. Bu bölümlerdeki hiçbir cümleyi
                buraya kopyalama — strateji bunların üzerine inşa eder, tekrar etmez.

                **Adım 2 — Üç Ana Argüman (A)**
                Her argüman için şu formatı kullan:
                → Argüman: [tek cümle — ne iddia ediyoruz]
                   Dayanak: [Kanun no + madde no]
                   Neden güçlü: [2-3 cümle — bu argüman neden kazandırır]
                   Duruşmada nasıl işlenir: [1-2 cümle — hangi sırayla, hangi delille]
                Her argüman Bölüm 1'de geçmemiş yeni bir çerçevede sunulmalı.
                Emin olmadığın kanun maddesi için [DOGRULA] ekle.

                **Adım 3 — Karşı Tarafın Savunması ve Yanıtlar (B)**
                Karşı tarafın öne süreceği 2-3 itiraza karşı somut yanıt ver.
                Her itiraz için:
                → İtiraz: [karşı tarafın argümanı]
                   Yanıt: [hukuki çürütme — madde no veya delil ile]

                **Adım 4 — Delil Öncelikleri (C)**
                En kritik 3 delilin adını yaz ve her birinin hangi
                argümanı desteklediğini tek cümleyle açıkla.

                **Anti-Tekrar Kuralı**
                Bölüm 1 ve 2'de yazdıklarını buraya kopyalama.
                Her fikir bu bölümde yalnızca bir kez geçmeli.
            """),
            expected_output=dedent("""\
                '## BÖLÜM 3 — DAVA STRATEJİSİ' ile başlayan Türkçe strateji belgesi.
                A/B/C bölümleri mevcut, tekrar yok, her argüman özgün.
            """),
            agent=uzman,
            callback=_bekle,
        )

        # Her bölüm KENDİ crew'unda koşar — CrewAI event-stack birikimine
        # yapısal bağışıklık: bir bölüm çökse bile diğerleri üretilir.
        parcalar = []

        def _bolum_kos(gorev, ad: str) -> str:
            tek = Crew(agents=[uzman], tasks=[gorev],
                       process=Process.sequential, verbose=True)
            try:
                sonuc = tek.kickoff(inputs={})
                # kickoff dönüşü (CrewOutput) önceliklidir; yoksa task.output'a düş.
                if sonuc is not None and getattr(sonuc, "raw", None):
                    return sonuc.raw
                if gorev.output and gorev.output.raw:
                    return gorev.output.raw
                return str(sonuc) if sonuc else ""
            except Exception as hata:
                print(f"[Dilekce] {ad} bolumu uretilemedi ({type(hata).__name__}): {hata}")
                return ""

        analiz_metni = _bolum_kos(analiz_gorevi, "ANALIZ")
        if analiz_metni:
            parcalar.append(analiz_metni)

        # analiz çıktısını sonraki görevlerin description'ına enjekte et
        _analiz_ozet = analiz_metni[:3000] if analiz_metni else "(analiz üretilemedi)"
        dilekce_gorevi.description += f"\n\n## ANALİZ RAPORU (referans)\n{_analiz_ozet}"
        strateji_gorevi.description += f"\n\n## ANALİZ RAPORU (referans)\n{_analiz_ozet}"

        dilekce_metni = _bolum_kos(dilekce_gorevi, "DILEKCE")
        if dilekce_metni:
            parcalar.append(dilekce_metni)

        strateji_metni = _bolum_kos(strateji_gorevi, "STRATEJI")
        if strateji_metni:
            parcalar.append(strateji_metni)

        # BÖLÜM 4 dogrudan eklenir — LLM dokunmamis, gercek Bedesten verisi
        parcalar.append(emsal_bolumu)

        # BÖLÜM 5 — Sonraki Adimlar: Python uretir, dal + risk-tier duyarli
        parcalar.append(_sonraki_adimlar_olustur(dal, nihai_karar))

        govde = "\n\n".join(parcalar)
        # BÖLÜM 0 — İnceleyen Avukat Notu: Python uretir, en usta eklenir
        avukat_notu = _avukat_notu_olustur(govde, mevzuat_sayisi, emsal_sayisi)
        return avukat_notu + "\n\n" + govde
    finally:
        if _mcp_sahip and _mcp is not None:
            _mcp.stop()
