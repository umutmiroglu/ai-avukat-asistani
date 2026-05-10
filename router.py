# router.py
"""
Jus Digitalis orkestratoru.
Dort crew'u sirasiyla cagırir; boz dongusunu yonetir.
"""
import yaml
from pathlib import Path

# Module-level fonksiyon referanslari (mock icin patch noktalari)
from crews.rotalama_bas import calistir as rotalama_bas_calistir
from crews.rotalama_alt import calistir as rotalama_alt_calistir
from crews.yargilama import calistir as yargilama_calistir
from crews.inceleme import calistir as inceleme_calistir
from crews.nihai import calistir as nihai_calistir
from crews.dilekce import calistir as dilekce_calistir

MAX_RETRY = 2
YAML_PATH = Path(__file__).parent / "config" / "hierarchy.yaml"


def _hiyerarsi_yukle() -> dict:
    with open(YAML_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Router:
    def __init__(self):
        self.hiyerarsi = _hiyerarsi_yukle()

    def _sinif_bilgisi(self, dal: str, alt_dal: str) -> dict:
        """YAML'dan dal/alt_dal icin config sozlugu doner."""
        return self.hiyerarsi["dallar"][dal]["alt_dallar"][alt_dal]

    def kickoff(self, dava_metni: str, kullanici_onayi: bool = False) -> str:
        """
        Tam yargilama akisini calistirir.
        kullanici_onayi=True  -> yonlendirme onayi interaktif sorulmaz (test modu).
        kullanici_onayi=False -> kullanicidan terminal onayi alir.
        Dondurulen deger: nihai karar belgesi (string).
        """
        # 1a. Bas Hakim: ana dal tayini
        bas = rotalama_bas_calistir(dava_metni)

        # 1b. Alt Hakim: alt dal tayini (dalina ozel uzman hakim)
        alt = rotalama_alt_calistir(dava_metni, dal=bas.dal)

        # 2. Kullanici onayi
        if not kullanici_onayi:
            print(f"\n[Yonlendirme Onerisi]")
            print(f"  Dal     : {bas.dal}  —  {bas.gerekce}")
            print(f"  Alt Dal : {alt.alt_dal}  —  {alt.gerekce}")
            cevap = input("\nOnayliyor musunuz? (e/h): ").strip().lower()
            if cevap != "e":
                secilen_dal = input("Dal girin: ").strip()
                secilen_alt_dal = input("Alt Dal girin: ").strip()
            else:
                secilen_dal = bas.dal
                secilen_alt_dal = alt.alt_dal
        else:
            secilen_dal = bas.dal
            secilen_alt_dal = alt.alt_dal

        # 3. Config yukle
        try:
            alt_dal_config = self._sinif_bilgisi(secilen_dal, secilen_alt_dal)
        except KeyError:
            raise ValueError(
                f"'{secilen_dal}.{secilen_alt_dal}' hierarchy.yaml'da bulunamadi."
            )

        ilk_derece_hakim_isim = alt_dal_config["ilk_derece_hakim"]
        alt_hakim_isim = self.hiyerarsi["dallar"][secilen_dal]["alt_hakim"]
        kanunlar = alt_dal_config["ilgili_kanunlar"]

        # 4. Yargilama + inceleme dongusu (max MAX_RETRY kez)
        ilk_karar = None
        for _ in range(MAX_RETRY):
            ilk_karar = yargilama_calistir(dava_metni, ilk_derece_hakim_isim, kanunlar, dal=secilen_dal)
            inceleme = inceleme_calistir(ilk_karar, kanunlar, alt_hakim_isim)
            if inceleme.karar == "ONAYLA":
                break

        # 5. Nihai karar
        nihai = nihai_calistir(ilk_karar)

        # 6. Hukuki Dossier
        dossier = dilekce_calistir(dava_metni, nihai)
        return dossier
