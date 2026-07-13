# router.py
"""
Jus Digitalis orkestratoru.
Dort crew'u sirasiyla cagırir; boz dongusunu yonetir.
"""
import logging
import yaml
from pathlib import Path

# Module-level fonksiyon referanslari (mock icin patch noktalari)
from crews.rotalama_bas import calistir as rotalama_bas_calistir
from crews.rotalama_alt import calistir as rotalama_alt_calistir
from crews.yargilama import calistir as yargilama_calistir, _yargi_mcp_baglanti
from crews.inceleme import calistir as inceleme_calistir
from crews.nihai import calistir as nihai_calistir
from crews.dilekce import calistir as dilekce_calistir

try:
    from crewai.events.event_context import restore_event_scope as _cw_restore_scope
except Exception:  # crewai ic API surumler arasi degisebilir
    _cw_restore_scope = None


def _event_stack_temizle() -> None:
    """crewai olay yigini (_event_id_stack) surec-global birikir; crew'lar arasi
    sifirlanmaz. Kapanmamis ('missing ending events') scope'lar 100 limitine
    carpip StackDepthExceededError atar ve pipeline'i dusurur. Her crew sinirinda
    yigini sifirla — Gorev 0a'nin dilekce icin sagladigi yapisal bagisikligi tum
    pipeline'a tasir. best-effort: crewai ic API degisirse sessizce no-op."""
    if _cw_restore_scope is not None:
        try:
            _cw_restore_scope(())
        except Exception:
            pass


logger = logging.getLogger(__name__)

MAX_RETRY = 2
YAML_PATH = Path(__file__).parent / "config" / "hierarchy.yaml"


class GecersizDavaError(ValueError):
    """Girdi anlamlı bir hukuki uyuşmazlık içermiyor — pipeline hiç başlatılmaz.

    Mesajı kullanıcıya aynen gösterilir (jobs.py str(e)'yi job:hata alanına yazar).
    """


def _hiyerarsi_yukle() -> dict:
    with open(YAML_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Router:
    def __init__(self):
        self.hiyerarsi = _hiyerarsi_yukle()

    def _sinif_bilgisi(self, dal: str, alt_dal: str) -> dict:
        """YAML'dan dal/alt_dal icin config sozlugu doner."""
        return self.hiyerarsi["dallar"][dal]["alt_dallar"][alt_dal]

    def kickoff(self, dava_metni: str, kullanici_onayi: bool = False,
                adim_callback=None) -> str:
        """
        Tam yargilama akisini calistirir.
        kullanici_onayi=True  -> yonlendirme onayi interaktif sorulmaz (test modu).
        adim_callback        -> callable(str) — her aşamada ilerleme mesajı için.
        Dondurulen deger: nihai karar belgesi (string).
        """
        def _adim(mesaj: str) -> None:
            if adim_callback:
                adim_callback(mesaj)

        # 1a. Bas Hakim: ana dal tayini
        _adim("Baş Hakim davayı sınıflandırıyor...")
        _event_stack_temizle()
        bas = rotalama_bas_calistir(dava_metni)

        # 1a'. Geçersiz girdi kapısı — anlamsız metne dosya uydurma
        if bas.dal == "gecersiz":
            _adim("Baş Hakim başvuruyu reddetti: metin hukuki uyuşmazlık içermiyor.")
            raise GecersizDavaError(
                "Dava dosyası açılamadı: girilen metin anlamlı bir hukuki uyuşmazlık "
                f"içermiyor. Baş Hakim gerekçesi: {bas.gerekce}"
            )

        # 1b. Alt Hakim: alt dal tayini (dalina ozel uzman hakim)
        _adim(f"Hukuk dalı belirlendi: {bas.dal}. Alt hakim göreve çağrılıyor...")
        _event_stack_temizle()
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

        # 4. Tek yargi-mcp baglantisi ac — tum crew'lara paylas
        _mcp = None
        _yargi_araclar = []
        try:
            _mcp, _yargi_araclar = _yargi_mcp_baglanti([
                "search_bedesten_unified",
                "search_emsal_detailed_decisions",
            ])
        except Exception as e:
            logger.warning("yargi-mcp baglantisi kurulamadi, ChromaDB fallback: %s", e)

        try:
            # 5. Yargilama + inceleme dongusu (max MAX_RETRY kez)
            ilk_karar = None
            inceleme = None
            inceleme_ozeti = ""
            for deneme in range(MAX_RETRY):
                _adim(f"Yargılama başladı (deneme {deneme + 1}/{MAX_RETRY})...")
                _event_stack_temizle()
                ilk_karar = yargilama_calistir(
                    dava_metni, ilk_derece_hakim_isim, kanunlar,
                    dal=secilen_dal,
                    inceleme_gerekce=inceleme_ozeti,
                    yargi_araclar=_yargi_araclar,
                )
                _adim("İnceleme hakimi kararı inceliyor...")
                _event_stack_temizle()
                inceleme = inceleme_calistir(ilk_karar, kanunlar, alt_hakim_isim)
                if inceleme.karar == "ONAYLA":
                    inceleme_ozeti = ""
                    break
                inceleme_ozeti = "; ".join([
                    *inceleme.yapisal_sorunlar,
                    *inceleme.analiz_eksiklikleri,
                    *inceleme.usul_ihlalleri,
                ])
                if deneme < MAX_RETRY - 1:
                    _adim("Karar bozuldu, yargılama yenileniyor...")

            # 6. Nihai karar
            _adim("Baş Hakim nihai kararı hazırlıyor...")
            _event_stack_temizle()
            nihai = nihai_calistir(
                ilk_karar,
                inceleme_gerekce=inceleme.gerekce if inceleme else "",
                yargi_araclar=_yargi_araclar,
            )

            # Risk tieri nihai karardan çıkar ve job adımına ekle
            from crews.nihai import _risk_tieri_cikar as _risk_cikar
            _risk = _risk_cikar(nihai)
            if _risk["tier"]:
                _adim(f"Risk Seviyesi: {_risk['tier']} (%{_risk['yuzde']})")

            # 7. Hukuki Dossier
            _adim("Hukuki dosya oluşturuluyor...")
            _event_stack_temizle()
            dossier = dilekce_calistir(
                dava_metni, nihai, yargi_araclar=_yargi_araclar, dal=secilen_dal
            )
            return dossier
        finally:
            if _mcp is not None:
                _mcp.stop()
