# crews/siniflandirma.py
"""
Baş Hakim dava metnini okur, hukuk dalı ve alt dalı tespit eder.
Çıkış: SiniflandirmaOutput (pydantic model)
"""
import json
import re
import yaml
from pathlib import Path
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_triage


class SiniflandirmaOutput(BaseModel):
    dal: str       # hierarchy.yaml'daki dal anahtarı (örn: "tuketici")
    alt_dal: str   # hierarchy.yaml'daki alt_dal anahtarı (örn: "eticaret")
    gerekce: str   # Neden bu kategoriye atandığının kısa gerekçesi


def _dal_listesi() -> str:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    satirlar = []
    for dal_key, dal in data["dallar"].items():
        for alt_key, alt in dal["alt_dallar"].items():
            satirlar.append(f"  - dal: {dal_key}, alt_dal: {alt_key} -> {alt['isim']}")
    return "\n".join(satirlar)


bas_hakim = Agent(
    role="Hukuk Siniflandirma Uzmani",
    goal="Dava metnini okuyarak dogru hukuk dali ve alt dalini tespit etmek.",
    backstory=dedent("""\
        Turk hukuk sisteminin tum dallarina hakim, 25 yillik deneyimli
        bir bas hakimsin. Bir dava metnini okuyunca hangi mahkemenin
        yetkili oldugunu aninda belirlersin.
    """),
    verbose=True,
    allow_delegation=False,
    llm=llm_triage,
)


def calistir(dava_metni: str) -> SiniflandirmaOutput:
    """Dava metnini siniflandirir. SiniflandirmaOutput doner."""
    siniflandirma_gorevi = Task(
        description=dedent(f"""\
            Asagidaki dava metnini incele ve hangi hukuk dali ile alt dalina
            girdigini belirle.

            Dava Metni:
            {dava_metni}

            Kullanilabilir kategoriler:
            {_dal_listesi()}

            Yalnizca listede yer alan dal ve alt_dal anahtarlarini kullan.
            Gerekçeni kisaca acikla.
        """),
        expected_output=dedent("""\
            JSON formatinda:
            {{
              "dal": "<dal_anahtari>",
              "alt_dal": "<alt_dal_anahtari>",
              "gerekce": "<kisa_gerekce>"
            }}
        """),
        agent=bas_hakim,
        output_json=SiniflandirmaOutput,
    )

    crew = Crew(
        agents=[bas_hakim],
        tasks=[siniflandirma_gorevi],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    # sonuc.pydantic bazen None donebiliyor — json_dict ve raw fallback
    if sonuc.pydantic is not None:
        return sonuc.pydantic
    if sonuc.json_dict is not None:
        return SiniflandirmaOutput(**sonuc.json_dict)
    match = re.search(r'\{.*?\}', sonuc.raw, re.DOTALL)
    if match:
        return SiniflandirmaOutput(**json.loads(match.group()))
    raise ValueError(f"Siniflandirma ciktisi ayristirilamadi: {sonuc.raw}")
