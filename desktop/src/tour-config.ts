export interface TurAdimi {
    hedef: string;
    baslik: string;
    aciklama: string;
}

export const TUR_ADIMLARI: Partial<Record<string, TurAdimi[]>> = {
    dilekce: [
        { hedef: '[data-tur="davaci"]',   baslik: "Davacı Bilgisi",  aciklama: "Davacının adını ve bilgilerini girin. KVKK maskelemesi otomatik uygulanır." },
        { hedef: '[data-tur="olay"]',     baslik: "Olay Özeti",      aciklama: "Olayı kısaca anlatın — ne kadar detay, o kadar güçlü analiz." },
        { hedef: '[data-tur="gonder"]',   baslik: "Dossier Oluştur", aciklama: "Formu doldurunca tıklayın. AI pipeline başlar, adımları gerçek zamanlı izlersiniz." },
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
        { hedef: "textarea", baslik: "Sorunuzu Sorun", aciklama: "Mevzuat bazlı RAG sohbet — ChromaDB ve Llama ile hukuki sorularınızı yanıtlar." },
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
        { hedef: '[data-tur="kasam-belge"]',      baslik: "Belge Yükleyin",          aciklama: "PDF dosyalarınızı yükleyin, ChromaDB'ye indekslenir." },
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
        { hedef: '[data-tur="arabuluculuk-taraf"]', baslik: "Başvurucu Taraf", aciklama: "Arabuluculuk başvurusunu yapan tarafın adını girin. KVKK anonimleştirmesi AI'ya gönderilmeden önce otomatik uygulanır." },
        { hedef: '[data-tur="arabuluculuk-dal"]', baslik: "Hukuk Dalı", aciklama: "Uyuşmazlığın hukuki dalını seçin — Jussi ilgili kanun maddelerini (Ticaret/İş/Tüketici) buna göre referans alır." },
        { hedef: '[data-tur="arabuluculuk-anlasmazlik"]', baslik: "Anlaşmazlık Konusu", aciklama: "Uyuşmazlığı özetleyin ve varsa talep edilen tutarı belirtin; BATNA/ZOPA analizi için en kritik girdidir. İpucu: bilinen alt/üst sınırları da eklerseniz müzakere aralığı daha isabetli çıkar." },
        { hedef: '[data-tur="arabuluculuk-gonder"]', baslik: "Dossier Oluştur", aciklama: "Başvuru formu, müzakere stratejisi ve tutanak taslağını tek tıkla üretir. İşlem 30–90 saniye sürer, adımları gerçek zamanlı izleyebilirsiniz." },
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
        { hedef: '[data-tur="ceviri-cevir"]', baslik: "Çevir", aciklama: "Llama 3.3 70B modeli hukuki terminolojiye özel çeviriyi üretir. Kısayol: Ctrl+Enter. Sonucu Word dosyası olarak da indirebilirsiniz." },
    ],
    video: [
        { hedef: '[data-tur="video-baslik"]', baslik: "Toplantı Başlığı", aciklama: "Toplantının konusunu girin — bu başlık kayıt geçmişinde görünür ve müvekkile iletilen linkin metinsel bağlamını oluşturur." },
        { hedef: '[data-tur="video-muvekkil"]', baslik: "Müvekkil Adı", aciklama: "Opsiyonel: Toplantıya katılacak müvekkili ekleyin. Yalnızca kayıt amacıyla saklanır; müvekkil tarayıcıdan bağlanabilir, uygulama gerekmez." },
        { hedef: '[data-tur="video-baslat"]', baslik: "Toplantı Başlat", aciklama: "Jitsi odası oluşturulur ve link panoya kopyalanabilir. Müvekkile linki gönderin; tarayıcıdan katılabilir, herhangi bir uygulama indirmesi gerekmez." },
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
};
