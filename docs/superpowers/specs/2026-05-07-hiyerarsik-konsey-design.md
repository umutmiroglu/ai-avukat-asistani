# Jus Digitalis — Hiyerarşik Konsey Mimarisi Tasarım Dokümanı

**Tarih:** 2026-05-07
**Durum:** Onaylandı
**Kapsam:** Mevcut 3-adım sequential `council.py`'nin çok katmanlı, config-driven hiyerarşik mimariye dönüştürülmesi

---

## 1. Amaç

Mevcut sistemde Baş Hakim, Karşı Avukat ve sabit bir 3-görev akışı vardır. Yeni mimari şunları sağlar:

- Dava türüne göre dinamik yönlendirme (hukuk dalı → alt dal)
- Her dava türü için uzman ajan seti (YAML config'den yüklenir)
- Adversarial yargılama katmanı (kullanıcı avukatı + karşı avukat)
- Temyiz benzeri inceleme döngüsü (onayla / boz, max 2 tekrar)
- Devil's advocate nihai denetim (Baş Anti-Hakim)

---

## 2. Dosya Yapısı

```
jus_digitalis/
├── config/
│   └── hierarchy.yaml        # Dal/alt-dal/hakim/kanun tanımları
├── crews/
│   ├── siniflandirma.py      # Baş Hakim: otomatik kategori tespiti
│   ├── yargilama.py          # İlk Derece Hakim + 2 avukat
│   ├── inceleme.py           # Alt Hakim: onayla / boz
│   └── nihai.py              # Baş Hakim + Baş Anti-Hakim
├── router.py                 # Python orkestratörü
├── council.py                # Entry point (router.kickoff() çağırır)
└── .env                      # GROQ_API_KEY (git'e gitmiyor)
```

Yeni hukuk dalı eklemek için yalnızca `hierarchy.yaml` düzenlenir — Python koduna dokunulmaz.

---

## 3. `config/hierarchy.yaml` Yapısı

```yaml
dallar:
  tuketici:
    isim: "Tüketici Hukuku"
    alt_hakim: "Kıdemli Tüketici Hukuku Hakimi"
    alt_dallar:
      eticaret:
        isim: "E-Ticaret Uyuşmazlıkları"
        ilk_derece_hakim: "E-Ticaret İlk Derece Hakimi"
        ilgili_kanunlar: ["6502 sayılı Kanun", "TBK md. 207-231"]
      ayipli_urun:
        isim: "Ayıplı Ürün / Hizmet"
        ilk_derece_hakim: "Ayıplı Ürün İlk Derece Hakimi"
        ilgili_kanunlar: ["6502 md. 56-63", "TBK md. 219"]

  ticaret:
    isim: "Ticaret Hukuku"
    alt_hakim: "Kıdemli Ticaret Hakimi"
    alt_dallar:
      sirketler:
        isim: "Şirketler Hukuku"
        ilk_derece_hakim: "Şirketler İlk Derece Hakimi"
        ilgili_kanunlar: ["TTK md. 124-644"]
      sozlesme:
        isim: "Ticari Sözleşme Uyuşmazlıkları"
        ilk_derece_hakim: "Ticari Sözleşme Hakimi"
        ilgili_kanunlar: ["TBK md. 1-82", "TTK md. 19-20"]
```

---

## 4. Akış

```
[Kullanıcı dava metnini girer]
        ↓
[siniflandirma.py]
  Baş Hakim metni okur → { dal, alt_dal, gerekçe } önerir
        ↓
[Kullanıcı: Onayla / Düzelt]
        ↓
[router.py — hierarchy.yaml'dan config yükler]
        ↓
[yargilama.py] (max 2 kez çalışabilir)
  İlk Derece Hakim ön değerlendirme
  Tüketici Avukatı + Karşı Avukat paralel argüman
  İlk Derece Hakim karar verir
        ↓
[inceleme.py]
  Alt Hakim madde madde hata tarar
  → ONAYLA: nihai.py'ye geç
  → BOZ: yargilama.py'ye geri dön (max 2 toplam deneme)
        ↓
[nihai.py]
  Baş Hakim taslak nihai hüküm yazar
  Baş Anti-Hakim en zayıf noktayı bulur, itiraz eder
  Baş Hakim itirazı yanıtlar, hüküm kilitlenir
        ↓
[Kullanıcıya nihai karar belgesi]
```

---

## 5. Ajan Tanımları

### 5.1 `siniflandirma.py`
| | |
|---|---|
| **Ajan** | Baş Hakim (mevcut) |
| **Giriş** | Serbest metin dava özeti |
| **Çıkış** | `{ "dal": str, "alt_dal": str, "gerekce": str }` |

### 5.2 `yargilama.py`
| Ajan | Rol |
|---|---|
| İlk Derece Hakim | YAML'dan gelen `ilk_derece_hakim` adıyla oluşturulur; ön değerlendirme + nihai ilk karar |
| Tüketici Avukatı | Sabit rol; kullanıcı/davacı lehine argüman |
| Karşı Avukat | Sabit rol; davalı/satıcı lehine argüman |

Görev sırası: Hakim ön değerlendirme → iki avukat (context paylaşımlı) → Hakim karar

### 5.3 `inceleme.py`
| | |
|---|---|
| **Ajan** | Alt Hakim (YAML'dan `alt_hakim` adıyla oluşturulur) |
| **Giriş** | İlk derece karar belgesi + ilgili kanunlar |
| **Çıkış** | `{ "karar": "ONAYLA" \| "BOZ", "gerekce": str }` |

### 5.4 `nihai.py`
| Ajan | Rol |
|---|---|
| Baş Hakim | Taslak nihai hüküm + itiraz yanıtı |
| Baş Anti-Hakim | Devil's advocate; kararın en zayıf hukuki noktasını tespit eder |

Görev sırası: Baş Hakim taslak → Anti-Hakim itiraz → Baş Hakim son yanıt + hüküm

---

## 6. `router.py` Boz Döngüsü

```python
MAX_RETRY = 2
for deneme in range(MAX_RETRY):
    ilk_karar = yargilama_crew.kickoff(dava, sinif, kanunlar)
    inceleme_sonucu = inceleme_crew.kickoff(ilk_karar, kanunlar)
    if inceleme_sonucu["karar"] == "ONAYLA":
        break
# Max deneme aşılsa bile son karar nihai aşamaya geçer
nihai_karar = nihai_crew.kickoff(ilk_karar)
```

---

## 7. Teknik Kısıtlar

- **LLM:** `groq/llama-3.3-70b-versatile` — tüm ajanlar aynı modeli kullanır
- **Çerçeve:** CrewAI `Process.sequential` her crew içinde korunur; crew'lar arası koordinasyon Python'da
- **Encoding:** `sys.stdout.reconfigure(encoding="utf-8")` council.py'de kalır
- **API anahtarı:** `.env` → `load_dotenv()` zinciri bozulmaz
- **Girinti:** 4 boşluk, tab yasak

---

## 8. Kapsam Dışı (Bu Fazda)

- RAG entegrasyonu (Yargıtay içtihat veritabanı) — sonraki faz
- Web arayüzü / API katmanı — sonraki faz
- Paralel crew çalıştırma — sonraki faz
