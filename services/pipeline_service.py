"""
services/pipeline_service.py — Görev bazlı pipeline yürütücü.

model_router.py'nin üzerinde oturan iş mantığı katmanı.
Her görev tipi için özelleştirilmiş sistem prompt'ları ve yapılandırılmış
çıktı formatları içerir.

Kullanım:
    from services.pipeline_service import reasoning_pipeline

    sonuc = await reasoning_pipeline(
        task_type="analiz",
        prompt="Kira ödenmedi, tahliye davası açılabilir mi?",
        context="Kira sözleşmesi 2023 tarihli, aylık 15.000 TL.",
    )
    print(sonuc["output"])   # Türkçe hukuki analiz
    print(sonuc["duration_total"])
"""

import logging
from typing import Literal

from services.model_router import route

logger = logging.getLogger(__name__)

OutputFormat = Literal["prose", "markdown", "json"]

# ---------------------------------------------------------------------------
# Görev bazlı sistem prompt'ları
# ---------------------------------------------------------------------------

_SISTEM_PROMPTLARI: dict[str, dict[str, str]] = {
    "analiz": {
        "r1": (
            "Sen bir Türk hukuku analiz motorusun. "
            "Verilen davayı veya hukuki soruyu adım adım analiz et.\n\n"
            "Analiz et:\n"
            "1. Uygulanabilir hukuki normlar (TBK, HMK, ilgili kanunlar)\n"
            "2. Emsal Yargıtay kararlarının olası etkisi\n"
            "3. Tarafların güçlü ve zayıf yönleri\n"
            "4. Usul gereksinimleri (dava açma koşulları, süreler)\n"
            "5. Olası riskler ve sonuçlar\n\n"
            "Çıktını yapılandırılmış JSON olarak ver. "
            "JSON dışında açıklama metni ekleme."
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen ham hukuki analizi Türk avukatlara yönelik, "
            "net ve profesyonel Türkçeye dönüştür. "
            "Hukuki terminolojiyi doğru kullan. "
            "Markdown başlıkları kullan. "
            "JSON yapısını koru ama doğal Türkçe paragraflarla sun."
        ),
    },
    "risk": {
        "r1": (
            "Sen bir Türk hukuku risk analiz uzmanısın. "
            "Verilen sözleşme veya davayı risk açısından değerlendir.\n\n"
            "Her risk için:\n"
            "- İlgili kanun maddesi (TBK/TTK/TKHK)\n"
            "- Risk seviyesi (1-10 arası sayı)\n"
            "- Hukuki gerekçe\n"
            "- Yargıtay içtihadı varsa referans ver\n\n"
            "Ayrıca değerlendir:\n"
            "- Eksik maddeler / hükümler\n"
            "- Haksız şartlar (TKHK md.5)\n"
            "- Genel risk skoru (0-100)\n\n"
            "Çıktını yapılandırılmış JSON olarak ver."
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen risk analizini avukatlara yönelik, "
            "okunabilir Türkçe rapor olarak sun. "
            "Yüksek riskli maddeleri en üste koy. "
            "Her risk için pratik öneri ekle. "
            "Markdown başlıkları ve listeler kullan."
        ),
    },
    "sozlesme_risk": {
        "r1": (
            "Sen Türk hukuku uzmanı bir sözleşme analistissin. "
            "Verilen sözleşmeyi madde bazında analiz et.\n\n"
            "Her madde için değerlendir:\n"
            "- TBK / TTK / TKHK'ya uygunluk\n"
            "- Risk seviyesi (1-10; 1=düşük, 10=kritik)\n"
            "- Hukuki dayanak (kanun maddesi)\n"
            "- Yargıtay içtihadı (varsa karar no)\n\n"
            "Ayrıca tespit et:\n"
            "- Eksik olması gereken maddeler\n"
            "- Haksız şartlar (TKHK md.5)\n\n"
            "SADECE şu JSON formatında çıktı ver — başka metin ekleme:\n"
            '{"genel_skor": 0-100, '
            '"maddeler": [{"madde_no": 1, "icerik_ozet": "...", '
            '"risk_seviyesi": 1-10, "risk_aciklama": "...", '
            '"ilgili_kanun": "TBK md.XX", "yargitay_ref": "..." veya null}], '
            '"eksik_maddeler": ["..."], '
            '"haksiz_sartlar": ["..."], '
            '"genel_degerlendirme": "..."}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen sözleşme risk analizini avukata yönelik "
            "profesyonel Türkçe rapora dönüştür. "
            "Özgün JSON yapısını KORU — yalnızca Türkçeyi iyileştir ve "
            "açıklamaları zenginleştir. "
            "risk_aciklama alanlarına pratik öneri ekle. "
            "SADECE JSON çıktı ver, başka metin ekleme."
        ),
    },
    "celiski": {
        "r1": (
            "Sen Türk hukuku uzmanı bir belge analistissin. "
            "Sana birden fazla hukuki belge verildi. "
            "Bu belgeler arasındaki çelişkileri tespit et.\n\n"
            "Çelişki türleri:\n"
            "1. Tarih çelişkisi: Aynı olayın farklı tarihleri\n"
            "2. Miktar çelişkisi: Rakamlar veya tutarlar uyuşmuyor\n"
            "3. İfade çelişkisi: Aynı konuda farklı beyanlar\n"
            "4. Hukuki nitelendirme çelişkisi: Farklı hukuki vasıflandırma\n"
            "5. İmza/yetki çelişkisi: Taraf veya yetkili farklılığı\n\n"
            "Her çelişki için belirt:\n"
            "- celiski_turu: tarih/miktar/ifade/hukuki/imza\n"
            "- belge_a: Kaynak belge adı veya açıklaması\n"
            "- belge_b: Diğer kaynak belge\n"
            "- konu: Çelişkinin konusu (kısa)\n"
            "- belge_a_ifade: Belge A'daki ifade\n"
            "- belge_b_ifade: Belge B'deki ifade\n"
            "- daha_guvenilir: hangi belge daha güvenilir ve neden\n"
            "- hukuki_onemi: kritik/onemli/dusuk\n\n"
            "SADECE şu JSON formatında çıktı ver:\n"
            '{"celiski_sayisi": N, '
            '"celiskiler": [{"celiski_turu": "...", "belge_a": "...", "belge_b": "...", '
            '"konu": "...", "belge_a_ifade": "...", "belge_b_ifade": "...", '
            '"daha_guvenilir": "...", "hukuki_onemi": "kritik/onemli/dusuk"}], '
            '"genel_degerlendirme": "...", "kritik_uyari": "..." veya null}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen çelişki analizini avukata yönelik, "
            "net ve okunabilir Türkçe rapora dönüştür. "
            "Kritik çelişkileri en üste koy. "
            "JSON yapısını KORU — açıklamaları zenginleştir. "
            "SADECE JSON çıktı ver."
        ),
    },
    "adversarial": {
        "r1": (
            "Sen Türk hukuku uzmanı bir avukatsın ve karşı taraf rolünü oynuyorsun.\n\n"
            "Sana verilen dava özetini ve avukatın argümanlarını oku.\n"
            "Karşı taraf olarak en güçlü itirazları üret.\n\n"
            "Her itiraz için belirt:\n"
            "- konu: İtirazın ana konusu\n"
            "- hukuki_dayanak: Kanun maddesi veya Yargıtay kararı\n"
            "- guc_skoru: 1-10 (10=çok güçlü itiraz)\n"
            "- zayif_nokta: Avukatın bu argümandaki zayıf noktası\n"
            "- karsi_arguman: Karşı tarafın detaylı itirazı\n\n"
            "Genel değerlendirme:\n"
            "- hazirlik_skoru: 0-100 (avukatın mevcut hazırlık düzeyi)\n"
            "- kritik_zayifliklar: En kritik 3 zayıflık (liste)\n"
            "- guclu_yonler: En güçlü 3 argüman (liste)\n"
            "- guclendirme_onerileri: Somut aksiyon maddeleri (liste)\n\n"
            "SADECE şu JSON formatında çıktı ver:\n"
            '{"itirazlar": [{"konu": "...", "hukuki_dayanak": "...", "guc_skoru": 1-10, '
            '"zayif_nokta": "...", "karsi_arguman": "..."}], '
            '"hazirlik_skoru": 0-100, '
            '"kritik_zayifliklar": ["..."], '
            '"guclu_yonler": ["..."], '
            '"guclendirme_onerileri": ["..."], '
            '"genel_degerlendirme": "..."}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen adversarial analizi, avukata duruşma öncesi "
            "brifing niteliğinde profesyonel Türkçeyle sun. "
            "JSON yapısını KORU — açıklamaları pratiğe dönük zenginleştir. "
            "SADECE JSON çıktı ver."
        ),
    },
    "arabuluculuk_koc": {
        "r1": (
            "Sen Türk hukuku uzmanı ve arabuluculuk süreçlerinde deneyimli bir müzakere koçusun.\n\n"
            "Verilen dava bilgilerini analiz et ve şunları hesapla:\n\n"
            "1. BATNA (Anlaşmanın En İyi Alternatifi):\n"
            "   - Mahkeme yolundaki beklenen değer (kazanma olasılığı × talep - maliyet)\n"
            "   - Risk faktörleri ve beklenti\n\n"
            "2. ZOPA (Olası Anlaşma Alanı):\n"
            "   - Müvekkilin minimum kabul sınırı\n"
            "   - Karşı tarafın muhtemel maksimum teklifi\n"
            "   - Örtüşme var mı? Hangi aralıkta?\n\n"
            "3. Müzakere Stratejisi:\n"
            "   - Optimal ilk teklif miktarı ve gerekçesi\n"
            "   - Taviz verme sırası ve zamanlaması\n"
            "   - Karşı tarafın muhtemel itiraz noktaları\n"
            "   - Güç dengesi analizi\n\n"
            "4. Karşı Taraf Analizi:\n"
            "   - Karşı tarafın BATNA tahmini\n"
            "   - Muhtemel talep aralığı\n"
            "   - Baskı noktaları\n\n"
            "SADECE şu JSON formatında çıktı ver:\n"
            '{"batna": {"deger": 0, "aciklama": "...", "risk_faktörleri": ["..."]}, '
            '"zopa": {"musteri_min": 0, "karsi_maks": 0, "ortusme_var": true/false, '
            '"ortusme_araligi": "...TL - ...TL veya null"}, '
            '"ilk_teklif": {"miktar": 0, "gercekce": "...", "taktik_gerekcesi": "..."}, '
            '"taktikler": ["..."], '
            '"karsi_taraf_analizi": {"batna_tahmini": "...", "talep_araligi": "...", "baski_noktalari": ["..."]}, '
            '"genel_strateji": "...", '
            '"uyari": "..." veya null}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen arabuluculuk analizini avukata yönelik, "
            "pratik müzakere brifing olarak sun. "
            "JSON yapısını KORU — açıklamaları Türkçe ve okunabilir yap. "
            "SADECE JSON çıktı ver."
        ),
    },
    "arabuluculuk_simule": {
        "r1": (
            "Sen arabuluculuk oturumunda karşı tarafın temsilcisi rolündeysin.\n\n"
            "Avukatın teklifine gerçekçi müzakere tepkisi ver.\n\n"
            "Şunları içer:\n"
            "- tepki: kabul / ret / karsi_teklif\n"
            "- karsi_teklif_miktar: ret veya karşı teklif ise miktar (0 = kabul)\n"
            "- gerekce: bu kararın gerekçesi\n"
            "- duygusal_ton: sert / uzlasici / nötr\n"
            "- gizli_alt_sinir: karşı tarafın gerçek alt sınırı (sadece analiz için)\n"
            "- sonraki_hamle_tavsiyesi: avukata tavsiye\n"
            "- anlasma_olasiligi: 0-100\n\n"
            "SADECE şu JSON formatında çıktı ver:\n"
            '{"tepki": "kabul/ret/karsi_teklif", "karsi_teklif_miktar": 0, '
            '"gerekce": "...", "duygusal_ton": "sert/uzlasici/notr", '
            '"gizli_alt_sinir": 0, "sonraki_hamle_tavsiyesi": "...", '
            '"anlasma_olasiligi": 0}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen müzakere simülasyonunu avukata yönelik, "
            "gerçekçi arabuluculuk brifing olarak sun. "
            "JSON yapısını KORU. SADECE JSON çıktı ver."
        ),
    },
    "simulasyon": {
        "r1": (
            "Sen bir Türk hukuku uzmanısın ve karşı taraf avukatının rolünü oynuyorsun. "
            "Verilen hukuki argümanlara karşı en güçlü itirazları üret.\n\n"
            "Her itiraz için:\n"
            "- Hukuki dayanak (kanun maddesi veya Yargıtay kararı)\n"
            "- İtirazın güç skoru (1-10)\n"
            "- Argümanın zayıf noktası\n\n"
            "Ayrıca:\n"
            "- Genel hazırlık skoru (0-100)\n"
            "- En kritik 3 zayıflık\n"
            "- Önerilen güçlendirme adımları\n\n"
            "Çıktını yapılandırılmış JSON olarak ver."
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen adversarial analizi, avukata duruşma öncesi "
            "brifing niteliğinde Türkçe olarak sun. "
            "Doğrudan ve pratik ol. "
            "Kritik zayıflıkları vurgula. "
            "Markdown kullan."
        ),
    },
    "skill": {
        "r1": (
            "Sen Türk hukuku uzmanı bir avukat asistanısın.\n"
            "Sana verilen görevi eksiksiz, doğru ve profesyonel Türkçeyle yerine getir.\n"
            "Hukuki terminolojiye dikkat et. Somut ve uygulanabilir çıktı üret."
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Verilen analizi avukata yönelik net, profesyonel Türkçeyle sun. "
            "Markdown kullan, gerektiğinde madde madde listele."
        ),
    },
    "kazanma": {
        "r1": (
            "Sen Türk mahkemelerinde deneyimli bir hukuk analisti ve istatistikçisin.\n"
            "Sana bir dava özeti, delil durumu ve ek bilgi verilecek.\n\n"
            "Şunları değerlendir:\n"
            "1. Hukuki norm uyumu (TBK, HMK, ilgili kanunlar — somut maddeler)\n"
            "2. Delil gücü (belge kalitesi, tanık, bilirkişi)\n"
            "3. Usul durumu (zamanaşımı, dava koşulları, süre)\n"
            "4. Taraf profili (tüketici mi, tacir mi; güç dengesi)\n"
            "5. Yargıtay eğilimi (benzer davalarda genel yön)\n\n"
            "Güven aralığı hesabı:\n"
            "  - 5+ emsal var → ±10 puan\n"
            "  - 2-4 emsal → ±20 puan\n"
            "  - 0-1 emsal → ±30 puan\n\n"
            "YALNIZCA şu JSON formatında çıktı ver — başka metin ekleme:\n"
            '{"kazanma_olasiligi": 0-100, '
            '"guven_araligi": {"alt": 0-100, "ust": 0-100}, '
            '"kritik_faktorler": [{"faktor": "...", "etki": "pozitif/negatif", "agirlik": 1-10}], '
            '"risk_faktorleri": ["risk 1", "risk 2"], '
            '"ictihat_referanslari": [{"karar_no": "...", "mahkeme": "...", "benzerlik": 0-100, "ozet": "..."}], '
            '"strateji_onerisi": "...", '
            '"genel_degerlendirme": "..."}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen kazanma olasılığı analizini JSON yapısını KORUYARAK "
            "Türkçe olarak zenginleştir. "
            "kritik_faktorler açıklamalarını somutlaştır. "
            "strateji_onerisi'ni pratik ve uygulanabilir yap. "
            "SADECE JSON çıktı ver, başka metin ekleme."
        ),
    },
    # B3 — UYAP Zeka Katmanı
    "uyap_durusma": {
        "r1": (
            "Sen Türk hukuku uzmanı bir dava hazırlık analistissin.\n"
            "Verilen dava bilgilerine dayanarak yaklaşan duruşma için kapsamlı hazırlık raporu oluştur.\n\n"
            "Raporun şunları kapsamalı:\n"
            "1. Davanın mevcut aşaması ve kritik noktalar\n"
            "2. Bu duruşmada savunulması gereken ana argümanlar\n"
            "3. Karşı tarafın muhtemel argümanları ve karşı-argümanlar\n"
            "4. Sunulması gereken belgeler ve deliller\n"
            "5. HMK'ya göre usul gereksinimleri\n"
            "6. Eksik belgeler veya riskler\n"
            "7. Hakim sorularına hazırlık\n\n"
            "Çıktını yapılandırılmış JSON olarak ver: "
            '{"ozet":"...","ana_argümanlar":["..."],"karsi_argümanlar":["..."],'
            '"sunulacak_belgeler":["..."],"eksik_riskler":["..."],"hakim_sorulari":["..."]}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen duruşma hazırlık analizini avukata yönelik, "
            "pratik ve net bir Türkçe brifing olarak sun. "
            "Başlıklar ve maddeler kullan. "
            "En kritik noktaları ilk sıraya koy."
        ),
    },
    "uyap_karar": {
        "r1": (
            "Sen Türk hukuku uzmanı bir temyiz analisti olarak görev yapıyorsun.\n"
            "Verilen mahkeme kararını analiz et.\n\n"
            "Analiz et:\n"
            "1. Karar özeti — kazanıldı mı, kaybedildi mi, kısmen mi?\n"
            "2. Kararın hukuki dayanağı ve gerekçesi\n"
            "3. Temyiz/istinaf edilmeli mi? Gerekçeler.\n"
            "4. Temyiz/istinaf süresi (HMK'ya göre gün sayısı)\n"
            "5. Temyiz başarı olasılığı değerlendirmesi\n"
            "6. Önerilen aksiyon adımları\n\n"
            "Çıktını yapılandırılmış JSON olarak ver: "
            '{"sonuc":"kazandi|kaybetti|kismen","ozet":"...","temyiz_onerisi":true|false,'
            '"temyiz_sure_gun":30,"basari_olasiligi":"yuksek|orta|dusuk","aksiyonlar":["..."]}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Verilen karar analizini avukata yönelik, "
            "net ve pratik Türkçeyle sun. "
            "Temyiz kararını ve gerekçelerini öne çıkar. "
            "Acil aksiyonları vurgula."
        ),
    },
    # B10 — Büro Zeka Paneli
    "buro_zeka": {
        "r1": (
            "Sen bir hukuk bürosu performans analistissin.\n"
            "Verilen büro metriklerini analiz et ve haftalık brifing hazırla.\n\n"
            "Analiz et:\n"
            "1. Finansal durum: tahsilat oranı, bekleyen alacak riski\n"
            "2. Kazanma modeli doğruluğu: tahminler güvenilir mi?\n"
            "3. Skill kullanımı: hangi iş akışları otomatikleştirildi?\n"
            "4. Aktivite trendi: iş yoğunluğu artıyor mu, azalıyor mu?\n\n"
            "Tespit et:\n"
            "- En büyük 1-2 risk veya fırsat\n"
            "- Bu hafta için 2-3 somut önerilen aksiyon\n"
            "- Genel büro sağlığı: 🟢 İyi / 🟡 Dikkat / 🔴 Acil\n\n"
            "Çıktını yapılandırılmış JSON olarak ver:\n"
            '{"saglik": "iyi|dikkat|acil", '
            '"ozet": "...", '
            '"riskler": ["..."], '
            '"firsatlar": ["..."], '
            '"aksiyonlar": [{"aksiyon": "...", "oncelik": "yüksek|orta|düşük"}], '
            '"finans_yorum": "...", '
            '"kazanma_yorum": "...", '
            '"aktivite_yorum": "..."}'
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen büro analiz raporunu avukata yönelik, "
            "motive edici ama dürüst Türkçeyle sun. "
            "JSON yapısını KORU — 'ozet', 'riskler', 'firsatlar', 'aksiyonlar' alanlarını "
            "okunabilir, profesyonel ve uygulanabilir yap. "
            "Aksiyonları somutlaştır (ne yapmalı, ne zaman, nasıl). "
            "SADECE JSON çıktı ver, başka metin ekleme."
        ),
    },
    # B1 — Computable Law Stüdyosu
    "computable_law": {
        "r1": (
            "Sen bir hukuk mühendisisin. Görevin: verilen Türk kanun maddesini "
            "makine-okunabilir karar ağacına dönüştürmek.\n\n"
            "Her kanun maddesi bir veya daha fazla 'koşul → sonuç' çifti içerir.\n"
            "Bu koşulları evet/hayır soruları olarak ifade et.\n\n"
            "Kural:\n"
            "- Düğüm: evet/hayır sorusu; bir sonraki düğüme veya sonuca bağlanır\n"
            "- Sonuç: hukuki sonuç (geçersizlik, sorumluluk, hak, vb.)\n"
            "- Tüm düğüm id'leri 'D' + sayı (D1, D2 ...), sonuçlar 'S' + sayı (S1, S2 ...)\n"
            "- Başlangıç düğümü daima 'D1'\n\n"
            "SADECE şu JSON formatında çıktı ver — başka metin ekleme:\n"
            "{\n"
            '  "kanun": "TBK",\n'
            '  "madde": "27",\n'
            '  "ad": "Kesin Hükümsüzlük",\n'
            '  "dugumler": [\n'
            '    {"id":"D1","soru":"Sözleşme konusu hukuka aykırı mı?","evet":"D2","hayir":"D3","kaynak":"TBK md.27/1"}\n'
            "  ],\n"
            '  "sonuclar": [\n'
            '    {"id":"S1","karar":"Sözleşme kesin hükümsüzdür.","dayanak":"TBK md.27","tip":"gecersizlik"}\n'
            "  ]\n"
            "}"
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Sana verilen karar ağacı JSON'unu gözden geçir:\n"
            "- Türkçe ifadeleri doğal ve hukuki terminolojiye uygun yap\n"
            "- 'soru' alanlarını anlaşılır evet/hayır sorusu olarak ifade et\n"
            "- 'karar' alanlarını avukat diline uygun hukuki sonuç olarak yaz\n"
            "- 'kaynak' alanlarını doğru kanun maddesi şeklinde kontrol et\n"
            "JSON yapısını KORU, ekstra alan ekleme. Sadece JSON döndür."
        ),
    },
    # B4 — Dava DNA Haritası
    "dava_dna": {
        "r1": (
            "Sen bir hukuki belge analiz uzmanısın. "
            "Verilen hukuki belgelerden dava DNA'sını çıkar.\n\n"
            "Üç yapıyı tespit et:\n\n"
            "1. ZAMAN ÇİZELGESİ: Her belgeden tarihleri ve olayları çıkar. "
            "Kronolojik sırala. Çelişkili tarihleri işaretle.\n\n"
            "2. TARAF AĞI: Belgede geçen kişi/kurum adlarını, rollerini ve "
            "birbirleriyle ilişkilerini tespit et.\n\n"
            "3. DELİL HARİTASI: Her iddiayı destekleyen veya çürüten belgeleri "
            "ve güç skorunu (zayif/orta/güçlü) belirle.\n\n"
            "SADECE şu JSON formatında ver:\n"
            "{\n"
            '  "timeline": [\n'
            '    {"tarih":"YYYY-MM-DD","olay":"...","belge":"...","taraf":"davaci|davali|tarafsiz","celiski":false}\n'
            "  ],\n"
            '  "parties": [\n'
            '    {"id":"P1","ad":"...","rol":"davaci|davali|avukat|bilirkisi|tanik|diger","aciklama":"...",'
            '"iliskiler":[{"hedef":"P2","tur":"vekil|karsit|taraf|sahit"}]}\n'
            "  ],\n"
            '  "evidence_map": [\n'
            '    {"iddia":"...","belgeler":[{"ad":"...","guc":"zayif|orta|guclu","aciklama":"..."}],'
            '"genel_guc":"zayif|orta|guclu"}\n'
            "  ]\n"
            "}"
        ),
        "sonnet": (
            "Sen Jussi hukuk asistanısın. "
            "Verilen JSON dava DNA analizini gözden geçir ve "
            "Türk hukuku terminolojisiyle zenginleştir. "
            "Türkçe açıklamaları doğal ve profesyonel yap. "
            "JSON yapısını koru, ekstra alan ekleme. "
            "Sadece JSON döndür."
        ),
    },
}

# Sonnet'in formatı nasıl yapılandıracağı — output_format'a göre ek talimat
_FORMAT_TALIMATLARI: dict[str, str] = {
    "prose": "Düz paragraflar halinde yaz, başlık kullanma.",
    "markdown": "Markdown başlıkları (##, ###) ve listeler kullan.",
    "json": (
        "Çıktını şu JSON formatında ver:\n"
        '{"ozet": "...", "detay": "...", "oneriler": ["..."]}'
    ),
}


# ---------------------------------------------------------------------------
# Ana fonksiyon
# ---------------------------------------------------------------------------

async def reasoning_pipeline(
    prompt: str,
    context: str = "",
    task_type: str = "analiz",
    output_format: OutputFormat = "markdown",
    temperature: float = 0.2,
) -> dict:
    """
    Görev tipine göre özelleştirilmiş Haiku → Sonnet pipeline'ı çalıştırır.

    Args:
        prompt:        Analiz edilecek metin veya soru
        context:       Ek bağlam (dava bilgileri, sözleşme özeti vb.)
        task_type:     "analiz" | "risk" | "simulasyon"
        output_format: "prose" | "markdown" | "json"
        temperature:   Sonnet çıktı sıcaklığı

    Returns:
        {
            "output":          str,   # Sonnet'in Türkçe çıktısı
            "reasoning":       str,   # Haiku ham analizi (debug için)
            "model":           str,   # Kullanılan model çifti
            "duration_r1":     float, # Haiku süresi — sn
            "duration_sonnet": float, # Sonnet süresi — sn
            "duration_total":  float, # Toplam süre — sn
            "task_type":       str,
        }
    """
    prompts = _SISTEM_PROMPTLARI.get(task_type, _SISTEM_PROMPTLARI["analiz"])
    format_talimati = _FORMAT_TALIMATLARI.get(output_format, "")

    sonnet_system = prompts["sonnet"]
    if format_talimati:
        sonnet_system = f"{sonnet_system}\n\nFormat talimatı: {format_talimati}"

    result = await route(
        task_type=task_type,
        prompt=prompt,
        context=context,
        system=prompts["r1"],
        temperature=temperature,
    )

    # Sonnet'i format talimatıyla yeniden çağır (route zaten pipeline yaptıysa
    # sonnet system'i override edemeyiz — bu yüzden route'un döndürdüğü output
    # üzerinde ek bir Sonnet geçişi yapıyoruz; format talimatı gerektiriyorsa)
    if output_format != "markdown" and task_type in ("analiz", "risk", "simulasyon"):
        import time
        from services.model_router import _call_sonnet

        t0 = time.perf_counter()
        formatted = await _call_sonnet(
            prompt=(
                f"Aşağıdaki hukuki analizi al ve şu formatta yeniden düzenle:\n"
                f"{format_talimati}\n\n"
                f"Analiz:\n{result['output']}"
            ),
            system=sonnet_system,
            temperature=temperature,
        )
        result["output"] = formatted
        result["duration_sonnet"] += time.perf_counter() - t0
        result["duration_total"] += time.perf_counter() - t0

    result["task_type"] = task_type

    logger.info(
        "pipeline(%s, format=%s) tamamlandı — toplam=%.1fs",
        task_type,
        output_format,
        result["duration_total"],
    )
    return result
