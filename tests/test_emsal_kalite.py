from crews.dilekce import _sorgular_olustur, _daire_uygun, _tarih_dogrula


def test_is_kanunu_maddeleri_yakalanir():
    karar = "4857 sayılı İş Kanunu md. 18 ve İK 21 uyarınca; ayrıca HMK 113."
    sorgular = _sorgular_olustur("dava", karar, dal="is_hukuku")
    birlesik = " ".join(sorgular)
    assert "4857" in birlesik or "İş Kanunu" in birlesik


def test_dal_anahtar_sorgusu_eklenir():
    sorgular = _sorgular_olustur("dava", "karar", dal="is_hukuku")
    assert any("işe iade" in s or "kıdem" in s for s in sorgular)


def test_ceza_dairesi_is_davasinda_elenir():
    assert _daire_uygun("9. Hukuk Dairesi", "is_hukuku") is True
    assert _daire_uygun("Ceza Genel Kurulu", "is_hukuku") is False
    assert _daire_uygun("12. Hukuk Dairesi", "is_hukuku") is False  # icra dairesi


def test_rakam_substring_cakismasi_elenir():
    # "3. Hukuk" anahtarı "13. Hukuk Dairesi" içinde eşleşmemeli (\b sınırlı)
    assert _daire_uygun("13. Hukuk Dairesi", "borclar_hukuku") is False
    assert _daire_uygun("22. Hukuk Dairesi", "aile_hukuku") is False
    assert _daire_uygun("12. Hukuk Dairesi", "aile_hukuku") is False
    # Pozitif kontrol: gerçek daire hâlâ eşleşmeli
    assert _daire_uygun("3. Hukuk Dairesi", "borclar_hukuku") is True


def test_bozuk_tarih_elenir():
    assert _tarih_dogrula("21.09.2006") == "21.09.2006"
    assert _tarih_dogrula("21.09.6006") == "—"
    assert _tarih_dogrula("17.06.2913") == "—"
