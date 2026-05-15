import pytest
from kvkk import anonimize


def test_tc_kimlik_no_anonimize_edilir():
    metin = "TC Kimlik No: 12345678901"
    sonuc = anonimize(metin)
    assert "12345678901" not in sonuc
    assert "[TC_KIMLIK_01]" in sonuc


def test_telefon_anonimize_edilir():
    metin = "Telefon: 05321234567"
    sonuc = anonimize(metin)
    assert "05321234567" not in sonuc
    assert "[TELEFON_01]" in sonuc


def test_telefon_bosluklu_anonimize_edilir():
    metin = "Telefon: 0532 123 45 67"
    sonuc = anonimize(metin)
    assert "0532 123 45 67" not in sonuc


def test_email_anonimize_edilir():
    metin = "E-posta: ahmet@ornek.com"
    sonuc = anonimize(metin)
    assert "ahmet@ornek.com" not in sonuc
    assert "[EMAIL_01]" in sonuc


def test_iban_anonimize_edilir():
    metin = "IBAN: TR330006100519786457841326"
    sonuc = anonimize(metin)
    assert "TR330006100519786457841326" not in sonuc
    assert "[IBAN_01]" in sonuc


def test_plaka_anonimize_edilir():
    metin = "Araç plakası 34ABC123 idi."
    sonuc = anonimize(metin)
    assert "34ABC123" not in sonuc
    assert "[PLAKA_01]" in sonuc


def test_birden_fazla_eslesme_numaralanir():
    metin = "Tel 1: 05321234567 Tel 2: 05439876543"
    sonuc = anonimize(metin)
    assert "[TELEFON_01]" in sonuc
    assert "[TELEFON_02]" in sonuc


def test_eslesme_olmayan_metin_degismez():
    metin = "Müvekkil mal bedelinin iadesini talep ediyor."
    sonuc = anonimize(metin)
    assert sonuc == metin


def test_bos_metin():
    assert anonimize("") == ""
