# crews/rotalama_alt.py
"""
Alt Hakim ikinci aşama: verilen dal içinde hangi alt dala girdiğini belirler.
Çıkış: RotalamaAltOutput (pydantic model)
"""
import json
import re
import yaml
from pathlib import Path
from textwrap import dedent
from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crews.llms import llm_triage


class RotalamaAltOutput(BaseModel):
    alt_dal: str  # hierarchy.yaml'daki alt_dal anahtarı (örn: "eticaret")
    gerekce: str  # neden bu alt dal seçildi


def _alt_dal_listesi(dal: str) -> str:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    alt_dallar = data["dallar"][dal]["alt_dallar"]
    satirlar = []
    for alt_key, alt in alt_dallar.items():
        satirlar.append(f'  ANAHTAR="{alt_key}"  aciklama="{alt["isim"]}"')
    return "\n".join(satirlar)


def _gecerli_alt_dallar(dal: str) -> list:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return list(data["dallar"][dal]["alt_dallar"].keys())


def _normalize_anahtar(ham: str, gecerli: list) -> str:
    """
    Modelin dondurebilecegi 'anahtar: aciklama' gibi kirlenmis degerleri temizler.
    Once tam eslesme arar; bulamazsa gecerli listeden en yakin eslesmeyi doner.
    """
    # 'anahtar: aciklama' veya 'anahtar aciklama' bicimlerini temizle
    temiz = ham.split(":")[0].split(" ")[0].strip()
    if temiz in gecerli:
        return temiz
    # Temiz deger gecerli listede yoksa icinde gecen ilk anahtari dene
    for k in gecerli:
        if k in ham:
            return k
    # Son care: ilk gecerli anahtari dondur (en azindan crash olmaz)
    return gecerli[0]


def _alt_hakim_isim(dal: str) -> str:
    yaml_path = Path(__file__).parent.parent / "config" / "hierarchy.yaml"
    with open(yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["dallar"][dal]["alt_hakim"]


def calistir(dava_metni: str, dal: str) -> RotalamaAltOutput:
    """
    Verilen dal kapsamında alt dal tayini yapar.
    dal: hierarchy.yaml'daki dal anahtarı (örn: "tuketici")
    """
    alt_hakim_isim = _alt_hakim_isim(dal)

    alt_hakim = Agent(
        role=alt_hakim_isim,
        goal=dedent(f"""\
            '{dal}' hukuku icinde davanin hangi alt dala girdigini tespit etmek.
        """),
        backstory=dedent(f"""\
            {alt_hakim_isim} olarak gorev yapiyorsun.
            '{dal}' hukukunun tum alt dallarinda derin uzmanligin var.
            Bas Hakim tarafindan sana yonlendirilen dava metnini okuyarak
            kendi yetki alaninizda hangi alt dala girdigini belirlersin.
        """),
        verbose=True,
        allow_delegation=False,
        llm=llm_triage,
    )

    gecerli = _gecerli_alt_dallar(dal)

    gorev = Task(
        description=dedent(f"""\
            Bu dava '{dal}' hukuku kapsaminda sana yonlendirildi.
            Asagidaki dava metnini incele ve hangi alt dala girdigini belirle.

            Dava Metni:
            {dava_metni}

            Mevcut alt dallar (ANAHTAR degerini aynen kullan):
            {_alt_dal_listesi(dal)}

            ONEMLI: "alt_dal" alanina yalnizca ANAHTAR degerini yaz.
            Aciklama, tire veya baska karakter EKLEME.
            Ornek dogru: "ayipli_urun"
            Ornek yanlis: "ayipli_urun: Ayipli Urun / Hizmet"
        """),
        expected_output=dedent(f"""\
            JSON formatinda, alt_dal alani tam olarak su degerlerden biri olmali:
            {gecerli}
            {{
              "alt_dal": "<sadece_anahtar>",
              "gerekce": "<kisa_gerekce>"
            }}
        """),
        agent=alt_hakim,
        output_json=RotalamaAltOutput,
    )

    crew = Crew(
        agents=[alt_hakim],
        tasks=[gorev],
        process=Process.sequential,
        verbose=True,
    )
    sonuc = crew.kickoff(inputs={})
    if sonuc.pydantic is not None:
        out = sonuc.pydantic
    elif sonuc.json_dict is not None:
        out = RotalamaAltOutput(**sonuc.json_dict)
    else:
        match = re.search(r'\{.*?\}', sonuc.raw, re.DOTALL)
        if match:
            out = RotalamaAltOutput(**json.loads(match.group()))
        else:
            raise ValueError(f"Rotalama Alt ciktisi ayristirilamadi: {sonuc.raw}")

    # Modelin kirlenmis deger dondurmesine karsi temizle
    out.alt_dal = _normalize_anahtar(out.alt_dal, gecerli)
    return out
