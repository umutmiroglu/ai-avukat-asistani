"""
radar.py — Mevzuat Değişiklik Radar motoru.

Günlük ARQ cron job tarafından çağrılır:
1. Resmi Gazete RSS'ini tarar
2. Takip listesindeki maddelerle eşleşen yayınları bulur
3. AI özetler
4. FCM push notification gönderir
5. degisiklik_gecmisi tablosuna kaydeder
6. (B8) Kullanıcının aktif davaları üzerindeki etkiyi analiz eder
"""
import json
import logging
import re

logger = logging.getLogger(__name__)

RESMI_GAZETE_RSS = "https://www.resmigazete.gov.tr/rss/rss.xml"


def _rss_tarama_mock(entry) -> dict:
    """RSS entry'den dict üretir (test için ayrı fonksiyon)."""
    return {
        "baslik": getattr(entry, "title", ""),
        "link": getattr(entry, "link", ""),
        "ozet": getattr(entry, "summary", ""),
    }


def madde_esle(baslik: str, madde: str) -> bool:
    """
    Resmi Gazete başlığının takip edilen maddeyle eşleşip eşleşmediğini kontrol eder.

    Örnekler:
        madde = "İş Kanunu md.14"
        baslik = "4857 Sayılı İş Kanunu'nda Değişiklik" → True (kanun adı eşleşiyor)
        baslik = "Vergi Kanunu" → False
    """
    madde_lower = madde.lower()
    baslik_lower = baslik.lower()

    # Madde numarası varsa (md.X), hem kanun adı hem madde numarası kontrolü
    madde_no_match = re.search(r"md\.?(\d+)", madde_lower)
    if madde_no_match:
        madde_no = madde_no_match.group(1)
        kanun_adi = re.sub(r"\s*md\.?\d+", "", madde_lower).strip()
        return kanun_adi in baslik_lower and (
            f"md.{madde_no}" in baslik_lower
            or f"madde {madde_no}" in baslik_lower
            or kanun_adi in baslik_lower  # genel kanun değişikliği de bildir
        )

    # Sadece kanun adı takibi
    return madde_lower in baslik_lower


def rss_tara() -> list[dict]:
    """Resmi Gazete RSS'ini tarar, son yayınları döner."""
    try:
        import feedparser
        feed = feedparser.parse(RESMI_GAZETE_RSS)
        return [_rss_tarama_mock(e) for e in feed.entries[:50]]
    except Exception as e:
        logger.warning("RSS taranamadi: %s", e)
        return []


def ai_ozet_uret(baslik: str, icerik: str, takip_madde: str) -> str:
    """
    LLM ile değişiklik özeti ve etki analizi üretir.
    Kısa, deterministik — hallüsinasyon riski düşük.
    """
    try:
        import litellm
        prompt = (
            f"Resmi Gazete'de şu yayın çıktı:\n"
            f"Başlık: {baslik}\n"
            f"Avukat '{takip_madde}' maddesini takip ediyor.\n\n"
            f"2-3 cümleyle: Bu değişiklik ne anlama geliyor ve "
            f"'{takip_madde}' ile ilgili davalara etkisi ne olabilir? "
            f"Sadece özet yaz, kesin sonuç söyleme."
        )
        resp = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
            temperature=0.1,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("AI ozet uretimi basarisiz: %s", e)
        return f"Resmi Gazete'de '{takip_madde}' ile ilgili yayın çıktı: {baslik}"


def dava_etki_analizi(
    degisiklik_id: int,
    degisiklik: dict,
    kullanici: str,
    davalar: list[dict],
) -> None:
    """
    Bir mevzuat değişikliğinin kullanıcının aktif davalarına etkisini analiz eder.
    litellm 70B kullanır (kısa analiz — pipeline gerekmez).
    Sonuçları etki_analizi tablosuna kaydeder.
    """
    if not davalar:
        return

    dava_listesi = "\n".join(
        f"- ID: {d['id']}, Ad: {d['ad']}, Açıklama: {d.get('aciklama', '')}"
        for d in davalar[:20]
    )

    prompt = (
        f"Resmi Gazete'de bir mevzuat değişikliği yayımlandı:\n"
        f"Takip edilen madde: {degisiklik['madde']}\n"
        f"Başlık: {degisiklik['baslik']}\n"
        f"Özet: {degisiklik.get('ozet', '')}\n\n"
        f"Avukatın aktif davaları:\n{dava_listesi}\n\n"
        f"Her dava için etki seviyesini belirle:\n"
        f"'kritik' — Değişiklik bu davayı doğrudan ve acil etkiliyor (hemen aksiyon şart).\n"
        f"'onemli' — Değişiklik bu davayla ilgili ama acil değil (takip et).\n"
        f"'bilgi'  — Dolaylı ilgi, bilinmesi yeterli.\n"
        f"Etkilenmeyen davaları çıktıya ALMA.\n\n"
        f"SADECE JSON, başka hiçbir şey:\n"
        f'{{"etkilenen_davalar": [{{'
        f'"dava_id": "...", "dava_adi": "...", '
        f'"etki_seviyesi": "kritik|onemli|bilgi", '
        f'"etki_aciklama": "...", "onerilen_aksiyon": "..."'
        f'}}]}}'
    )

    try:
        import litellm
        resp = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000,
            temperature=0.1,
        )
        cikti = resp.choices[0].message.content.strip()
        if cikti.startswith("```"):
            satirlar = cikti.split("\n")
            cikti = "\n".join(
                satirlar[1:-1] if satirlar[-1].startswith("```") else satirlar[1:]
            ).strip()

        analiz = json.loads(cikti)
        from moduller.mevzuat_zeka import radar_db
        for item in analiz.get("etkilenen_davalar", []):
            seviye = item.get("etki_seviyesi", "")
            if seviye not in ("kritik", "onemli", "bilgi"):
                continue
            radar_db.etki_analizi_kaydet(
                degisiklik_id=degisiklik_id,
                kullanici=kullanici,
                dava_id=item.get("dava_id", ""),
                dava_adi=item.get("dava_adi", ""),
                etki_seviyesi=seviye,
                etki_aciklama=item.get("etki_aciklama", ""),
                onerilen_aksiyon=item.get("onerilen_aksiyon", ""),
            )
    except Exception as e:
        logger.warning("Dava etki analizi basarisiz kullanici=%s: %s", kullanici, e)


def radar_calistir() -> int:
    """
    Tüm takip listesini tarar, eşleşen değişiklikleri bildirir.
    Returns: Gönderilen bildirim sayısı
    """
    from moduller.mevzuat_zeka import radar_db
    from moduller.dava_kasasi import dava_kasasi_db
    from notifications import bildirim_gonder

    yayinlar = rss_tara()
    if not yayinlar:
        logger.info("Radar: RSS bos ya da ulasılamadı.")
        return 0

    takipler = radar_db.tum_takip_maddeleri()
    if not takipler:
        logger.info("Radar: Hicbir kullanıcı takip listesi olusturmamıs.")
        return 0

    bildirim_sayisi = 0

    for yayin in yayinlar:
        for takip in takipler:
            if not madde_esle(yayin["baslik"], takip["madde"]):
                continue

            ozet = ai_ozet_uret(yayin["baslik"], yayin["ozet"], takip["madde"])
            radar_db.degisiklik_kaydet(
                madde=takip["madde"],
                baslik=yayin["baslik"],
                ozet=ozet,
                resmi_gazete=yayin["link"],
            )

            # Yeni kaydedilen değişikliğin id'sini al
            son_kayitlar = radar_db.degisiklik_gecmisi(madde=takip["madde"], limit=1)
            degisiklik_id = son_kayitlar[0]["id"] if son_kayitlar else None
            degisiklik_bilgi = {
                "madde": takip["madde"],
                "baslik": yayin["baslik"],
                "ozet": ozet,
            }

            kullanicilar = radar_db.takip_kullanicilari(takip["madde"])
            for kullanici in kullanicilar:
                # B8: Dava etki analizi
                if degisiklik_id:
                    try:
                        davalar = dava_kasasi_db.davalari_listele(kullanici)
                        dava_etki_analizi(degisiklik_id, degisiklik_bilgi, kullanici, davalar)
                    except Exception as e:
                        logger.warning("Etki analizi atlandı kullanici=%s: %s", kullanici, e)

                try:
                    fcm_token = dava_kasasi_db.fcm_token_getir(kullanici)
                    if not fcm_token:
                        continue
                    gonderildi = bildirim_gonder(
                        fcm_token,
                        f"Mevzuat Değişikliği: {takip['madde']}",
                        ozet[:100] + ("..." if len(ozet) > 100 else ""),
                    )
                    if gonderildi:
                        bildirim_sayisi += 1
                except Exception as e:
                    logger.warning("FCM bildirimi gonderilemedi: %s → %s", kullanici, e)

    logger.info("Radar tamamlandi: %d bildirim gonderildi.", bildirim_sayisi)
    return bildirim_sayisi
