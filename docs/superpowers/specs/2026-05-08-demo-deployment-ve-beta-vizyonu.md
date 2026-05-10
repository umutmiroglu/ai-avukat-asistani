# Jus Digitalis — Demo Deployment ve Beta Vizyonu

**Tarih:** 2026-05-08
**Durum:** Onaylandı
**Hedef:** 2-3 pilot avukata özel URL ile demo; ardından beta için interaktif ajan diyaloğu

---

## 1. Bağlam

Aşama 0 tamamlandı:
- PDF export (DejaVuSans, Türkçe karakter yok)
- Word (.docx) export
- 4 bölümlü Hukuki Dossier (Analiz / Dilekçe / Strateji / Emsal)
- Together AI Llama-3.3-70B entegrasyonu
- Bedesten üzerinden gerçek emsal kararları (Python-driven, sıfır halüsinasyon)

Sıradaki iki aşama:
1. **Demo** — Mevcut sistemi çalıştırılabilir URL'ye al, 2-3 pilota ver
2. **Beta** — Ürün vizyonu değişikliği: hazır dilekçe yerine interaktif ajan diyaloğu

---

## 2. Demo Aşaması — Deployment

### Hedef Kullanıcı
2-3 seçilmiş pilot avukat. Kapalı test. Public erişim yok.

### Aşama 1a — Cloudflare Tunnel (Demo)

**Neden:** Ücretsiz, 30 dakikada kurulur, HTTPS URL verir. Makine açık kaldığı sürece stabil.

**Neden Vercel/serverless değil:** CrewAI pipeline 3-5 dakika çalışıyor; serverless timeout (30s) içinde tamamlanamaz. ChromaDB persistent disk gerektiriyor.

**Akış:**
```
Avukat browser → cloudflare HTTPS URL → localhost:8080 (uvicorn) → CrewAI pipeline
```

**Kurulum adımları:**
1. `cloudflared` indir ve kur
2. `cloudflared tunnel --url http://localhost:8080` komutu
3. Verilen `*.trycloudflare.com` URL'yi pilot avukatlara gönder
4. `uvicorn app:app --port 8080` arka planda çalışır

**Kısıtlamalar:**
- Makinenin açık kalması gerekiyor
- URL makine her yeniden başladığında değişir (sabit subdomain için `cloudflared login` gerekir)
- Eş zamanlı 2-3 kullanıcı için yeterli

**Geçiş kriteri:** Pilot avukat kendi davasıyla formu doldurup PDF + Word indirdi.

---

### Aşama 1b — Oracle Cloud Always Free (Feedback Sonrası)

**Ne zaman:** Pilotlardan en az 1 somut feedback gelince.

**Neden:** Gerçekten ücretsiz, sonsuza kadar. ARM VM: 4 CPU + 24 GB RAM — CrewAI + ChromaDB için yeterli.

**Neden Render değil:** $7/ay ödeme istemiyoruz; Oracle Free Tier gerçek anlamda ücretsiz ve daha güçlü.

**Kurulum:**
1. Oracle Cloud hesabı → Always Free VM (Ampere A1, Ubuntu 24)
2. Docker + docker-compose (FastAPI container + ChromaDB volume)
3. Nginx reverse proxy + Let's Encrypt SSL
4. `veri_yukleyici.py` çalıştır — PDF'leri ChromaDB'ye yükle
5. `.env` değişkenlerini Oracle ortam değişkenlerine taşı
6. Cloudflare Tunnel yerine direkt domain (opsiyonel: `api.jusdigitalis.com`)

**Geçiş kriteri:** HTTPS üzerinden çalışan API, makineye bağımlı değil, pilot avukat hâlâ kullanabilir.

---

## 3. Beta Vizyonu — İnteraktif Ajan Diyaloğu

### Ürün Değişikliği

**Mevcut:** Avukat formu doldurur → sistem tamamen otomatik 4 bölümlü dilekçe üretir → avukat PDF indirir.

**Beta:** Arka planda crew'lar çalışır, verdict çıkınca sistem avukatla diyaloğa girer. Her bölümü yazmadan önce soru sorar, avukat yönlendirir, sistem yazar.

**Neden bu daha iyi:**
- Avukat kör teslimat almak yerine sürece dahil olur
- Her paragraf avukatın tercihine göre şekillenir
- "AI taslağı düzenleme" yerine "birlikte yazma" deneyimi
- Animasyonlu streaming ile canlı hissi

### Akış

```
Avukat form doldurur
  → Crew'lar arka planda çalışır (mevcut 6-crew pipeline değişmez)
  → Verdict çıkınca interaktif diyalog başlar:

Sistem: "Analizi tamamladım. Güçlü tarafın TKHK md. 11 uyarınca iade hakkı.
         Dilekçeye geçmeden önce — hangi mahkemeye başvuracaksın?"

Avukat: "Tüketici Mahkemesi, Ankara"

Sistem: [streaming ile dilekçe girişi yazılır...]
         "Giriş bölümü hazır. Delil sırasını nasıl kuralım?..."
```

### Teknik Gereksinimler (Beta)

| Bileşen | Teknoloji | Not |
|---|---|---|
| Streaming | SSE veya WebSocket | Her cümle avukata anlık akıtılır |
| Chat UI | React (Tauri içinde) veya web | Mesaj balonu animasyonu |
| Session state | Redis veya in-memory | Diyalog geçmişi crew verdict'iyle birlikte tutulur |
| Desktop shell | Tauri (Rust + React) | Windows .msi installer, auto-updater |
| Backend | Mevcut FastAPI | Yeni `/chat/{job_id}` endpoint eklenir |

### Kapsam Dışı (Beta'dan Sonraya)

- KVKK Presidio anonimleştirme (ticari lansman öncesi zorunlu)
- Paddle abonelik sistemi
- PostgreSQL kullanıcı DB
- Windows kod imzalama (EV sertifika)
- Ticaret/iş hukuku PDF ekleme

---

## 4. Başarı Kriterleri

### Demo (Aşama 1a)
- [ ] Pilot avukat URL'yi açıp formu doldurabildi
- [ ] 10 dakika içinde 4 bölümlü dossier geldi
- [ ] PDF + Word indirildi, Türkçe karakter yok
- [ ] En az 1 gerçek Bedesten emsal kararı listelendi
- [ ] En az 1 somut feedback alındı

### Demo (Aşama 1b)
- [ ] Oracle Free VPS'te HTTPS üzerinden çalışıyor
- [ ] Makine bağımlılığı yok
- [ ] Downtime <%1

### Beta
- [ ] Crew verdict sonrası avukatla diyalog başlatılıyor
- [ ] Streaming animasyonu akıcı, takılma yok
- [ ] Avukat her bölüm için yönlendirme yapabiliyor
- [ ] Tauri .msi ile terminale dokunmadan kurulum

---

## 5. Sıralama

```
Aşama 1a: Cloudflare Tunnel → Demo (bu hafta)
Aşama 1b: Oracle Free VPS  → Stabil demo (feedback sonrası, ~1-2 hafta)
Aşama 2:  Tauri + Chat UI  → Beta (1b geçiş kriteri sonrası, ~4-6 hafta)
```
