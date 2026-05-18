"""
radar.py — Mevzuat Değişiklik Radar motoru.

Günlük ARQ cron job tarafından çağrılır:
1. Resmi Gazete RSS'ini tarar
2. Takip listesindeki maddelerle eşleşen yayınları bulur
3. AI özetler
4. FCM push notification gönderir
5. degisiklik_gecmisi tablosuna kaydeder
"""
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


def radar_calistir() -> int:
    """
    Tüm takip listesini tarar, eşleşen değişiklikleri bildirir.
    Returns: Gönderilen bildirim sayısı
    """
    import radar_db
    import dava_kasasi_db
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

            kullanicilar = radar_db.takip_kullanicilari(takip["madde"])
            for kullanici in kullanicilar:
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
