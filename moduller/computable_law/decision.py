"""Pure decision helpers shared by the API and offline checks."""

def _json_temizle(metin: str) -> str:
    metin = metin.strip()
    if metin.startswith("```"):
        satirlar = metin.split("\n")
        bitis = len(satirlar) - 1 if satirlar[-1].strip().startswith("```") else len(satirlar)
        metin = "\n".join(satirlar[1:bitis])
    return metin.strip()


def _agac_dogrula(raw: dict) -> dict:
    """Pipeline çıktısından ağaç alanlarını çıkarır; eksikleri varsayılanla doldurur."""
    return {
        "kanun":    raw.get("kanun", ""),
        "madde":    str(raw.get("madde", "")),
        "ad":       raw.get("ad", ""),
        "dugumler": raw.get("dugumler", []),
        "sonuclar": raw.get("sonuclar", []),
    }


def _dava_gec(dugumler: list, sonuclar: list, cevaplar: dict) -> dict:
    """
    Verilen evet/hayır cevaplarıyla ağaçtan geçer.
    Cevap eksikse o düğümde durur (bir sonraki soruyu döner).

    Dönüş:
      { "gecilen_yol": [...], "mevcut_dugum": {...} | None,
        "sonuc": {...} | None, "tamamlandi": bool }
    """
    dugum_map  = {d["id"]: d for d in dugumler}
    sonuc_map  = {s["id"]: s for s in sonuclar}

    mevcut_id  = "D1"
    gecilen    = []

    for _ in range(50):  # sonsuz döngü koruması
        # Sonuç düğümü mü?
        if mevcut_id in sonuc_map:
            return {
                "gecilen_yol":   gecilen,
                "mevcut_dugum":  None,
                "sonuc":         sonuc_map[mevcut_id],
                "tamamlandi":    True,
            }

        dugum = dugum_map.get(mevcut_id)
        if dugum is None:
            break

        if mevcut_id not in cevaplar:
            # Cevap yok — bu düğümde dur
            return {
                "gecilen_yol":  gecilen,
                "mevcut_dugum": dugum,
                "sonuc":        None,
                "tamamlandi":   False,
            }

        raw = cevaplar[mevcut_id]
        cevap = raw.strip().lower() if isinstance(raw, str) else ""
        if cevap == "hayır":
            cevap = "hayir"
        if cevap not in ("evet", "hayir"):
            # A missing or invalid fact cannot establish a negative answer.
            return {
                "gecilen_yol": gecilen,
                "mevcut_dugum": dugum,
                "sonuc": None,
                "tamamlandi": False,
                "hata": "invalid_answer",
            }
        gecilen.append({"dugum_id": mevcut_id, "soru": dugum["soru"], "cevap": cevap})

        if cevap == "evet":
            mevcut_id = dugum.get("evet", "")
        else:
            mevcut_id = dugum.get("hayir", "")

        if not mevcut_id:
            break

    return {
        "gecilen_yol":  gecilen,
        "mevcut_dugum": None,
        "sonuc":        None,
        "tamamlandi":   False,
    }
