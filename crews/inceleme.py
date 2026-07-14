# crews/inceleme.py
"""
Alt Hakim ilk derece kararini inceler: ONAYLA veya BOZ.
Cikis: IncelemeOutput (pydantic model)
"""
import json
import re
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
# Araç kullanmayan crew — güçlü yazım/muhakeme modeli kullanılır (hibrit strateji)
from crews.llms import llm_yazim


class IncelemeOutput(BaseModel):
    karar: str                           # "ONAYLA" veya "BOZ"
    gerekce: str                         # Özet gerekçe
    yapisal_sorunlar: list[str] = []     # Hüküm yapısı sorunları
    analiz_eksiklikleri: list[str] = []  # Analiz eksiklikleri + [DOGRULA] flag
    usul_ihlalleri: list[str] = []       # Prosedür ihlalleri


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
            Ilk derece kararini once butunsel oku, karar turunu tespit et.
            Sonra sirayla: yapisal sorunlar → analiz eksiklikleri → usul ihlalleri.
            Hukuka uygunsa onayla, hata varsa bozmak icin 3 alanli yapili cikti uret.
        """),
        backstory=dedent(f"""\
            {alt_hakim_isim} olarak temyiz incelemesinde uzmanlasmis kidemli bir hakimsin.
            Once kararin butununü okur, acele etmezsin.
            Yapisal sorun varsa usul incelemesine gecmeden once onu cozersun.
            Hukuki cikarimlarin emin olmadiklarina [DOGRULA] etiketi koyarsun.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_yazim,
    )

    inceleme_gorevi = Task(
        description=dedent(f"""\
            ## Inceleme Gorevi

            Asagidaki ilk derece kararini incele:

            {ilk_karar}

            Uygulanmasi gereken mevzuat:
            {kanun_listesi}

            ### Inceleme Protokolu (sirayi atla ma)

            **Adim 1 — Butunsel Okuma**
            Karari tepeden tirnaga oku. Ilk gordugune tepki verme.
            Karar turunu tespit et: tazminat / alacak / icra / ceza / idare / diger.

            **Adim 2 — Yapisal Sorunlar (once)**
            - Huküm bolumu var mi?
            - Talep ile sonuc ortusuyor mu?
            - Gerekce ile huküm tutarli mi?
            Sorun yoksa `yapisal_sorunlar` listesi bos kalir.

            **Adim 3 — Analiz Eksiklikleri**
            - Uygulanan kanun maddeleri dogru mu?
            - Madde - olgu baglantisi acikca kurulmus mu?
            - Karsi arguman ele alinmis mi?
            Emin olmadigin her hukuki cikarim icin cumlenin sonuna [DOGRULA] ekle.

            **Adim 4 — Usul Ihlalleri**
            - HMK / CMK proseduru uyuldu mu?
            - Tebligat, sure, yetki kurallari?
            Ihlal yoksa `usul_ihlalleri` listesi bos kalir.

            **Karar Kurali**
            Herhangi bir listede en az bir madde varsa karar "BOZ".
            Her liste bossa karar "ONAYLA".
        """),
        expected_output=dedent("""\
            JSON formatinda:
            {
              "karar": "ONAYLA" veya "BOZ",
              "gerekce": "<tek cumlelik ozet>",
              "yapisal_sorunlar": ["<sorun 1>", ...],
              "analiz_eksiklikleri": ["<eksiklik 1 [DOGRULA]>", ...],
              "usul_ihlalleri": ["<ihlal 1>", ...]
            }
            Liste bossa bos dizi [] kullan, null degil.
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
    match = re.search(r'\{.*\}', sonuc.raw, re.DOTALL)
    if match:
        return IncelemeOutput(**json.loads(match.group()))
    raise ValueError(f"Inceleme ciktisi ayristirilamadi: {sonuc.raw}")
