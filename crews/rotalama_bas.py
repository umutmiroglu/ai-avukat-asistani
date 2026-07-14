# crews/rotalama_bas.py
"""
Baş Hakim birinci aşama: yalnızca hangi ana hukuk dalına girdiğini belirler.
Çıkış: RotalamaBasOutput (pydantic model)
"""
import functools
import json
import re
import yaml
from pathlib import Path
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_triage


GECERSIZ_DAL = "gecersiz"  # metin hukuki uyuşmazlık içermiyorsa Baş Hakim bunu döner


class RotalamaBasOutput(BaseModel):
    dal: str      # hierarchy.yaml'daki dal anahtarı (örn: "tuketici") veya GECERSIZ_DAL
    gerekce: str  # neden bu dal seçildi


@functools.lru_cache(maxsize=1)
def _yaml_yukle() -> dict:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _dal_listesi() -> str:
    data = _yaml_yukle()
    satirlar = []
    for dal_key, dal in data["dallar"].items():
        satirlar.append(f'  ANAHTAR="{dal_key}"  aciklama="{dal["isim"]}"')
    return "\n".join(satirlar)


def _gecerli_dallar() -> list:
    data = _yaml_yukle()
    return list(data["dallar"].keys())


def _normalize_anahtar(ham: str, gecerli: list) -> str:
    temiz = ham.split(":")[0].split(" ")[0].strip()
    if temiz in gecerli:
        return temiz
    for k in gecerli:
        if k in ham:
            return k
    return gecerli[0]


def calistir(dava_metni: str) -> RotalamaBasOutput:
    """Dava metnini okur, yalnızca ana hukuk dalını belirler."""
    bas_hakim = Agent(
        role="Bas Hakim",
        goal="Dava metnini okuyarak hangi ana hukuk dalina girdigini tespit etmek.",
        backstory=dedent("""\
            Turk hukuk sisteminin tum dallarina hakim, 30 yillik deneyimli
            bir Bas Hakimsin. Dava metnini okuyunca hangi ana hukuk dalinin
            yetkili oldugunu aninda belirlersin.
            Gorevini salt dal tayiniyle sinirli tut; alt dal secimi sana ait degil.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_triage,
    )

    gecerli = _gecerli_dallar()

    gorev = Task(
        description=dedent(f"""\
            Asagidaki dava metnini incele ve hangi ana hukuk dalina girdigini belirle.

            Dava Metni:
            {dava_metni}

            Mevcut dallar (ANAHTAR degerini aynen kullan):
            {_dal_listesi()}

            GECERSIZ GIRDI KONTROLU (once bunu yap):
            Metin anlamli bir hukuki uyusmazlik icermiyorsa — rastgele karakterler,
            anlamsiz/saka/test metni, taraflari veya somut olayi belli olmayan icerik —
            "dal" alanina "gecersiz" yaz ve gerekcede nedenini kisaca acikla.
            Boyle bir metin icin ASLA gercek bir dal secme, uydurma.

            ONEMLI: "dal" alanina yalnizca ANAHTAR degerini yaz.
            Aciklama veya baska karakter EKLEME.
            Ornek dogru: "tuketici"
            Ornek yanlis: "tuketici: Tuketici Hukuku"
        """),
        expected_output=dedent(f"""\
            JSON formatinda, dal alani tam olarak su degerlerden biri olmali:
            {gecerli + [GECERSIZ_DAL]}
            {{
              "dal": "<sadece_anahtar>",
              "gerekce": "<kisa_gerekce>"
            }}
        """),
        agent=bas_hakim,
        output_json=RotalamaBasOutput,
    )

    crew = Crew(
        agents=[bas_hakim],
        tasks=[gorev],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    if sonuc.pydantic is not None:
        out = sonuc.pydantic
    elif sonuc.json_dict is not None:
        out = RotalamaBasOutput(**sonuc.json_dict)
    else:
        match = re.search(r'\{.*?\}', sonuc.raw, re.DOTALL)
        if match:
            out = RotalamaBasOutput(**json.loads(match.group()))
        else:
            raise ValueError(f"Rotalama Bas ciktisi ayristirilamadi: {sonuc.raw}")

    # Modelin kirlenmis deger dondurmesine karsi temizle
    # (gecersiz de kabul edilir — normalize fallback'i gercek bir dala düşmesin)
    out.dal = _normalize_anahtar(out.dal, gecerli + [GECERSIZ_DAL])
    return out
