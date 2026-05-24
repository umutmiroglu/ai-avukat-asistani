"""
kvkk.py — Regex tabanlı KVKK anonimleştirme.

LLM'e gönderilmeden önce yapısal PII (TC Kimlik, telefon, e-posta, IBAN, plaka)
[LABEL_N] token'larıyla değiştirilir. İsim/adres tespiti regex ile güvenilir
yapılamadığından kullanıcıya UI'da not gösterilir.
"""
import re
from typing import Callable


# (regex_pattern, token_etiketi) çiftleri — sıralı uygulanır
# Sıralama önemli: daha uzun/özgül desenler önce gelmeli (IBAN > TELEFON > TC_KIMLIK)
_DESENLERI = [
    # IBAN: TR + 24 rakam (TC Kimlik'ten önce eşleşmeli — 26 karakter)
    (r'\bTR\d{24}\b', "IBAN"),
    # Türk cep telefonu: 05XX XXX XX XX (boşluklu veya bitişik, +90 ile de)
    # TC_KIMLIK'ten önce gelmeli — aksi hâlde 11 rakam TC_KIMLIK olarak eşleşir
    (r'(?:\+90\s?|0)(?:5\d{2})\s?\d{3}\s?\d{2}\s?\d{2}', "TELEFON"),
    # TC Kimlik No: tam 11 rakam (önünde/arkasında rakam olmayan)
    (r'(?<!\d)\d{11}(?!\d)', "TC_KIMLIK"),
    # E-posta
    (r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', "EMAIL"),
    # Türk araç plakası: 2 rakam + 1-3 harf + 2-4 rakam (boşluklu veya bitişik)
    (r'\b\d{2}\s?[A-ZÜÖŞĞÇİ]{1,3}\s?\d{2,4}\b', "PLAKA"),
    # Kredi/banka kartı: 16 rakam (boşluklu veya tire ile 4'lü gruplar dahil)
    (r'\b(?:\d{4}[\s\-]?){3}\d{4}\b', "KART"),
    # IPv4 adresi
    (r'\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b', "IPV4"),
]


def anonimize(metin: str) -> str:
    """
    Metindeki yapısal PII'yi [LABEL_N] token'larıyla değiştirir.
    Aynı kategori için birden fazla eşleşme sıralı numaralanır: [TELEFON_01], [TELEFON_02] ...
    """
    sayaclar: dict[str, int] = {}

    def _degistir(etiket: str) -> Callable:
        def _ic(m: re.Match) -> str:
            sayaclar[etiket] = sayaclar.get(etiket, 0) + 1
            return f"[{etiket}_{sayaclar[etiket]:02d}]"
        return _ic

    for desen, etiket in _DESENLERI:
        metin = re.sub(desen, _degistir(etiket), metin)

    return metin
