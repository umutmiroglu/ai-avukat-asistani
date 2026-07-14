export interface TurAdimi {
    hedef: string;
    baslik: string;
    aciklama: string;
}

export const TUR_ADIMLARI: Partial<Record<string, TurAdimi[]>> = {
    dilekce: [
        { hedef: '[data-tur="davaci"]',   baslik: "Davacı Bilgisi",  aciklama: "Davacının adını ve bilgilerini girin. KVKK maskelemesi otomatik uygulanır." },
        { hedef: '[data-tur="olay"]',     baslik: "Olay Özeti",      aciklama: "Olayı kısaca anlatın — ne kadar detay, o kadar güçlü analiz." },
        { hedef: '[data-tur="gonder"]',   baslik: "Dosyayı Oluştur", aciklama: "Formu doldurunca tıklayın. Yapay zeka analizi başlar, adımları gerçek zamanlı izlersiniz." },
    ],
    sablon: [
        { hedef: '[data-tur="sablon-sec"]',  baslik: "Şablon Seçin",   aciklama: "7 hazır şablon türünden birini seçin." },
        { hedef: '[data-tur="sablon-form"]', baslik: "Formu Doldurun", aciklama: "Alanları doldurun, Jussi parametrik belgeyi üretir." },
    ],
    kontrol: [
        { hedef: '[data-tur="kontrol-metin"]',   baslik: "Dilekçeyi Yapıştırın", aciklama: "Denetlemek istediğiniz dilekçe veya belge metnini buraya yapıştırın." },
        { hedef: '[data-tur="kontrol-denetle"]', baslik: "Denetle",              aciklama: "Büro politikalarınıza uygunluk denetimi çalıştırır." },
    ],
    asistan: [
        { hedef: "textarea", baslik: "Sorunuzu Sorun", aciklama: "Mevzuat tabanlı sohbet — yüklü kanun ve içtihat veritabanıyla hukuki sorularınızı yanıtlar." },
    ],
    ekonomi: [
        { hedef: '[data-tur="ekonomi-tur"]',     baslik: "Hesaplama Türü", aciklama: "Faiz, kıdem, harç veya vekalet hesabı seçin." },
        { hedef: '[data-tur="ekonomi-hesapla"]', baslik: "Hesapla",        aciklama: "Parametreleri girdikten sonra sonuçları anında görün." },
    ],
    ictihat: [
        { hedef: '[data-tur="ictihat-ara"]', baslik: "Karar Arama", aciklama: "Esas/karar no yazın (örn: 2024/1234) veya konu girin. Yargıtay, Danıştay, UYAP Emsal taranır." },
    ],
    kasam: [
        { hedef: '[data-tur="kasam-koleksiyon"]', baslik: "Dava Dosyası Oluşturun", aciklama: "Davalarınızı klasörlere ayırın — 'Tahliye', 'İşçi Alacağı' gibi." },
        { hedef: '[data-tur="kasam-belge"]',      baslik: "Belge Yükleyin",          aciklama: "PDF dosyalarınızı yükleyin, arama için otomatik indekslenir." },
        { hedef: '[data-tur="kasam-sohbet"]',     baslik: "Belgelerle Konuşun",      aciklama: "'Bilirkişi raporunda kusur oranı kime verilmiş?' gibi sorular sorun." },
    ],
    finans: [
        { hedef: '[data-tur="finans-muvekkil"]', baslik: "Müvekkil Ekleyin", aciklama: "Müvekkil kaydı oluşturun, gelir ve giderlerinizi bağlayın." },
        { hedef: '[data-tur="finans-rapor"]',    baslik: "Rapor",            aciklama: "Tahsilat oranı, net kâr ve bekleyen alacaklarınızı tek bakışta görün." },
    ],
    abonelik: [
        { hedef: '[data-tur="abonelik-plan"]', baslik: "Plan Detaylarınız", aciklama: "Mevcut planınız ve aylık kullanım istatistikleriniz burada." },
    ],
    arabuluculuk: [
        { hedef: '[data-tur="arabuluculuk-taraf"]', baslik: "Başvurucu Taraf", aciklama: "Arabuluculuk başvurusunu yapan tarafın adını girin. KVKK anonimleştirmesi yapay zekaya gönderilmeden önce otomatik uygulanır." },
        { hedef: '[data-tur="arabuluculuk-dal"]', baslik: "Hukuk Dalı", aciklama: "Uyuşmazlığın hukuki dalını seçin — Jussi ilgili kanun maddelerini (Ticaret/İş/Tüketici) buna göre referans alır." },
        { hedef: '[data-tur="arabuluculuk-anlasmazlik"]', baslik: "Anlaşmazlık Konusu", aciklama: "Uyuşmazlığı özetleyin ve varsa talep edilen tutarı belirtin; BATNA/ZOPA analizi için en kritik girdidir. İpucu: bilinen alt/üst sınırları da eklerseniz müzakere aralığı daha isabetli çıkar." },
        { hedef: '[data-tur="arabuluculuk-gonder"]', baslik: "Belgeleri Oluştur", aciklama: "Başvuru formu, müzakere stratejisi ve tutanak taslağını tek tıkla üretir. İşlem 30–90 saniye sürer, adımları gerçek zamanlı izleyebilirsiniz." },
    ],
    icra: [
        { hedef: '[data-tur="icra-anapara"]', baslik: "Anapara Tutarı", aciklama: "TRY cinsinden anapara miktarını girin. Faiz hesabı bu değer üzerinden yürütülür; ondalık kesirlere gerek yoktur." },
        { hedef: '[data-tur="icra-takip"]', baslik: "Takip Türü", aciklama: "İlamsız veya ilamlı takip seçin. İlamsız itiraz hakkı tanır; ilamlı için mahkeme ilamı gerekir — elinizdeyse ilamlıyı tercih edin." },
        { hedef: '[data-tur="icra-gonder"]', baslik: "Belgeleri Oluştur", aciklama: "İcra takip talebi ve haciz talepnamesi paralel olarak üretilir. Sonuçları iki sekme arasında görüntüleyebilir ve kopyalayabilirsiniz." },
    ],
    radar: [
        { hedef: '[data-tur="radar-madde"]', baslik: "Madde Ekle", aciklama: "Takip etmek istediğiniz kanun maddesini yazın (örn: TBK md.125, İş Kanunu md.17). Enter'a basarak veya butona tıklayarak listeye ekleyebilirsiniz." },
        { hedef: '[data-tur="radar-ekle"]', baslik: "Takibe Al", aciklama: "Eklediğiniz madde için Resmi Gazete taraması aktifleşir. Radar her sabah 08:00'de çalışır; değişiklik olduğunda mobil uygulamanıza bildirim gelir ve davalarınıza etkisi analiz edilir." },
    ],
    ceviri: [
        { hedef: '[data-tur="ceviri-kaynak"]', baslik: "Kaynak Dil", aciklama: "Çevireceğiniz metnin dilini seçin. 12 dil desteklenir; hukuki terimler ve kanun madde numaraları otomatik olarak korunur." },
        { hedef: '[data-tur="ceviri-hedef"]', baslik: "Hedef Dil", aciklama: "Çevirinin yapılacağı dili seçin. Ok butonuyla iki dili hızlıca takas edebilir, mevcut metinler de yer değiştirir." },
        { hedef: '[data-tur="ceviri-metin"]', baslik: "Hukuki Metin", aciklama: "Çevirmek istediğiniz dilekçe, sözleşme veya belge metnini yapıştırın. Maksimum 8.000 karakter; büyük belgeler için parçalara bölün." },
        { hedef: '[data-tur="ceviri-cevir"]', baslik: "Çevir", aciklama: "Yapay zeka hukuki terminolojiye özel çeviriyi üretir. Kısayol: Ctrl+Enter. Sonucu Word dosyası olarak da indirebilirsiniz." },
    ],
    video: [
        { hedef: '[data-tur="video-baslik"]', baslik: "Toplantı Başlığı", aciklama: "Toplantının konusunu girin — bu başlık kayıt geçmişinde görünür ve müvekkile iletilen bağlantının metinsel bağlamını oluşturur." },
        { hedef: '[data-tur="video-muvekkil"]', baslik: "Müvekkil Adı", aciklama: "Opsiyonel: Toplantıya katılacak müvekkili ekleyin. Yalnızca kayıt amacıyla saklanır; müvekkil tarayıcıdan bağlanabilir, uygulama gerekmez." },
        { hedef: '[data-tur="video-baslat"]', baslik: "Toplantı Başlat", aciklama: "Görüşme odası oluşturulur ve bağlantı panoya kopyalanabilir. Müvekkile bağlantıyı gönderin; tarayıcıdan katılabilir, herhangi bir uygulama indirmesi gerekmez." },
    ],
    risk: [
        { hedef: '[data-tur="risk-metin"]', baslik: "Sözleşme Metni", aciklama: "Analiz edilecek sözleşme veya belge metnini yapıştırın. PDF veya DOCX dosyasını da sürükle-bırak yöntemiyle yükleyebilirsiniz." },
        { hedef: '[data-tur="risk-analiz"]', baslik: "Analiz Başlat", aciklama: "TBK, TTK ve TKHK'ya göre madde bazlı risk taraması başlar. Sonuçta 0–100 risk skoru, eksik maddeler ve haksız şartlar listelenir. İpucu: yüksek riskli maddelerde 'Düzelt' butonu TBK uyumlu alternatif taslak üretir." },
    ],
    celiski: [
        { hedef: '[data-tur="celiski-yukle"]', baslik: "Belge Ekle", aciklama: "En az 2, en fazla 10 belge yükleyin (PDF, DOCX, TXT). Dilekçe, sözleşme, tanık ifadesi ve mahkeme kararı birlikte karşılaştırılabilir." },
        { hedef: '[data-tur="celiski-analiz"]', baslik: "Çelişkileri Bul", aciklama: "Tüm belgeler yüklendikten sonra tıklayın. Analiz kritik/önemli/düşük öncelik sıralamasıyla çelişkileri listeler; her çelişki için daha güvenilir belge de gösterilir." },
    ],
    adversarial: [
        { hedef: '[data-tur="adversarial-ozet"]', baslik: "Dava Özeti", aciklama: "Davanın tarafları, konusu ve hukuki arka planını özetleyin. Ne kadar spesifik olursanız karşı argümanlar o kadar gerçekçi ve hedefe yönelik olur." },
        { hedef: '[data-tur="adversarial-argumanlar"]', baslik: "Avukatın Argümanları", aciklama: "Dayanacağınız hukuki argümanları, kanun maddelerini ve emsal kararları yazın. Simülatör bunları hedef alarak itirazlar üretir — zayıf noktaları duruşmadan önce tespit edin." },
        { hedef: '[data-tur="adversarial-baslat"]', baslik: "Simülasyonu Başlat", aciklama: "Seçilen modda (Karşı Taraf / Hakim / Savcı) adversarial analiz çalışır. Sonuçta hazırlık skoru, güçlü/zayıf yönler ve itiraz listesi görünür; çok turlu devam da mümkündür." },
    ],
    arbkoc: [
        { hedef: '[data-tur="arbkoc-ozet"]', baslik: "Dava Özeti", aciklama: "Anlaşmazlığın tarafları, konusu ve mevcut durumunu özetleyin. Bilinen alt/üst sınırları da eklemeniz BATNA/ZOPA hesabını önemli ölçüde keskinleştirir." },
        { hedef: '[data-tur="arbkoc-talep"]', baslik: "Müvekkil Talebi", aciklama: "Müvekkilin istediği tutarı TL cinsinden girin. Bu değer ZOPA aralığının üst sınırını belirler ve önerilen ilk teklifi etkiler." },
        { hedef: '[data-tur="arbkoc-hesapla"]', baslik: "BATNA/ZOPA Hesapla", aciklama: "Analiz tamamlandıktan sonra Simülasyon sekmesine geçerek karşı taraf tepkilerini tur tur simüle edebilir, Strateji Raporu sekmesinde taktikler ve karşı taraf analizini görebilirsiniz." },
    ],
    skills: [
        { hedef: '[data-tur="skills-baslik"]', baslik: "Beceri Kütüphanesi", aciklama: "Tekrar kullandığınız hukuki iş akışlarını beceri olarak kaydedin — yapay zeka komutu, parametre şablonu veya büro kuralı olarak tanımlayabilirsiniz. İpucu: sık kullandığınız dava analiz komutlarını beceriye dönüştürün, tek tıkla çalıştırın." },
        { hedef: '[data-tur="skills-yeni"]', baslik: "Yeni Beceri Oluştur", aciklama: "Beceri adı, tipi (Yapay Zeka Komutu / Şablon / Kural) ve prompt şablonunu girerek yeni bir iş akışı tanımlayın. {parametre} sözdizimi ile değişken alanlar ekleyebilirsiniz; çalıştırma sırasında her parametre için değer istenir." },
    ],
    kazanma: [
        { hedef: '[data-tur="kazanma-ozet"]', baslik: "Dava Özeti", aciklama: "Davanın taraflarını, olayı ve hukuki dayanağını özetleyin; en az 30 karakter olması gerekir. İpucu: ne kadar detaylı olursa yapay zeka analizi o kadar isabetli olur." },
        { hedef: '[data-tur="kazanma-tur"]', baslik: "Dava Türü", aciklama: "İş, kira, ticaret, tazminat gibi dava türünü girin — model bu alana göre ilgili içtihadı ve risk faktörlerini önceliklendirir." },
        { hedef: '[data-tur="kazanma-delil"]', baslik: "Delil Durumu", aciklama: "Sözleşme, fatura, yazışma, tanık gibi elinizdeki delilleri listeleyin. Somut deliller skoru keskinleştirir; eksik deliller risk faktörü olarak işaretlenir." },
        { hedef: '[data-tur="kazanma-baslat"]', baslik: "Analizi Başlat", aciklama: "Yapay zeka analizi başlar; kazanma olasılığı (0–100%), güven aralığı, kritik faktörler ve benzer içtihat referansları üretilir. Sonuçları Geçmiş sekmesine kaydedip gerçek dava sonucuyla karşılaştırabilirsiniz." },
    ],
    computable_law: [
        { hedef: '[data-tur="computable_law-kanun"]', baslik: "Kanun Seçin", aciklama: "TBK, HMK, TTK gibi kanunlardan birini seçin; yapay zeka tarafından üretilen ağaç otomatik olarak bu kanuna atıfla etiketlenir." },
        { hedef: '[data-tur="computable_law-metin"]', baslik: "Kanun Maddesi", aciklama: "Karar ağacına dönüştürmek istediğiniz kanun maddesinin tam metnini yapıştırın. Yapay zeka maddeyi evet/hayır dallarına ayırır ve her kola farklı hukuki sonuç bağlar." },
        { hedef: '[data-tur="computable_law-olustur"]', baslik: "Ağaç Oluştur", aciklama: "R1 modeli maddeyi analiz eder, görsel React Flow karar ağacı üretir ve kütüphaneye kaydeder. Ağacı Dava Değerlendir sekmesinde gerçek bir davaya uygulayarak adım adım hukuki sonuca ulaşabilirsiniz." },
    ],
    muvekkil_portal: [
        { hedef: '[data-tur="muvekkil_portal-nav"]', baslik: "Portal Sekmeleri", aciklama: "Müvekkiller / Davalar / Belgeler sekmelerini kullanarak müvekkil yönetimini merkezi olarak yürütün. Müvekkiller sekmesinde bir müvekkil seçildiğinde dava ve belgeler otomatik filtrelenir." },
        { hedef: '[data-tur="muvekkil_portal-davet"]', baslik: "Müvekkil Davet Et", aciklama: "İsim ve e-posta girerek tek kullanımlık davet bağlantısı oluşturun. Müvekkil bağlantıya tıklayarak tarayıcıdan portala erişir — uygulama indirmesi gerekmez." },
        { hedef: '[data-tur="muvekkil_portal-isim"]', baslik: "Müvekkil Adı", aciklama: "Müvekkilin adını ve e-posta adresini girin. Davet bağlantısı 30 gün geçerlidir ve KVKK kapsamında güvenli erişim sağlar; bağlantı tek kullanımlıktır." },
    ],
    etebligat: [
        { hedef: '[data-tur="etebligat-baslik"]', baslik: "E-Tebligat Yönetimi", aciklama: "PTT e-tebligat entegrasyonu ile gelen ve giden tebligatlarınızı takip edin. HMK/İİK süre hesaplamaları otomatik çalışır; kritik sürelere yaklaşıldığında renk kodlu uyarılar görünür." },
        { hedef: '[data-tur="etebligat-nav"]', baslik: "Tebligat Sekmeleri", aciklama: "Gelen tebligatları görüntüleyin, süre uyarılarını takip edin veya Gönder sekmesinden yeni PTT e-tebligatı oluşturun. Yapay Zeka ile Sınıflandır butonu hukuki kategoriyi otomatik atanır." },
    ],
    buro_zeka: [
        { hedef: '[data-tur="buro_zeka-nav"]', baslik: "Büro Metrikleri", aciklama: "Dashboard sekmesinde finans özeti, kazanma oranı ve aktif beceri istatistiklerinizi tek ekranda görün. Veriler her sekme açılışında otomatik güncellenir." },
        { hedef: '[data-tur="buro_zeka-insight"]', baslik: "Yapay Zeka Koç Analizi", aciklama: "Yapay Zeka Koç sekmesine geçerek haftalık brifing, risk ve fırsat analizi ile öncelikli aksiyon listesi alın. Sonuçlar finans, kazanma modeli ve aktivite verilerinize göre kişiselleştirilir." },
    ],
    uyap_zeka: [
        { hedef: '[data-tur="uyap_zeka-baslik"]', baslik: "UYAP Zekası", aciklama: "Chrome eklentisi UYAP'ta gezinirken duruşma ve karar olaylarını otomatik tespit eder ve buraya gönderir. Eklenti yüklü değilse chrome-extension/ klasöründen yükleyin ve UYAP'ta birkaç sayfaya girin." },
        { hedef: '[data-tur="uyap_zeka-yenile"]', baslik: "Yenile", aciklama: "Aktivite listesi 30 saniyede bir otomatik güncellenir; acil kontrol için Yenile butonuna tıklayın. Her aktiviteye tıkladığınızda sağ panelde yapay zeka tarafından hazırlanan duruşma veya karar raporu görünür." },
        { hedef: '[data-tur="uyap_zeka-liste"]', baslik: "Aktivite Listesi", aciklama: "UYAP'ta gerçekleşen yeni dava, duruşma ve karar olayları burada listelenir. Duruşma ve karar tipindeki aktiviteleri seçtiğinizde yapay zeka hazırlık raporu ~30–60 saniyede otomatik oluşturulur." },
    ],
    dava_dna: [
        { hedef: '[data-tur="dava_dna-davaid"]', baslik: "Dava No", aciklama: "Esas numarasını (örn. 2024/1234) girin; DNA haritası bu kimlikle kaydedilir ve sonraki açılışlarda sol paneldeki Kayıtlı sekmesinden erişilir." },
        { hedef: '[data-tur="dava_dna-belge"]', baslik: "Belge Yükle", aciklama: "PDF, DOCX veya TXT formatında belgeler yükleyin — dilekçe, tanık ifadesi, sözleşme ve mahkeme kararını birlikte karşılaştırabilirsiniz. Çoklu seçim desteklenir; her belge ayrı analiz edilir." },
        { hedef: '[data-tur="dava_dna-cikart"]', baslik: "DNA Haritası Çıkar", aciklama: "Yapay zeka belgeleri analiz eder; Zaman Çizelgesi (kronoloji), Taraf Ağı (rol bazlı ilişki haritası) ve Delil Haritası (iddia→delil→güç skoru) otomatik üretilir. İşlem ~30–90 saniye sürer." },
    ],
    whatsapp: [
        { hedef: '[data-tur="whatsapp-durum"]', baslik: "Bağlantı Durumu", aciklama: "WhatsApp bağlantı durumunu buradan izleyin. Bağlanmak için Meta Business API kimlik bilgilerini .env dosyasına ekleyin: WHATSAPP_TOKEN, WHATSAPP_PHONE_ID ve WHATSAPP_APP_SECRET." },
        { hedef: '[data-tur="whatsapp-otomod"]', baslik: "Otomatik Mod", aciklama: "Otomatik Mod açıkken gelen mesajlara yapay zeka yanıtları otomatik gönderilir. Kapalıyken önce sizin onayınızı bekler — önerilen yanıtı düzenleyip Gönder'e tıklarsınız. Başlangıçta kapalı tutulması önerilir." },
        { hedef: '[data-tur="whatsapp-listesi"]', baslik: "Konuşma Listesi", aciklama: "Sol panelden bir müvekkil konuşması seçin; sağ panelde mesaj geçmişi ve bekleyen yapay zeka önerileri görünür. Bekleyen önerileri onaylayabilir, düzenleyebilir veya iptal edebilirsiniz." },
    ],

    // ── Alt-sekme turları ─────────────────────────────────────────────────
    // Anahtar biçimi "sekme:altsekme"; ilgili alt-sekme butonuna tıklanınca
    // (data-tur-tetik niteliği üzerinden) bir kez gösterilir.
    "ictihat:koleksiyonlar": [
        { hedef: '[data-tur="ictihat-koleksiyon-panel"]', baslik: "Koleksiyonlarım", aciklama: "Kararlarınızı dava bazlı klasörlerde toplayın. Ad yazıp 'Yeni Koleksiyon'a tıklayarak klasör oluşturun; arama sonuçlarındaki 'Kaydet' menüsüyle kararları buraya ekleyebilir, her karara kendi notunuzu yazabilirsiniz." },
    ],
    "ictihat:toplu": [
        { hedef: '[data-tur="ictihat-toplu-liste"]', baslik: "Esas Numaraları", aciklama: "Her satıra bir esas numarası girin (örn. 2024/1234). Virgül veya noktalı virgülle de ayırabilirsiniz; tek seferde en fazla 50 numara sorgulanır." },
        { hedef: '[data-tur="ictihat-toplu-baslat"]', baslik: "Toplu Sorgula", aciklama: "Sorgu arka planda çalışır, ilerlemeyi çubuktan izlersiniz. Tamamlanınca sonuçlar tablo olarak listelenir ve CSV dosyası olarak indirilebilir." },
    ],
    "ekonomi:zamanasimi": [
        { hedef: '[data-tur="ekonomi-zaman-panel"]', baslik: "Zamanaşımı Hesaplama", aciklama: "Dava türünü seçip olay veya öğrenme tarihini girin; son başvuru tarihi ve kalan süre otomatik hesaplanır. Sonucu 'Takvime Ekle' ile .ics dosyası olarak indirip takviminize hatırlatma kurabilirsiniz." },
    ],
    "ekonomi:tercume": [
        { hedef: '[data-tur="ekonomi-tercume-panel"]', baslik: "Hukuki Tercüme", aciklama: "Türkçe–İngilizce hukuki metin çevirisi yapın — kanun maddesi numaraları ve hukuki terimler korunur. Metni yapıştırıp yönü seçin; sonucu tek tıkla kopyalayabilirsiniz." },
    ],
    "ekonomi:davaekonomisi": [
        { hedef: '[data-tur="ekonomi-davaekonomisi-panel"]', baslik: "Dava Ekonomisi", aciklama: "Talep tutarı, tahmini dava süresi ve faiz oranını girin; enflasyon ve piyasa verileriyle talebin gerçek değer kaybı hesaplanır. Analist raporunu müvekkilinizle paylaşılabilir bir bağlantı olarak da gönderebilirsiniz." },
    ],
    "finans:muvekkiller": [
        { hedef: '[data-tur="finans-muvekkiller-panel"]', baslik: "Müvekkil Kayıtları", aciklama: "Müvekkillerinizi ad, telefon ve e-posta bilgileriyle kaydedin. Gelir ve gider kayıtlarını müvekkillere bağlayarak müvekkil bazlı tahsilat takibi yapabilirsiniz." },
    ],
    "finans:gelirler": [
        { hedef: '[data-tur="finans-gelirler-panel"]', baslik: "Dava Gelirleri", aciklama: "Her dava için toplam ücreti ve tahsil edilen tutarı kaydedin. Durum alanı (beklemede / kısmi / tahsil edildi) rapor sekmesindeki tahsilat oranını besler." },
    ],
    "finans:giderler": [
        { hedef: '[data-tur="finans-giderler-panel"]', baslik: "Büro Giderleri", aciklama: "Mahkeme harcı, bilirkişi, tebligat gibi giderleri tür ve tarih bilgisiyle kaydedin. Fatura/makbuz işaretlemesi vergi dönemi hazırlığını kolaylaştırır." },
    ],
    "kontrol:uslup": [
        { hedef: '[data-tur="uslup-ornek-ekle"]', baslik: "Örnek Dilekçe Yükleyin", aciklama: "Büronuzun kendi dilekçelerinden örnekler ekleyin — PDF yükleyebilir veya metni doğrudan yapıştırabilirsiniz. En az 2 örnek gerekir; örnek sayısı arttıkça profil isabetli olur." },
        { hedef: '[data-tur="uslup-profil-olustur"]', baslik: "Üslup Profili Oluştur", aciklama: "Yapay zeka örneklerinizden büronuzun yazım üslubunu çıkarır. Profil oluştuktan sonra Derin DNA ve Uyum Kontrolü sekmeleri aktifleşir; dilekçe stüdyosundaki 'Üsluba Uyarla' aracı da bu profili kullanır." },
    ],
    "uslup:dna": [
        { hedef: '[data-tur="uslup-dna-panel"]', baslik: "Derin Yazım DNA'sı", aciklama: "Üslup profilinizden argüman sırası, atıf tercihi, ton ve kapanış kalıpları gibi derin metrikler çıkarılır. Profil zamanla değiştikçe geçmiş anlık görüntülerle evrimi izleyebilirsiniz." },
    ],
    "uslup:uyum": [
        { hedef: '[data-tur="uslup-uyum-panel"]', baslik: "Uyum Kontrolü", aciklama: "Bir dilekçe veya paragraf yapıştırın; metin, büro üslup profilinize göre 0–100 arası puanlanır. Uyumlu ve uyumsuz özellikler ayrı ayrı listelenir." },
    ],
    "computable_law:kutuphane": [
        { hedef: '[data-tur="computable_law-kutuphane-panel"]', baslik: "Ağaç Kütüphanesi", aciklama: "Oluşturduğunuz karar ağaçları burada saklanır. Bir ağacı seçerek görselini inceleyebilir, JSON/YAML olarak dışa aktarabilir veya doğrudan 'Değerlendir' ile bir davaya uygulayabilirsiniz." },
    ],
    "computable_law:degerlendir": [
        { hedef: '[data-tur="computable_law-degerlendir-panel"]', baslik: "Dava Değerlendirme", aciklama: "Bir karar ağacı seçin ve dava olgularınıza göre evet/hayır sorularını yanıtlayın. Her adımda geçilen yol görünür; sonunda ağacın bağladığı hukuki sonuca ulaşırsınız." },
    ],
    "kazanma:gecmis": [
        { hedef: '[data-tur="kazanma-gecmis-panel"]', baslik: "Geçmiş Tahminler", aciklama: "Kaydettiğiniz analizler burada listelenir. Dava sonuçlandığında 'Sonucu Gir' ile gerçek sonucu işaretleyin — modelin tahmin doğruluğu bu verilerle hesaplanır ve zamanla isabet oranını görürsünüz." },
    ],
    "muvekkil_portal:davalar": [
        { hedef: '[data-tur="muvekkil_portal-davalar-panel"]', baslik: "Müvekkil Davaları", aciklama: "Önce Müvekkiller sekmesinden bir müvekkil seçin; ardından 'Dava Ekle' ile dava adı, esas no ve mahkeme bilgisini girin. Durum notu alanına yazdıklarınız müvekkilin portalında görünür." },
    ],
    "muvekkil_portal:belgeler": [
        { hedef: '[data-tur="muvekkil_portal-belgeler-panel"]', baslik: "Belge Paylaşımı", aciklama: "Seçili müvekkile belge gönderin — dilekçe, sözleşme veya bilgilendirme dosyaları. Müvekkil belgelere portal üzerinden güvenle erişir; her belgeye kısa bir açıklama ekleyebilirsiniz." },
    ],
    "etebligat:gonder": [
        { hedef: '[data-tur="etebligat-alici"]', baslik: "Alıcı TC/VKN", aciklama: "Tebligat gönderilecek kişinin TC kimlik numarasını veya vergi kimlik numarasını girin. PTT API anahtarı tanımlı değilse deneme modunda çalışır — gerçek gönderim yapılmaz." },
        { hedef: '[data-tur="etebligat-gonder"]', baslik: "PTT ile Gönder", aciklama: "Alıcı, konu ve içerik doldurulduktan sonra tıklayın. Başarılı gönderimde PTT numarası alırsınız ve tebligat Giden listesinde otomatik takip edilir." },
    ],
    "buro_zeka:insight": [
        { hedef: '[data-tur="buro_zeka-baslat"]', baslik: "Analizi Başlat", aciklama: "Tıklandığında yapay zeka tüm büro verilerinizi analiz eder ve yapılandırılmış bir brifing üretir. İşlem yaklaşık 30 saniye sürer; son sonuç otomatik kaydedilir, her ziyarette yeniden başlatmanız gerekmez." },
    ],
    "dava_dna:kayitli": [
        { hedef: '[data-tur="dava_dna-kayitli-panel"]', baslik: "Kayıtlı DNA Haritaları", aciklama: "Daha önce çıkardığınız DNA haritaları dava numarasıyla burada saklanır. Bir kayda tıklayarak zaman çizelgesi, taraf ağı ve delil haritasını yeniden açabilirsiniz." },
    ],
};
