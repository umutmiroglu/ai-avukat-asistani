# tests/test_katman3_atif.py
"""Katman 3 — Atıf Kapsam Denetimi testleri (LLM ve ChromaDB mock'lu)."""
import json

from moduller.dilekce_kontrolu.katman3_atif import (
    MAX_ATIF,
    atif_denetimi,
    atiflari_cikar,
)

ORNEK_METIN = (
    "Davacının iş sözleşmesi geçerli neden olmaksızın feshedilmiştir; "
    "HMK md. 119 uyarınca dilekçe unsurları tamdır. "
    "İşe iade şartları 4857 sayılı İş Kanunu madde 18 kapsamında oluşmuştur. "
    "Ayrıca TBK 112 gereği tazminat talep edilebilir. "
    "Zamanaşımı definin TBK 112 gereği ileri sürülmesi mümkün değildir."
)


# ---------------------------------------------------------------------------
# 1. geçiş — çıkarma (deterministik)
# ---------------------------------------------------------------------------

class TestAtiflariCikar:
    def test_kisaltma_ve_sayili_kanun_yakalanir(self):
        atiflar = atiflari_cikar(ORNEK_METIN)
        metinler = [a["atif"] for a in atiflar]
        assert any("HMK" in m for m in metinler)
        assert any("TBK" in m for m in metinler)
        assert any("4857" in m for m in metinler)

    def test_onerme_atifin_gectigi_cumledir(self):
        atiflar = atiflari_cikar(ORNEK_METIN)
        hmk = next(a for a in atiflar if a["kanun"] == "HMK")
        assert "dilekçe unsurları" in hmk["onerme"]

    def test_ayni_madde_farkli_onerme_ayri_sayilir(self):
        # TBK 112 iki farklı cümlede geçiyor — ikisi de denetlenmeli
        atiflar = atiflari_cikar(ORNEK_METIN)
        tbk = [a for a in atiflar if a["kanun"] == "TBK" and a["madde"] == "112"]
        assert len(tbk) == 2

    def test_atifsiz_metin_bos_liste(self):
        assert atiflari_cikar("Bu metinde hicbir kanun atfi yok.") == []


# ---------------------------------------------------------------------------
# 2. geçiş — denetim (mock'lu)
# ---------------------------------------------------------------------------

def _mock_mevzuat(kanun, madde):
    if kanun == "HMK":
        return "HMK madde 119: Dava dilekçesinde şu hususlar bulunur..."
    return ""  # diğerleri bulunamasın


def _mock_llm(kullanici_mesaj):
    # Tek denetlenebilir atıf (HMK) — DESTEKLIYOR döndür
    return json.dumps([{"id": 1, "sonuc": "DESTEKLIYOR", "aciklama": "md.119 unsurları sayar"}])


class TestAtifDenetimi:
    def test_kapsam_raporu_sayilari_tutar(self):
        rapor = atif_denetimi(ORNEK_METIN, mevzuat_cek=_mock_mevzuat, llm_cagri=_mock_llm)
        assert rapor["toplam"] == len(atiflari_cikar(ORNEK_METIN))
        assert rapor["destekleyen"] == 1
        assert rapor["kaynak_bulunamayan"] == rapor["toplam"] - 1
        assert rapor["kontrol_edilen"] == 1
        assert str(rapor["toplam"]) in rapor["kapsam"]

    def test_kaynak_bulunamayan_asla_dogrulandi_sayilmaz(self):
        rapor = atif_denetimi(ORNEK_METIN, mevzuat_cek=lambda k, m: "", llm_cagri=_mock_llm)
        assert rapor["kontrol_edilen"] == 0
        assert rapor["destekleyen"] == 0
        assert all(s["sonuc"] == "KAYNAK_BULUNAMADI" for s in rapor["sonuclar"])

    def test_bilinmeyen_llm_etiketi_kismen_e_duser(self):
        def kirli_llm(_):
            return json.dumps([{"id": 1, "sonuc": "SUPER_DOGRU", "aciklama": "x"}])
        rapor = atif_denetimi(ORNEK_METIN, mevzuat_cek=_mock_mevzuat, llm_cagri=kirli_llm)
        hmk = next(s for s in rapor["sonuclar"] if "HMK" in s["atif"])
        assert hmk["sonuc"] == "KISMEN"  # temkinli taraf

    def test_llm_sonuc_dondurmezse_denetlenemedi(self):
        rapor = atif_denetimi(ORNEK_METIN, mevzuat_cek=_mock_mevzuat, llm_cagri=lambda _: "[]")
        hmk = next(s for s in rapor["sonuclar"] if "HMK" in s["atif"])
        assert hmk["sonuc"] == "KAYNAK_BULUNAMADI"

    def test_atifsiz_metin_llm_cagirmaz(self):
        def patlayan_llm(_):
            raise AssertionError("LLM çağrılmamalıydı")
        rapor = atif_denetimi("atifsiz metin", mevzuat_cek=_mock_mevzuat, llm_cagri=patlayan_llm)
        assert rapor["toplam"] == 0
        assert "bulunamadı" in rapor["kapsam"]

    def test_max_atif_siniri_kapsamda_belirtilir(self):
        cok_atifli = " ".join(
            f"TBK {100 + i} geregi durum {i} boyledir." for i in range(MAX_ATIF + 5)
        )
        rapor = atif_denetimi(cok_atifli, mevzuat_cek=lambda k, m: "", llm_cagri=_mock_llm)
        assert rapor["toplam"] == MAX_ATIF + 5
        assert f"ilk {MAX_ATIF}" in rapor["kapsam"]
