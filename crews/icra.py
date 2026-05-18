"""
icra.py — İcra Takip Crew

2 task, 1 icra uzmanı agent:
  1. takip_gorevi  → İİK md.58 uyumlu icra takip talebi
  2. haciz_gorevi  → Haciz talepnamesi
"""
from datetime import date

from crewai import Agent, Crew, Process, Task

from crews.llms import llm_analiz
from icra_hesap import toplam_alacak_hesapla, YASAL_FAIZ_ORANLARI


def _bekle():
    pass


def calistir(
    alacakli: str,
    borçlu: str,
    anapara: float,
    faiz_baslangic: date,
    takip_turu: str = "ilamsiz",  # "ilamsiz" veya "ilamli"
    faiz_turu: str = "yasal_faiz",
    bitis_tarihi: date | None = None,
    adim_callback=None,
) -> str:
    """
    İcra takip belgelerini oluşturur.

    Args:
        alacakli: Alacaklı taraf adı
        borçlu: Borçlu taraf adı
        anapara: Asıl alacak tutarı (TRY)
        faiz_baslangic: Faiz başlangıç tarihi (temerrüt/vade tarihi)
        takip_turu: "ilamsiz" veya "ilamli"
        faiz_turu: YASAL_FAIZ_ORANLARI'ndan bir anahtar
        bitis_tarihi: Faiz bitiş tarihi (None ise bugün)
        adim_callback: İlerleme callback'i
    """
    if bitis_tarihi is None:
        bitis_tarihi = date.today()

    faiz_orani = YASAL_FAIZ_ORANLARI.get(faiz_turu, 0.09)
    alacak = toplam_alacak_hesapla(anapara, faiz_orani, faiz_baslangic, bitis_tarihi)

    def _bildir(mesaj):
        if adim_callback:
            adim_callback(mesaj)

    uzman = Agent(
        role="İcra Hukuku Uzmanı",
        goal="İİK hükümlerine uygun icra takip belgelerini eksiksiz hazırla.",
        backstory=(
            "İcra iflas hukuku alanında uzmanlaşmış, UYAP sistemini yakından bilen "
            "bir hukuk asistanısın. İİK md.58 formatını ve icra dairesi uygulamalarını "
            "çok iyi biliyorsun."
        ),
        llm=llm_analiz,
        allow_delegation=False,
        verbose=True,
    )

    _bildir("İcra takip talebi hazırlanıyor...")

    takip_gorevi = Task(
        description=f"""
        İcra İflas Kanunu md.58 formatına uygun icra takip talebi hazırla.

        TARAF BİLGİLERİ:
        Alacaklı: {alacakli}
        Borçlu: {borçlu}

        ALACAK HESABI (Deterministik):
        Anapara: {alacak['anapara']:,.2f} TRY
        Faiz Türü: {faiz_turu} (%{faiz_orani*100:.0f} yıllık)
        Faiz Başlangıç: {faiz_baslangic.strftime('%d.%m.%Y')}
        Faiz Bitiş: {bitis_tarihi.strftime('%d.%m.%Y')}
        Faiz Tutarı: {alacak['faiz']:,.2f} TRY
        TOPLAM ALACAK: {alacak['toplam']:,.2f} TRY
        Süre: {alacak['sure_gun']} gün

        TAKİP TÜRÜ: {takip_turu.upper()}

        Takip talebinde şunlar bulunmalı:
        - Alacaklı ve borçlu tam bilgileri
        - Alacak miktarı (anapara + faiz ayrıntılı)
        - Takip türü (ilamlı/ilamsız)
        - Ödeme emri türü
        - İcra dairesi başlık formatı
        - İİK md.58 zorunlu unsurları
        - Vekalet ücreti talebi

        Başlık: ## İCRA TAKİP TALEBİ
        UYARI: Bu taslak avukat kontrolünden geçirilmelidir.
        """,
        expected_output="İcra dairesine sunulmaya hazır, İİK md.58 uyumlu takip talebi.",
        agent=uzman,
    )

    _bekle()
    _bildir("Haciz talepnamesi hazırlanıyor...")

    haciz_gorevi = Task(
        description=f"""
        {borçlu} aleyhine haciz talepnamesi hazırla.

        Alacaklı: {alacakli}
        Toplam Alacak: {alacak['toplam']:,.2f} TRY

        Talepname şunları içermeli:
        - Maaş/ücret haczi talebi (varsa işveren bilgileri için yer bırak)
        - Banka hesabı haczi talebi (tüm bankalar)
        - Taşınmaz haczi talebi (tapuda kayıtlı)
        - Araç haczi talebi (trafik siciline)
        - Haciz ihbarnamesi gönderilecek kurumlar listesi

        Başlık: ## HACİZ TALEPNAMESİ
        """,
        expected_output="Kapsamlı haciz talepnamesi, tüm haciz türlerini içerir.",
        agent=uzman,
        context=[takip_gorevi],
    )

    crew = Crew(
        agents=[uzman],
        tasks=[takip_gorevi, haciz_gorevi],
        process=Process.sequential,
        verbose=False,
    )

    _bildir("Belgeler tamamlanıyor...")
    crew.kickoff()

    bolumler = []
    for gorev in crew.tasks:
        if gorev.output and gorev.output.raw:
            bolumler.append(gorev.output.raw.strip())

    return "\n\n---\n\n".join(bolumler)
