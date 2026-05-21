# Yeni Modül Ekleme Adımları

## 1. Dosyaları kopyala

```bash
cp -r moduller/_template moduller/{yeni_modul}/
mv moduller/{yeni_modul}/api_template.py moduller/{yeni_modul}/api_{modul}.py
```

## 2. api_{modul}.py içinde TODO'ları doldur

- `MODUL_ADI` → "risk", "celiski", "simulasyon" vb.
- `task_type` → "analiz" | "risk" | "simulasyon"
- Pydantic girdisine modüle özel alanlar ekle
- Auth satırlarının yorumunu kaldır

## 3. app.py'e router'ı ekle

```python
from moduller.{yeni_modul}.api_{modul} import router as {modul}_router
app.include_router({modul}_router)
```

## 4. Yeni task_type ekliyorsan pipeline_service.py'e sistem prompt'u ekle

```python
# services/pipeline_service.py — _SISTEM_PROMPTLARI dict'ine ekle:
"yeni_tip": {
    "r1": "Sen bir ... uzmanısın. ...",
    "sonnet": "Sen Jussi hukuk asistanısın. ...",
},
```

## 5. Test

```bash
# Backend çalışıyorken:
curl -X POST http://localhost:8080/api/{modul} \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "test", "context": ""}'
# → {"job_id": "...", "durum": "isleniyor"}

curl http://localhost:8080/api/{modul}/{job_id}
# → {"durum": "tamamlandi", "sonuc": "..."}
```
