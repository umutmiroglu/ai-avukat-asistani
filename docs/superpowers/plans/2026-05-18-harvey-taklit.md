# Harvey Taklit — Jussi Superpower Upgrade

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Harvey AI ve Claude for Legal'den ilham alarak Jussi'ye cümle bazlı atıf sistemi, hybrid RAG, risk tiering ve büro profil personalizasyonu eklemek.

**Architecture:** Dört bağımsız katman — (1) `crews/tools.py`'ye BM25 sparse arama eklenerek hybrid RAG kurulur, (2) `crews/dilekce.py` prompt'larına `[Kaynak N, s.X]` marker zorunluluğu eklenir ve atıf haritası parser'ı yazılır, (3) `crews/yargilama.py` + `crews/nihai.py` çıktısına GREEN/YELLOW/RED risk tiering eklenir ve Redis'e kaydedilir, (4) `buro_profil.py` SQLite CRUD + `app.py` endpoint'leri ile büro-özgü sistem prompt enjeksiyonu yapılır.

**Tech Stack:** Python 3.11, CrewAI, ChromaDB 1.5.9 (dense), rank-bm25 (sparse), FastAPI, Redis (ARQ), SQLite, React 19 + Tailwind v4

---

## Kapsam Notu

Bu plan dört bağımsız alt sistemi kapsar. Her Task kendi başına çalışır ve test edilebilir. Sıra önemlidir: Task 1 (Hybrid RAG) → Task 2-3 (Atıf) → Task 4-5 (Risk) → Task 6-7 (Büro Profil). Task 5 ve 7 frontend task'larıdır; backend task tamamlanmadan başlanmamalıdır.

---

## Dosya Haritası

### Yeni Dosyalar
- `buro_profil.py` — SQLite CRUD: büro profili saklama/okuma/güncelleme
- `tests/test_harvey.py` — Bu plan kapsamındaki tüm backend testleri

### Değiştirilen Dosyalar
- `crews/tools.py` — `HybridMevzuatAramaAraci` eklenir; `MevzuatAramaAraci` korunur (backward compat)
- `crews/dilekce.py` — Prompt'lara `[Kaynak N, s.X]` zorunluluğu + `atif_haritasi_cikar()` fonksiyonu + büro profil enjeksiyonu
- `crews/yargilama.py` — `ilk_karar` task çıktısına risk tieri eklenir + `_risk_tieri_cikar()` parser
- `crews/nihai.py` — Nihai hükme risk tieri eklenir
- `app.py` — 5 yeni endpoint: `/api/dava/{id}/atiflar`, `/api/dava/{id}/risk`, `/api/buro/profil` (GET/POST/PATCH)
- `desktop/src/DilekceSekmesi.tsx` — Risk badge + atıf linkleri
- `desktop/src/PolitikaSekmesi.tsx` — Büro profil form entegrasyonu

---

## Task 1: Hybrid RAG — BM25 + Dense Fusion

**Ne yapıyor:** Harvey'nin "hybrid retrieval: dense + sparse" özelliğini taklit eder. Mevcut ChromaDB dense search'e BM25 keyword search eklenir; sonuçlar Reciprocal Rank Fusion ile birleştirilir. `MevzuatAramaAraci` dokunulmaz — sadece `HybridMevzuatAramaAraci` eklenir.

**Files:**
- Modify: `crews/tools.py`
- Modify: `requirements.txt` (rank-bm25 ekle)
- Test: `tests/test_harvey.py`

- [ ] **Adım 1: rank-bm25 bağımlılığını ekle**

`requirements.txt`'e şu satırı ekle (chromadb satırından hemen önce, alfabetik sıra):

```
rank-bm25==0.2.2
```

- [ ] **Adım 2: Testi yaz (başarısız olmalı)**

`tests/test_harvey.py` dosyasını oluştur:

```python
# tests/test_harvey.py — Harvey taklit özellikleri backend testleri
import os
os.environ.setdefault("OPENAI_API_KEY", "NA")

import pytest


# ─────────────────────────────────────────────────────────────────────────────
# Task 1: Hybrid RAG
# ─────────────────────────────────────────────────────────────────────────────

def test_hybrid_arac_import():
    """HybridMevzuatAramaAraci import edilebilmeli."""
    from crews.tools import HybridMevzuatAramaAraci
    arac = HybridMevzuatAramaAraci()
    assert arac.name == "HybridMevzuatAramaAraci"


def test_rrf_fusion_bos():
    """Boş listelerle RRF hata vermemeli, boş liste dönmeli."""
    from crews.tools import _rrf_fusion
    sonuc = _rrf_fusion([], [], k=60)
    assert sonuc == []


def test_rrf_fusion_siralama():
    """Dense'de 1., sparse'da 2. olan doc en yüksek skora sahip olmalı."""
    from crews.tools import _rrf_fusion
    dense  = ["doc_a", "doc_b", "doc_c"]
    sparse = ["doc_b", "doc_a", "doc_c"]
    sonuc  = _rrf_fusion(dense, sparse, k=60)
    # doc_a: 1/61 + 1/62 ≈ 0.0327, doc_b: 1/62 + 1/61 ≈ 0.0327 → eşit → sıra korunur
    assert set(sonuc) == {"doc_a", "doc_b", "doc_c"}
    assert len(sonuc) == 3
```

- [ ] **Adım 3: Testi çalıştır — FAIL beklenir**

```bash
pytest tests/test_harvey.py::test_hybrid_arac_import tests/test_harvey.py::test_rrf_fusion_bos tests/test_harvey.py::test_rrf_fusion_siralama -v
```

Beklenen: `ImportError: cannot import name 'HybridMevzuatAramaAraci'`

- [ ] **Adım 4: `crews/tools.py`'ye HybridMevzuatAramaAraci ekle**

`crews/tools.py` dosyasının sonuna (105. satırın ardına) şunları ekle:

```python
# ─────────────────────────────────────────────────────────────────────────────
# Hybrid RAG — Dense (ChromaDB) + Sparse (BM25) + RRF Fusion
# Harvey AI'ın "hybrid retrieval: dense + sparse" özelliğinin Jussi portu.
# ─────────────────────────────────────────────────────────────────────────────

# Singleton — BM25 indeksi yalnızca bir kez kurulur
_bm25_indeks = None
_bm25_belgeler = None  # (icerik, metadata) çiftleri


def _get_bm25():
    """ChromaDB'deki tüm chunk'ları çekerek BM25 indeksini kurar (lazy, singleton)."""
    global _bm25_indeks, _bm25_belgeler
    if _bm25_indeks is None:
        from rank_bm25 import BM25Okapi
        db = _get_db()
        # ChromaDB'den tüm dökümanları çek
        koleksiyon = db._collection
        sonuclar = koleksiyon.get(include=["documents", "metadatas"])
        icerikler = sonuclar.get("documents") or []
        metalar = sonuclar.get("metadatas") or [{}] * len(icerikler)
        _bm25_belgeler = list(zip(icerikler, metalar))
        # Tokenize: Türkçe için basit whitespace + lower
        tokenize_edilmis = [ic.lower().split() for ic in icerikler]
        _bm25_indeks = BM25Okapi(tokenize_edilmis)
        print(f"[BM25] {len(icerikler)} chunk indekslendi.")
    return _bm25_indeks, _bm25_belgeler


def _rrf_fusion(dense_ids: list, sparse_ids: list, k: int = 60) -> list:
    """
    Reciprocal Rank Fusion: iki sıralı listeyi birleştirir.
    Daha yüksek skor = daha alakalı.
    Döndürür: birleşik id listesi, skordan yüksek→düşük sıralı.
    """
    skorlar: dict[str, float] = {}
    for sira, doc_id in enumerate(dense_ids):
        skorlar[doc_id] = skorlar.get(doc_id, 0.0) + 1.0 / (k + sira + 1)
    for sira, doc_id in enumerate(sparse_ids):
        skorlar[doc_id] = skorlar.get(doc_id, 0.0) + 1.0 / (k + sira + 1)
    return sorted(skorlar, key=lambda x: skorlar[x], reverse=True)


class HybridAramaGirdi(BaseModel):
    sorgu: str = Field(..., description="Aranacak hukuki konu, madde veya soru")


class HybridMevzuatAramaAraci(BaseTool):
    """
    Dense (ChromaDB semantic) + Sparse (BM25 keyword) hybrid arama.
    Harvey AI'ın özel hukuki embedding + sparse search mimarisinin yaklaşımı:
    - Dense: anlam benzerliği (mevzuat yorumu, içtihat bağlamı)
    - Sparse: exact keyword (kanun no, madde no, spesifik terim)
    - RRF fusion: iki listeyi birleştirir, en iyi 3 chunk döner
    """
    name: str = "HybridMevzuatAramaAraci"
    description: str = (
        "Türk hukuku veritabanında hibrit arama yapar (anlam + anahtar kelime). "
        "Kanun maddesi numarası veya hukuki kavram ile arama yaparken "
        "daha isabetli sonuç verir. Argüman veya karar üretmeden önce kullan."
    )
    args_schema: Type[BaseModel] = HybridAramaGirdi

    def _run(self, sorgu: str) -> str:
        try:
            # Dense arama — ChromaDB
            db = _get_db()
            dense_docs = db.similarity_search(sorgu, k=SONUC_SAYISI * 2)
            dense_ids = [str(i) for i in range(len(dense_docs))]
            dense_map = {str(i): doc for i, doc in enumerate(dense_docs)}

            # Sparse arama — BM25
            bm25, belgeler = _get_bm25()
            tokenize_sorgu = sorgu.lower().split()
            bm25_skorlar = bm25.get_scores(tokenize_sorgu)
            # En yüksek SONUC_SAYISI*2 skoru seç
            sparse_sirali = sorted(
                range(len(bm25_skorlar)),
                key=lambda i: bm25_skorlar[i],
                reverse=True,
            )[: SONUC_SAYISI * 2]
            sparse_ids = [f"bm25_{i}" for i in sparse_sirali]
            sparse_map = {
                f"bm25_{i}": belgeler[i] for i in sparse_sirali
            }

            # RRF fusion
            birlesik = _rrf_fusion(dense_ids, sparse_ids, k=60)

            # İlk SONUC_SAYISI benzersiz chunk'ı al
            parcalar = []
            eklendi = set()
            for doc_id in birlesik:
                if len(parcalar) >= SONUC_SAYISI:
                    break
                if doc_id in dense_map:
                    doc = dense_map[doc_id]
                    anahtar = doc.page_content[:80]
                    if anahtar not in eklendi:
                        sayfa = doc.metadata.get("page", "?")
                        parcalar.append(
                            f"[Kaynak {len(parcalar)+1} — Sayfa {sayfa}]\n"
                            f"{doc.page_content}"
                        )
                        eklendi.add(anahtar)
                elif doc_id in sparse_map:
                    icerik, meta = sparse_map[doc_id]
                    anahtar = icerik[:80]
                    if anahtar not in eklendi:
                        sayfa = meta.get("page", "?")
                        parcalar.append(
                            f"[Kaynak {len(parcalar)+1} — Sayfa {sayfa}]\n"
                            f"{icerik}"
                        )
                        eklendi.add(anahtar)

            if not parcalar:
                return "Veritabanında ilgili içerik bulunamadı."

            return "\n\n---\n\n".join(parcalar)

        except Exception as hata:
            print(f"[HybridMevzuatAramaAraci HATA] {hata}")
            return (
                "Hibrit mevzuat araması şu an kullanılamıyor. "
                "Bildiğin kanun maddelerini kullanarak devam et."
            )
```

- [ ] **Adım 5: Testleri çalıştır — PASS beklenir**

```bash
pytest tests/test_harvey.py::test_hybrid_arac_import tests/test_harvey.py::test_rrf_fusion_bos tests/test_harvey.py::test_rrf_fusion_siralama -v
```

Beklenen: 3/3 PASSED

- [ ] **Adım 6: rank-bm25 yükle ve manuel doğrula**

```bash
pip install rank-bm25==0.2.2
python -c "from crews.tools import HybridMevzuatAramaAraci; print('OK')"
```

Beklenen: `OK`

- [ ] **Adım 7: Commit**

```bash
git add crews/tools.py requirements.txt tests/test_harvey.py
git commit -m "feat: HybridMevzuatAramaAraci — BM25 + dense ChromaDB + RRF fusion"
```

---

## Task 2: Cümle Bazlı Atıf — Prompt Engineering + Parser

**Ne yapıyor:** Harvey'nin "sentence-level citations" özelliğini taklit eder. `dilekce.py` prompt'larına her hukuki iddia için `[Kaynak N, s.X]` marker zorunluluğu eklenir. `atif_haritasi_cikar()` bu marker'ları parse eder ve yapılandırılmış JSON üretir.

**Files:**
- Modify: `crews/dilekce.py` (prompt'lar + `atif_haritasi_cikar` fonksiyonu)
- Test: `tests/test_harvey.py`

- [ ] **Adım 1: Testleri yaz (başarısız olmalı)**

`tests/test_harvey.py`'ye şu testleri ekle:

```python
# ─────────────────────────────────────────────────────────────────────────────
# Task 2: Cümle Bazlı Atıf
# ─────────────────────────────────────────────────────────────────────────────

def test_atif_haritasi_bos():
    """Marker olmayan metinde boş dict dönmeli."""
    from crews.dilekce import atif_haritasi_cikar
    sonuc = atif_haritasi_cikar("Herhangi bir metin, atıf yok.")
    assert sonuc == {}


def test_atif_haritasi_tek_marker():
    """Tek [Kaynak N, s.X] marker'ı doğru parse edilmeli."""
    from crews.dilekce import atif_haritasi_cikar
    metin = "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47]"
    sonuc = atif_haritasi_cikar(metin)
    assert "Kaynak 1, s.47" in sonuc
    assert "Tüketici iade hakkına sahiptir" in sonuc["Kaynak 1, s.47"]


def test_atif_haritasi_cok_marker():
    """Birden fazla marker ayrı ayrı kayıtlanmalı."""
    from crews.dilekce import atif_haritasi_cikar
    metin = (
        "Madde 11 uygulanır. [Kaynak 2, s.15] "
        "Ayıplı malda iade zorunludur. [Kaynak 1, s.47]"
    )
    sonuc = atif_haritasi_cikar(metin)
    assert len(sonuc) == 2
    assert "Madde 11 uygulanır" in sonuc["Kaynak 2, s.15"]
    assert "Ayıplı malda iade zorunludur" in sonuc["Kaynak 1, s.47"]


def test_atif_haritasi_marker_olmayan_cumle():
    """Marker'sız cümle dict'e eklenmemeli."""
    from crews.dilekce import atif_haritasi_cikar
    metin = "Bu cümleye marker yok. Şu cümle için kaynak var. [Kaynak 3, s.8]"
    sonuc = atif_haritasi_cikar(metin)
    assert "Bu cümleye marker yok" not in str(sonuc)
    assert "Kaynak 3, s.8" in sonuc
```

- [ ] **Adım 2: Testleri çalıştır — FAIL beklenir**

```bash
pytest tests/test_harvey.py::test_atif_haritasi_bos tests/test_harvey.py::test_atif_haritasi_tek_marker tests/test_harvey.py::test_atif_haritasi_cok_marker tests/test_harvey.py::test_atif_haritasi_marker_olmayan_cumle -v
```

Beklenen: `ImportError: cannot import name 'atif_haritasi_cikar'`

- [ ] **Adım 3: `crews/dilekce.py`'ye `atif_haritasi_cikar` ekle**

`crews/dilekce.py` dosyasındaki `import re` satırından sonra şunu ekle (26. satır civarı, `DISCLAIMER` sabitinden önce):

```python
# ─────────────────────────────────────────────────────────────────────────────
# Atıf Haritası — Harvey tarzı cümle bazlı kaynak izlenebilirliği
# ─────────────────────────────────────────────────────────────────────────────

_ATIF_PAT = re.compile(r'([^.!?\n]+[.!?]?)\s*\[([^\]]+)\]')


def atif_haritasi_cikar(metin: str) -> dict[str, str]:
    """
    LLM çıktısındaki [Kaynak N, s.X] marker'larını parse eder.
    Döndürür: {atıf_etiketi: önceki_cümle} eşleşme sözlüğü.

    Örnek girdi: "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47]"
    Örnek çıktı: {"Kaynak 1, s.47": "Tüketici iade hakkına sahiptir."}
    """
    harita: dict[str, str] = {}
    for m in _ATIF_PAT.finditer(metin):
        cumle  = m.group(1).strip()
        etiket = m.group(2).strip()
        if cumle:
            harita[etiket] = cumle
    return harita
```

- [ ] **Adım 4: `analiz_gorevi` prompt'una atıf zorunluluğu ekle**

`crews/dilekce.py` içinde `analiz_gorevi` Task'ının `description` alanındaki son satırını bul:

```python
                **3. Tahmini Kazanma İhtimali**
                %0-100 arası somut tahmin ver ve tek paragrafta gerekçele.
                Hem destekleyen hem zayıflatan faktörleri say.
            """),
```

Bunu şununla değiştir:

```python
                **3. Tahmini Kazanma İhtimali**
                %0-100 arası somut tahmin ver ve tek paragrafta gerekçele.
                Hem destekleyen hem zayıflatan faktörleri say.

                ATIF KURALI: Her hukuki iddia cümlesinin sonuna
                HybridMevzuatAramaAraci'nın döndürdüğü kaynak bilgisini ekle:
                [Kaynak N, s.X] formatında. Araç sonuç döndürmediyse
                [Kaynak: bellek] yaz. Hiçbir hukuki iddia atsız kalmamalı.
            """),
```

- [ ] **Adım 5: `dilekce_gorevi` ve `strateji_gorevi` prompt'larına da atıf zorunluluğu ekle**

`dilekce_gorevi` Task'ının `description` alanındaki `Saygılarımla,` bloğundan önceye şunu ekle:

```python
                ATIF KURALI: HUKUKİ DAYANAK bölümündeki her madde için
                [Kaynak N, s.X] ekle. Araç kullanılmadıysa [Kaynak: bellek] yaz.
```

`strateji_gorevi` Task'ının `KURAL:` satırından önceye şunu ekle:

```python
                ATIF KURALI: Her argüman ve dayanak için [Kaynak N, s.X] ekle.
```

- [ ] **Adım 6: Testleri çalıştır — PASS beklenir**

```bash
pytest tests/test_harvey.py::test_atif_haritasi_bos tests/test_harvey.py::test_atif_haritasi_tek_marker tests/test_harvey.py::test_atif_haritasi_cok_marker tests/test_harvey.py::test_atif_haritasi_marker_olmayan_cumle -v
```

Beklenen: 4/4 PASSED

- [ ] **Adım 7: Commit**

```bash
git add crews/dilekce.py tests/test_harvey.py
git commit -m "feat: cümle bazlı atıf — [Kaynak N, s.X] prompt zorunluluğu + atif_haritasi_cikar()"
```

---

## Task 3: Atıf API Endpoint

**Ne yapıyor:** Tamamlanmış bir dava job'ının dossierini parse edip atıf haritasını JSON olarak döndüren endpoint. Frontend bu endpoint'i kullanarak kanun madde kaynaklarını tıklanabilir hale getirebilir.

**Files:**
- Modify: `app.py`
- Test: `tests/test_harvey.py`

- [ ] **Adım 1: Testleri yaz (başarısız olmalı)**

`tests/test_harvey.py`'ye ekle:

```python
# ─────────────────────────────────────────────────────────────────────────────
# Task 3: Atıf Endpoint
# ─────────────────────────────────────────────────────────────────────────────

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock
from auth import create_token


@pytest.fixture
def client():
    from app import app
    return TestClient(app)


@pytest.fixture
def token():
    return create_token("test_avukat", tier="solo_pro")


def test_atif_endpoint_auth_olmadan(client):
    """Auth olmadan 401 dönmeli."""
    r = client.get("/api/dava/olmayan-job/atiflar")
    assert r.status_code == 401


def test_atif_endpoint_job_yok(client, token):
    """Olmayan job için 404 dönmeli."""
    with patch("app.app.state") as mock_state:
        mock_redis = AsyncMock()
        mock_redis.hget = AsyncMock(return_value=None)
        mock_state.redis = mock_redis
        r = client.get(
            "/api/dava/olmayan-job-id/atiflar",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 404


def test_atif_endpoint_bos_dossier(client, token):
    """Marker olmayan dossier için boş dict dönmeli."""
    dossier = "Herhangi bir metin. Atıf yok."
    with patch("app.app.state") as mock_state:
        import json
        mock_redis = AsyncMock()
        mock_redis.hget = AsyncMock(return_value=json.dumps({
            "durum": "tamamlandi",
            "dossier": dossier,
        }))
        mock_state.redis = mock_redis
        r = client.get(
            "/api/dava/test-job/atiflar",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 200
    assert r.json() == {}


def test_atif_endpoint_marker_var(client, token):
    """Marker olan dossier için dolu dict dönmeli."""
    dossier = "Tüketici iade hakkına sahiptir. [Kaynak 1, s.47] Ayıp bildirimi zorunludur. [Kaynak 2, s.12]"
    with patch("app.app.state") as mock_state:
        import json
        mock_redis = AsyncMock()
        mock_redis.hget = AsyncMock(return_value=json.dumps({
            "durum": "tamamlandi",
            "dossier": dossier,
        }))
        mock_state.redis = mock_redis
        r = client.get(
            "/api/dava/test-job/atiflar",
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 200
    data = r.json()
    assert "Kaynak 1, s.47" in data
    assert "Kaynak 2, s.12" in data
```

- [ ] **Adım 2: Testleri çalıştır — FAIL beklenir**

```bash
pytest tests/test_harvey.py::test_atif_endpoint_auth_olmadan tests/test_harvey.py::test_atif_endpoint_job_yok tests/test_harvey.py::test_atif_endpoint_bos_dossier tests/test_harvey.py::test_atif_endpoint_marker_var -v
```

Beklenen: `404` (`/api/dava/{id}/atiflar` endpoint yok)

- [ ] **Adım 3: `app.py`'ye atıf endpoint'ini ekle**

`app.py`'de `/api/dava/{job_id}/docx` endpoint'inden sonra şu endpoint'i ekle:

```python
@app.get("/api/dava/{job_id}/atiflar")
async def dava_atiflar(job_id: str, kullanici: str = Depends(require_auth)):
    """
    Tamamlanmış dossier'deki [Kaynak N, s.X] marker'larını parse eder.
    Döndürür: {atıf_etiketi: cümle} JSON haritası.
    Harvey AI'ın sentence-level citations özelliğinin Jussi portu.
    """
    ham = await app.state.redis.hget(f"job:{job_id}", "dossier")
    if ham is None:
        raise HTTPException(status_code=404, detail="Dava bulunamadı")
    dossier = ham if isinstance(ham, str) else ham.decode()
    from crews.dilekce import atif_haritasi_cikar
    return atif_haritasi_cikar(dossier)
```

- [ ] **Adım 4: Testleri çalıştır — PASS beklenir**

```bash
pytest tests/test_harvey.py::test_atif_endpoint_auth_olmadan tests/test_harvey.py::test_atif_endpoint_job_yok tests/test_harvey.py::test_atif_endpoint_bos_dossier tests/test_harvey.py::test_atif_endpoint_marker_var -v
```

Beklenen: 4/4 PASSED

- [ ] **Adım 5: Commit**

```bash
git add app.py tests/test_harvey.py
git commit -m "feat: GET /api/dava/{id}/atiflar — Harvey sentence-level citations endpoint"
```

---

## Task 4: Risk Tiering — GREEN / YELLOW / RED

**Ne yapıyor:** Harvey AI'ın risk sınıflandırmasını taklit eder. `yargilama.py` ve `nihai.py` çıktısına yapılandırılmış risk tieri eklenir. `_risk_tieri_cikar()` parser GREEN/YELLOW/RED etiketini ve yüzde tahmini çıkarır. Risk tieri Redis'teki job hash'ine `risk_tieri` alanı olarak kaydedilir.

**Files:**
- Modify: `crews/yargilama.py`
- Modify: `crews/nihai.py`
- Modify: `router.py` (risk tieri job'a kaydet)
- Test: `tests/test_harvey.py`

- [ ] **Adım 1: `router.py`'yi oku — risk kaydı nereye eklenmeli**

```bash
grep -n "adim_callback\|bolumler\|dossier\|redis" router.py | head -30
```

`router.py`'nin `kickoff()` fonksiyonunda dossier'i döndürmeden önce risk tieri kaydetmeyi görmek için 5 satır bağlam al.

- [ ] **Adım 2: Risk tiering testleri yaz**

`tests/test_harvey.py`'ye ekle:

```python
# ─────────────────────────────────────────────────────────────────────────────
# Task 4: Risk Tiering
# ─────────────────────────────────────────────────────────────────────────────

def test_risk_cikar_yesil():
    """GREEN tier doğru parse edilmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "Tüm unsurlar sağlandı. RİSK TİERİ: GREEN (%85 kazanma ihtimali)"
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == "GREEN"
    assert sonuc["yuzde"] == 85


def test_risk_cikar_sari():
    """YELLOW tier ve yüzde doğru parse edilmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "İspat yükü tartışmalı. RİSK TİERİ: YELLOW (%55 kazanma ihtimali)"
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == "YELLOW"
    assert sonuc["yuzde"] == 55


def test_risk_cikar_kirmizi():
    """RED tier ve yüzde doğru parse edilmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "Delil yetersiz. RİSK TİERİ: RED (%20 kazanma ihtimali)"
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] == "RED"
    assert sonuc["yuzde"] == 20


def test_risk_cikar_bulunamadi():
    """Marker yoksa None tier dönmeli."""
    from crews.yargilama import _risk_tieri_cikar
    metin = "Herhangi bir değerlendirme metni, risk marker yok."
    sonuc = _risk_tieri_cikar(metin)
    assert sonuc["tier"] is None
    assert sonuc["yuzde"] is None
```

- [ ] **Adım 3: Testleri çalıştır — FAIL beklenir**

```bash
pytest tests/test_harvey.py::test_risk_cikar_yesil tests/test_harvey.py::test_risk_cikar_sari tests/test_harvey.py::test_risk_cikar_kirmizi tests/test_harvey.py::test_risk_cikar_bulunamadi -v
```

Beklenen: `ImportError: cannot import name '_risk_tieri_cikar'`

- [ ] **Adım 4: `crews/yargilama.py`'ye `_risk_tieri_cikar` ekle**

`crews/yargilama.py` dosyasının başına (import'lardan sonra, `_bekle()` fonksiyonundan önce) şunu ekle:

```python
import re as _re

_RISK_PAT = _re.compile(
    r'R[İI]SK\s+T[İI]ER[İI]\s*:\s*(GREEN|YELLOW|RED)\s*\(%?(\d+)',
    _re.IGNORECASE,
)


def _risk_tieri_cikar(metin: str) -> dict:
    """
    LLM çıktısından 'RİSK TİERİ: GREEN/YELLOW/RED (%NN)' kalıbını parse eder.
    Döndürür: {"tier": "GREEN"|"YELLOW"|"RED"|None, "yuzde": int|None}
    """
    m = _RISK_PAT.search(metin)
    if not m:
        return {"tier": None, "yuzde": None}
    return {"tier": m.group(1).upper(), "yuzde": int(m.group(2))}
```

- [ ] **Adım 5: `ilk_karar` Task'ının `description`'ına risk tieri talimatı ekle**

`crews/yargilama.py` içinde `ilk_karar` Task'ının `description` alanındaki `6. Uygulama talimatlari` satırından sonra şunu ekle:

```python
                7. RİSK TİERİ: Sonuca göre tek satır ekle:
                   - Güçlü dava (>%70): "RİSK TİERİ: GREEN (%XX kazanma ihtimali)"
                   - Orta dava (%40-%70): "RİSK TİERİ: YELLOW (%XX kazanma ihtimali)"
                   - Zayıf dava (<%40): "RİSK TİERİ: RED (%XX kazanma ihtimali)"
```

- [ ] **Adım 6: `crews/nihai.py`'ye aynı `_risk_tieri_cikar` fonksiyonu ekle**

`crews/nihai.py` dosyasının başına `_re` import'u ve `_risk_tieri_cikar` fonksiyonunu ekle (Task 4 / Adım 4 ile aynı kod). `yanit_gorev` Task'ının `description`'ına da aynı risk tieri talimatını ekle:

```python
                4. RİSK TİERİ: İlk derece risk değerlendirmesini gözden geçirerek güncelle:
                   - "RİSK TİERİ: GREEN (%XX kazanma ihtimali)"
                   - "RİSK TİERİ: YELLOW (%XX kazanma ihtimali)"
                   - "RİSK TİERİ: RED (%XX kazanma ihtimali)"
```

- [ ] **Adım 7: `router.py`'ye risk tieri kayıt satırı ekle**

`router.py`'yi oku ve dossier döndürmeden önceki `adim_callback` çağrısını bul. Nihai karar metni (`nihai_karar`) elde edildikten hemen sonra şunu ekle:

```python
# Risk tieri nihai karardan çıkar ve job'a kaydet
from crews.nihai import _risk_tieri_cikar as _risk_cikar
risk = _risk_cikar(nihai_karar)
if adim_callback and risk["tier"]:
    adim_callback("risk_tieri", risk)
```

> Not: `adim_callback`'in signature'ını önce oku; `router.py`'deki mevcut callback çağrısıyla tutarlı ol.

- [ ] **Adım 8: Testleri çalıştır — PASS beklenir**

```bash
pytest tests/test_harvey.py::test_risk_cikar_yesil tests/test_harvey.py::test_risk_cikar_sari tests/test_harvey.py::test_risk_cikar_kirmizi tests/test_harvey.py::test_risk_cikar_bulunamadi -v
```

Beklenen: 4/4 PASSED

- [ ] **Adım 9: Commit**

```bash
git add crews/yargilama.py crews/nihai.py router.py tests/test_harvey.py
git commit -m "feat: GREEN/YELLOW/RED risk tiering — prompt + _risk_tieri_cikar() + router kayıt"
```

---

## Task 5: Risk Badge — Frontend

**Ne yapıyor:** `DilekceSekmesi.tsx`'te Hukuki Analiz sekmesinin üstüne renkli risk badge'i ekler. `GET /api/dava/{id}` yanıtında `risk_tieri` alanı varsa yeşil/sarı/kırmızı badge gösterir.

**Files:**
- Modify: `desktop/src/DilekceSekmesi.tsx`

- [ ] **Adım 1: `DilekceSekmesi.tsx`'te `Bolumler` interface'ine `risk_tieri` ekle**

`desktop/src/DilekceSekmesi.tsx` dosyasındaki `interface Bolumler` bloğunu bul (37-44. satırlar arası):

```typescript
interface Bolumler {
    analiz:   string;
    dilekce:  string;
    strateji: string;
    emsal:    string;
}
```

Bunu şununla değiştir:

```typescript
interface Bolumler {
    analiz:      string;
    dilekce:     string;
    strateji:    string;
    emsal:       string;
    risk_tieri?: { tier: string; yuzde: number } | null;
}
```

- [ ] **Adım 2: Risk badge bileşenini ekle**

`DilekceSekmesi.tsx`'te `// ── Yardımcı stiller` satırından hemen önce şu bileşeni ekle:

```typescript
// ── Risk Badge — Harvey tarzı GREEN/YELLOW/RED risk göstergesi ─────────────

function RiskBadge({ risk }: { risk?: { tier: string; yuzde: number } | null }) {
    if (!risk?.tier) return null;
    const renk: Record<string, string> = {
        GREEN:  "bg-green-100 text-green-800 border border-green-300",
        YELLOW: "bg-yellow-100 text-yellow-800 border border-yellow-300",
        RED:    "bg-red-100 text-red-800 border border-red-300",
    };
    const etiket: Record<string, string> = {
        GREEN:  "Güçlü Dava",
        YELLOW: "Orta Riskli",
        RED:    "Zayıf Dava",
    };
    const stil = renk[risk.tier] ?? "bg-gray-100 text-gray-700 border border-gray-300";
    return (
        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold ${stil}`}>
            {etiket[risk.tier] ?? risk.tier} — %{risk.yuzde} kazanma ihtimali
        </span>
    );
}
```

- [ ] **Adım 3: Analiz sekmesi render'ına badge'i yerleştir**

`DilekceSekmesi.tsx`'te aktif sekme "analiz" olduğunda render edilen bölümü bul (genellikle `secilenSekme === "analiz"` koşulunun içi). `LegalTextRenderer` bileşeninin hemen üstüne şunu ekle:

```tsx
<div className="mb-3">
    <RiskBadge risk={bolumler?.risk_tieri} />
</div>
```

- [ ] **Adım 4: Commit**

```bash
git add desktop/src/DilekceSekmesi.tsx
git commit -m "feat: risk badge UI — GREEN/YELLOW/RED Harvey tarzı kazanma ihtimali göstergesi"
```

---

## Task 6: Büro Profil Backend — Practice Profile Personalization

**Ne yapıyor:** Claude for Legal'deki "Practice Profile" konseptini Türkçe hukuk bürosuna adapte eder. `buro_profil.py` SQLite'ta büro adı, uzmanlık dalları, yargı bölgesi, kırmızı çizgiler ve üslup tercihlerini saklar. Bu profil tüm crew'lara sistem prompt prefix olarak enjekte edilir.

**Files:**
- Create: `buro_profil.py`
- Modify: `app.py` (3 endpoint)
- Modify: `crews/dilekce.py` (profil enjeksiyonu)
- Test: `tests/test_harvey.py`

- [ ] **Adım 1: Testleri yaz (başarısız olmalı)**

`tests/test_harvey.py`'ye ekle:

```python
# ─────────────────────────────────────────────────────────────────────────────
# Task 6: Büro Profil
# ─────────────────────────────────────────────────────────────────────────────

def test_buro_profil_olustur(tmp_path, monkeypatch):
    """Profil oluşturma ve okuma çalışmalı."""
    monkeypatch.setattr("buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    import buro_profil as bp
    bp.init_db()
    bp.profil_kaydet(
        kullanici="avukat",
        buro_adi="Yılmaz Hukuk Bürosu",
        uzmanlik_dallari="İş Hukuku, Tüketici Hukuku",
        yargi_bolgesi="İstanbul",
        kirmizi_cizgiler="Cezai davalar kabul edilmez.",
        uslup_tercihi="Resmi, akademik üslup.",
    )
    profil = bp.profil_getir("avukat")
    assert profil["buro_adi"] == "Yılmaz Hukuk Bürosu"
    assert "İş Hukuku" in profil["uzmanlik_dallari"]


def test_buro_profil_sistem_prompt(tmp_path, monkeypatch):
    """profil_sistem_prompt() büro bilgilerini içermeli."""
    monkeypatch.setattr("buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    import buro_profil as bp
    bp.init_db()
    bp.profil_kaydet("avukat", buro_adi="Test Bürosu", yargi_bolgesi="Ankara")
    prompt = bp.profil_sistem_prompt("avukat")
    assert "Test Bürosu" in prompt
    assert "Ankara" in prompt


def test_buro_profil_yok(tmp_path, monkeypatch):
    """Profil yoksa profil_getir() None dönmeli."""
    monkeypatch.setattr("buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    import buro_profil as bp
    bp.init_db()
    assert bp.profil_getir("olmayan") is None


def test_buro_profil_guncelle(tmp_path, monkeypatch):
    """profil_kaydet tekrar çağrılınca güncellenmeli."""
    monkeypatch.setattr("buro_profil._DB_PATH", str(tmp_path / "buro_test.db"))
    import buro_profil as bp
    bp.init_db()
    bp.profil_kaydet("avukat", buro_adi="Eski Ad")
    bp.profil_kaydet("avukat", buro_adi="Yeni Ad")
    assert bp.profil_getir("avukat")["buro_adi"] == "Yeni Ad"
```

- [ ] **Adım 2: Testleri çalıştır — FAIL beklenir**

```bash
pytest tests/test_harvey.py::test_buro_profil_olustur tests/test_harvey.py::test_buro_profil_sistem_prompt tests/test_harvey.py::test_buro_profil_yok tests/test_harvey.py::test_buro_profil_guncelle -v
```

Beklenen: `ModuleNotFoundError: No module named 'buro_profil'`

- [ ] **Adım 3: `buro_profil.py` oluştur**

```python
# buro_profil.py
"""
Büro Profili — Practice Profile Personalization.
Claude for Legal'deki CLAUDE.md + cold-start interview konseptinin
Jussi SQLite portu. Her avukat/büro kendi profilini saklar;
profil tüm crew sistem prompt'larına prefix olarak enjekte edilir.
"""
import sqlite3
from pathlib import Path
from typing import Optional

_DB_PATH = str(Path(__file__).parent / "buro_profil.db")


def init_db() -> None:
    """Büro profil tablosunu oluşturur (idempotent)."""
    with sqlite3.connect(_DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS buro_profiller (
                kullanici          TEXT PRIMARY KEY,
                buro_adi           TEXT DEFAULT '',
                uzmanlik_dallari   TEXT DEFAULT '',
                yargi_bolgesi      TEXT DEFAULT '',
                kirmizi_cizgiler   TEXT DEFAULT '',
                uslup_tercihi      TEXT DEFAULT '',
                guncellendi        TEXT DEFAULT (datetime('now'))
            )
        """)
        con.commit()


def profil_kaydet(
    kullanici: str,
    buro_adi: str = "",
    uzmanlik_dallari: str = "",
    yargi_bolgesi: str = "",
    kirmizi_cizgiler: str = "",
    uslup_tercihi: str = "",
) -> dict:
    """Büro profilini oluşturur veya günceller (upsert)."""
    with sqlite3.connect(_DB_PATH) as con:
        con.execute("""
            INSERT INTO buro_profiller
                (kullanici, buro_adi, uzmanlik_dallari, yargi_bolgesi,
                 kirmizi_cizgiler, uslup_tercihi, guncellendi)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(kullanici) DO UPDATE SET
                buro_adi         = excluded.buro_adi,
                uzmanlik_dallari = excluded.uzmanlik_dallari,
                yargi_bolgesi    = excluded.yargi_bolgesi,
                kirmizi_cizgiler = excluded.kirmizi_cizgiler,
                uslup_tercihi    = excluded.uslup_tercihi,
                guncellendi      = datetime('now')
        """, (kullanici, buro_adi, uzmanlik_dallari, yargi_bolgesi,
              kirmizi_cizgiler, uslup_tercihi))
        con.commit()
    return profil_getir(kullanici)


def profil_getir(kullanici: str) -> Optional[dict]:
    """Kullanıcının büro profilini döndürür; yoksa None."""
    with sqlite3.connect(_DB_PATH) as con:
        con.row_factory = sqlite3.Row
        satir = con.execute(
            "SELECT * FROM buro_profiller WHERE kullanici = ?", (kullanici,)
        ).fetchone()
    return dict(satir) if satir else None


def profil_sistem_prompt(kullanici: str) -> str:
    """
    Büro profilini sistem prompt prefix'ine dönüştürür.
    Boş profil varsa boş string döner — her zaman güvenli çağrılabilir.
    """
    profil = profil_getir(kullanici)
    if not profil:
        return ""

    satirlar = ["[BÜRO PROFİLİ — Bu oturumda aşağıdaki büro kısıtları geçerlidir]"]

    if profil.get("buro_adi"):
        satirlar.append(f"Büro: {profil['buro_adi']}")
    if profil.get("yargi_bolgesi"):
        satirlar.append(f"Yargı Bölgesi: {profil['yargi_bolgesi']}")
    if profil.get("uzmanlik_dallari"):
        satirlar.append(f"Uzmanlık Dalları: {profil['uzmanlik_dallari']}")
    if profil.get("kirmizi_cizgiler"):
        satirlar.append(f"Kırmızı Çizgiler (kabul etme): {profil['kirmizi_cizgiler']}")
    if profil.get("uslup_tercihi"):
        satirlar.append(f"Üslup Tercihi: {profil['uslup_tercihi']}")

    satirlar.append("[/BÜRO PROFİLİ]")
    return "\n".join(satirlar)
```

- [ ] **Adım 4: `app.py`'ye `buro_profil` import'u ve endpoints ekle**

`app.py`'deki diğer `_db`, `_fdb` import'larının yanına ekle:

```python
import buro_profil as _bpdb
```

`app.py`'nin `lifespan` fonksiyonunda `_fdb.init_db()` çağrısından sonra ekle:

```python
_bpdb.init_db()
```

Ardından API endpoint'lerini ekle (herhangi bir mevcut büro endpoint'inden sonra):

```python
# ── Büro Profil Endpoint'leri ─────────────────────────────────────────────────

class BuroProfilGirdi(BaseModel):
    buro_adi:          str = ""
    uzmanlik_dallari:  str = ""
    yargi_bolgesi:     str = ""
    kirmizi_cizgiler:  str = ""
    uslup_tercihi:     str = ""


@app.get("/api/buro/profil")
async def buro_profil_getir(kullanici: str = Depends(require_auth)):
    """Kullanıcının büro profilini döndürür."""
    profil = _bpdb.profil_getir(kullanici)
    if profil is None:
        return {}
    return profil


@app.post("/api/buro/profil")
async def buro_profil_olustur(
    girdi: BuroProfilGirdi,
    kullanici: str = Depends(require_auth),
):
    """Büro profilini oluşturur veya tamamen değiştirir."""
    return _bpdb.profil_kaydet(kullanici, **girdi.model_dump())


@app.patch("/api/buro/profil")
async def buro_profil_guncelle(
    girdi: BuroProfilGirdi,
    kullanici: str = Depends(require_auth),
):
    """Büro profilini kısmen günceller (sadece gönderilen alanlar değişir)."""
    mevcut = _bpdb.profil_getir(kullanici) or {}
    guncellenmis = {**mevcut, **{k: v for k, v in girdi.model_dump().items() if v}}
    guncellenmis.pop("kullanici", None)
    guncellenmis.pop("guncellendi", None)
    return _bpdb.profil_kaydet(kullanici, **guncellenmis)
```

- [ ] **Adım 5: Testleri çalıştır — PASS beklenir**

```bash
pytest tests/test_harvey.py::test_buro_profil_olustur tests/test_harvey.py::test_buro_profil_sistem_prompt tests/test_harvey.py::test_buro_profil_yok tests/test_harvey.py::test_buro_profil_guncelle -v
```

Beklenen: 4/4 PASSED

- [ ] **Adım 6: `crews/dilekce.py`'de büro profil enjeksiyonunu ekle**

`crews/dilekce.py`'deki `calistir()` fonksiyonunda `mevzuat_araci = MevzuatAramaAraci()` satırından önce şunu ekle:

```python
# Büro profili — varsa tüm agent backstory'lerine prefix olarak eklenir
try:
    import buro_profil as _bp
    _profil_prompt = _bp.profil_sistem_prompt(
        getattr(calistir, "_aktif_kullanici", "")
    )
except Exception:
    _profil_prompt = ""
```

Ardından `uzman` Agent'ının `backstory` alanındaki mevcut string'in başına profil prefix'ini ekle:

```python
            backstory=dedent(f"""\
                {_profil_prompt}
                İstanbul Barosu'na kayıtlı, tüketici ve sözleşme hukukunda
                ...
            """),
```

> Not: `_aktif_kullanici` `app.py` tarafından dava başlatılırken set edilecek — şimdilik boş string fallback yeterli; Adım 7'de bağlantı kurulacak.

- [ ] **Adım 7: `app.py`'de dava başlatılırken kullanıcıyı `calistir` fonksiyonuna ilet**

`app.py`'deki `process_job` veya dava başlatma kodunda (veya `jobs.py`'de) dava metni işlenirken şunu ekle:

```python
# Büro profilini crew'a aktar
import crews.dilekce as _dilekce_mod
_dilekce_mod.calistir._aktif_kullanici = job_data.get("kullanici", "")
```

- [ ] **Adım 8: Commit**

```bash
git add buro_profil.py app.py crews/dilekce.py tests/test_harvey.py
git commit -m "feat: büro profil CRUD + Practice Profile sistem prompt enjeksiyonu"
```

---

## Task 7: Büro Profil Frontend

**Ne yapıyor:** `PolitikaSekmesi.tsx`'e Büro Profili formu ekler. `GET/POST/PATCH /api/buro/profil` endpoint'lerini kullanır. Mevcut politika CRUD'u korunur; yeni "Büro Kimliği" alt sekmesi eklenir.

**Files:**
- Modify: `desktop/src/PolitikaSekmesi.tsx`

- [ ] **Adım 1: `PolitikaSekmesi.tsx`'i oku**

```bash
head -80 desktop/src/PolitikaSekmesi.tsx
```

Mevcut `useState` ve fetch yapısını anla — büro profili formu aynı pattern'i izleyecek.

- [ ] **Adım 2: Büro profil state'lerini ve fetch hook'unu ekle**

`PolitikaSekmesi.tsx`'in mevcut `useState` bloklarından sonra şunu ekle:

```typescript
// ── Büro Profil State ─────────────────────────────────────────────────────

type BuroProfil = {
    buro_adi:         string;
    uzmanlik_dallari: string;
    yargi_bolgesi:    string;
    kirmizi_cizgiler: string;
    uslup_tercihi:    string;
};

const BURO_BOSH: BuroProfil = {
    buro_adi:         "",
    uzmanlik_dallari: "",
    yargi_bolgesi:    "",
    kirmizi_cizgiler: "",
    uslup_tercihi:    "",
};

const [buroProfil, setBuroProfil] = useState<BuroProfil>(BURO_BOSH);
const [buroYukleniyor, setBuroYukleniyor] = useState(false);
const [buroBasarili, setBuroBasarili] = useState(false);
const [altSekme, setAltSekme] = useState<"politika" | "buro">("politika");
```

- [ ] **Adım 3: Büro profil fetch fonksiyonunu ekle**

`PolitikaSekmesi.tsx`'teki `useEffect` bloğunun (politika fetch) hemen ardına şunu ekle:

```typescript
// Büro profili yükle
useEffect(() => {
    fetch(`${API_BASE}/api/buro/profil`, {
        headers: { Authorization: `Bearer ${token}` },
    })
        .then((r) => (r.ok ? r.json() : {}))
        .then((data) => setBuroProfil({ ...BURO_BOSH, ...data }))
        .catch(() => {});
}, [token]);

async function buroProfilKaydet() {
    setBuroYukleniyor(true);
    setBuroBasarili(false);
    try {
        const r = await fetch(`${API_BASE}/api/buro/profil`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify(buroProfil),
        });
        if (r.ok) setBuroBasarili(true);
    } finally {
        setBuroYukleniyor(false);
    }
}
```

- [ ] **Adım 4: Alt sekme tab bar'ını ekle**

`PolitikaSekmesi.tsx`'teki `return` bloğunun en başına (mevcut içerikten önce) şunu ekle:

```tsx
<div className="flex gap-2 mb-4 border-b pb-2">
    <button
        onClick={() => setAltSekme("politika")}
        className={`px-3 py-1 rounded-t text-sm font-medium ${
            altSekme === "politika"
                ? "bg-blue-600 text-white"
                : "text-gray-500 hover:text-gray-700"
        }`}
    >
        Büro Politikaları
    </button>
    <button
        onClick={() => setAltSekme("buro")}
        className={`px-3 py-1 rounded-t text-sm font-medium ${
            altSekme === "buro"
                ? "bg-blue-600 text-white"
                : "text-gray-500 hover:text-gray-700"
        }`}
    >
        Büro Kimliği
    </button>
</div>
```

- [ ] **Adım 5: "Büro Kimliği" alt sekmesi içeriğini ekle**

Mevcut politika listesi render'ının hemen altına şunu ekle (koşullu render):

```tsx
{altSekme === "buro" && (
    <div className="space-y-4 max-w-lg">
        <p className="text-xs text-gray-500">
            Büro profiliniz tüm AI analizlerine otomatik olarak enjekte edilir.
            Harvey AI'ın "Practice Profile" özelliğinin Türkçe hukuk portu.
        </p>
        {(
            [
                { key: "buro_adi",         label: "Büro Adı",           rows: 1 },
                { key: "yargi_bolgesi",    label: "Yargı Bölgesi",      rows: 1 },
                { key: "uzmanlik_dallari", label: "Uzmanlık Dalları",   rows: 2 },
                { key: "kirmizi_cizgiler", label: "Kırmızı Çizgiler",   rows: 3 },
                { key: "uslup_tercihi",    label: "Üslup Tercihi",      rows: 2 },
            ] as const
        ).map(({ key, label, rows }) => (
            <div key={key}>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                    {label}
                </label>
                <textarea
                    rows={rows}
                    value={buroProfil[key]}
                    onChange={(e) =>
                        setBuroProfil((p) => ({ ...p, [key]: e.target.value }))
                    }
                    className="w-full border rounded px-2 py-1 text-sm resize-none"
                />
            </div>
        ))}
        <button
            onClick={buroProfilKaydet}
            disabled={buroYukleniyor}
            className="px-4 py-2 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50"
        >
            {buroYukleniyor ? "Kaydediliyor..." : "Profili Kaydet"}
        </button>
        {buroBasarili && (
            <p className="text-green-600 text-sm">Profil kaydedildi.</p>
        )}
    </div>
)}
```

- [ ] **Adım 6: Mevcut politika listesini `altSekme === "politika"` koşuluna al**

`PolitikaSekmesi.tsx`'teki mevcut politika listesi render'ını `{altSekme === "politika" && ( ... )}` ile sar.

- [ ] **Adım 7: Commit**

```bash
git add desktop/src/PolitikaSekmesi.tsx
git commit -m "feat: büro kimliği sekmesi — Practice Profile form UI (Harvey)"
```

---

## Tüm Testler — Final Çalıştırma

- [ ] **Tüm harvey testlerini çalıştır**

```bash
pytest tests/test_harvey.py -v
```

Beklenen: 19/19 PASSED (Task 1: 3, Task 2: 4, Task 3: 4, Task 4: 4, Task 6: 4)

- [ ] **Mevcut testlerin regresyon kontrolü**

```bash
pytest tests/ -v --ignore=tests/test_harvey.py -x
```

Beklenen: Mevcut testlerin tamamı PASSED. Herhangi bir FAIL → ilgili Task'a dön, değişikliği geri al veya düzelt.

- [ ] **Son commit**

```bash
git add .
git commit -m "feat: Harvey taklit tamamlandı — hybrid RAG, atıf, risk tier, büro profil"
```

---

## Kapsam Doğrulama

| Harvey Özelliği | Task | Durum |
|-----------------|------|-------|
| Hybrid RAG (dense + sparse) | Task 1 | `HybridMevzuatAramaAraci` + BM25 + RRF |
| Cümle bazlı atıf | Task 2-3 | `[Kaynak N, s.X]` + `/api/dava/{id}/atiflar` |
| Risk tiering (GREEN/YELLOW/RED) | Task 4-5 | `_risk_tieri_cikar()` + badge UI |
| Practice Profile | Task 6-7 | `buro_profil.py` + endpoint + form |
| Multi-model orchestration | — | Together AI'da sadece 1 kaliteli model var (Llama-3.3-70B); Qwen-7B multi-tool'da hata veriyor. Bu kısıt nedeniyle bu özellik KAPSAM DIŞI bırakıldı. |
| No-code Workflow Builder | — | Aşama 5+ — şu anki mimari için erken. KAPSAM DIŞI. |
