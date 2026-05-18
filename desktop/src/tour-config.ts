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
};
