"""
Jus Digitalis - Web API
=======================
FastAPI tabanlı REST arayuzu.

Calistirmak icin:
  uvicorn app:app --reload --port 8080

Endpoints:
  GET  /                    → HTML form
  POST /api/dava            → Yeni dava baslat  (6 alan)
  GET  /api/dava/{id}       → Durumu sorgula
  GET  /api/dava/{id}/events → SSE ilerleme akışı
  GET  /api/dava/{id}/pdf   → Dossier'i PDF indir
  GET  /api/dava/{id}/docx  → Dossier'i Word indir
"""

import asyncio
import io
import json
import os
import re
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

import redis as sync_redis
import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

# --- Ortam Kurulumu -------------------------------------------------------

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv
load_dotenv()

if not os.environ.get("TOGETHERAI_API_KEY"):
    raise EnvironmentError(
        "TOGETHERAI_API_KEY bulunamadi. .env dosyasina TOGETHERAI_API_KEY=... ekleyin."
    )
os.environ.setdefault("OPENAI_API_KEY", "NA")

from router import Router
import kvkk as _kvkk

# --- Redis / ARQ Ayarları -------------------------------------------------

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = aioredis.from_url(
        f"redis://{REDIS_HOST}:{REDIS_PORT}", decode_responses=True
    )
    app.state.redis_sync = sync_redis.Redis(
        host=REDIS_HOST, port=REDIS_PORT, decode_responses=True
    )
    app.state.arq = await create_pool(RedisSettings(host=REDIS_HOST, port=REDIS_PORT))
    yield
    await app.state.redis.aclose()
    app.state.redis_sync.close()
    await app.state.arq.aclose()


# --- Pydantic Model --------------------------------------------------------

class DavaGirdi(BaseModel):
    davaci: str                    # Ad, talep edilen miktar/hak
    davali: str                    # Ad, temel savunması/iddiası
    olay_ozeti: str                # Ne oldu, ne zaman, nasıl
    talep: str                     # Müvekkil ne istiyor?
    deliller: str                  # Belgeler, tanıklar, kayıtlar
    karsi_taraf_argumanlari: str   # Bilinen savunma/itirazlar


def _alanlari_birlestir(
    davaci: str,
    davali: str,
    olay_ozeti: str,
    talep: str,
    deliller: str,
    karsi_taraf_argumanlari: str,
) -> str:
    """6 form alanını router'ın beklediği tek dava_metni'ne dönüştürür."""
    return (
        f"DAVACI: {davaci}\n\n"
        f"DAVALI: {davali}\n\n"
        f"OLAY ÖZETİ: {olay_ozeti}\n\n"
        f"TALEP: {talep}\n\n"
        f"MEVCUT DELİLLER: {deliller}\n\n"
        f"KARŞI TARAF ARGÜMANLARI: {karsi_taraf_argumanlari}"
    )


def _bolumler_ayir(dossier: str) -> dict:
    """
    Dossier stringini 4 bölüme ayırır.
    Bölüm başlıkları: '## BÖLÜM N — ' ile başlar.
    """
    bolumler = {"analiz": "", "dilekce": "", "strateji": "", "emsal": ""}
    eslesme = {
        "ANALİZ": "analiz",
        "DİLEKÇE": "dilekce",
        "STRATEJİ": "strateji",
        "EMSAL": "emsal",
    }
    parcalar = re.split(r"## BÖLÜM \d+ —", dossier)
    for parca in parcalar[1:]:  # ilk parça boş
        ilk_satir = parca.strip().upper().split("\n")[0]
        for anahtar, alan in eslesme.items():
            if anahtar in ilk_satir:
                bolumler[alan] = parca.strip()
                break
    # Hiç ayrıştırılamazsa tüm metni analiz bölümüne koy
    if not any(bolumler.values()):
        bolumler["analiz"] = dossier
    return bolumler


# --- FastAPI App ----------------------------------------------------------

app = FastAPI(
    title="Jus Digitalis API",
    description="Otonom yapay zeka hukuk konseyi — Türk hukuku",
    version="3.0.0",
    lifespan=lifespan,
)


async def _job_oku(r, job_id: str) -> Optional[dict]:
    """Redis hash'ten job bilgisini okur; bulunamazsa None döner."""
    job = await r.hgetall(f"job:{job_id}")
    if not job:
        return None
    if job.get("bolumler"):
        try:
            job["bolumler"] = json.loads(job["bolumler"])
        except (json.JSONDecodeError, TypeError):
            job["bolumler"] = None
    # Boş stringleri None'a çevir (Redis "" saklar, client None bekler)
    for alan in ("bitis", "sonuc", "bolumler", "hata"):
        if job.get(alan) == "":
            job[alan] = None
    return job


def _job_oku_sync(r, job_id: str) -> Optional[dict]:
    """Sync version — def endpoint'lerden (pdf, docx) çağrılır; await kullanamaz."""
    job = r.hgetall(f"job:{job_id}")
    if not job:
        return None
    if job.get("bolumler"):
        try:
            job["bolumler"] = json.loads(job["bolumler"])
        except (json.JSONDecodeError, TypeError):
            job["bolumler"] = None
    for alan in ("bitis", "sonuc", "bolumler", "hata"):
        if job.get(alan) == "":
            job[alan] = None
    return job


@app.post("/api/dava", status_code=202)
async def yeni_dava(girdi: DavaGirdi, request: Request):
    """Yeni bir dava oturumu baslatir."""
    if not girdi.davaci.strip() or not girdi.olay_ozeti.strip():
        return JSONResponse(status_code=400, content={"hata": "Davacı ve olay özeti zorunludur."})

    dava_metni = _alanlari_birlestir(
        davaci=girdi.davaci,
        davali=girdi.davali,
        olay_ozeti=girdi.olay_ozeti,
        talep=girdi.talep,
        deliller=girdi.deliller,
        karsi_taraf_argumanlari=girdi.karsi_taraf_argumanlari,
    )
    dava_metni = _kvkk.anonimize(dava_metni)

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(
        f"job:{job_id}",
        mapping={
            "durum": "isleniyor",
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "bitis": "",
            "sonuc": "",
            "bolumler": "",
            "hata": "",
        },
    )

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job("process_job", job_id, dava_metni)
    return {"job_id": job_id, "durum": "isleniyor"}


@app.get("/api/dava/{job_id}/pdf")
def dava_pdf(job_id: str, request: Request):
    """Dossier'i PDF olarak indirir."""
    r = request.app.state.redis_sync
    job = _job_oku_sync(r, job_id)
    if job is None or job.get("durum") != "tamamlandi":
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi veya henuz tamamlanmadi."})

    from fpdf import FPDF
    import os as _os

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Turkce Unicode destegi: proje icindeki fonts/ klasorunden DejaVuSans kullan.
    # Bu yol hem Windows hem Linux/VPS'te calisir; sistem fontuna bagimlilik yok.
    _proje_kok = _os.path.dirname(_os.path.abspath(__file__))
    _font_regular = _os.path.join(_proje_kok, "fonts", "DejaVuSans.ttf")
    _font_bold    = _os.path.join(_proje_kok, "fonts", "DejaVuSans-Bold.ttf")
    _use_unicode  = _os.path.exists(_font_regular)

    if _use_unicode:
        pdf.add_font("DejaVu", style="",  fname=_font_regular)
        pdf.add_font("DejaVu", style="B", fname=_font_bold)

    def _set_font(bold=False, size=9):
        if _use_unicode:
            pdf.set_font("DejaVu", style="B" if bold else "", size=size)
        else:
            pdf.set_font("Helvetica", "B" if bold else "", size)

    def _yaz(metin):
        if _use_unicode:
            pdf.multi_cell(0, 5, metin)
        else:
            temiz = metin.encode("latin-1", errors="replace").decode("latin-1")
            pdf.multi_cell(0, 5, temiz)

    pdf.add_page()
    _set_font(bold=True, size=16)
    pdf.cell(0, 10, "JUS DIGITALIS - HUKUKI DOSSIER", ln=True, align="C")
    _set_font(size=9)
    pdf.cell(0, 6, f"Tarih: {(job.get('bitis') or '')[:10]}", ln=True, align="C")
    pdf.ln(6)

    bolumler = job.get("bolumler") or {}
    sonuc = job.get("sonuc", "")

    basliklar = [
        ("analiz",   "BÖLÜM 1 — ANALİZ RAPORU"),
        ("dilekce",  "BÖLÜM 2 — DİLEKÇE TASLAĞI"),
        ("strateji", "BÖLÜM 3 — DAVA STRATEJİSİ"),
        ("emsal",    "BÖLÜM 4 — EMSAL KARARLAR"),
    ]

    for anahtar, baslik in basliklar:
        icerik = bolumler.get(anahtar) or (sonuc if anahtar == "analiz" else "")
        if not icerik:
            continue
        _set_font(bold=True, size=11)
        pdf.cell(0, 8, baslik, ln=True)
        _set_font(size=9)
        _yaz(icerik)
        pdf.ln(4)

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=dossier-{job_id[:8]}.pdf"},
    )


@app.get("/api/dava/{job_id}/docx")
def dava_docx(job_id: str, request: Request):
    """Dossier'i Word (.docx) olarak indirir."""
    r = request.app.state.redis_sync
    job = _job_oku_sync(r, job_id)
    if job is None or job.get("durum") != "tamamlandi":
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi veya henuz tamamlanmadi."})

    from crews.dilekce import dossier_to_docx
    docx_bytes = dossier_to_docx(job.get("sonuc") or "")
    return StreamingResponse(
        io.BytesIO(docx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename=hukuki_dossier_{job_id[:8]}.docx"},
    )


@app.get("/api/dava/{job_id}/events")
async def dava_etkinlikleri(job_id: str, request: Request):
    """SSE stream — adımlar Redis list'ten okunur; pipeline bitince 'bitti' eventi gönderilir."""
    r = request.app.state.redis

    async def generator():
        gonderilen = 0
        while True:
            if await request.is_disconnected():
                return

            # Yeni adımları Redis list'ten al
            adimlar = await r.lrange(f"job:{job_id}:adimlar", gonderilen, -1)
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            durum = await r.hget(f"job:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Dava bulunamadı"}
                return
            if durum != "isleniyor":
                yield {"event": "bitti", "data": durum}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())


@app.get("/api/dava/{job_id}")
async def dava_durumu(job_id: str, request: Request):
    """Dava durumunu sorgular."""
    r = request.app.state.redis
    job = await _job_oku(r, job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi."})
    return job


@app.get("/health")
async def health(request: Request):
    """Sunucu ve Redis sağlık kontrolü."""
    try:
        r = request.app.state.redis
        await r.ping()
        return {"durum": "ok", "redis": "ok"}
    except Exception as e:
        return JSONResponse(status_code=503, content={"durum": "hata", "redis": str(e)})


@app.get("/", response_class=HTMLResponse)
def anasayfa():
    return HTML_FORM


# --- HTML Form ------------------------------------------------------------

HTML_FORM = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Jus Digitalis</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: 'Georgia', serif;
      background: #0f1117;
      color: #e8e6e1;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 2rem 1rem;
    }

    header {
      text-align: center;
      margin-bottom: 2.5rem;
    }
    header h1 {
      font-size: 2rem;
      letter-spacing: 0.12em;
      color: #c9a84c;
    }
    header p {
      font-size: 0.85rem;
      color: #888;
      margin-top: 0.4rem;
      letter-spacing: 0.05em;
    }

    .card {
      background: #1a1d27;
      border: 1px solid #2a2d3a;
      border-radius: 10px;
      padding: 2rem;
      width: 100%;
      max-width: 860px;
    }

    label {
      display: block;
      font-size: 0.75rem;
      letter-spacing: 0.08em;
      color: #c9a84c;
      text-transform: uppercase;
      margin-bottom: 0.4rem;
    }

    textarea {
      width: 100%;
      background: #0f1117;
      border: 1px solid #2a2d3a;
      border-radius: 6px;
      color: #e8e6e1;
      font-family: inherit;
      font-size: 0.9rem;
      line-height: 1.6;
      padding: 0.75rem 0.9rem;
      resize: vertical;
      outline: none;
      transition: border-color 0.2s;
    }
    textarea:focus { border-color: #c9a84c; }

    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1rem;
      margin-bottom: 1rem;
    }
    .field { margin-bottom: 1rem; }
    .field:last-child { margin-bottom: 0; }

    .hint {
      font-size: 0.76rem;
      color: #666;
      margin-top: 0.4rem;
    }

    #gonder {
      margin-top: 1.5rem;
      width: 100%;
      padding: 0.85rem;
      background: #c9a84c;
      color: #0f1117;
      font-family: inherit;
      font-size: 0.95rem;
      font-weight: bold;
      letter-spacing: 0.06em;
      border: none;
      border-radius: 6px;
      cursor: pointer;
      transition: background 0.2s;
    }
    #gonder:hover { background: #e0bf6a; }
    #gonder:disabled { background: #555; cursor: not-allowed; }

    #durum {
      margin-top: 1.5rem;
      padding: 1rem;
      border-radius: 6px;
      font-size: 0.88rem;
      display: none;
    }
    #durum.isleniyor {
      background: #1e2535;
      border: 1px solid #2a3a5a;
      color: #7aadff;
    }
    #durum.tamamlandi {
      background: #101e14;
      border: 1px solid #2a5a35;
      color: #7affaa;
    }
    #durum.hata {
      background: #1e1010;
      border: 1px solid #5a2a2a;
      color: #ff7a7a;
    }

    .sekme-btn {
      background: transparent;
      border: 1px solid #2a2d3a;
      color: #888;
      padding: 0.4rem 0.9rem;
      border-radius: 5px;
      cursor: pointer;
      font-family: inherit;
      font-size: 0.82rem;
      transition: all 0.2s;
    }
    .sekme-btn.aktif, .sekme-btn:hover { border-color: #c9a84c; color: #c9a84c; }

    .bolum {
      background: #0f1117;
      border: 1px solid #2a2d3a;
      border-radius: 6px;
      padding: 1rem;
      white-space: pre-wrap;
      font-family: 'Courier New', monospace;
      font-size: 0.82rem;
      line-height: 1.7;
      color: #c8c5be;
      max-height: 600px;
      overflow-y: auto;
    }

    #pdf-btn {
      margin-top: 1rem;
      padding: 0.6rem 1.4rem;
      background: transparent;
      border: 1px solid #c9a84c;
      color: #c9a84c;
      font-family: inherit;
      font-size: 0.85rem;
      border-radius: 6px;
      cursor: pointer;
      transition: all 0.2s;
    }
    #pdf-btn:hover { background: #c9a84c; color: #0f1117; }

    footer {
      margin-top: 3rem;
      font-size: 0.72rem;
      color: #444;
      letter-spacing: 0.05em;
    }
  </style>
</head>
<body>
  <header>
    <h1>JUS DIGITALIS</h1>
    <p>Otonom Yapay Zeka Hukuk Konseyi &mdash; Türk Hukuku</p>
  </header>

  <div class="card">
    <!-- 6 alan form -->
    <div class="grid-2">
      <div>
        <label for="davaci">Davacı</label>
        <textarea id="davaci" rows="3" placeholder="Ad, talep edilen miktar veya hak"></textarea>
      </div>
      <div>
        <label for="davali">Davalı</label>
        <textarea id="davali" rows="3" placeholder="Ad, temel savunması veya iddiası"></textarea>
      </div>
    </div>
    <div class="field">
      <label for="olay_ozeti">Olay Özeti</label>
      <textarea id="olay_ozeti" rows="4" placeholder="Ne oldu, ne zaman, nasıl gelişti..."></textarea>
    </div>
    <div class="field">
      <label for="talep">Talep</label>
      <textarea id="talep" rows="2" placeholder="Müvekkil ne istiyor? (iade, tazminat, onarım...)"></textarea>
    </div>
    <div class="grid-2">
      <div>
        <label for="deliller">Mevcut Deliller</label>
        <textarea id="deliller" rows="3" placeholder="Belgeler, fotoğraflar, tanıklar, kayıtlar..."></textarea>
      </div>
      <div>
        <label for="karsi_taraf">Karşı Taraf Argümanları</label>
        <textarea id="karsi_taraf" rows="3" placeholder="Bilinen savunma veya itirazlar..."></textarea>
      </div>
    </div>
    <p class="hint">Davacı ve olay özeti zorunludur. İşlem 5–10 dakika sürebilir.</p>

    <button id="gonder" onclick="gonderiDava()">Konseyi Topla &rarr;</button>

    <div id="durum"></div>
    <p id="ilerleme-mesaji" style="color:#c9a84c; font-size:0.85rem; margin-top:0.5rem; min-height:1.2em; text-align:center;"></p>

    <!-- 4 bölüm çıktı -->
    <div id="sonuc" style="display:none;margin-top:1.5rem">
      <div style="display:flex;gap:0.5rem;margin-bottom:1rem;border-bottom:1px solid #2a2d3a;padding-bottom:0.5rem;flex-wrap:wrap">
        <button class="sekme-btn aktif" onclick="sekmeGoster('analiz',this)">Analiz</button>
        <button class="sekme-btn" onclick="sekmeGoster('dilekce',this)">Dilekçe</button>
        <button class="sekme-btn" onclick="sekmeGoster('strateji',this)">Strateji</button>
        <button class="sekme-btn" onclick="sekmeGoster('emsal',this)">Emsal Kararlar</button>
      </div>
      <pre id="bolum-analiz" class="bolum"></pre>
      <pre id="bolum-dilekce" class="bolum" style="display:none"></pre>
      <pre id="bolum-strateji" class="bolum" style="display:none"></pre>
      <pre id="bolum-emsal" class="bolum" style="display:none"></pre>
      <button id="pdf-btn" style="display:none" onclick="pdfIndir()">&#8595; PDF İndir</button>
      <button id="docx-btn" style="display:none;margin-left:0.5rem" onclick="docxIndir()">&#8595; Word İndir</button>
    </div>
  </div>

  <footer>Jus Digitalis &mdash; Together AI / Llama-3.3-70B &mdash; CrewAI &mdash; ChromaDB &mdash; Yargı MCP</footer>

  <script>
    function setDurum(cls, mesaj) {
      const el = document.getElementById('durum');
      el.className = cls;
      el.textContent = mesaj;
      el.style.display = 'block';
      if (cls !== 'isleniyor') {
        const ilerlemeEl = document.getElementById('ilerleme-mesaji');
        if (ilerlemeEl) ilerlemeEl.textContent = '';
      }
    }

    function sekmeGoster(id, btn) {
      document.querySelectorAll('.bolum').forEach(el => el.style.display = 'none');
      document.getElementById('bolum-' + id).style.display = 'block';
      document.querySelectorAll('.sekme-btn').forEach(b => b.classList.remove('aktif'));
      btn.classList.add('aktif');
    }

    function pdfIndir() {
      const jobId = document.getElementById('pdf-btn').getAttribute('data-job');
      window.open('/api/dava/' + jobId + '/pdf', '_blank');
    }

    function docxIndir() {
      const jobId = document.getElementById('pdf-btn').getAttribute('data-job');
      window.open('/api/dava/' + jobId + '/docx', '_blank');
    }

    async function gonderiDava() {
      const davaci = document.getElementById('davaci').value.trim();
      const olay_ozeti = document.getElementById('olay_ozeti').value.trim();
      if (!davaci || !olay_ozeti) {
        alert('Davacı ve olay özeti zorunludur.');
        return;
      }

      const btn = document.getElementById('gonder');
      btn.disabled = true;
      document.getElementById('sonuc').style.display = 'none';
      setDurum('isleniyor', 'Dava dosyası gönderildi, konsey toplanıyor...');

      const payload = {
        davaci,
        davali: document.getElementById('davali').value.trim(),
        olay_ozeti,
        talep: document.getElementById('talep').value.trim(),
        deliller: document.getElementById('deliller').value.trim(),
        karsi_taraf_argumanlari: document.getElementById('karsi_taraf').value.trim(),
      };

      try {
        const r = await fetch('/api/dava', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await r.json();
        if (!r.ok) { throw new Error(data.hata || 'Sunucu hatası'); }
        baslatSSE(data.job_id);
      } catch (e) {
        setDurum('hata', 'Hata: ' + e.message);
        btn.disabled = false;
      }
    }

    function baslatSSE(jobId) {
      const es = new EventSource('/api/dava/' + jobId + '/events');
      const ilerlemeEl = document.getElementById('ilerleme-mesaji');

      es.addEventListener('adim', function(e) {
        if (ilerlemeEl) ilerlemeEl.textContent = e.data;
      });

      es.addEventListener('bitti', function(e) {
        es.close();
        if (e.data === 'tamamlandi') {
          fetch('/api/dava/' + jobId)
            .then(r => r.json())
            .then(data => {
              setDurum('tamamlandi', 'Hukuki Dossier hazır.');
              const b = data.bolumler || {};
              document.getElementById('bolum-analiz').textContent = b.analiz || '';
              document.getElementById('bolum-dilekce').textContent = b.dilekce || '';
              document.getElementById('bolum-strateji').textContent = b.strateji || '';
              document.getElementById('bolum-emsal').textContent = b.emsal || '';
              document.getElementById('sonuc').style.display = 'block';
              const pdfBtn = document.getElementById('pdf-btn');
              pdfBtn.style.display = 'inline-block';
              pdfBtn.setAttribute('data-job', jobId);
              const docxBtn = document.getElementById('docx-btn');
              docxBtn.style.display = 'inline-block';
              document.getElementById('gonder').disabled = false;
            })
            .catch(function() {
              setDurum('hata', 'Sonuçlar alınamadı. Sayfayı yenileyin.');
              document.getElementById('gonder').disabled = false;
            });
        } else {
          setDurum('hata', 'Pipeline hatası: ' + e.data);
          document.getElementById('gonder').disabled = false;
        }
      });

      es.addEventListener('hata', function(e) {
        es.close();
        setDurum('hata', e.data || 'Bağlantı hatası.');
        document.getElementById('gonder').disabled = false;
      });

      es.onerror = function() {
        es.close();
        setDurum('hata', 'SSE bağlantısı koptu.');
        document.getElementById('gonder').disabled = false;
      };
    }
  </script>
</body>
</html>
"""
