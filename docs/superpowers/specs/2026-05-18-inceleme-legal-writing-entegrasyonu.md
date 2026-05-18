# İnceleme — legal-writing Entegrasyonu Spec

## Özet

`crews/inceleme.py`'deki Alt Hakim'in karar inceleme kalitesini Anthropic'in `legal-writing`
disiplinleriyle güçlendirme. Mevcut 4 maddelik checklist yerine yapısal okuma protokolü;
`IncelemeOutput` modeline 3 yeni alan; BOZ döngüsünün yargilama ve nihai crew'larına
yapılandırılmış geri bildirim iletmesi.

## Motivasyon

Mevcut sorunlar:

1. **Kör BOZ döngüsü** — `yargilama.py` retry neden bozulduğunu bilmez, aynı hatayı tekrarlar.
2. **Düz checklist** — 4 madde paralel kontrol edilir; yapısal sorun varsa usule bakmanın anlamı yoktur.
3. **Halüsinasyon sessiz geçer** — LLM emin olmadığı hukuki çıkarımları işaretlemez.
4. **nihai.py inceleme bulgularını görmez** — Final hakim, Alt Hakim'in tespitlerinden habersizdir.

## Değişiklikler

### 1 — `IncelemeOutput` (crews/inceleme.py)

```python
class IncelemeOutput(BaseModel):
    karar: str                      # "ONAYLA" / "BOZ" — değişmez
    gerekce: str                    # Özet, router callback — değişmez
    yapisal_sorunlar: list[str]     # Hüküm yapısı sorunları
    analiz_eksiklikleri: list[str]  # Hukuki analiz eksiklikleri + [DOGRULA] flag
    usul_ihlalleri: list[str]       # Prosedür ihlalleri
```

### 2 — Task description (legal-writing disiplinleri)

Adım sırası (kısa devre yok):
1. Kararı tepeden tırnağa oku; karar türünü tespit et (tazminat/alacak/icra/ceza/...)
2. Yapısal sorunlar (hüküm bölümü, talep-sonuç bağı, gerekçe-hüküm tutarsızlığı)
3. Analiz eksiklikleri (kanun maddesi–olgu bağı kurulmuş mu? Karşı argüman ele alındı mı?)
4. Usul ihlalleri (HMK/CMK prosedür, tebliğ, süre)
- Emin olmadığın her hukuki çıkarıma `[DOGRULA]` ekle
- `yapisal_sorunlar` boşsa yapısal sorun yok demektir; gereksiz madde üretme

### 3 — `yargilama.py`

```python
def calistir(
    dava_metni: str,
    ilk_derece_hakim_isim: str,
    kanunlar: list,
    dal: str = "tuketici",
    inceleme_gerekce: str = "",   # YENİ — BOZ gerekçesi
) -> str:
```

`inceleme_gerekce` doluysa task description'a eklenir:
```
## Önceki Karar Bozulma Gerekçesi
{inceleme_gerekce}
Bu sorunları bu kez gider.
```

### 4 — `nihai.py`

```python
def calistir(ilk_karar: str, inceleme_gerekce: str = "") -> str:
```

`inceleme_gerekce` doluysa task description'a eklenir:
```
## Alt Hakim İnceleme Bulguları
{inceleme_gerekce}
Nihai kararda bu bulgulara yanıt ver.
```

### 5 — `router.py`

BOZ döngüsünde feedback iletimi:

```python
inceleme_ozeti = "; ".join([
    *inceleme.yapisal_sorunlar,
    *inceleme.analiz_eksiklikleri,
    *inceleme.usul_ihlalleri,
])
ilk_karar = yargilama_calistir(..., inceleme_gerekce=inceleme_ozeti)
```

Nihai çağrısı:
```python
nihai = nihai_calistir(ilk_karar, inceleme_gerekce=inceleme.gerekce)
```

## Etkilenen Dosyalar

| Dosya | Değişiklik türü |
|-------|----------------|
| `crews/inceleme.py` | Model + Agent goal/backstory + Task description |
| `crews/yargilama.py` | `inceleme_gerekce=""` opsiyonel param + task injection |
| `crews/nihai.py` | `inceleme_gerekce=""` opsiyonel param + task injection |
| `router.py` | BOZ özet üretimi + yargilama/nihai çağrısı güncelleme |
| `tests/test_router.py` | `_mock_inceleme` yeni field'lar + BOZ feedback testi |

## Geriye Uyumluluk

- `karar` ve `gerekce` field'ları değişmez → mevcut `router.py:89` kontrolü çalışmaya devam eder
- Yeni 3 field default `[]` → mevcut mock'lar `MagicMock(spec=IncelemeOutput)` ile çalışır
- `yargilama` ve `nihai` yeni paramlar opsiyonel → doğrudan çağrılar bozulmaz
