"""
arabuluculuk.py — Zorunlu Arabuluculuk Crew

3 task, 1 uzman agent:
  1. basvuru_gorevi   -> Arabuluculuk Kanunu md.18/A uyumlu başvuru formu
  2. strateji_gorevi  -> Müzakere stratejisi ve BATNA analizi
  3. tutanak_gorevi   -> Olası anlaşma tutanak taslağı
"""
from crewai import Agent, Crew, Process, Task

from crews.llms import llm_analiz


def _bekle():
    pass  # Together AI'da rate limit yok


def calistir(
    taraf1: str,
    taraf2: str,
    anlasmazlik: str,
    dal: str = "ticaret",
    adim_callback=None,
) -> str:
    """
    Arabuluculuk sürecini yürütür.

    Args:
        taraf1: Başvurucu taraf (avukatın müvekkili)
        taraf2: Karşı taraf
        anlasmazlik: Anlaşmazlık konusu ve talep miktarı
        dal: Hukuk dalı (ticaret/is/tuketici)
        adim_callback: Opsiyonel ilerleme callback'i

    Returns:
        3 bölümlü arabuluculuk dossieri (başvuru + strateji + tutanak)
    """

    def _bildir(mesaj: str):
        if adim_callback:
            adim_callback(mesaj)

    # ── Agent ────────────────────────────────────────────────────────────────
    uzman = Agent(
        role="Arabuluculuk Uzmanı",
        goal=(
            "Taraflar arasındaki hukuki anlaşmazlığı arabuluculuk süreciyle "
            "etkin biçimde çözmek için gerekli belgeleri ve stratejiyi hazırla."
        ),
        backstory=(
            "On yıllık deneyime sahip bir arabuluculuk uzmanısın. "
            "Arabuluculuk Kanunu, HMK ve ilgili yönetmeliklere hakimsin. "
            "Tarafların çıkarlarını dengeli analiz ederek kalıcı çözümler üretirsin."
        ),
        llm=llm_analiz,
        allow_delegation=False,
        verbose=True,
    )

    # ── Tasks ─────────────────────────────────────────────────────────────────
    _bildir("Arabuluculuk başvurusu hazırlanıyor...")

    basvuru_gorevi = Task(
        description=f"""
        Arabuluculuk Kanunu md.18/A ve ilgili yönetmelik formatına uygun
        resmi arabuluculuk başvurusu hazırla.

        TARAF BİLGİLERİ:
        Başvurucu: {taraf1}
        Karşı Taraf: {taraf2}
        Hukuk Dalı: {dal}

        ANLAŞMAZLIK KONUSU:
        {anlasmazlik}

        Başvuruda şunlar bulunmalı:
        - Taraf bilgileri (ad-soyad/ünvan, adres)
        - Anlaşmazlık konusunun özeti
        - Talep edilen tutar veya konu
        - İlgili hukuki dayanak (kanun maddeleri)
        - Arabuluculuğa başvurma zorunluluğunun dayanağı
        - Uygun arabuluculuk merkezi önerisi

        Başlık: ## ARABULUCULUK BAŞVURUSU
        """,
        expected_output=(
            "Arabuluculuk Kanunu formatında eksiksiz başvuru metni. "
            "Mahkemeye veya arabuluculuk merkezine doğrudan sunulabilir düzeyde."
        ),
        agent=uzman,
    )

    _bekle()
    _bildir("Müzakere stratejisi oluşturuluyor...")

    strateji_gorevi = Task(
        description=f"""
        {taraf1} adına kapsamlı bir müzakere stratejisi hazırla.

        Anlaşmazlık: {anlasmazlik}
        Karşı Taraf: {taraf2}
        Hukuk Dalı: {dal}

        Strateji şunları içermeli:
        1. BATNA (En İyi Alternatif Müzakere Anlaşması) analizi
        2. Müvekkil açısından kabul edilebilir minimum çözüm
        3. Karşı tarafın muhtemel tutumu ve zayıf noktaları
        4. Önerilen açılış teklifi ve taviz sırası
        5. Arabuluculuk seansında dikkat edilecek noktalar
        6. Anlaşmazlığın çözülmemesi durumunda alternatif yollar

        Başlık: ## MÜZAKERE STRATEJİSİ
        """,
        expected_output=(
            "Avukata rehberlik edecek detaylı müzakere stratejisi. "
            "Pratik, uygulanabilir adımlar içermeli."
        ),
        agent=uzman,
        context=[basvuru_gorevi],
    )

    _bekle()
    _bildir("Anlaşma tutanak taslağı hazırlanıyor...")

    tutanak_gorevi = Task(
        description=f"""
        Tarafların anlaşmaya varması durumunda imzalanacak arabuluculuk
        anlaşma tutanağının taslağını hazırla.

        Taraflar: {taraf1} — {taraf2}
        Anlaşmazlık: {anlasmazlik}

        Tutanak şunları içermeli:
        - Taraf bilgileri ve imza blokları
        - Anlaşılan ödeme miktarı/koşulları (yer tutucu ile)
        - Ödeme takvimi (varsa)
        - Karşılıklı feragat hükmü
        - Gizlilik maddesi
        - İcra edilebilirlik şerhi (Arabuluculuk Kanunu md.18 uyarınca)
        - Tarih ve imza alanları

        Başlık: ## ANLAŞMA TUTANAĞI TASLAĞI

        UYARI: Bu taslak hukuki tavsiye değildir. Avukat kontrolü zorunludur.
        """,
        expected_output=(
            "İcra edilebilir nitelikte arabuluculuk anlaşma tutanağı taslağı. "
            "Boş bırakılan yerler [TUTAR], [TARİH] formatında işaretlenmeli."
        ),
        agent=uzman,
        context=[basvuru_gorevi, strateji_gorevi],
    )

    # ── Crew ──────────────────────────────────────────────────────────────────
    crew = Crew(
        agents=[uzman],
        tasks=[basvuru_gorevi, strateji_gorevi, tutanak_gorevi],
        process=Process.sequential,
        verbose=False,
    )

    _bildir("Arabuluculuk dossieri tamamlanıyor...")
    crew.kickoff()

    bolumler = []
    for gorev in crew.tasks:
        if gorev.output and gorev.output.raw:
            bolumler.append(gorev.output.raw.strip())

    return "\n\n---\n\n".join(bolumler)
