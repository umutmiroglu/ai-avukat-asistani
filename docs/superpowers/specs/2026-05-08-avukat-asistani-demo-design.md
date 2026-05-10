# Jus Digitalis — Avukatlık Asistanı Demo Tasarımı

**Tarih:** 2026-05-08  
**Durum:** Onaylandı  
**Hedef:** Serbest avukata yönelik çalışan demo — ~1.5 hafta

---

## 1. Bağlam ve Amaç

Jus Digitalis şu an bir "dava metni → kilitlenmiş nihai hüküm" üretiyor. Demo, bunu avukatın günlük iş akışına entegre edilebilir bir **Hukuki Dossier** üreticisine dönüştürür.

**Temel değer önerisi:**
- **Hız:** Dilekçe yazma saatlerden dakikalara iner.
- **Güven:** Her kanun maddesi gerçek PDF'ten (ChromaDB), her emsal gerçek Yargıtay/UYAP kararından (yargi-mcp). Avukat hallüsinasyon riski olmadan kullanır.

**Hedef kullanıcı:** Serbest avukat / küçük büro — günde onlarca dava dosyası okuyan, içtihat araştırması için saat harcayan avukat.

---

## 2. Kullanıcı Akışı

```
Avukat form doldurur (6 alan)
  → Router: dal tespiti (Groq 8B, ücretsiz)
  → Router: alt_dal tespiti (Groq 8B, ücretsiz)
  → Yargılama crew: hakim + 2 avukat (Gemini Flash)
  → İnceleme crew: ONAYLA / BOZ (Gemini Flash)
  → Nihai crew: Baş hakim + Anti-hakim (Gemini Flash)
  → Dilekçe crew: 4 bölümlü Hukuki Dossier (Gemini Flash)
  → Avukat çıktıyı görür, PDF olarak indirir
```

---

## 3. Input — Yapılandırılmış Form

6 alan, tek sayfada, serbest metin kutularıyla:

| Alan | Açıklama |
|---|---|
| Davacı Bilgisi | Ad, talep edilen miktar veya hak |
| Davalı Bilgisi | Ad, temel savunması / iddiası |
| Olay Özeti | Ne oldu, ne zaman, nasıl |
| Talep | Müvekkil ne istiyor? |
| Mevcut Deliller | Belgeler, tanıklar, kayıtlar |
| Karşı Taraf Argümanları | Bilinen savunma / itirazlar |

6 alan `app.py`'de string birleştirilip `dava_metni`'ne dönüştürülür — mevcut router arayüzü değişmez.

---

## 4. Output — Hukuki Dossier (4 Bölüm)

Yeni `crews/dilekce.py` crew'u nihai hükmü ve dava analizini alıp 4 bölümlü dossier üretir:

### Bölüm 1 — Analiz Raporu
- Güçlü ve zayıf taraflar
- Hukuki riskler
- Tahmini kazanma ihtimali ve gerekçesi

### Bölüm 2 — Dilekçe Taslağı
- Biçimsel mahkeme dilekçesi formatı
- Başlık, taraflar, olgular, hukuki dayanak (madde numarasıyla), sonuç ve talep
- Avukat sadece düzenleyip imzalar

### Bölüm 3 — Dava Stratejisi
- Öne çıkarılacak 3 ana argüman
- Karşı tarafın muhtemel itirazları ve yanıtları
- Delil kullanım önerileri

### Bölüm 4 — Emsal Kararlar
- Gerçek Yargıtay/UYAP kararları (yargi-mcp'den)
- Karar numarası, dairesi, tarihi
- Her kararın davaya bağlantısı

---

## 5. Teknik Değişiklikler

### 5.1 LLM Stratejisi — Groq + Gemini

```python
# crews/llms.py
llm_triage = LLM(model="groq/llama-3.1-8b-instant", temperature=0.1)   # değişmez
llm_analiz = LLM(model="gemini/gemini-2.0-flash-exp", temperature=0.2)  # Groq 70B → Gemini Flash
```

- Routing (8B): Groq ücretsiz devam eder
- Tüm analiz crew'ları (yargilama, inceleme, nihai, dilekce): Gemini Flash
- Tahmini maliyet: ~$0.02–0.05 / tam oturum
- Günlük limit yok → demo güvenli

Gereksinim: `.env`'e `GEMINI_API_KEY` eklenir, `litellm` Gemini'yi destekler.

### 5.2 Yeni Crew — `crews/dilekce.py`

Tek ajanlı crew. Girdi: orijinal `dava_metni` + `nihai_karar` (nihai.calistir() çıktısı). Çıktı: 4 bölümlü Hukuki Dossier (Markdown).

Ajan: `Hukuki Dossier Uzmanı` — dilekçe biçimini ve strateji yazımını bilen, emsal kararları düzenleyen uzman. `MevzuatAramaAraci` ve `search_bedesten_unified` araçlarına sahip.

### 5.3 Router Güncellemesi — `router.py`

Mevcut son adım `nihai.calistir()` → yeni son adım zinciri:

```python
nihai_karar = nihai.calistir(ilk_karar)
dossier = dilekce.calistir(dava_metni, nihai_karar)
return dossier
```

### 5.4 Web Arayüzü — `app.py`

- **Form:** Tek metin kutusu → 6 alanlı yapılandırılmış form
- **İlerleme:** Her crew tamamlandığında adım adım ilerleme mesajı (mevcut polling sistemi korunur, mesajlar güncellenir)
- **Çıktı:** 4 ayrı sekme veya bölüm (Analiz / Dilekçe / Strateji / Emsal)
- **PDF Export:** `/api/dava/{id}/pdf` endpoint — weasyprint veya pdfkit ile HTML → PDF

---

## 6. Korunan Mimari

Aşağıdakiler **değişmez:**

- `crews/rotalama_bas.py` — dal tespiti
- `crews/rotalama_alt.py` — alt_dal tespiti
- `crews/yargilama.py` — hakim + 2 avukat + ChromaDB + yargi-mcp
- `crews/inceleme.py` — ONAYLA / BOZ döngüsü
- `crews/nihai.py` — Baş hakim + Anti-hakim
- `crews/tools.py` — MevzuatAramaAraci (ChromaDB)
- yargi-mcp STDIO entegrasyonu
- `config/hierarchy.yaml` — dal/alt-dal tanımları

---

## 7. Demo Kapsam Dışı (Beta'ya Bırakılan)

- Kullanıcı girişi / auth
- Dava geçmişi / veritabanı
- Dosya yükleme (PDF/Word input)
- Mobil optimizasyon
- Ticaret ve diğer hukuk dalları için PDF ekleme
- Çok dilli destek

---

## 8. Başarı Kriterleri

Demo başarılı sayılır eğer:

1. Avukat formu 5 dakikada doldurabilir
2. Sistem 10 dakika içinde 4 bölümlü dossier üretir
3. Her kanun maddesi gerçek kaynak numarasıyla gelir
4. En az 1 gerçek Yargıtay/UYAP emsal kararı listelenir
5. Çıktı PDF olarak indirilebilir
6. Demo sırasında rate limit hatası oluşmaz

---

## 9. Bağımlılıklar

```
google-generativeai    # Gemini API
litellm[gemini]        # LiteLLM Gemini desteği (zaten mevcut olabilir)
weasyprint             # PDF export
```

`.env` eklemesi:
```
GEMINI_API_KEY=...
```
