"""
Jussi — Hukuki Asistan: Sohbet Motoru

RAG bağlamıyla Llama 3.3 70B'ye soru sorar.
Stateless: geçmiş mesajlar caller tarafından iletilir.

Kullanım:
    from moduller.hukuki_asistan.sohbet_motoru import sohbet_yanitla
    sonuc = sohbet_yanitla("kira zamanaşımı nedir?", mesajlar=[], rag_sonuclari=[...])
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import litellm
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

MODEL = "together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo"

DISCLAIMER = (
    "[UYARI] Bu içerik yapay zeka tarafından üretilmiş bir taslaktır ve hukuki tavsiye "
    "niteliği taşımamaktadır. Bir avukat tarafından incelenmesi zorunludur."
)

_SISTEM_RAG = """\
Sen Türk hukuku konusunda uzman bir asistansın. Aşağıdaki kanun maddelerine \
dayanarak soruyu yanıtla. Yanıtının sonunda her zaman şu uyarıyı ekle:
"{disclaimer}"

Kanun maddeleri:
{rag_metni}""".format

_SISTEM_GENEL = (
    "Sen Türk hukuku konusunda uzman bir asistansın. Genel hukuki bilginle soruyu yanıtla. "
    "Yanıtının sonunda her zaman şu uyarıyı ekle: "
    f'"{DISCLAIMER} Yerel mevzuat veritabanında ilgili madde bulunamadı."'
)


def sohbet_yanitla(
    soru: str,
    mesajlar: list[dict[str, str]],
    rag_sonuclari: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    soru         : Avukatın sorusu
    mesajlar     : [{"rol": "kullanici"|"asistan", "icerik": "..."}]
    rag_sonuclari: rag_ara() çıktısı

    Döner: {ok, cevap, kaynaklar, rag_bulundu, disclaimer, hata?}
    """
    api_key = os.getenv("TOGETHER_API_KEY")

    try:
        if rag_sonuclari:
            rag_metni = "\n\n".join(
                f"[{s['kanun']} md.{s['madde_no']} — {s['baslik']}]\n{s['metin']}"
                for s in rag_sonuclari
            )
            sistem = _SISTEM_RAG(rag_metni=rag_metni, disclaimer=DISCLAIMER)
        else:
            sistem = _SISTEM_GENEL

        # Mesaj dizisi: sistem + geçmiş + yeni soru
        llm_mesajlar: list[dict[str, str]] = [{"role": "system", "content": sistem}]
        for m in mesajlar:
            rol = "user" if m["rol"] == "kullanici" else "assistant"
            llm_mesajlar.append({"role": rol, "content": m["icerik"]})
        llm_mesajlar.append({"role": "user", "content": soru})

        yanit = litellm.completion(
            model=MODEL,
            messages=llm_mesajlar,
            api_key=api_key,
            temperature=0.3,
            max_tokens=1024,
        )
        cevap = yanit.choices[0].message.content or ""

        return {
            "ok": True,
            "cevap": cevap,
            "kaynaklar": [
                {"kanun": s["kanun"], "madde_no": s["madde_no"], "baslik": s["baslik"]}
                for s in rag_sonuclari
            ],
            "rag_bulundu": bool(rag_sonuclari),
            "disclaimer": DISCLAIMER,
        }

    except Exception as exc:
        return {"ok": False, "hata": str(exc)}
