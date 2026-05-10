# crews/inceleme.py
"""
Alt Hakim ilk derece kararini inceler: ONAYLA veya BOZ.
Cikis: IncelemeOutput (pydantic model)
"""
import json
import re
import time
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_analiz


class IncelemeOutput(BaseModel):
    karar: str    # "ONAYLA" veya "BOZ"
    gerekce: str  # Onay/boz gerekçesi


def calistir(ilk_karar: str, kanunlar: list, alt_hakim_isim: str) -> IncelemeOutput:
    """
    Alt hakim incelemesi. IncelemeOutput doner.
    karar == "ONAYLA" -> router nihai asamaya gecer.
    karar == "BOZ"    -> router yargilamayi tekrar calistirir.
    """
    kanun_listesi = "\n".join(f"  - {k}" for k in kanunlar)

    alt_hakim = Agent(
        role=alt_hakim_isim,
        goal=dedent("""\
            Ilk derece kararini madde madde inceleyip hatalari tespit etmek;
            hukuka uygunsa onaylamak, hata varsa bozmak.
        """),
        backstory=dedent(f"""\
            {alt_hakim_isim} olarak gorev yapan, temyiz incelemesinde
            uzmanlasmis kidemli bir hakimsin. Hukuki hatalari, delil
            degerlendirme eksikliklerini ve usul ihlallerini tespit edersin.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_analiz,
    )

    inceleme_gorevi = Task(
        description=dedent(f"""\
            ## Inceleme Gorevi

            Asagidaki ilk derece kararini incele:

            {ilk_karar}

            Uygulanmasi gereken mevzuat:
            {kanun_listesi}

            Sunlari kontrol et:
            1. Uygulanan kanun maddeleri dogru mu?
            2. Delil degerlendirmesi yeterli ve mantikli mi?
            3. Hukum acik ve uygulanabilir mi?
            4. Usul kurallarina uyulmus mu?

            Karar: yalnizca "ONAYLA" veya "BOZ" yaz.
            Gerekçeni kisaca acikla.
        """),
        expected_output=dedent("""\
            JSON formatinda:
            {{
              "karar": "ONAYLA" veya "BOZ",
              "gerekce": "<kisa_gerekce>"
            }}
        """),
        agent=alt_hakim,
        output_json=IncelemeOutput,
    )

    crew = Crew(
        agents=[alt_hakim],
        tasks=[inceleme_gorevi],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    # sonuc.pydantic bazen None donebiliyor — json_dict ve raw fallback
    if sonuc.pydantic is not None:
        return sonuc.pydantic
    if sonuc.json_dict is not None:
        return IncelemeOutput(**sonuc.json_dict)
    match = re.search(r'\{.*?\}', sonuc.raw, re.DOTALL)
    if match:
        return IncelemeOutput(**json.loads(match.group()))
    raise ValueError(f"Inceleme ciktisi ayristirilamadi: {sonuc.raw}")
