"""
jobs.py — ARQ iş fonksiyonu ve worker ayarları.

Worker başlatmak için:
  arq jobs.WorkerSettings

ARQ, Redis'teki kuyruğu dinler; iş gelince process_job() çalıştırır.
"""
import asyncio
import json
import logging
import os
import re
from datetime import datetime, timezone

from config import JOB_TTL_BASARILI, JOB_TTL_HATA, NOTIFICATION_WINDOW_H

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

from arq import cron
from arq.connections import RedisSettings
from dotenv import load_dotenv

load_dotenv()  # lokal geliştirme: .env'den REDIS_HOST/API anahtarları (VPS'te Docker env sağlar)

REDIS_HOST     = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT     = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None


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


async def process_job(ctx, job_id: str, dava_metni: str, kullanici: str = "") -> None:
    """
    ARQ tarafından çağrılır. Router pipeline'ını sync executor'da çalıştırır;
    her aşamada Redis list'e ilerleme mesajı yazar.
    """
    r = ctx["redis"]
    loop = asyncio.get_running_loop()

    async def adim_ekle(mesaj: str) -> None:
        await r.rpush(f"job:{job_id}:adimlar", mesaj)

    def _konsey_yaz(m):
        """Executor thread'inden çağrılır — async rpush'u ana loop'a köprüle."""
        try:
            asyncio.run_coroutine_threadsafe(
                r.rpush(f"job:{job_id}:konsey", json.dumps(m, ensure_ascii=False)),
                loop,
            )
        except Exception:
            logger.warning("konsey mesajı yazılamadı: job_id=%s", job_id, exc_info=True)

    try:
        from router import Router, MAX_RETRY, _event_stack_temizle, GecersizDavaError
        from crews.rotalama_bas import calistir as _rotalama_bas
        from crews.rotalama_alt import calistir as _rotalama_alt
        from crews.yargilama import calistir as _yargilama
        from crews.inceleme import calistir as _inceleme
        from crews.nihai import calistir as _nihai
        from crews.dilekce import calistir as _dilekce

        # Büro profilini dilekce crew'una aktar
        try:
            import crews.dilekce as _dilekce_mod
            _dilekce_mod.calistir._aktif_kullanici = kullanici
        except Exception:
            pass

        router = Router()

        await adim_ekle("Baş Hakim davayı sınıflandırıyor...")

        def _kos_rotalama_bas():
            _event_stack_temizle()
            return _rotalama_bas(dava_metni)

        bas = await loop.run_in_executor(None, _kos_rotalama_bas)

        # Geçersiz girdi kapısı (router.kickoff'taki ile aynı — process_job akışı ayrı)
        if bas.dal == "gecersiz":
            await adim_ekle("Baş Hakim başvuruyu reddetti: metin hukuki uyuşmazlık içermiyor.")
            raise GecersizDavaError(
                "Dava dosyası açılamadı: girilen metin anlamlı bir hukuki uyuşmazlık "
                f"içermiyor. Baş Hakim gerekçesi: {bas.gerekce}"
            )

        await adim_ekle(f"Hukuk dalı belirlendi: {bas.dal}. Alt hakim göreve çağrılıyor...")
        _dal_bas = bas.dal

        def _kos_rotalama_alt():
            _event_stack_temizle()
            return _rotalama_alt(dava_metni, dal=_dal_bas)

        alt = await loop.run_in_executor(None, _kos_rotalama_alt)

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
            _deneme = deneme

            def _kos_yargilama():
                _event_stack_temizle()
                return _yargilama(dava_metni, ilk_derece_hakim_isim, kanunlar, dal=_dal,
                                  mesaj_callback=_konsey_yaz, deneme=_deneme)

            ilk_karar = await loop.run_in_executor(None, _kos_yargilama)

            await adim_ekle("İnceleme hakimi kararı inceliyor...")
            _karar = ilk_karar

            def _kos_inceleme():
                _event_stack_temizle()
                return _inceleme(_karar, kanunlar, alt_hakim_isim)

            inceleme = await loop.run_in_executor(None, _kos_inceleme)
            if inceleme.karar == "ONAYLA":
                break
            if deneme < MAX_RETRY - 1:
                await adim_ekle("Karar bozuldu, yargılama yenileniyor...")

        await adim_ekle("Baş Hakim nihai kararı hazırlıyor...")
        _karar_final = ilk_karar

        def _kos_nihai():
            _event_stack_temizle()
            return _nihai(_karar_final, mesaj_callback=_konsey_yaz)

        nihai = await loop.run_in_executor(None, _kos_nihai)

        await adim_ekle("Hukuki dosya oluşturuluyor...")
        _nihai_val = nihai
        _dal_dilekce = bas.dal

        def _kos_dilekce():
            _event_stack_temizle()
            return _dilekce(dava_metni, _nihai_val, dal=_dal_dilekce)

        dossier = await loop.run_in_executor(None, _kos_dilekce)

        sonuc_str = str(dossier)
        bolumler = _bolumler_ayir(sonuc_str)

        # Konseyin RİSK TİERİ'ni kazanma_db'ye kalibrasyon verisi olarak yaz.
        # Tier, dossier metninde değil "nihai" (kilitli hüküm) metninde geçer
        # (crews/nihai.py yanit_gorev "RİSK TİERİ: ..." üretir; dossier bu
        # metni yeniden ifade eder, kalıbı birebir taşımaz — bkz. router.py'de
        # aynı kaynaktan aynı şekilde çıkarılıyor). Best-effort: pipeline'ı
        # asla düşürmemeli.
        try:
            from crews.nihai import _risk_tieri_cikar
            from moduller.kazanma import kazanma_db

            _tier = _risk_tieri_cikar(str(nihai))
            if _tier["tier"]:
                _yuzde = _tier["yuzde"]
                kazanma_db.init_db()
                kazanma_db.tahmin_kaydet(
                    kullanici=kullanici,
                    dava_ozeti=dava_metni[:500],
                    dava_turu=bas.dal,
                    kazanma_olasiligi=_yuzde,
                    guven_araligi_alt=max(0, _yuzde - 15),
                    guven_araligi_ust=min(100, _yuzde + 15),
                    kritik_faktorler=[],
                    risk_faktorleri=[],
                    ictihat_referanslari=[],
                    strateji_onerisi="",
                    genel_degerlendirme="",
                    kaynak="konsey",
                    tier=_tier["tier"],
                )
        except Exception:
            logger.warning("Konsey RİSK TİERİ kazanma_db'ye yazilamadi", exc_info=True)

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
        await r.expire(f"job:{job_id}", JOB_TTL_BASARILI)
        await r.expire(f"job:{job_id}:adimlar", JOB_TTL_BASARILI)
        await r.expire(f"job:{job_id}:konsey", JOB_TTL_BASARILI)

    except Exception as e:
        logger.exception("process_job basarisiz: job_id=%s hata=%s", job_id, e)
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
        await r.expire(f"job:{job_id}", JOB_TTL_HATA)
        await r.expire(f"job:{job_id}:adimlar", JOB_TTL_HATA)
        await r.expire(f"job:{job_id}:konsey", JOB_TTL_HATA)


async def process_toplu_sorgu(
    ctx, job_id: str, esas_numaralari: list[str], daire: str | None
) -> None:
    """
    Birden fazla esas numarasını sırayla Yargıtay'da sorgular.
    Her sonuç Redis hash'e eklenir; SSE ilerleme mesajları list'e yazılır.
    """
    r = ctx["redis"]
    loop = asyncio.get_running_loop()

    async def adim_ekle(mesaj: str) -> None:
        await r.rpush(f"toplu:{job_id}:adimlar", mesaj)

    try:
        from moduller.ictihat_motoru.yargi_arama import emsal_getir

        def _no_ayristir_lokal(no: str):
            import re as _re
            eslesme = _re.match(r"^(\d{4})/(\d+)(?:-(\d+))?$", no.strip())
            if not eslesme:
                return None, None, None
            return eslesme.group(1), eslesme.group(2), eslesme.group(3)

        sonuclar: list[dict] = []
        toplam = len(esas_numaralari)

        for i, esas_no in enumerate(esas_numaralari, 1):
            await adim_ekle(f"[{i}/{toplam}] Sorgulanıyor: {esas_no}")

            yil, ilk, _ = _no_ayristir_lokal(esas_no)
            if not yil or not ilk:
                sonuclar.append({
                    "esas_no": esas_no,
                    "karar_no": "", "daire": "", "karar_tarihi": "",
                    "ozet": "", "orijinal_link": "",
                    "hata": "Esas numarası 'YYYY/NNNN' formatında değil.",
                })
                await r.hset(f"toplu:{job_id}", "tamamlanan", str(i))
                continue

            kwargs = {
                "sorgu": "",
                "daire": daire or None,
                "esas_yil": yil,
                "esas_ilk_sira": ilk,
                "esas_son_sira": ilk,
                "sayfa_boyutu": 3,
                "sikilastirma": False,
            }

            try:
                rapor = await loop.run_in_executor(
                    None, lambda kw=kwargs: emsal_getir(**kw)
                )

                if rapor.get("ok") and rapor.get("kararlar"):
                    k = rapor["kararlar"][0]
                    sonuclar.append({
                        "esas_no":       k.get("esas_no", esas_no),
                        "karar_no":      k.get("karar_no", ""),
                        "daire":         k.get("daire", ""),
                        "karar_tarihi":  k.get("karar_tarihi", ""),
                        "ozet":          k.get("ozet", ""),
                        "orijinal_link": k.get("orijinal_link", ""),
                        "hata":          "",
                    })
                else:
                    sonuclar.append({
                        "esas_no": esas_no,
                        "karar_no": "", "daire": "", "karar_tarihi": "",
                        "ozet": "", "orijinal_link": "",
                        "hata": rapor.get("hata") or "Karar bulunamadı.",
                    })
            except Exception as exc:
                logger.warning("Toplu sorgu satırı başarısız: esas_no=%s hata=%s", esas_no, exc)
                sonuclar.append({
                    "esas_no": esas_no,
                    "karar_no": "", "daire": "", "karar_tarihi": "",
                    "ozet": "", "orijinal_link": "",
                    "hata": "Sorgu sırasında beklenmedik bir hata oluştu.",
                })

            await r.hset(f"toplu:{job_id}", "tamamlanan", str(i))

        await r.hset(
            f"toplu:{job_id}",
            mapping={
                "durum": "tamamlandi",
                "sonuclar": json.dumps(sonuclar, ensure_ascii=False),
                "bitis": datetime.now(timezone.utc).isoformat(),
                "hata": "",
            },
        )
        await r.expire(f"toplu:{job_id}", JOB_TTL_BASARILI)
        await r.expire(f"toplu:{job_id}:adimlar", JOB_TTL_BASARILI)

    except Exception as e:
        logger.exception("process_toplu_sorgu basarisiz: job_id=%s hata=%s", job_id, e)
        await r.hset(
            f"toplu:{job_id}",
            mapping={
                "durum": "hata",
                "hata": str(e),
                "bitis": datetime.now(timezone.utc).isoformat(),
            },
        )
        await r.expire(f"toplu:{job_id}", JOB_TTL_HATA)
        await r.expire(f"toplu:{job_id}:adimlar", JOB_TTL_HATA)


async def bildirim_kontrol(ctx) -> None:
    """
    ARQ cron job — dakikada bir çalışır.
    Yaklaşan duruşmalar için FCM push bildirimi gönderir.
    """
    from moduller.dava_kasasi import dava_kasasi_db as _dkdb
    import notifications

    simdi = datetime.now(timezone.utc)
    durusmalar = _dkdb.bildirim_bekleyen_durusmalar()

    for d in durusmalar:
        try:
            durusma_tarihi = datetime.fromisoformat(d["tarih"])
            if durusma_tarihi.tzinfo is None:
                durusma_tarihi = durusma_tarihi.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

        fark_dk = (durusma_tarihi - simdi).total_seconds() / 60

        token = _dkdb.fcm_token_getir(d["kullanici"])
        if not token:
            continue

        if d["bildirim_1g"] == 0 and 23 * 60 <= fark_dk <= 25 * 60:
            gonderildi = notifications.bildirim_gonder(
                token,
                "Yarın duruşmanız var",
                f"{d['mahkeme']} — {durusma_tarihi.strftime('%H:%M')}",
            )
            if gonderildi:
                _dkdb.bildirim_flag_guncelle(d["id"], "bildirim_1g")

        elif d["bildirim_1s"] == 0 and 50 <= fark_dk <= 70:
            gonderildi = notifications.bildirim_gonder(
                token,
                "Duruşmanıza 1 saat kaldı",
                f"{d['mahkeme']} — {durusma_tarihi.strftime('%H:%M')}",
            )
            if gonderildi:
                _dkdb.bildirim_flag_guncelle(d["id"], "bildirim_1s")


async def process_arabuluculuk(
    ctx,
    job_id: str,
    taraf1: str,
    taraf2: str,
    anlasmazlik: str,
    dal: str,
) -> None:
    """ARQ worker: arabuluculuk crew'unu çalıştırır."""
    import redis as sync_redis
    r_sync = sync_redis.Redis(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD, db=0)
    loop = asyncio.get_running_loop()

    try:
        from crews.arabuluculuk import calistir

        def _adim(mesaj: str):
            r_sync.rpush(f"arb:{job_id}:adimlar", mesaj)

        sonuc = await loop.run_in_executor(
            None,
            lambda: calistir(
                taraf1=taraf1,
                taraf2=taraf2,
                anlasmazlik=anlasmazlik,
                dal=dal,
                adim_callback=_adim,
            ),
        )

        r_sync.hset(f"arb:{job_id}", mapping={
            "durum": "tamamlandi",
            "sonuc": sonuc,
            "bitis": datetime.now(timezone.utc).isoformat(),
            "hata": "",
        })
        r_sync.expire(f"arb:{job_id}", JOB_TTL_BASARILI)

    except Exception as e:
        logger.exception("process_arabuluculuk basarisiz: job_id=%s", job_id)
        r_sync.hset(f"arb:{job_id}", mapping={
            "durum": "hata",
            "hata": str(e),
            "bitis": datetime.now(timezone.utc).isoformat(),
        })
        r_sync.expire(f"arb:{job_id}", JOB_TTL_HATA)


async def process_icra(
    ctx,
    job_id: str,
    alacakli: str,
    borclu: str,
    anapara: float,
    faiz_baslangic_str: str,
    takip_turu: str,
    faiz_turu: str,
) -> None:
    """ARQ worker: icra takip crew'unu çalıştırır."""
    import redis as sync_redis
    from datetime import date as _date
    r_sync = sync_redis.Redis(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD, db=0)
    loop = asyncio.get_running_loop()

    try:
        from crews.icra import calistir
        faiz_baslangic = _date.fromisoformat(faiz_baslangic_str)

        def _adim(mesaj: str):
            r_sync.rpush(f"icra:{job_id}:adimlar", mesaj)

        sonuc = await loop.run_in_executor(
            None,
            lambda: calistir(
                alacakli=alacakli,
                borçlu=borclu,
                anapara=anapara,
                faiz_baslangic=faiz_baslangic,
                takip_turu=takip_turu,
                faiz_turu=faiz_turu,
                adim_callback=_adim,
            ),
        )

        r_sync.hset(f"icra:{job_id}", mapping={
            "durum": "tamamlandi",
            "sonuc": sonuc,
            "bitis": datetime.now(timezone.utc).isoformat(),
            "hata": "",
        })
        r_sync.expire(f"icra:{job_id}", JOB_TTL_BASARILI)

    except Exception as e:
        logger.exception("process_icra basarisiz: job_id=%s", job_id)
        r_sync.hset(f"icra:{job_id}", mapping={
            "durum": "hata",
            "hata": str(e),
            "bitis": datetime.now(timezone.utc).isoformat(),
        })
        r_sync.expire(f"icra:{job_id}", JOB_TTL_HATA)


async def radar_kontrol(ctx) -> None:
    """Günlük mevzuat değişiklik taraması — her sabah 08:00."""
    try:
        from moduller.mevzuat_zeka.radar import radar_calistir
        loop = asyncio.get_running_loop()
        sayi = await loop.run_in_executor(None, radar_calistir)
        logger.info("radar_kontrol tamamlandi: %d bildirim", sayi)
    except Exception as e:
        logger.exception("radar_kontrol basarisiz: %s", e)


async def whatsapp_mesaj_temizle(ctx) -> None:
    """Aylık WhatsApp mesaj temizliği — her ayın 1'i saat 03:00.
    90 günden eski gönderilmiş/iptal mesajları siler."""
    try:
        from moduller.whatsapp.whatsapp_db import eski_mesajlari_temizle
        loop = asyncio.get_running_loop()
        silinen = await loop.run_in_executor(None, eski_mesajlari_temizle, 90)
        logger.info("whatsapp_mesaj_temizle tamamlandi: %d mesaj silindi", silinen)
    except Exception:
        logger.exception("whatsapp_mesaj_temizle basarisiz")


from tasks.pipeline_tasks import run_pipeline_task


class WorkerSettings:
    functions = [process_job, process_toplu_sorgu, process_arabuluculuk, process_icra, run_pipeline_task]
    cron_jobs = [
        cron(bildirim_kontrol, minute=set(range(60))),  # her dakika
        cron(radar_kontrol, hour=8, minute=0),           # her sabah 08:00
        cron(whatsapp_mesaj_temizle, day=1, hour=3, minute=0),  # her ayın 1'i 03:00
    ]
    # conn_timeout: WSL2 localhost yönlendirmesi ilk bağlantıda 1s'yi aşabiliyor
    redis_settings = RedisSettings(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD, conn_timeout=10)
    max_jobs = 2
    job_timeout = 1800  # 30 dakika — R1 timeout (180s) × 2 aşama + Sonnet
    max_tries = 1       # Pipeline uzun — retry yerine doğrudan hata yaz
