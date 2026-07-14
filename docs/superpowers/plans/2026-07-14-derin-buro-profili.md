# Derin Büro Profili (Cold-Start Mülakat) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: subagent-driven-development. Steps use checkbox syntax.

**Goal:** claude-for-legal'ın cold-start interview kalıbını Jussi'ye taşımak: mevcut 5 alanlı sığ büro profili → risk kalibrasyonu, uzlaşma yetki merdiveni, sık dava tipleri ve kırmızı çizgiler içeren derin profile; çok adımlı mülakat sihirbazı; profil enjeksiyonunun dilekçe dışına genişletilmesi; boş profilde "çıktı genel" uyarısı.

**Architecture:** `buro_profiller` tablosuna `derin_profil` JSON sütunu (uslup_db `derin_metrik` kalıbı — idempotent ALTER). Mülakat v1 **form-tabanlı** (LLM'siz, kredi bağımsız, deterministik); LLM'li serbest-metin özetleme v2'ye. Profil promptu `profil_sistem_prompt()` içinde genişler ama **~1500 karakterde kırpılır** (token bütçesi). Enjeksiyon: dilekçe (mevcut) + **yalnız davacı avukatı** ajanı — hakim/anti-hakim ajanlarına ASLA (tarafsızlık ilkesi).

**Ortam notu:** Bu Windows makinesinde pytest TAM çalışır (`python -X utf8 -m pytest tests/ -q`). Together kredisi yoksa canlı LLM testleri otomatik skip olur — bu plan LLM'siz ilerleyebilir.

**Kararlar (2026-07-14 oturumu):**
- Mülakat v1 form-tabanlı; LLM özetleme sonraya
- Hakim ajanlarına profil enjekte edilmez — yalnız davacı avukatı + dilekçe uzmanı
- UI: KontrolHub'a 3. alt sekme "Büro Profili" (mevcut profil UI'si PolitikaSekmesi.tsx içinde gömülü — oradan çıkarılıp büyütülecek)

---

## Dosya Haritası

| Dosya | İş |
|-------|-----|
| `moduller/buro_profil/buro_profil.py` | `derin_profil` JSON sütunu + `derin_profil_kaydet/getir` + prompt genişletme + kırpma |
| `app.py` | `PUT /api/buro-profil/derin` ucu (mevcut GET/POST/PUT üçlüsünün yanına, ~3768) |
| `jobs.py` | `_aktif_kullanici` köprüsünü yargilama'ya da geçir (dilekçe kalıbı, satır ~88) |
| `crews/yargilama.py` | davacı avukatı backstory'sine `profil_sistem_prompt` prefix (dilekce.py kalıbı) |
| `crews/dilekce.py` | `_avukat_notu_olustur`'a `profil_var: bool` parametresi → boşsa uyarı satırı |
| `tests/test_buro_profil.py` | migration idempotent + kırpma + boş profil güvenli + enjeksiyon hedefleri |
| `desktop/src/BuroProfilSekmesi.tsx` (yeni) | 4 adımlı sihirbaz |
| `desktop/src/Dashboard.tsx` | KontrolHub'a 3. alt sekme |
| `desktop/src/test/buro_profil.test.tsx` (yeni) | sihirbaz smoke |

---

### Task 1: buro_profil.py — derin_profil şeması

**Files:** Modify `moduller/buro_profil/buro_profil.py`, yeni `tests/test_buro_profil.py`

- [ ] **Step 1 (test önce):** `tests/test_buro_profil.py` — tmp SQLite ile: init_db iki kez çağrılınca patlamaz; `derin_profil_kaydet` dict alır JSON yazar; `derin_profil_getir` yoksa `{}` döner.
- [ ] **Step 2:** `init_db`'ye idempotent migration (uslup_db kalıbı):
```python
try:
    con.execute("ALTER TABLE buro_profiller ADD COLUMN derin_profil TEXT DEFAULT '{}'")
except sqlite3.OperationalError:
    pass  # sütun zaten var
```
- [ ] **Step 3:** Derin profil şeması (JSON içinde — yeni sütun eklemeden genişleyebilir):
```json
{
  "risk_istahi": "ilkesel davalari savas, kucuk uyusmazliklari hizla uzlas",
  "uzlasma_merdiveni": [
    {"esik_tl": 100000, "onay": "avukat"},
    {"esik_tl": 500000, "onay": "kidemli ortak"}
  ],
  "sik_dava_tipleri": ["ise_iade", "kidem_tazminati"],
  "teklif_edilmez": ["ceza sarti kabulu", "delil sozlesmesi"],
  "muvekkil_tipi": "isci|isveren|karma",
  "dilekce_uzunluk": "kisa|standart|ayrintili"
}
```
- [ ] **Step 4:** `profil_sistem_prompt` genişletmesi: derin alanları satırlara çevir; toplam çıktıyı 1500 karakterde kırp (`[:1500]` değil — satır sınırında kes); boş/kısmi profilde mevcut davranış korunur (güvenli boş string).
- [ ] **Step 5:** `pytest tests/test_buro_profil.py -q` yeşil.

### Task 2: API ucu

**Files:** Modify `app.py`

- [ ] **Step 1:** `PUT /api/buro-profil/derin` — Pydantic `DerinProfilGirdi` (yukarıdaki şema, hepsi opsiyonel), `require_auth`, `derin_profil_kaydet` çağrısı. Mevcut buro-profil uçlarının hemen altına.
- [ ] **Step 2:** `GET /api/buro-profil` yanıtına `derin_profil` alanını ekle (geriye uyumlu — mevcut alanlar değişmez).
- [ ] **Step 3:** test: `tests/test_buro_profil.py`'ye TestClient ile 401 (auth'suz) + kaydet/oku round-trip.

### Task 3: Enjeksiyon genişletmesi (tarafsızlık korunarak)

**Files:** Modify `jobs.py`, `crews/yargilama.py`, `crews/dilekce.py`

- [ ] **Step 1:** `jobs.py` process_job içinde dilekçe kalıbıyla aynı köprü (satır ~88 civarı):
```python
import crews.yargilama as _yarg_mod
_yarg_mod.calistir._aktif_kullanici = kullanici
```
- [ ] **Step 2:** `yargilama.py` calistir başında `_profil_prompt` çek (dilekce.py:327-334 kalıbı) ve YALNIZ `tuketici_avukati` backstory'sine prefix. Hakim + karşı avukat DOKUNULMAZ (karşı avukatın işi bizim profili yıkmak; hakim tarafsız).
- [ ] **Step 3:** `dilekce.py` — `_avukat_notu_olustur`'a `profil_var: bool` param; False ise Kaynaklar satırına: "Büro profili tanımlanmamış — çıktı genel kalıptadır, Kontrol → Büro Profili'nden mülakatı doldurun." `calistir` içinde `_profil_prompt` boş mu kontrolüyle geçir.
- [ ] **Step 4:** testler: mevcut `test_yargilama.py`'ye profil-enjeksiyon testi (mock profil → yalnız davacı avukatı backstory'sinde görünür, hakimde görünmez — KRİTİK assert); `test_dilekce.py`'ye profil_var=False notu testi.

### Task 4: Frontend sihirbaz

**Files:** Yeni `desktop/src/BuroProfilSekmesi.tsx`, modify `Dashboard.tsx`, yeni `desktop/src/test/buro_profil.test.tsx`

- [ ] **Step 1:** `BuroProfilSekmesi.tsx` — 4 adımlı wizard (adım göstergesi + geri/ileri):
  1. **Kimlik:** büro adı, yargı bölgesi, uzmanlık dalları, müvekkil tipi (mevcut alanlar)
  2. **Risk Kalibrasyonu:** risk iştahı (serbest metin + 3 hazır kalıp butonu), sık dava tipleri (hierarchy.yaml dallarından çoklu seçim)
  3. **Uzlaşma & Yetki:** uzlaşma merdiveni satır ekle/sil (eşik TL + onaylayan), teklif edilmez şartlar listesi
  4. **Üslup:** dilekçe uzunluk tercihi, kırmızı çizgiler, üslup tercihi (mevcut alan) + ÖZET ekranı → Kaydet (`PUT /api/buro-profil/derin` + mevcut PUT)
- [ ] **Step 2:** `Dashboard.tsx` KontrolHub'a 3. alt sekme "Büro Profili" (`kontrol-tab` kalıbı); lazy import zinciri korunur.
- [ ] **Step 3:** PolitikaSekmesi.tsx içindeki eski gömülü profil formu varsa kaldır/yönlendir (tek doğruluk kaynağı sihirbaz).
- [ ] **Step 4:** vitest smoke: 4 adım gezinme + kaydet fetch çağrısı mock; `npx tsc --noEmit` 0.

### Task 5: Doğrulama + kapanış

- [ ] `python -X utf8 -m pytest tests/ -q` — tam suite yeşil (~700+)
- [ ] `cd desktop && npx tsc --noEmit && npx vitest run` — 0 hata
- [ ] Together kredisi varsa: e2e_test kullanıcısına dolu profil kaydet → dava koş → dilekçe çıktısında profil izlerini (üslup/kırmızı çizgi) gözle doğrula; Avukat Notu'nda "profil tanımlanmamış" uyarısının KAYBOLDUĞUNU doğrula
- [ ] Commit kalıbı: Task başına 1 commit (`feat(profil): ...`), push `ui/cilalama-batch`

---

## Bu Plandan SONRAKİ Yol (sıra korunmalı)

1. **Together kredisi gelince:** tam canlı E2E (hibrit model kalitesi + Avukat Notu + kaynak etiketleri + BÖLÜM 5 + Atıf denetimi gerçek dossier'de). Komut/akış: `project_ui_cilalama_batch` memory dosyasında.
2. **Gemini anahtarı gelince:** `.env`'e `LLM_ANALIZ_MODEL=gemini/gemini-2.5-pro` + canlı tarama testi (feedback_llm_provider memory'deki şablonla) + kısa E2E.
3. **main'e merge:** canlı E2E onayından sonra; ~70+ commit, çakışma beklenmiyor.
4. **VPS deploy:** merge sonrası `git pull` + `docker-compose build api worker` (lucide-react web-builder aşamasını yeniden derletir).
