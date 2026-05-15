"""
jobs.py — ARQ iş fonksiyonu ve worker ayarları.

Worker başlatmak için:
  arq jobs.WorkerSettings

ARQ, Redis'teki kuyruğu dinler; iş gelince process_job() çalıştırır.
"""
import asyncio
import json
import os
import re
from datetime import datetime, timezone

from arq.connections import RedisSettings

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


def _bolumler_ayir(dossier: str) -> dict:
    """4 bölümü regex ile ayırır — app.py ile özdeş (import döngüsünü önler)."""
    bolumler = {"analiz": "", "dilekce": "", "strateji": "", "emsal": ""}
    eslesme = {
        "ANALİZ": "analiz",
        "DİLEKÇE": "dilekce",
        "STRATEJİ": "strateji",
        "EMSAL": "emsal",
    }
    parcalar = re.split(r"## BÖLÜM \d+ —", dossier)
    for parca in parcalar[1:]:
        ilk_satir = parca.strip().upper().split("\n")[0]
        for anahtar, alan in eslesme.items():
            if anahtar in ilk_satir:
                bolumler[alan] = parca.strip()
                break
    if not any(bolumler.values()):
        bolumler["analiz"] = dossier
    return bolumler


async def process_job(ctx, job_id: str, dava_metni: str) -> None:
    """
    ARQ tarafından çağrılır. Router pipeline'ını sync executor'da çalıştırır;
    her aşamada Redis list'e ilerleme mesajı yazar.
    """
    r = ctx["redis"]
    loop = asyncio.get_running_loop()

    async def adim_ekle(mesaj: str) -> None:
        await r.rpush(f"job:{job_id}:adimlar", mesaj)

    try:
        from router import Router, MAX_RETRY
        from crews.rotalama_bas import calistir as _rotalama_bas
        from crews.rotalama_alt import calistir as _rotalama_alt
        from crews.yargilama import calistir as _yargilama
        from crews.inceleme import calistir as _inceleme
        from crews.nihai import calistir as _nihai
        from crews.dilekce import calistir as _dilekce

        router = Router()

        await adim_ekle("Baş Hakim davayı sınıflandırıyor...")
        bas = await loop.run_in_executor(None, _rotalama_bas, dava_metni)

        await adim_ekle(f"Hukuk dalı belirlendi: {bas.dal}. Alt hakim göreve çağrılıyor...")
        alt = await loop.run_in_executor(
            None, lambda: _rotalama_alt(dava_metni, dal=bas.dal)
        )

        try:
            alt_dal_config = router._sinif_bilgisi(bas.dal, alt.alt_dal)
        except KeyError:
            raise ValueError(
                f"'{bas.dal}.{alt.alt_dal}' hierarchy.yaml'da bulunamadi."
            )

        ilk_derece_hakim_isim = alt_dal_config["ilk_derece_hakim"]
        alt_hakim_isim = router.hiyerarsi["dallar"][bas.dal]["alt_hakim"]
        kanunlar = alt_dal_config["ilgili_kanunlar"]

        ilk_karar = None
        for deneme in range(MAX_RETRY):
            await adim_ekle(f"Yargılama başladı (deneme {deneme + 1}/{MAX_RETRY})...")
            _dal = bas.dal
            ilk_karar = await loop.run_in_executor(
                None,
                lambda: _yargilama(dava_metni, ilk_derece_hakim_isim, kanunlar, dal=_dal),
            )
            await adim_ekle("İnceleme hakimi kararı inceliyor...")
            _karar = ilk_karar
            inceleme = await loop.run_in_executor(
                None,
                lambda: _inceleme(_karar, kanunlar, alt_hakim_isim),
            )
            if inceleme.karar == "ONAYLA":
                break
            if deneme < MAX_RETRY - 1:
                await adim_ekle("Karar bozuldu, yargılama yenileniyor...")

        await adim_ekle("Baş Hakim nihai kararı hazırlıyor...")
        _karar_final = ilk_karar
        nihai = await loop.run_in_executor(None, lambda: _nihai(_karar_final))

        await adim_ekle("Hukuki dossier oluşturuluyor...")
        _nihai_val = nihai
        dossier = await loop.run_in_executor(
            None, lambda: _dilekce(dava_metni, _nihai_val)
        )

        sonuc_str = str(dossier)
        bolumler = _bolumler_ayir(sonuc_str)

        await r.hset(
            f"job:{job_id}",
            mapping={
                "durum": "tamamlandi",
                "sonuc": sonuc_str,
                "bolumler": json.dumps(bolumler, ensure_ascii=False),
                "bitis": datetime.now(timezone.utc).isoformat(),
                "hata": "",
            },
        )
        # 7 günlük TTL — demo için yeterli
        await r.expire(f"job:{job_id}", 86400 * 7)
        await r.expire(f"job:{job_id}:adimlar", 86400 * 7)

    except Exception as e:
        await r.hset(
            f"job:{job_id}",
            mapping={
                "durum": "hata",
                "hata": str(e),
                "bitis": datetime.now(timezone.utc).isoformat(),
                "sonuc": "",
                "bolumler": "",
            },
        )
        await r.expire(f"job:{job_id}", 86400 * 7)
        await r.expire(f"job:{job_id}:adimlar", 86400 * 7)


class WorkerSettings:
    functions = [process_job]
    redis_settings = RedisSettings(host=REDIS_HOST, port=REDIS_PORT)
    max_jobs = 2
    job_timeout = 1200  # 20 dakika
    max_tries = 1       # Pipeline uzun — retry yerine doğrudan hata yaz
