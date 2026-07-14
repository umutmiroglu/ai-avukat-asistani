# crews/yargilama.py
"""
Ilk Derece Hakim + Tuketici Avukati + Karsi Avukat.
Akis: Hakim on degerlendirme -> iki avukat arguman -> Hakim ilk karar.
Cikis: Ilk derece karar metni (str)
"""
import time
import re as _re
from textwrap import dedent
from crewai import Agent, Crew, Process, Task
from crews.common import bekle as _bekle, yargi_mcp_baglanti as _yargi_mcp_baglanti, konsey_yayinci, ARAC_GUVENLIK_KURALI
from crews.llms import llm_analiz
from crews.tools import MevzuatAramaAraci, sanitize_mcp_tools

_RISK_PAT = _re.compile(
    r'R[İI]SK\s+T[İI]ER[İI]\s*:\s*(GREEN|YELLOW|RED)\s*\(%?(\d+)',
    _re.IGNORECASE,
)


def _risk_tieri_cikar(metin: str) -> dict:
    """
    LLM ciktisindan 'RİSK TİERİ: GREEN/YELLOW/RED (%NN)' kalibini parse eder.
    Dondurur: {"tier": "GREEN"|"YELLOW"|"RED"|None, "yuzde": int|None}
    """
    m = _RISK_PAT.search(metin)
    if not m:
        return {"tier": None, "yuzde": None}
    return {"tier": m.group(1).upper(), "yuzde": int(m.group(2))}



def calistir(
    dava_metni: str,
    ilk_derece_hakim_isim: str,
    kanunlar: list,
    dal: str = "tuketici",  # API uyumlulugu icin korundu
    inceleme_gerekce: str = "",
    yargi_araclar: list | None = None,
    mesaj_callback=None,
    deneme=0,
) -> str:
    """
    Ilk derece yargilama oturumunu calistirir.
    yargi_araclar verilirse dis MCP baglantisi kullanilir (router.py tarafindan);
    verilmezse kendi baglantisini kurar (standalone/geriye donuk uyumluluk).
    Dondrulen deger: ilk derece karar belgesi (string).
    """
    kanun_listesi = "\n".join(f"  - {k}" for k in kanunlar)
    boz_notu = ""
    if inceleme_gerekce:
        boz_notu = dedent(f"""\

            ## Onceki Karar Bozulma Gerekçesi
            {inceleme_gerekce}

            Bu sorunlari bu kez gider.
        """)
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

    tum_araclar = [mevzuat_araci] + sanitize_mcp_tools(yargi_araclar)

    try:
        ilk_derece_hakim = Agent(
            role=ilk_derece_hakim_isim,
            goal=dedent("""\
                Davay tarafsiz bicimde degerlendirip her iki avukati dinleyerek
                gerekçeli bir ilk derece karari vermek.
                Kanun metni icin MevzuatAramaAraci, emsal Yargitay/UYAP kararlari
                icin search_bedesten_unified veya search_emsal_detailed_decisions kullan.
            """),
            backstory=dedent(f"""\
                {ilk_derece_hakim_isim} olarak gorev yapan, ilgili hukuk alaninda
                15 yillik deneyime sahip uzman bir hakimsin.
                Kararlarinda delil ustunlugu ilkesini ve hakkaniyet dengesini gozetirsin.
                Bellekten kanun maddeleri veya emsal uretmezsin; araclari kullanarak
                buldugun mevzuati ve Yargitay kararlarini dogrudan alintilarsın.
                {ARAC_GUVENLIK_KURALI}
            """),
            verbose=True,
            allow_delegation=False,
            max_iter=8,
            llm=llm_analiz,
            tools=tum_araclar,
        )

        tuketici_avukati = Agent(
            role="Tuketici / Davaci Haklari Avukati",
            goal=dedent("""\
                Davaci lehine en guclu hukuki argumani olusturmak.
                Kanun metni icin MevzuatAramaAraci, emsal Yargitay/UYAP kararlari
                icin search_bedesten_unified veya search_emsal_detailed_decisions kullan.
            """),
            backstory=dedent(f"""\
                Tuketici ve davaci haklari alaninda uzmanlasmis, 12 yillik
                deneyimli bir avukatsin. Delilleri sistematik sunar,
                kanun maddelerini ve emsal Yargitay kararlarini davaci lehine
                yorumlarsın. Bellekten hukuki kaynak uretmezsin; araclari kullan.
                {ARAC_GUVENLIK_KURALI}
            """),
            verbose=True,
            allow_delegation=False,
            max_iter=8,
            llm=llm_analiz,
            tools=tum_araclar,
        )

        karsi_avukat = Agent(
            role="Davali / Satici Avukati",
            goal=dedent("""\
                Davali lehine tum itirazlari ortaya koyup davay dusurmek.
                Kanun metni icin MevzuatAramaAraci, emsal Yargitay/UYAP kararlari
                icin search_bedesten_unified veya search_emsal_detailed_decisions kullan.
            """),
            backstory=dedent(f"""\
                Kurumsal ve ticari hukukta uzmanlasmis, agresif bir savunma
                avukatisın. Ispat yuku eksikliklerini bulur, alternatif
                hukuki yorumlar uretirsin. Bellekten hukuki kaynak uretmezsin;
                emsal kararlari araclari kullanarak bulursun.
                {ARAC_GUVENLIK_KURALI}
            """),
            verbose=True,
            allow_delegation=False,
            max_iter=8,
            llm=llm_analiz,
            tools=tum_araclar,
        )

        on_degerlendirme = Task(
            description=dedent(f"""\
                ## On Degerlendirme

                Asagidaki davay incele:
                {dava_metni}

                Ilgili mevzuat basliklari (aramanizi yonlendirmek icin):
                {kanun_listesi}

                MevzuatAramaAraci ile kanun maddelerini, search_bedesten_unified
                veya search_emsal_detailed_decisions ile emsal kararlari ara,
                sonra tarafsiz bir on degerlendirme yap:
                1. Uyusmazligin ozeti
                2. Uygulanacak hukuki normlar (kanun maddesi numarasiyla)
                3. Ilgili Yargitay/UYAP emsal kararlari (varsa)
                4. Acik kalan sorular
            """),
            expected_output="Yapilandirilmis Turkce on degerlendirme raporu (kanun maddeleri ve emsal kararlarla destekli).",
            agent=ilk_derece_hakim,
            callback=konsey_yayinci(mesaj_callback, "hakim", "İlk Derece Hakim", deneme),
        )

        davaci_arguman = Task(
            description=dedent("""\
                ## Davaci Avukati - Acilis Beyani

                On degerlendirmeyi dikkate alarak davaci lehine guclu bir
                hukuki arguman olustur. Gerekirse MevzuatAramaAraci ile
                ek kanun maddesi, search_bedesten_unified ile emsal karar ara.

                1. Hukuki dayanak (kanun maddesi numarasiyla)
                2. Emsal Yargitay/UYAP kararlari (davaci lehine)
                3. Delil analizi (davaci lehine yorum)
                4. Talep (somut ve acik)
            """),
            expected_output="Turkce, numarali maddeler halinde davaci beyani (emsal kararlar ve mevzuatla destekli).",
            agent=tuketici_avukati,
            context=[on_degerlendirme],
            callback=konsey_yayinci(mesaj_callback, "davaci", "Davacı Avukatı", deneme),
        )

        davali_arguman = Task(
            description=dedent("""\
                ## Davali Avukati - Savunma Beyani

                Davaci avukatinin beyanini ve on degerlendirmeyi dikkate alarak
                davali lehine kapsamli savunma yaz. Gerekirse MevzuatAramaAraci
                ile ek kanun maddesi, search_bedesten_unified ile emsal karar ara.

                1. Ispat yuku itirazlari (madde numarasiyla)
                2. Alternatif hukuki yorum (emsal karar varsa alintila)
                3. Prosedürel itirazlar (varsa)
                4. Sonuc talebi (reddet / dusur)
            """),
            expected_output="Turkce, agresif ve numarali savunma beyani (emsal kararlar ve mevzuatla destekli).",
            agent=karsi_avukat,
            context=[on_degerlendirme, davaci_arguman],
            callback=konsey_yayinci(mesaj_callback, "davali", "Davalı Avukatı", deneme),
        )

        davaci_cevap = Task(
            description=dedent("""\
                ## Davaci Avukati - Cevaba Cevap (Rebuttal)

                Davali avukatinin savunmasini oku. EN FAZLA 300 KELIME ile
                yalnizca savunmanin en zayif 2 noktasina odaklan:
                1. Davalinin hangi iddiasi delillerle celisiyor?
                2. Davalinin hukuki yorumundaki hata nedir? (madde numarasiyla)

                Yeni arguman ACMA; yalnizca curut. Gerekirse MevzuatAramaAraci kullan.
            """),
            expected_output="Turkce, en fazla 300 kelimelik odakli curutme beyani.",
            agent=tuketici_avukati,
            context=[davali_arguman],
            callback=konsey_yayinci(mesaj_callback, "davaci", "Davacı Avukatı", deneme),
        )

        ilk_karar = Task(
            description=dedent(f"""\
                ## Ilk Derece Karar

                Her iki tarafin beyanlarini degerlendirerek ilk derece kararini ver
                (davaci avukatinin cevaba-cevap/rebuttal beyani dahil).
                Eksik hukuki dayanak icin MevzuatAramaAraci veya
                search_bedesten_unified ile ek arama yap.

                1. Uyusmazlik tespiti
                2. Davaci argümanlarinin degerlendirmesi (rebuttal dahil) (kabul/ret + gerekce)
                3. Davali argümanlarinin degerlendirmesi (kabul/ret + gerekce)
                4. Hukuki gerekce (kanun maddesi + emsal karar numaralarıyla)
                5. HUKÜM: Tek cumlelik net karar
                6. Uygulama talimatlari
                7. RİSK TİERİ: Sonuca gore tek satir ekle:
                   - Guclu dava (>%70): "RİSK TİERİ: GREEN (%XX kazanma ihtimali)"
                   - Orta dava (%40-%70): "RİSK TİERİ: YELLOW (%XX kazanma ihtimali)"
                   - Zayif dava (<%40): "RİSK TİERİ: RED (%XX kazanma ihtimali)"
            {boz_notu}"""),
            expected_output=dedent("""\
                Turkce, mahkeme karari formatinda ilk derece karar belgesi.
                5. maddede tek cumlelik hukum acikca yer almali.
            """),
            agent=ilk_derece_hakim,
            context=[on_degerlendirme, davaci_arguman, davali_arguman, davaci_cevap],
            callback=konsey_yayinci(mesaj_callback, "hakim", "İlk Derece Hakim", deneme),
        )

        crew = Crew(
            agents=[ilk_derece_hakim, tuketici_avukati, karsi_avukat],
            tasks=[on_degerlendirme, davaci_arguman, davali_arguman, davaci_cevap, ilk_karar],
            process=Process.sequential,
            verbose=True,
        )
        sonuc = crew.kickoff(inputs={})
        return str(sonuc)
    finally:
        if _mcp_sahip and _mcp is not None:
            _mcp.stop()
