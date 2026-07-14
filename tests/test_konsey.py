"""Konsey canlı izleme — konsey_yayinci callback fabrikası birim testleri."""
from crews.common import konsey_yayinci


class SahteOutput:
    """CrewAI TaskOutput taklidi — .raw taşır."""
    def __init__(self, raw):
        self.raw = raw


def test_yayinci_dogru_mesaj_uretir():
    kayit = []
    cb = konsey_yayinci(kayit.append, "davaci", "Davacı Avukatı")
    cb(SahteOutput("Müvekkilim ayıbı süresinde ihbar etmiştir."))
    assert len(kayit) == 1
    m = kayit[0]
    assert m["rol"] == "davaci"
    assert m["ajan"] == "Davacı Avukatı"
    assert m["icerik"] == "Müvekkilim ayıbı süresinde ihbar etmiştir."
    assert m["deneme"] == 0


def test_yayinci_deneme_numarasi_tasir():
    kayit = []
    cb = konsey_yayinci(kayit.append, "hakim", "İlk Derece Hakim", deneme=1)
    cb(SahteOutput("Ön değerlendirme."))
    assert kayit[0]["deneme"] == 1


def test_yayinci_raw_yoksa_str_fallback():
    kayit = []
    cb = konsey_yayinci(kayit.append, "anti", "Anti-Hakim")
    cb("düz metin çıktı")  # .raw yok
    assert kayit[0]["icerik"] == "düz metin çıktı"


def test_yayinci_callback_none_ise_sessiz():
    cb = konsey_yayinci(None, "davaci", "Davacı Avukatı")
    cb(SahteOutput("x"))  # patlamaMALI


def test_yayinci_callback_hatasi_yutulur():
    def patlayan(_):
        raise RuntimeError("redis yok")
    cb = konsey_yayinci(patlayan, "davali", "Davalı Avukatı")
    cb(SahteOutput("x"))  # istisna yukarı sızMAMALI
