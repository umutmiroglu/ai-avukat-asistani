"""
Jus Digitalis - Entry Point
============================
Hiyerarsik konsey mimarisini baslatir.

Calistirmak icin:
  python council.py

.env dosyasinda GROQ_API_KEY tanimli olmali.
"""
import os
import sys
from dotenv import load_dotenv

# Windows terminali icin UTF-8 ciktisini zorla
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

load_dotenv()

if not os.environ.get("GROQ_API_KEY"):
    raise EnvironmentError(
        "GROQ_API_KEY bulunamadi.\n"
        "Proje klasorundeki .env dosyasina su satiri ekleyin:\n"
        "  GROQ_API_KEY=gsk_..."
    )

os.environ.setdefault("OPENAI_API_KEY", "NA")

from router import Router

ORNEK_DAVA = (
    "30 Nisan 2026 tarihinde bir e-ticaret platformundan 4.500 TL'ye "
    "aldigim akilli telefon 10 gun icinde ekraninda catlak olusstu. "
    "Satici, 'dusme sonucu hasar' oldugunu one surerek garanti kapsami "
    "disinda tuttu ve ucretsiz onarim/iade talebimi reddetti. "
    "Telefonu dusurrmedigimi kanitleyen goruntu kaydigim mevcut. "
    "Satici savunmasi: Kargo teslim fotograflari urunun sagam teslim "
    "edildigini gosteriyor; ekran hasari 6502 md. 56 uyarinca garanti disi."
)


def _interaktif_giris() -> str:
    """
    Kullanicidan cok satirli dava metni alir.
    Bos satir ile bitirmek icin Enter'a iki kez basin.
    """
    print("Dava metnini girin (bitmek icin bos bir satir birakip Enter'a basin):")
    print("  - Davacinin sikayeti VE satici savunmasi tek metinde olabilir.")
    print("  - Ornek icin Enter'a basin (bos birak).\n")
    satirlar = []
    while True:
        try:
            satir = input()
        except EOFError:
            break
        if satir == "" and satirlar:
            break
        satirlar.append(satir)
    metin = "\n".join(satirlar).strip()
    if not metin:
        print("Metin girilmedi — ornek dava kullaniliyor.\n")
        return ORNEK_DAVA
    return metin


def _calistir(dava_metni: str, kullanici_onayi: bool = True) -> str:
    print("\n" + "=" * 70)
    print("  JUS DIGITALIS - HIYERARSIK KONSEY OTURUMU BASLIYOR")
    print("=" * 70 + "\n")
    router = Router()
    nihai_karar = router.kickoff(dava_metni, kullanici_onayi=kullanici_onayi)
    print("\n" + "=" * 70)
    print("  KILITLENMIS NIHAI KARAR")
    print("=" * 70)
    print(nihai_karar)
    return nihai_karar


if __name__ == "__main__":
    # python council.py "dava metni..."   → argüman olarak
    # python council.py                   → interaktif giriş
    if len(sys.argv) > 1:
        dava_metni = " ".join(sys.argv[1:])
    else:
        dava_metni = _interaktif_giris()

    _calistir(dava_metni)
