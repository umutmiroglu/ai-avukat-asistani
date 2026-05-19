# crews/nihai.py
"""
Bas Hakim taslak nihai hukum yazar.
Bas Anti-Hakim devil's advocate itirazı yapar.
Bas Hakim itirazı yanitlar ve hukmu kilitler.
Cikis: Nihai karar belgesi (str)
"""
import time
import re as _re
from textwrap import dedent
from crewai import Agent, Crew, Process, Task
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


def _bekle(_):
    pass  # Groq TPM limiti icin gerekiyordu; Gemini'de rate limit yok


def _yargi_mcp_baglanti(tool_names: list[str]):
    """
    Yargi-MCP STDIO sunucusuna baglanir, istenen araclari dondurur.
    Basarisiz olursa bos liste dondurur (ChromaDB fallback).
    Donenler: (adapter | None, [tool, ...])
    """
    try:
        from mcp import StdioServerParameters
        from crewai_tools import MCPServerAdapter
        adapter = MCPServerAdapter(
            StdioServerParameters(command="yargi-mcp", args=[]),
            *tool_names,
            connect_timeout=30,
        )
        araclar = adapter.tools
        print(f"[Yargi MCP] {len(araclar)} canli mahkeme karari araci baglandi.")
        return adapter, araclar
    except Exception as hata:
        print(f"[UYARI] Yargi MCP baglanamaadi ({hata}) — sadece ChromaDB kullaniliyor.")
        return None, []


def calistir(ilk_karar: str, inceleme_gerekce: str = "", yargi_araclar: list | None = None) -> str:
    """
    Nihai oturumu calistirir. Nihai karar belgesini string olarak doner.
    yargi_araclar verilirse dis MCP baglantisi kullanilir; verilmezse kendi kurar.
    """
    inceleme_notu = ""
    if inceleme_gerekce:
        inceleme_notu = dedent(f"""\

            ## Alt Hakim Inceleme Bulgulari
            {inceleme_gerekce}

            Nihai kararda bu bulgulara yanit ver.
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
        bas_hakim = Agent(
            role="Bas Hakim",
            goal=dedent("""\
                Incelemeden gecmis ilk derece kararini esas alarak baglayi,
                tartismaya kapali nihai hukmu kurmak.
                Kanun metni icin MevzuatAramaAraci, emsal Yargitay/UYAP kararlari
                icin search_bedesten_unified veya search_emsal_detailed_decisions kullan.
            """),
            backstory=dedent("""\
                Turk yargisinin en ust kademesinde 25 yil gorev yapmis,
                emsal olusturan kararlariyla tanınan bir bas hakimsin.
                Kararlarin hem hukuka hem hakkaniyete uygun olmasini saglarsin.
                Bellekten kaynak uretmezsin; mevzuat ve Yargitay emsal araclari
                kullanarak buldugun kaynaklari dogrudan alintilarsın.
            """),
            verbose=True,
            allow_delegation=False,
            llm=llm_analiz,
            tools=tum_araclar,
        )

        bas_anti_hakim = Agent(
            role="Bas Denetim Hakimi (Devil's Advocate)",
            goal=dedent("""\
                Nihai hukumun en zayif hukuki noktasini bulmak ve guclu bir
                itiraz gelistirmek — kararin saglamligini test etmek.
                Kanun metni icin MevzuatAramaAraci, alternatif emsal icin
                search_bedesten_unified veya search_emsal_detailed_decisions kullan.
            """),
            backstory=dedent("""\
                Hukuki hatalarin onune gecmek icin gorevlendirilmis bagimsiz
                bir denetim hakimsin. Karari savunmak degil, zayif yonlerini
                ortaya cikarmak senin gorevın. Itirazin gucluys karar revize edilir.
                Bellekten kaynak uretmezsin; araclari kullanarak alternatif emsal bulursun.
            """),
            verbose=True,
            allow_delegation=False,
            llm=llm_analiz,
            tools=tum_araclar,
        )

        taslak_gorev = Task(
            description=dedent(f"""\
                ## Nihai Hukum Taslagi

                Asagidaki onaylanmis ilk derece kararini esas al:

                {ilk_karar}

                MevzuatAramaAraci ile ek hukuki dayanak, search_bedesten_unified
                veya search_emsal_detailed_decisions ile emsal Yargitay karari ara.
                Baglayi nihai hukmu yaz:
                1. Nihai uyusmazlik tespiti
                2. Hukuki gerekce (kanun maddesi + emsal karar numarasiyla)
                3. HUKUM: Tek cumlelik, kesin karar
                4. Uygulama talimatlari (sureler dahil)
            {inceleme_notu}"""),
            expected_output="Turkce, mahkeme karari formatinda nihai hukum taslagi.",
            agent=bas_hakim,
            callback=_bekle,
        )

        itiraz_gorev = Task(
            description=dedent("""\
                ## Devil's Advocate Itirazi

                Bas Hakim'in nihai hukum taslagini oku.
                MevzuatAramaAraci veya search_bedesten_unified ile
                alternatif hukuki dayanak ara.
                Kararin EN ZAYIF tek hukuki noktasini belirle ve
                guclu bir itiraz gelistir:
                - Hangi madde yanlis uygulanmis?
                - Hangi delil goz ardi edilmis?
                - Alternatif yorumla sonuc nasil degisirdi?

                Amacin karari bozmak degil, saglamligini test etmek.
            """),
            expected_output="Turkce, odakli ve gerekçeli tek-nokta itiraz belgesi.",
            agent=bas_anti_hakim,
            context=[taslak_gorev],
            callback=_bekle,
        )

        yanit_gorev = Task(
            description=dedent("""\
                ## Nihai Hukumun Kilitlenmesi

                Denetim Hakim'inin itirazini oku ve yanitla:
                1. Itirazin kabul edilen yonleri (varsa) ve revizyon
                2. Itirazin reddedilen yonleri ve gerekçesi
                3. KILITLENMIS NIHAI HUKUM: Tek cumlelik kesin karar
                4. RİSK TİERİ: Ilk derece degerlendirmesini gozden gecirerek guncelle:
                   "RİSK TİERİ: GREEN/YELLOW/RED (%XX kazanma ihtimali)"

                Bu karar tartismaya kapalidir.
            """),
            expected_output=dedent("""\
                Turkce nihai karar belgesi. Itiraz yaniti ve
                "KILITLENMIS NIHAI HUKUM" basligi altinda tek cumlelik hukum icermeli.
            """),
            agent=bas_hakim,
            context=[taslak_gorev, itiraz_gorev],
        )

        crew = Crew(
            agents=[bas_hakim, bas_anti_hakim],
            tasks=[taslak_gorev, itiraz_gorev, yanit_gorev],
            process=Process.sequential,
            verbose=True,
        )
        sonuc = crew.kickoff(inputs={})
        return str(sonuc)
    finally:
        if _mcp_sahip and _mcp is not None:
            _mcp.stop()
