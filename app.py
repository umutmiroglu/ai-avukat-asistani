"""
Jussi - Web API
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
import logging
import os
import re
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from config import BLACKLIST_TTL, JOB_TTL_BASARILI, JOB_TTL_HATA, LOGIN_LIMIT, LOGIN_WINDOW

logger = logging.getLogger(__name__)


class _TokenMasker(logging.Filter):
    """Uvicorn access log'larındaki ?token=<JWT> değerini gizler."""
    import re as _re
    _TOKEN_RE = _re.compile(r'(\?|&)(token=)[^"\s&]+')

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, (list, tuple)):
            record.args = tuple(
                self._TOKEN_RE.sub(r'\1\2[MASKED]', a) if isinstance(a, str) else a
                for a in record.args
            )
        elif isinstance(record.args, dict):
            record.args = {
                k: (self._TOKEN_RE.sub(r'\1\2[MASKED]', v) if isinstance(v, str) else v)
                for k, v in record.args.items()
            }
        return True

import redis as sync_redis
import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import RedisSettings
import pathlib
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from rate_limit import RateLimitMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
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
from auth import LoginGirdi, check_login, check_blacklist, create_token, require_auth, require_auth_info, verify_token, verify_token_tier
from moduller.ictihat_motoru import koleksiyonlar_db as _kdb
from moduller.dava_kasasi import dava_kasasi_db as _dkdb
from moduller.dilekce_kontrolu import politika_db as _pdb
from moduller.dilekce_kontrolu import uslup_db as _udb
import db as _db
from kayit import router as kayit_router
from moduller.finans import finans_db as _fdb
from moduller.mevzuat_zeka import radar_db as _radar_db
from moduller.buro_profil import buro_profil as _bpdb

try:
    import pytesseract
    from PIL import Image as PilImage, ImageEnhance
    OCR_MEVCUT = True
except ImportError:
    OCR_MEVCUT = False

_UPLOADS = pathlib.Path("uploads")
_PDF_MAX_BYTES = 50 * 1024 * 1024   # 50 MB
_OCR_MAX_BYTES = 10 * 1024 * 1024   # 10 MB


def _guvenli_adi(s: str) -> str:
    """Path traversal'ı önlemek için kullanıcı adı / UUID'yi dizin adına dönüştürür."""
    return re.sub(r'[^\w\-]', '_', s)

try:
    from moduller.ictihat_motoru.yargi_arama import emsal_getir
    ICTIHAT_MEVCUT = True
except Exception:
    ICTIHAT_MEVCUT = False

from moduller.ceviri.api_ceviri import router as ceviri_router
from moduller.toplanti.api_toplanti import router as toplanti_router
from moduller.risk_skoru.api_risk import router as risk_skoru_router
from moduller.celiski.api_celiski import router as celiski_router
from moduller.adversarial.api_adversarial import router as adversarial_router
from moduller.arabuluculuk_koc.api_arabuluculuk_koc import router as arb_koc_router
from moduller.mevzuat_zeka.api_mevzuat_zeka import router as mevzuat_zeka_router
from moduller.skills.api_skills import router as skills_router
from moduller.kazanma.api_kazanma import router as kazanma_router
from moduller.computable_law.api_computable_law import router as computable_law_router
from moduller.buro_zeka.api_buro_zeka import router as buro_zeka_router
from moduller.uyap_zeka.api_uyap_zeka import router as uyap_zeka_router
from moduller.dava_dna.api_dava_dna import router as dava_dna_router
from moduller.muvekkil_portal.api_muvekkil_portal import router as muvekkil_portal_router
from moduller.etebligat.api_etebligat import router as etebligat_router
from moduller.whatsapp.api_whatsapp import router as whatsapp_router

# --- Redis / ARQ Ayarları -------------------------------------------------

REDIS_HOST     = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT     = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None


_GUVENSIZ_JWT    = "degistir-bunu-production-da"
_GUVENSIZ_DBPASS = "degistir"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ?token= değerini Uvicorn access loglarından maskele
    logging.getLogger("uvicorn.access").addFilter(_TokenMasker())

    if os.getenv("JWT_SECRET", _GUVENSIZ_JWT) == _GUVENSIZ_JWT:
        logging.warning("GÜVENLİK UYARISI: JWT_SECRET varsayılan değerde — production'da mutlaka değiştirin!")
    if os.getenv("POSTGRES_PASSWORD", _GUVENSIZ_DBPASS) == _GUVENSIZ_DBPASS:
        logging.warning("GÜVENLİK UYARISI: POSTGRES_PASSWORD varsayılan değerde — production'da mutlaka değiştirin!")
    if not REDIS_PASSWORD:
        logging.warning("GÜVENLİK UYARISI: REDIS_PASSWORD ayarlanmamış — production'da requirepass zorunludur!")
    import db as _db_module
    try:
        _db_module.init_db()
    except Exception as _db_err:
        logging.warning(f"PostgreSQL bağlantısı kurulamadı, DB özellikleri devre dışı: {_db_err}")
    _kdb.init_db()
    _dkdb.init_db()
    _pdb.init_db()
    _udb.init_db()
    _fdb.init_db()
    _bpdb.init_db()
    _radar_db.init_db()
    from moduller.skills import skills_db as _skills_db; _skills_db.init_db()
    from moduller.toplanti import toplanti_db as _toplanti_db; _toplanti_db.init_db()
    from moduller.muvekkil_portal import muvekkil_rapor_db as _mrdb_init; _mrdb_init.init_db()
    from moduller.muvekkil_portal import muvekkil_db as _mvkdb; _mvkdb.init_db()
    from moduller.etebligat import etebligat_db as _etdb; _etdb.init_db()
    from moduller.kazanma import kazanma_db as _kzdb; _kzdb.init_db()
    from moduller.computable_law import computable_law_db as _cldb; _cldb.init_db()
    from moduller.uyap_zeka import uyap_aktivite_db as _uadb; _uadb.init_db()
    from moduller.dava_dna import dava_dna_db as _dddb; _dddb.init_db()
    _UPLOADS.mkdir(exist_ok=True)
    try:
        _redis_url = (
            f"redis://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}"
            if REDIS_PASSWORD else
            f"redis://{REDIS_HOST}:{REDIS_PORT}"
        )
        app.state.redis = aioredis.from_url(_redis_url, decode_responses=True)
        app.state.redis_sync = sync_redis.Redis(
            host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD, decode_responses=True
        )
        app.state.arq = await create_pool(
            RedisSettings(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD)
        )
    except Exception as _redis_err:
        logging.warning(f"Redis bağlantısı kurulamadı, job queue devre dışı: {_redis_err}")
        app.state.redis = None
        app.state.redis_sync = None
        app.state.arq = None
    yield
    if app.state.redis:
        await app.state.redis.aclose()
    if app.state.redis_sync:
        app.state.redis_sync.close()
    await app.state.arq.aclose()


# --- Pydantic Model --------------------------------------------------------

class IctihatAramaGirdi(BaseModel):
    sorgu: str = ""
    esas_no: Optional[str] = None       # "2024/12345" formatında
    karar_no: Optional[str] = None      # "2024/456" formatında
    daire: Optional[str] = None
    tarih_baslangic: Optional[str] = None  # DD.MM.YYYY
    tarih_bitis: Optional[str] = None      # DD.MM.YYYY
    sayfa_boyutu: int = 10


def _no_ayristir(no: str):
    """'YYYY/NNNN' → (yil, ilk_sira, son_sira=None). '2024/100-200' → ('2024','100','200')."""
    eslesme = re.match(r"^(\d{4})/(\d+)(?:-(\d+))?$", no.strip())
    if not eslesme:
        return None, None, None
    return eslesme.group(1), eslesme.group(2), eslesme.group(3)


# Kanun rehberi: kısa kod → ad + mevzuat.gov.tr kanun numarası
KANUN_REHBERI: dict[str, dict] = {
    "TMK":   {"ad": "Türk Medeni Kanunu",                         "no": 4721},
    "TBK":   {"ad": "Türk Borçlar Kanunu",                        "no": 6098},
    "HMK":   {"ad": "Hukuk Muhakemeleri Kanunu",                  "no": 6100},
    "TTK":   {"ad": "Türk Ticaret Kanunu",                        "no": 6102},
    "TCK":   {"ad": "Türk Ceza Kanunu",                           "no": 5237},
    "CMK":   {"ad": "Ceza Muhakemesi Kanunu",                     "no": 5271},
    "İİK":   {"ad": "İcra ve İflas Kanunu",                       "no": 2004},
    "İŞK":   {"ad": "İş Kanunu",                                  "no": 4857},
    "TKHK":  {"ad": "Tüketicinin Korunması Hakkında Kanun",       "no": 6502},
    "KVKK":  {"ad": "Kişisel Verilerin Korunması Kanunu",         "no": 6698},
    "AİHM":  {"ad": "Avrupa İnsan Hakları Mahkemesi İçtüzüğü",   "no": None},
}

_MADDE_RE = re.compile(
    r'\b(TMK|TBK|HMK|TTK|TCK|CMK|İİK|İşK|TKHK|KVKK)\s*(?:m\.|md\.|madde)\s*(\d+)',
    re.IGNORECASE,
)


def _madde_cikar(metin: str) -> list[dict]:
    """Karar metninden kanun maddesi referanslarını çıkarır; tekrarları eler."""
    goruldu: set[str] = set()
    sonuc: list[dict] = []
    for m in _MADDE_RE.finditer(metin):
        kanun = m.group(1).upper().replace("İŞK", "İŞK")
        madde_no = int(m.group(2))
        anahtar = f"{kanun}/{madde_no}"
        if anahtar not in goruldu:
            goruldu.add(anahtar)
            sonuc.append({"kanun": kanun, "madde_no": madde_no})
        if len(sonuc) >= 12:
            break
    return sonuc


class DavaGirdi(BaseModel):
    davaci: str                    # Ad, talep edilen miktar/hak
    davali: str                    # Ad, temel savunması/iddiası
    olay_ozeti: str                # Ne oldu, ne zaman, nasıl
    talep: str                     # Müvekkil ne istiyor?
    deliller: str                  # Belgeler, tanıklar, kayıtlar
    karsi_taraf_argumanlari: str   # Bilinen savunma/itirazlar
    hukuk_dali: Optional[str] = None  # D31: domain expert hint


def _alanlari_birlestir(
    davaci: str,
    davali: str,
    olay_ozeti: str,
    talep: str,
    deliller: str,
    karsi_taraf_argumanlari: str,
    hukuk_dali: Optional[str] = None,
) -> str:
    """6 form alanını router'ın beklediği tek dava_metni'ne dönüştürür."""
    baz = (
        f"DAVACI: {davaci}\n\n"
        f"DAVALI: {davali}\n\n"
        f"OLAY ÖZETİ: {olay_ozeti}\n\n"
        f"TALEP: {talep}\n\n"
        f"MEVCUT DELİLLER: {deliller}\n\n"
        f"KARŞI TARAF ARGÜMANLARI: {karsi_taraf_argumanlari}"
    )
    if hukuk_dali and hukuk_dali != "otomatik":
        baz = f"HUKUK DALI: {hukuk_dali}\n\n" + baz
    return baz


def _bolumler_ayir(dossier: str) -> dict:
    """
    Dossier stringini bölümlere ayırır (BÖLÜM 0 avukat notu + 4 içerik bölümü).
    Bölüm başlıkları: '## BÖLÜM N — ' ile başlar.
    """
    bolumler = {"analiz": "", "dilekce": "", "strateji": "", "emsal": "",
                "avukat_notu": "", "sonraki_adimlar": ""}
    eslesme = {
        "AVUKAT NOTU": "avukat_notu",        # BÖLÜM 0 — Python üretir
        "SONRAKİ": "sonraki_adimlar",        # BÖLÜM 5 — Python üretir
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
    title="Jussi API",
    description="Otonom yapay zeka hukuk konseyi — Türk hukuku",
    version="3.0.0",
    lifespan=lifespan,
)

# Tauri desktop app: http://tauri.localhost (Windows) / tauri://localhost (macOS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://tauri.localhost",     # Tauri production (Windows)
        "https://tauri.localhost",
        "tauri://localhost",           # Tauri production (macOS)
        "http://localhost:1420",       # Tauri dev mode (Vite)
        "http://localhost:5173",       # Vite fallback port
    ],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(RateLimitMiddleware)


app.include_router(ceviri_router)
app.include_router(toplanti_router)
app.include_router(risk_skoru_router)
app.include_router(celiski_router)
app.include_router(adversarial_router)
app.include_router(arb_koc_router)
app.include_router(mevzuat_zeka_router)
app.include_router(skills_router)
app.include_router(kazanma_router)
app.include_router(computable_law_router)
app.include_router(buro_zeka_router)
app.include_router(uyap_zeka_router)
app.include_router(dava_dna_router)
app.include_router(muvekkil_portal_router)
app.include_router(etebligat_router)
app.include_router(whatsapp_router)
app.include_router(kayit_router)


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


def _sahiplik_dogrula(job_kullanici: Optional[str], mevcut: str, job_id: str) -> None:
    """Job sahibini doğrular; eşleşmezse 404 fırlatır (varlığı sızdırmamak için 403 değil)."""
    if job_kullanici is None or job_kullanici != mevcut:
        raise HTTPException(status_code=404, detail="Dava bulunamadı.")


_LOGIN_LIMIT = LOGIN_LIMIT
_LOGIN_WINDOW = LOGIN_WINDOW


@app.post("/api/auth/login")
async def login(girdi: LoginGirdi, request: Request):
    """Kullanıcı adı + şifre ile JWT token üretir."""
    client_ip = (request.client.host if request.client else "unknown")
    rl_key = f"login_attempt:{client_ip}"
    r = getattr(request.app.state, "redis", None)
    if r is not None:
        count = await r.incr(rl_key)
        if count == 1:
            await r.expire(rl_key, _LOGIN_WINDOW)
        if count > _LOGIN_LIMIT:
            ttl = await r.ttl(rl_key)
            raise HTTPException(status_code=429, detail=f"Çok fazla giriş denemesi. {ttl} saniye bekleyin.")
    tier = check_login(girdi.username, girdi.password)
    if tier is None:
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya şifre hatalı.")
    deneme_bitis = None
    if tier == "deneme":
        # Süresi geçmiş deneme: DB'de kalıcı olarak stajyer'e düşür
        try:
            user = _db.get_user(girdi.username)
            deneme_bitis = (user or {}).get("deneme_bitis")
            if deneme_bitis and datetime.fromisoformat(deneme_bitis) < datetime.now(timezone.utc):
                _db.update_user_tier(girdi.username, "stajyer")
                tier, deneme_bitis = "stajyer", None
        except Exception:
            logger.warning("Deneme süresi kontrolü başarısız — mevcut tier ile devam", exc_info=True)
    return {"token": create_token(girdi.username, tier, deneme_bitis),
            "username": girdi.username, "tier": tier}


@app.post("/api/auth/logout")
async def logout(request: Request, kullanici: str = Depends(require_auth)):
    """
    Mevcut kullanıcının tüm token'larını geçersiz kılar.
    Redis'e bl:user:{username} = şimdiki zaman yazar.
    Bu andan önceki iat'a sahip her token reddedilir.
    """
    now = datetime.now(timezone.utc).timestamp()
    r = request.app.state.redis
    await r.set(f"bl:user:{kullanici}", str(now), ex=BLACKLIST_TTL)
    logger.info("logout — kullanici=%s, revoke_time=%.0f", kullanici, now)
    return {"mesaj": "Oturum başarıyla sonlandırıldı."}


@app.post("/api/dava", status_code=202)
async def yeni_dava(girdi: DavaGirdi, request: Request, kullanici: str = Depends(require_auth)):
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
        hukuk_dali=girdi.hukuk_dali,
    )
    dava_metni = _kvkk.anonimize(dava_metni)

    # Tier limit kontrolü
    LIMITLER = {"stajyer": 5, "solo_pro": 150, "buro_standard": 300, "buro_pro": 9999, "deneme": 25}
    try:
        user = _db.get_user(kullanici)
        if user:
            tier = user["tier"]
            limit = LIMITLER.get(tier, 5)
            kullanim = _db.aylik_kullanim(kullanici)
            if kullanim >= limit:
                raise HTTPException(
                    status_code=429,
                    detail=f"Aylık {limit} dava limitinize ulaştınız. "
                           f"Planınızı yükseltin: https://jussi.tr/fiyatlar"
                )
    except HTTPException:
        raise
    except Exception as e:
        logger.warning("Tier limit kontrolü başarısız, limit uygulanmıyor: %s", e)

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(
        f"job:{job_id}",
        mapping={
            "durum": "isleniyor",
            "kullanici": kullanici,
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "bitis": "",
            "sonuc": "",
            "bolumler": "",
            "hata": "",
        },
    )

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job("process_job", job_id, dava_metni, kullanici)

    # Job geçmişine kaydet (hata fırlatmaz)
    try:
        _db.kaydet_job(kullanici, job_id)
    except Exception:
        logger.warning("kaydet_job başarısız: job_id=%s", job_id, exc_info=True)

    return {"job_id": job_id, "durum": "isleniyor"}


@app.get("/api/dava/{job_id}/pdf")
def dava_pdf(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Dossier'i PDF olarak indirir."""
    r = request.app.state.redis_sync
    job = _job_oku_sync(r, job_id)
    if job is None or job.get("durum") != "tamamlandi":
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadı veya henüz tamamlanmadı."})
    _sahiplik_dogrula(job.get("kullanici"), kullanici, job_id)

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
    pdf.cell(0, 10, "JUSSİ — HUKUKİ DOSYA", ln=True, align="C")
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

    # Disclaimer
    pdf.ln(6)
    _set_font(size=8)
    pdf.set_text_color(120, 120, 120)
    _yaz(
        "Bu taslak hukuki tavsiye niteliği taşımamaktadır. "
        "Mahkemeye sunulmadan önce bir avukat tarafından incelenmesi zorunludur."
    )
    pdf.set_text_color(0, 0, 0)

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=hukuki-dosya-{job_id[:8]}.pdf"},
    )


@app.get("/api/dava/{job_id}/docx")
def dava_docx(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Dossier'i Word (.docx) olarak indirir."""
    r = request.app.state.redis_sync
    job = _job_oku_sync(r, job_id)
    if job is None or job.get("durum") != "tamamlandi":
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadı veya henüz tamamlanmadı."})
    _sahiplik_dogrula(job.get("kullanici"), kullanici, job_id)

    from crews.dilekce import dossier_to_docx
    docx_bytes = dossier_to_docx(job.get("sonuc") or "")
    return StreamingResponse(
        io.BytesIO(docx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename=hukuki_dosya_{job_id[:8]}.docx"},
    )


@app.get("/api/dava/{job_id}/atiflar")
async def dava_atiflar(job_id: str, kullanici: str = Depends(require_auth)):
    """
    Tamamlanmış dossier'deki [Kaynak N, s.X] marker'larını parse eder.
    Döndürür: {atıf_etiketi: cümle} JSON haritası.
    Harvey AI'ın sentence-level citations özelliğinin Jussi portu.
    """
    r = app.state.redis
    job_kullanici = await r.hget(f"job:{job_id}", "kullanici")
    if job_kullanici is None:
        raise HTTPException(status_code=404, detail="Dava bulunamadı")
    _sahiplik_dogrula(
        job_kullanici if isinstance(job_kullanici, str) else job_kullanici.decode(),
        kullanici, job_id,
    )
    ham = await r.hget(f"job:{job_id}", "dossier")
    if ham is None:
        raise HTTPException(status_code=404, detail="Dava bulunamadı")
    dossier = ham if isinstance(ham, str) else ham.decode()
    from crews.dilekce import atif_haritasi_cikar
    return atif_haritasi_cikar(dossier)


@app.get("/api/dava/{job_id}/udf")
def dava_udf(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """C17: Dossier'i UYAP uyumlu UDF (XML) formatında indirir."""
    import xml.etree.ElementTree as _ET
    from xml.dom.minidom import parseString as _pretty

    r = request.app.state.redis_sync
    job = _job_oku_sync(r, job_id)
    if job is None or job.get("durum") != "tamamlandi":
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadı veya henüz tamamlanmadı."})
    _sahiplik_dogrula(job.get("kullanici"), kullanici, job_id)

    sonuc = job.get("sonuc") or ""

    root = _ET.Element("UDF")
    root.set("xmlns", "urn:jussi:udf:1.0")
    root.set("version", "1.0")
    root.set("olusturma_tarihi", __import__("datetime").datetime.now().strftime("%Y-%m-%dT%H:%M:%S"))

    meta = _ET.SubElement(root, "Meta")
    _ET.SubElement(meta, "Baslik").text = "Hukuki Dosya"
    _ET.SubElement(meta, "Kaynak").text = "Jussi AI Hukuk Konseyi"
    _ET.SubElement(meta, "JobId").text = job_id

    icerik = _ET.SubElement(root, "Icerik")
    _ET.SubElement(icerik, "Metin").text = sonuc

    bolumler_el = _ET.SubElement(root, "Bolumler")
    try:
        bolumler = _bolumler_ayir(sonuc)
        for isim, metin in bolumler.items():
            b = _ET.SubElement(bolumler_el, "Bolum")
            b.set("ad", isim)
            b.text = metin
    except Exception:
        logger.warning("UDF bölümlere ayırma hatası: job_id=%s", job_id, exc_info=True)

    xml_bytes = _pretty(_ET.tostring(root, encoding="unicode")).encode("utf-8")
    return StreamingResponse(
        io.BytesIO(xml_bytes),
        media_type="application/xml",
        headers={"Content-Disposition": f"attachment; filename=hukuki_dosya_{job_id[:8]}.udf"},
    )


@app.get("/api/dava/{job_id}/events")
async def dava_etkinlikleri(job_id: str, request: Request, token: Optional[str] = None):
    """SSE stream — adımlar Redis list'ten okunur; pipeline bitince 'bitti' eventi gönderilir.

    Kimlik doğrulama: Bearer header VEYA ?token= query param (EventSource header desteklemez).
    """
    # Bearer header veya ?token= query param kontrolü
    raw_token = token
    if raw_token is None:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header[7:]
    if raw_token is None:
        raise HTTPException(status_code=401, detail="Yetkilendirme gerekli.")
    _token_info = verify_token_tier(raw_token)
    mevcut_kullanici = _token_info["sub"]
    await check_blacklist(mevcut_kullanici, _token_info["iat"], request.app.state.redis)

    r = request.app.state.redis
    job_kullanici = await r.hget(f"job:{job_id}", "kullanici")
    if job_kullanici is None:
        raise HTTPException(status_code=404, detail="Dava bulunamadı.")
    _sahiplik_dogrula(
        job_kullanici if isinstance(job_kullanici, str) else job_kullanici.decode(),
        mevcut_kullanici, job_id,
    )

    async def generator():
        gonderilen = 0
        gonderilen_konsey = 0
        while True:
            if await request.is_disconnected():
                return

            adimlar = await r.lrange(f"job:{job_id}:adimlar", gonderilen, -1)
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            konsey = await r.lrange(f"job:{job_id}:konsey", gonderilen_konsey, -1)
            for k in konsey:
                yield {"event": "konsey", "data": k}
                gonderilen_konsey += 1

            durum = await r.hget(f"job:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Dava bulunamadı"}
                return
            if durum != "isleniyor":
                konsey = await r.lrange(f"job:{job_id}:konsey", gonderilen_konsey, -1)
                for k in konsey:
                    yield {"event": "konsey", "data": k}
                    gonderilen_konsey += 1
                yield {"event": "bitti", "data": durum}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())


@app.get("/api/dava/{job_id}/konsey")
async def dava_konsey(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Kaydedilmiş konsey tartışması mesajlarını dizi olarak döner."""
    r = request.app.state.redis
    job_kullanici = await r.hget(f"job:{job_id}", "kullanici")
    if job_kullanici is None:
        raise HTTPException(status_code=404, detail="Dava bulunamadı.")
    _sahiplik_dogrula(
        job_kullanici if isinstance(job_kullanici, str) else job_kullanici.decode(),
        kullanici, job_id,
    )
    ham = await r.lrange(f"job:{job_id}:konsey", 0, -1)
    mesajlar = []
    for x in ham:
        try:
            mesajlar.append(json.loads(x))
        except Exception:
            continue
    return mesajlar


@app.get("/api/dava/{job_id}")
async def dava_durumu(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Dava durumunu sorgular."""
    r = request.app.state.redis
    job = await _job_oku(r, job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"hata": "Dava bulunamadi."})
    _sahiplik_dogrula(job.get("kullanici"), kullanici, job_id)
    return job


# ── Admin: Kullanıcı Yönetimi ─────────────────────────────────────────────────

def _admin_gerektir(mevcut: str) -> None:
    """Çağıran kullanıcının DB'de is_admin=True olup olmadığını kontrol eder."""
    user = _db.get_user(mevcut)
    if not user or not user.get("is_admin"):
        raise HTTPException(403, "Yetkisiz.")


class KullaniciOlusturGirdi(BaseModel):
    username: str
    password: str
    email: str = ""
    tier: str = "stajyer"
    is_admin: bool = False


class TierGuncelleGirdi(BaseModel):
    tier: str


@app.post("/api/admin/kullanici", status_code=201)
def admin_kullanici_olustur(girdi: KullaniciOlusturGirdi, mevcut: str = Depends(require_auth)):
    """Yeni kullanıcı oluşturur. Yalnızca admin."""
    _admin_gerektir(mevcut)
    if girdi.tier not in _db.TIERS:
        raise HTTPException(400, f"Geçersiz tier. Geçerli değerler: {_db.TIERS}")
    try:
        u = _db.create_user(girdi.username, girdi.password, girdi.email, girdi.tier, girdi.is_admin)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return u


@app.patch("/api/admin/kullanici/{username}/tier")
def admin_tier_guncelle(username: str, girdi: TierGuncelleGirdi, mevcut: str = Depends(require_auth)):
    """Kullanıcı tier'ını günceller. Yalnızca admin."""
    _admin_gerektir(mevcut)
    if girdi.tier not in _db.TIERS:
        raise HTTPException(400, f"Geçersiz tier: {girdi.tier}")
    _db.update_user_tier(username, girdi.tier)
    return {"username": username, "tier": girdi.tier}


@app.post("/api/admin/kullanici/{username}/revoke")
async def admin_token_iptal(username: str, request: Request, mevcut: str = Depends(require_auth)):
    """Belirtilen kullanıcının tüm aktif token'larını geçersiz kılar. Yalnızca admin."""
    _admin_gerektir(mevcut)
    now = datetime.now(timezone.utc).timestamp()
    r = request.app.state.redis
    await r.set(f"bl:user:{username}", str(now), ex=BLACKLIST_TTL)
    logger.info("admin_revoke — hedef=%s, admin=%s, revoke_time=%.0f", username, mevcut, now)
    return {"mesaj": f"{username} kullanıcısının token'ları iptal edildi."}


class DavetKoduGirdi(BaseModel):
    adet: int = 1


@app.post("/api/admin/davet-kodu", status_code=201)
def admin_davet_kodu_uret(girdi: DavetKoduGirdi, mevcut: str = Depends(require_auth)):
    """Tek kullanımlık davet kodu üretir. Yalnızca admin."""
    _admin_gerektir(mevcut)
    kodlar = _db.davet_kodu_uret(girdi.adet, mevcut)
    return {"kodlar": kodlar}


@app.get("/api/admin/davet-kodlari")
def admin_davet_kodlari(mevcut: str = Depends(require_auth)):
    """Tüm davet kodlarını durumuyla listeler. Yalnızca admin."""
    _admin_gerektir(mevcut)
    return _db.davet_kodlari_listele()


@app.get("/api/kullanici/ben")
def kullanici_bilgisi(kullanici: str = Depends(require_auth)):
    """Giriş yapmış kullanıcının bilgilerini ve kullanım istatistiklerini döner."""
    user = _db.get_user(kullanici)
    if user is None:
        return {"username": kullanici, "email": "", "tier": "stajyer", "aylik_kullanim": 0, "aylik_limit": 5, "olusturma_tarihi": "", "is_admin": False}
    kullanim = _db.aylik_kullanim(kullanici)
    LIMITLER = {
        "stajyer": 5, "solo_pro": 150, "buro_standard": 300, "buro_pro": 9999, "deneme": 25
    }
    limit = LIMITLER.get(user["tier"], 5)
    return {
        "username": user["username"],
        "email": user["email"],
        "tier": user["tier"],
        "aylik_kullanim": kullanim,
        "aylik_limit": limit,
        "olusturma_tarihi": user.get("created_at", ""),
        "is_admin": user.get("is_admin", False),
    }


@app.get("/api/kullanici/gecmis")
def kullanici_gecmisi(kullanici: str = Depends(require_auth)):
    """Kullanıcının dava geçmişini döner (son 50)."""
    return {"gecmis": _db.kullanici_job_gecmisi(kullanici)}


# ── Paddle Webhook ────────────────────────────────────────────────────────────

@app.post("/api/paddle/webhook", status_code=200)
async def paddle_webhook(request: Request):
    """Paddle Billing webhook endpoint."""
    import paddle as _paddle
    raw_body = await request.body()
    signature = request.headers.get("Paddle-Signature", "")
    if not _paddle.verify_signature(raw_body, signature):
        raise HTTPException(status_code=400, detail="Geçersiz webhook imzası.")
    body = json.loads(raw_body)
    sonuc = _paddle.handle_event(body)
    return {"ok": True, "sonuc": sonuc}


# ---------------------------------------------------------------------------
# Pipeline API — yeni modüller (risk, analiz, simülasyon)
# ---------------------------------------------------------------------------

class PipelineGirdi(BaseModel):
    task_type: str      # "analiz" | "risk" | "simulasyon"
    prompt: str
    context: str = ""
    output_format: str = "markdown"  # "markdown" | "prose" | "json"


@app.post("/api/pipeline", status_code=202)
async def pipeline_baslat(
    girdi: PipelineGirdi,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    """Pipeline görevi kuyruğa alır, job_id döner."""
    job_id = str(uuid.uuid4())
    r = request.app.state.redis

    # İlk durumu hemen yaz (SSE bağlantısı job_id alınca başlayabilir)
    await r.hset(
        f"pipe:{job_id}",
        mapping={
            "durum": "isleniyor",
            "task_type": girdi.task_type,
            "kullanici": kullanici,
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "sonuc": "", "hata": "",
        },
    )
    await r.expire(f"pipe:{job_id}", JOB_TTL_HATA)  # işlenirken — başarı/hata gelince güncellenir

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job(
        "run_pipeline_task",
        job_id,
        girdi.task_type,
        girdi.prompt,
        girdi.context,
        kullanici,
        girdi.output_format,
    )
    return {"job_id": job_id, "durum": "isleniyor"}


@app.get("/api/pipeline/{job_id}/events")
async def pipeline_events(
    job_id: str,
    request: Request,
    token: Optional[str] = None,
):
    """SSE — pipe:{job_id}:adimlar listesini dinler."""
    raw_token = token
    if raw_token is None:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header[7:]
    if raw_token is None:
        raise HTTPException(status_code=401, detail="Yetkilendirme gerekli.")
    _token_info = verify_token_tier(raw_token)
    _pipe_user = _token_info["sub"]
    r = request.app.state.redis
    await check_blacklist(_pipe_user, _token_info["iat"], r)

    async def generator():
        gonderilen = 0
        while True:
            if await request.is_disconnected():
                return

            adimlar = await r.lrange(f"pipe:{job_id}:adimlar", gonderilen, -1)
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            durum = await r.hget(f"pipe:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Görev bulunamadı"}
                return
            if durum != "isleniyor":
                yield {"event": "bitti", "data": durum}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())


@app.get("/api/pipeline/{job_id}")
async def pipeline_sonuc(
    job_id: str,
    request: Request,
    _: str = Depends(require_auth),
):
    """Pipeline görev sonucunu döner."""
    r = request.app.state.redis
    data = await r.hgetall(f"pipe:{job_id}")
    if not data:
        return JSONResponse(status_code=404, content={"hata": "Görev bulunamadı."})
    return {
        "job_id":    job_id,
        "durum":     data.get("durum", ""),
        "task_type": data.get("task_type", ""),
        "sonuc":     data.get("sonuc", ""),
        "reasoning": data.get("reasoning", ""),
        "model":     data.get("model", ""),
        "duration_total": data.get("duration_total", ""),
        "hata":      data.get("hata", ""),
        "bitis":     data.get("bitis", ""),
    }


@app.get("/health")
async def health(request: Request):
    """Sunucu ve Redis sağlık kontrolü."""
    try:
        r = request.app.state.redis
        await r.ping()
        return {"durum": "ok", "redis": "ok"}
    except Exception as e:
        return JSONResponse(status_code=503, content={"durum": "hata", "redis": str(e)})


@app.post("/api/ictihat/ara")
def ictihat_ara(girdi: IctihatAramaGirdi, _: str = Depends(require_auth)):
    """Yargıtay içtihat araması — serbest metin veya esas/karar numarasıyla."""
    if not ICTIHAT_MEVCUT:
        raise HTTPException(status_code=503, detail="İçtihat modülü yüklü değil.")

    kwargs: dict = {
        "sorgu": girdi.sorgu,
        "daire": girdi.daire,
        "baslangic_tarihi": girdi.tarih_baslangic,
        "bitis_tarihi": girdi.tarih_bitis,
        "sayfa_boyutu": min(girdi.sayfa_boyutu, 10),
        "sikilastirma": False,
    }

    if girdi.esas_no:
        yil, ilk, son = _no_ayristir(girdi.esas_no)
        if yil:
            kwargs["esas_yil"] = yil
            kwargs["esas_ilk_sira"] = ilk
            if son:
                kwargs["esas_son_sira"] = son

    if girdi.karar_no:
        yil, ilk, son = _no_ayristir(girdi.karar_no)
        if yil:
            kwargs["karar_yil"] = yil
            kwargs["karar_ilk_sira"] = ilk
            if son:
                kwargs["karar_son_sira"] = son

    rapor = emsal_getir(**kwargs)

    # Büyük alanları (slack_blocks, notion_blocks) kırp; maddeler karar metninden çıkarılır
    kararlar = []
    for k in rapor.get("kararlar", []):
        tam_metin = k.get("karar_metni_anonim", "") or ""
        kararlar.append({
            "esas_no":       k.get("esas_no", ""),
            "karar_no":      k.get("karar_no", ""),
            "daire":         k.get("daire", ""),
            "karar_tarihi":  k.get("karar_tarihi", ""),
            "ozet":          k.get("ozet", ""),
            "orijinal_link": k.get("orijinal_link", ""),
            "maddeler":      _madde_cikar(tam_metin),
        })

    return {
        "ok":          rapor.get("ok", False),
        "hata":        rapor.get("hata"),
        "kayit_sayisi": rapor.get("kayit_sayisi", 0),
        "kararlar":    kararlar,
    }


class GecerlilikGirdi(BaseModel):
    esas_no:  str
    karar_no: str
    daire:    str = ""


_BOZMA_RE     = re.compile(r'\bBOZULMASINA\b', re.IGNORECASE)
_ONAMA_RE     = re.compile(r'\bONANMASINA\b',  re.IGNORECASE)
_KISMI_RE     = re.compile(r'\bKISMEN\s+BOZULMASINA\b', re.IGNORECASE)


def _karar_ozetle(k: dict) -> dict:
    return {
        "esas_no":      k.get("esas_no", ""),
        "karar_no":     k.get("karar_no", ""),
        "daire":        k.get("daire", ""),
        "karar_tarihi": k.get("karar_tarihi", ""),
        "ozet":         k.get("ozet", ""),
        "orijinal_link": k.get("orijinal_link", ""),
    }


@app.post("/api/ictihat/gecerlilik")
def ictihat_gecerlilik(girdi: GecerlilikGirdi, _: str = Depends(require_auth)):
    """Kararın HGK/CGK tarafından incelenip incelenmediğini ve sonucunu döner."""
    if not ICTIHAT_MEVCUT:
        raise HTTPException(status_code=503, detail="İçtihat modülü yüklü değil.")

    esas_yil, esas_sira, _ = _no_ayristir(girdi.esas_no)
    if not esas_yil:
        return {"durum": "bilinmiyor", "aciklama": "Esas no parse edilemedi.", "kaynak": None}

    # Hangi Genel Kurul? Ceza dairesi → CGK, diğerleri → HGK
    hgk_daire = (
        "Ceza Genel Kurulu"
        if "ceza" in girdi.daire.lower()
        else "Hukuk Genel Kurulu"
    )

    # 1. Aşama: HGK/CGK'da bu kararın esas nosunu ara
    rapor = emsal_getir(
        sorgu=girdi.esas_no,
        daire=hgk_daire,
        esas_yil=esas_yil,
        sayfa_boyutu=5,
        sikilastirma=False,
    )

    # 2. Aşama: Sonuç yoksa aynı dairede daha geniş ara (içtihat değişikliği)
    if not rapor["ok"] or rapor["kayit_sayisi"] == 0:
        rapor = emsal_getir(
            sorgu=girdi.esas_no,
            sayfa_boyutu=5,
            sikilastirma=False,
        )

    if not rapor["ok"] or rapor["kayit_sayisi"] == 0:
        return {"durum": "bilinmiyor", "aciklama": "İnceleme kararı bulunamadı.", "kaynak": None}

    for karar in rapor["kararlar"]:
        # Bulunan karar zaten kendisi değilse incele
        if karar.get("esas_no") == girdi.esas_no and karar.get("karar_no") == girdi.karar_no:
            continue
        metin = (karar.get("karar_metni_anonim") or "").upper()
        if _KISMI_RE.search(metin):
            return {"durum": "kismi_bozma", "aciklama": "Kısmen bozuldu.",  "kaynak": _karar_ozetle(karar)}
        if _BOZMA_RE.search(metin):
            return {"durum": "bozuldu",     "aciklama": "Bozuldu.",          "kaynak": _karar_ozetle(karar)}
        if _ONAMA_RE.search(metin):
            return {"durum": "onandi",      "aciklama": "Onandı.",           "kaynak": _karar_ozetle(karar)}

    return {"durum": "bilinmiyor", "aciklama": "Sonuç tespit edilemedi.", "kaynak": None}


class DogrulamaGirdi(BaseModel):
    esas_no: str               # "2024/12345" formatında
    daire:   str = ""


@app.post("/api/ictihat/dogrula")
def ictihat_dogrula(girdi: DogrulamaGirdi, _: str = Depends(require_auth)):
    """İçtihat referansını yargi-mcp'de doğrular; halüsinasyon tespiti için."""
    if not ICTIHAT_MEVCUT:
        raise HTTPException(status_code=503, detail="İçtihat modülü yüklü değil.")

    yil, sira, _ = _no_ayristir(girdi.esas_no)
    if not yil or not sira:
        return {"bulundu": False, "karar": None, "aciklama": "Esas no parse edilemedi."}

    rapor = emsal_getir(
        sorgu="",
        daire=girdi.daire or None,
        esas_yil=yil,
        esas_ilk_sira=sira,
        esas_son_sira=sira,
        sayfa_boyutu=3,
        sikilastirma=False,
    )

    if rapor["ok"] and rapor["kayit_sayisi"] > 0:
        return {"bulundu": True,  "karar": _karar_ozetle(rapor["kararlar"][0]), "aciklama": "Karar doğrulandı."}
    return {"bulundu": False, "karar": None, "aciklama": "Karar bulunamadı — olası halüsinasyon."}


# ── A8: Hukuki Asistan — Çoklu Tur Bağlamsal Muhakeme ─────────────────────────

_ASISTAN_SISTEM = """Sen Jussi'nin Hukuki Asistanısın — Türk hukuku konusunda uzman bir yapay zeka.
Görevin:
- Avukatın sorduğu hukuki soruları net ve kaynaklı biçimde yanıtlamak
- İlgili kanun maddelerini (TMK m.X, TBK m.X gibi) doğrudan anmak
- Yargıtay kararlarına atıfta bulunurken esas numarasını belirtmek (E: YYYY/NNN formatında)
- Önceki mesajlardaki bağlamı koruyarak zincirli diyalog yürütmek
- Yanıtları Türkçe ve hukuki üslupta sunmak
- Kesin bilmediğin durumlarda bunu belirtmek, uydurma yapmamak

Önemli: Bu yanıtlar hukuki tavsiye değil, bilgilendirme amaçlıdır."""


class SohbetMesaj(BaseModel):
    rol:    str   # "user" | "assistant"
    icerik: str


class SohbetGirdi(BaseModel):
    mesajlar: list[SohbetMesaj]


@app.post("/api/asistan/sohbet")
def asistan_sohbet(girdi: SohbetGirdi, _: str = Depends(require_auth)):
    """Çoklu tur hukuki sohbet — mesaj geçmişiyle bağlamsal muhakeme."""
    import litellm

    messages = [{"role": "system", "content": _ASISTAN_SISTEM}]
    for m in girdi.mesajlar:
        rol = "user" if m.rol == "user" else "assistant"
        messages.append({"role": rol, "content": m.icerik})

    try:
        resp = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=messages,
            temperature=0.3,
            max_tokens=2048,
        )
        cevap = resp.choices[0].message.content or ""
    except Exception:
        logger.exception("LLM hatası: ictihat/sohbet endpoint")
        raise HTTPException(status_code=502, detail="Yapay zeka servisi geçici olarak kullanılamıyor.")

    return {"cevap": cevap}


# ── E38: Toplu UYAP Evrak Sorgulama ───────────────────────────────────────────

class TopluSorguGirdi(BaseModel):
    esas_numaralari: list[str]   # ["2024/1234", "2023/5678", ...]
    daire: Optional[str] = None


@app.post("/api/ictihat/toplu")
async def ictihat_toplu_basla(
    girdi: TopluSorguGirdi,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    """Birden fazla esas numarası için toplu Yargıtay sorgusu başlatır."""
    if not ICTIHAT_MEVCUT:
        raise HTTPException(status_code=503, detail="İçtihat modülü yüklü değil.")

    esas_numaralari = [n.strip() for n in girdi.esas_numaralari if n.strip()]
    if not esas_numaralari:
        raise HTTPException(status_code=400, detail="En az bir esas numarası gerekli.")
    if len(esas_numaralari) > 50:
        raise HTTPException(status_code=400, detail="Tek sorguda en fazla 50 esas numarası girilebilir.")

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(
        f"toplu:{job_id}",
        mapping={
            "durum": "isleniyor",
            "kullanici": kullanici,
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "bitis": "",
            "toplam": len(esas_numaralari),
            "tamamlanan": "0",
            "sonuclar": "[]",
            "hata": "",
        },
    )
    await r.expire(f"toplu:{job_id}", JOB_TTL_HATA)

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job(
        "process_toplu_sorgu", job_id, esas_numaralari, girdi.daire
    )

    return {"job_id": job_id, "toplam": len(esas_numaralari), "durum": "isleniyor"}


@app.get("/api/ictihat/toplu/{job_id}")
async def ictihat_toplu_durum(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Toplu sorgu işinin durumunu ve (tamamlandıysa) sonuçları döner."""
    r = request.app.state.redis
    job = await r.hgetall(f"toplu:{job_id}")
    if not job:
        raise HTTPException(status_code=404, detail="Sorgu bulunamadı.")
    _sahiplik_dogrula(job.get("kullanici"), kullanici, job_id)

    sonuclar = []
    try:
        sonuclar = json.loads(job.get("sonuclar", "[]"))
    except (json.JSONDecodeError, TypeError):
        pass

    return {
        "durum":      job.get("durum", "bilinmiyor"),
        "toplam":     int(job.get("toplam", 0)),
        "tamamlanan": int(job.get("tamamlanan", 0)),
        "sonuclar":   sonuclar,
        "hata":       job.get("hata", ""),
    }


@app.get("/api/ictihat/toplu/{job_id}/events")
async def ictihat_toplu_events(
    job_id: str, request: Request, token: Optional[str] = None
):
    """SSE — toplu sorgu ilerlemesini gerçek zamanlı aktarır."""
    raw_token = token
    if raw_token is None:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header[7:]
    if raw_token is None:
        raise HTTPException(status_code=401, detail="Yetkilendirme gerekli.")
    _token_info = verify_token_tier(raw_token)
    mevcut_kullanici = _token_info["sub"]
    r = request.app.state.redis
    await check_blacklist(mevcut_kullanici, _token_info["iat"], r)

    job_kullanici = await r.hget(f"toplu:{job_id}", "kullanici")
    if job_kullanici is None:
        raise HTTPException(status_code=404, detail="Sorgu bulunamadı.")
    _sahiplik_dogrula(
        job_kullanici if isinstance(job_kullanici, str) else job_kullanici.decode(),
        mevcut_kullanici, job_id,
    )

    async def generator():
        gonderilen = 0
        while True:
            if await request.is_disconnected():
                return

            adimlar = await r.lrange(f"toplu:{job_id}:adimlar", gonderilen, -1)
            for adim in adimlar:
                yield {"event": "adim", "data": adim}
                gonderilen += 1

            durum = await r.hget(f"toplu:{job_id}", "durum")
            if durum is None:
                yield {"event": "hata", "data": "Sorgu bulunamadı"}
                return
            if durum != "isleniyor":
                tamamlanan = await r.hget(f"toplu:{job_id}", "tamamlanan")
                toplam     = await r.hget(f"toplu:{job_id}", "toplam")
                yield {"event": "bitti", "data": json.dumps({"durum": durum, "tamamlanan": tamamlanan, "toplam": toplam})}
                return

            await asyncio.sleep(1)

    return EventSourceResponse(generator())


@app.get("/api/ictihat/toplu/{job_id}/csv")
def ictihat_toplu_csv(job_id: str, request: Request, kullanici: str = Depends(require_auth)):
    """Toplu sorgu sonuçlarını CSV olarak indirir."""
    r = request.app.state.redis_sync
    job = r.hgetall(f"toplu:{job_id}")
    if not job:
        raise HTTPException(status_code=404, detail="Sorgu bulunamadı.")
    _sahiplik_dogrula(job.get("kullanici"), kullanici, job_id)
    if job.get("durum") != "tamamlandi":
        raise HTTPException(status_code=409, detail="Sorgu henüz tamamlanmadı.")

    try:
        sonuclar = json.loads(job.get("sonuclar", "[]"))
    except (json.JSONDecodeError, TypeError):
        sonuclar = []

    import csv as _csv
    output = io.StringIO()
    yazar = _csv.DictWriter(
        output,
        fieldnames=["esas_no", "karar_no", "daire", "karar_tarihi", "ozet", "orijinal_link", "hata"],
    )
    yazar.writeheader()
    for satir in sonuclar:
        yazar.writerow({
            "esas_no":       satir.get("esas_no", ""),
            "karar_no":      satir.get("karar_no", ""),
            "daire":         satir.get("daire", ""),
            "karar_tarihi":  satir.get("karar_tarihi", ""),
            "ozet":          satir.get("ozet", "")[:200],
            "orijinal_link": satir.get("orijinal_link", ""),
            "hata":          satir.get("hata", ""),
        })

    csv_bytes = output.getvalue().encode("utf-8-sig")  # BOM — Excel uyumu
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8-sig",
        headers={"Content-Disposition": f"attachment; filename=toplu-sorgu-{job_id[:8]}.csv"},
    )


# ── B9: Koleksiyonlar (Klasörleme) + Manuel Not ────────────────────────────────

class KoleksiyonOlusturGirdi(BaseModel):
    ad: str

class KararEkleGirdi(BaseModel):
    esas_no:  str = ""
    karar_no: str = ""
    daire:    str = ""
    tarih:    str = ""
    ozet:     str = ""
    link:     str = ""

class NotGuncelleGirdi(BaseModel):
    not_metni: str


@app.get("/api/koleksiyonlar")
def koleksiyonlari_listele_ep(kullanici: str = Depends(require_auth)):
    return {"koleksiyonlar": _kdb.koleksiyonlari_listele(kullanici)}


@app.post("/api/koleksiyonlar")
def koleksiyon_olustur_ep(girdi: KoleksiyonOlusturGirdi, kullanici: str = Depends(require_auth)):
    ad = girdi.ad.strip()
    if not ad:
        raise HTTPException(400, "Koleksiyon adı boş olamaz.")
    return _kdb.koleksiyon_olustur(kullanici, ad)


@app.get("/api/koleksiyonlar/{koleksiyon_id}")
def koleksiyon_getir_ep(koleksiyon_id: str, kullanici: str = Depends(require_auth)):
    k = _kdb.koleksiyon_getir(koleksiyon_id, kullanici)
    if not k:
        raise HTTPException(404, "Koleksiyon bulunamadı.")
    return k


@app.delete("/api/koleksiyonlar/{koleksiyon_id}")
def koleksiyon_sil_ep(koleksiyon_id: str, kullanici: str = Depends(require_auth)):
    if not _kdb.koleksiyon_sil(koleksiyon_id, kullanici):
        raise HTTPException(404, "Koleksiyon bulunamadı.")
    return {"tamam": True}


@app.post("/api/koleksiyonlar/{koleksiyon_id}/karar")
def koleksiyona_karar_ekle_ep(
    koleksiyon_id: str,
    girdi: KararEkleGirdi,
    kullanici: str = Depends(require_auth),
):
    if not _kdb.koleksiyon_getir(koleksiyon_id, kullanici):
        raise HTTPException(404, "Koleksiyon bulunamadı.")
    return _kdb.karar_ekle(
        koleksiyon_id, kullanici,
        girdi.esas_no, girdi.karar_no, girdi.daire,
        girdi.tarih, girdi.ozet, girdi.link,
    )


@app.delete("/api/koleksiyonlar/{koleksiyon_id}/karar/{karar_id}")
def koleksiyondan_karar_sil_ep(
    koleksiyon_id: str,
    karar_id: str,
    kullanici: str = Depends(require_auth),
):
    if not _kdb.karar_sil(karar_id, kullanici):
        raise HTTPException(404, "Karar bulunamadı.")
    return {"tamam": True}


@app.patch("/api/koleksiyonlar/{koleksiyon_id}/karar/{karar_id}/not")
def karar_not_guncelle_ep(
    koleksiyon_id: str,
    karar_id: str,
    girdi: NotGuncelleGirdi,
    kullanici: str = Depends(require_auth),
):
    if not _kdb.not_guncelle(karar_id, kullanici, girdi.not_metni):
        raise HTTPException(404, "Karar bulunamadı.")
    return {"tamam": True}


# ── B10: Dava Kasası (Workspace / Vault) ──────────────────────────────────────

class DavaOlusturGirdi(BaseModel):
    ad:       str
    aciklama: str = ""


@app.get("/api/kasam")
def kasam_listele(kullanici: str = Depends(require_auth)):
    return {"davalar": _dkdb.davalari_listele(kullanici)}


@app.post("/api/kasam")
def kasam_dava_olustur(girdi: DavaOlusturGirdi, kullanici: str = Depends(require_auth)):
    ad = girdi.ad.strip()
    if not ad:
        raise HTTPException(400, "Dava adı boş olamaz.")
    return _dkdb.dava_olustur(kullanici, ad, girdi.aciklama.strip())


@app.get("/api/kasam/{dava_id}")
def kasam_dava_getir(dava_id: str, kullanici: str = Depends(require_auth)):
    d = _dkdb.dava_getir(dava_id, kullanici)
    if not d:
        raise HTTPException(404, "Dava bulunamadı.")
    return d


@app.delete("/api/kasam/{dava_id}")
def kasam_dava_sil(dava_id: str, kullanici: str = Depends(require_auth)):
    yollar = _dkdb.dava_belge_yollari(dava_id, kullanici)
    if not _dkdb.dava_sil(dava_id, kullanici):
        raise HTTPException(404, "Dava bulunamadı.")
    for yol in yollar:
        try:
            pathlib.Path(yol).unlink(missing_ok=True)
        except Exception:
            pass
    return {"tamam": True}


@app.post("/api/kasam/{dava_id}/belge")
async def kasam_belge_yukle(
    dava_id:  str,
    dosya:    UploadFile = File(...),
    kullanici: str = Depends(require_auth),
):
    if not _dkdb.dava_getir(dava_id, kullanici):
        raise HTTPException(404, "Dava bulunamadı.")

    dosya_adi = dosya.filename or "belge.pdf"
    if not dosya_adi.lower().endswith(".pdf"):
        raise HTTPException(400, "Yalnızca PDF dosyaları kabul edilir.")

    dava_dir = _UPLOADS / _guvenli_adi(kullanici) / _guvenli_adi(dava_id)
    dava_dir.mkdir(parents=True, exist_ok=True)

    belge_uuid = str(uuid.uuid4())
    dosya_yolu = str(dava_dir / f"{belge_uuid}.pdf")

    icerik = await dosya.read()
    if len(icerik) > _PDF_MAX_BYTES:
        raise HTTPException(413, "PDF dosyası 50MB sınırını aşıyor.")
    with open(dosya_yolu, "wb") as f:
        f.write(icerik)

    return _dkdb.belge_ekle(dava_id, kullanici, dosya_adi, dosya_yolu, len(icerik))


@app.get("/api/kasam/{dava_id}/belge/{belge_id}")
def kasam_belge_indir(dava_id: str, belge_id: str, kullanici: str = Depends(require_auth)):
    d = _dkdb.dava_getir(dava_id, kullanici)
    if not d:
        raise HTTPException(404, "Dava bulunamadı.")
    belge = next((b for b in d["belgeler"] if b["id"] == belge_id), None)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")
    p = pathlib.Path(belge["dosya_yolu"])
    if not p.exists():
        raise HTTPException(404, "Dosya sunucuda bulunamadı.")
    return FileResponse(str(p), filename=belge["dosya_adi"], media_type="application/pdf")


@app.delete("/api/kasam/{dava_id}/belge/{belge_id}")
def kasam_belge_sil(dava_id: str, belge_id: str, kullanici: str = Depends(require_auth)):
    yol = _dkdb.belge_sil(belge_id, kullanici)
    if yol is None:
        raise HTTPException(404, "Belge bulunamadı.")
    try:
        pathlib.Path(yol).unlink(missing_ok=True)
    except Exception:
        logger.warning("Belge dosyası silinemedi: yol=%s", yol, exc_info=True)
    return {"tamam": True}


# ── E35: UYAP Chrome Extension — Aktar ────────────────────────────────────

class UyapMeta(BaseModel):
    esas_no:     str = ""
    mahkeme:     str = ""
    davaci:      str = ""
    davali:      str = ""
    dava_turu:   str = ""
    durusma_tar: str = ""


@app.post("/api/kasam/uyap-aktar")
async def uyap_aktar(
    meta: str = Form(...),
    belgeler: list[UploadFile] = File(default=[]),
    kullanici: str = Depends(require_auth),
):
    """UYAP Chrome Extension'dan gelen dava meta + PDF'leri kasaya ekler."""
    from moduller.dava_kasasi import belge_rag

    try:
        meta_dict = json.loads(meta)
    except json.JSONDecodeError:
        raise HTTPException(400, "meta geçerli bir JSON string olmalı.")

    validated = UyapMeta(**meta_dict)

    # KVKK ikinci geçiş — extension zaten anonimize etti, backend güvenlik katmanı
    validated.davaci      = _kvkk.anonimize(validated.davaci)
    validated.davali      = _kvkk.anonimize(validated.davali)

    kasa_adi = _kvkk.anonimize(
        validated.esas_no or validated.mahkeme or "UYAP Davası"
    )
    aciklama = (
        f"Mahkeme: {validated.mahkeme} | Tür: {validated.dava_turu}"
    ).strip(" |")

    kasa = _dkdb.dava_olustur(kullanici, kasa_adi, aciklama)
    dava_id = kasa["id"]

    dava_dir = _UPLOADS / _guvenli_adi(kullanici) / _guvenli_adi(dava_id)
    dava_dir.mkdir(parents=True, exist_ok=True)

    belge_sayisi = 0
    for dosya in belgeler:
        if not dosya.filename:
            continue
        dosya_adi = dosya.filename
        if not dosya_adi.lower().endswith(".pdf"):
            continue

        belge_uuid = str(uuid.uuid4())
        dosya_yolu = str(dava_dir / f"{belge_uuid}.pdf")
        icerik = await dosya.read()
        if len(icerik) > _PDF_MAX_BYTES:
            continue  # tek bir aşırı büyük dosyayı atla, diğerlerine devam et
        with open(dosya_yolu, "wb") as f:
            f.write(icerik)

        belge = _dkdb.belge_ekle(dava_id, kullanici, dosya_adi, dosya_yolu, len(icerik))
        try:
            belge_rag.belge_indeksle(belge["id"], dosya_yolu)
        except Exception:
            pass

        belge_sayisi += 1

    return {
        "kasa_id": dava_id,
        "kasa_url": f"/api/kasam/{dava_id}",
        "belgeler": belge_sayisi,
        "durum": "isleniyor",
    }


# ── B11: Kendi Dosyanla Soru-Cevap (RAG) ──────────────────────────────────────

class BelgeSoruGirdi(BaseModel):
    soru:     str
    mesajlar: list[SohbetMesaj] = []   # geçmiş turlar


@app.post("/api/kasam/{dava_id}/belge/{belge_id}/indeksle")
def belge_indeksle_ep(dava_id: str, belge_id: str, kullanici: str = Depends(require_auth)):
    """PDF'i ChromaDB'ye indeksler (CPU-ağırlıklı, thread pool'da çalışır)."""
    from moduller.dava_kasasi import belge_rag

    d = _dkdb.dava_getir(dava_id, kullanici)
    if not d:
        raise HTTPException(404, "Dava bulunamadı.")
    belge = next((b for b in d["belgeler"] if b["id"] == belge_id), None)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")
    try:
        chunk_sayisi = belge_rag.belge_indeksle(belge_id, belge["dosya_yolu"])
        return {"tamam": True, "chunk_sayisi": chunk_sayisi}
    except Exception as e:
        raise HTTPException(500, f"İndeksleme hatası: {e}")


@app.get("/api/kasam/{dava_id}/belge/{belge_id}/indeks_durum")
def belge_indeks_durum(dava_id: str, belge_id: str, kullanici: str = Depends(require_auth)):
    """Belgenin indekslenip indekslenmediğini döner."""
    from moduller.dava_kasasi import belge_rag

    return {"indeksli": belge_rag.belge_indeksli_mi(belge_id)}


@app.post("/api/kasam/{dava_id}/belge/{belge_id}/soru")
def belge_soru_ep(
    dava_id:  str,
    belge_id: str,
    girdi:    BelgeSoruGirdi,
    kullanici: str = Depends(require_auth),
):
    """RAG tabanlı belge soru-cevap — ilgili chunk'ları bağlam olarak LLM'e verir."""
    import litellm
    from moduller.dava_kasasi import belge_rag

    d = _dkdb.dava_getir(dava_id, kullanici)
    if not d:
        raise HTTPException(404, "Dava bulunamadı.")
    belge = next((b for b in d["belgeler"] if b["id"] == belge_id), None)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")

    parcalar = belge_rag.belge_sorgula(belge_id, girdi.soru, top_k=5)
    if not parcalar:
        raise HTTPException(422, "Belge henüz indekslenmemiş veya ilgili içerik bulunamadı.")

    baglam = "\n\n---\n\n".join(parcalar)

    sistem = f"""Sen hukuki bir belge analisti. Sana verilen belge parçalarına dayanarak soruları yanıtla.
Belge: {belge['dosya_adi']}

Belge içeriği (ilgili bölümler):
{baglam}

Kurallar:
- Yalnızca verilen belge içeriğine dayan; tahmin veya ekleme yapma.
- Belgede olmayan bilgiyi "Belgede bu bilgi bulunmuyor." diyerek belirt.
- Yanıtları Türkçe, net ve hukuki üslupta sun.
- İlgili kanun maddelerini (TMK m.X gibi) metin varsa aktar."""

    messages = [{"role": "system", "content": sistem}]
    for m in girdi.mesajlar:
        messages.append({"role": "user" if m.rol == "user" else "assistant", "content": m.icerik})
    messages.append({"role": "user", "content": girdi.soru})

    try:
        resp = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=messages,
            temperature=0.2,
            max_tokens=1024,
        )
        cevap = resp.choices[0].message.content or ""
    except Exception:
        logger.exception("LLM hatası: kasam/sohbet endpoint")
        raise HTTPException(502, "Yapay zeka servisi geçici olarak kullanılamıyor.")

    return {"cevap": cevap, "kaynak_parca_sayisi": len(parcalar)}


# ── B12: Tablo Bazlı Analiz ve Veri Çıkarımı ──────────────────────────────────

_ANALIZ_SISTEM = """Sen hukuki risk analisti. Verilen belgeyi analiz et ve risk/tutarsızlık tablosu oluştur.

SADECE aşağıdaki JSON formatında yanıt ver, başka hiçbir metin ekleme:
[
  {
    "id": 1,
    "konu": "Risk konusu başlığı",
    "risk_seviyesi": "yüksek",
    "aciklama": "Risk açıklaması (2-3 cümle)",
    "oneri": "Yapılması önerilen eylem"
  }
]

risk_seviyesi yalnızca şu değerlerden biri olabilir: "yüksek", "orta", "düşük"
- yüksek: Doğrudan hukuki sorumluluk veya maddi kayıp riski
- orta: Tek taraflı veya belirsiz, dikkat gerektiren maddeler
- düşük: İzlenecek veya netleştirilecek küçük sorunlar

5 ile 15 arasında madde döndür. Sadece geçerli JSON dizisi yaz."""


@app.post("/api/kasam/{dava_id}/belge/{belge_id}/analiz")
def belge_analiz_ep(dava_id: str, belge_id: str, kullanici: str = Depends(require_auth)):
    """PDF'den risk/tutarsızlık tablosu üretir (JSON dizisi)."""
    import json as _json
    import litellm
    from moduller.dava_kasasi import belge_rag

    d = _dkdb.dava_getir(dava_id, kullanici)
    if not d:
        raise HTTPException(404, "Dava bulunamadı.")
    belge = next((b for b in d["belgeler"] if b["id"] == belge_id), None)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")

    # Belge metnini al — önce ChromaDB, sonra doğrudan PDF
    if belge_rag.belge_indeksli_mi(belge_id):
        chunks = belge_rag.get_belge_chunks(belge_id, max_chunks=15)
        metin = "\n\n---\n\n".join(chunks)
    else:
        try:
            from pypdf import PdfReader
            reader = PdfReader(belge["dosya_yolu"])
            metin = "\n".join(p.extract_text() or "" for p in reader.pages)
            metin = metin[:10000]
        except Exception:
            logger.exception("PDF okuma hatası: belge=%s", belge.get("dosya_yolu"))
            raise HTTPException(500, "Belge okunamadı. Dosya bozuk veya şifreli olabilir.")

    messages = [
        {"role": "system", "content": _ANALIZ_SISTEM},
        {"role": "user", "content": f"Belge: {belge['dosya_adi']}\n\nİçerik:\n{metin}"},
    ]

    try:
        resp = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=messages,
            temperature=0.1,
            max_tokens=2048,
        )
        cevap = (resp.choices[0].message.content or "").strip()
    except Exception:
        logger.exception("LLM hatası: belge tablo analiz endpoint")
        raise HTTPException(502, "Yapay zeka servisi geçici olarak kullanılamıyor.")

    # ```json ... ``` sarmalını temizle
    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        tablo = _json.loads(cevap)
        if not isinstance(tablo, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    return {"tablo": tablo, "belge_adi": belge["dosya_adi"]}


# ── B13: Otomatik Kronoloji ────────────────────────────────────────────────────

_KRONOLOJI_SISTEM = """Sen Türk hukuku konusunda uzman bir yapay zeka asistanısın.
Sana bir dava dosyasındaki belgelerin metni verilecek.
Belgelerdeki tarihli olayları (sözleşme, ihtarname, dava açma, ödeme, karar, tebligat tarihleri vb.) çıkar ve kronolojik zaman çizelgesi oluştur.

YALNIZCA aşağıdaki JSON dizisi formatında yanıt ver, başka hiçbir şey ekleme:
[
  {
    "tarih": "YYYY-MM-DD",
    "tarih_metin": "15 Mayıs 2023",
    "olay": "Olayın kısa açıklaması",
    "kaynak_belge": "belge.pdf",
    "onem": "yüksek"
  }
]

Önem seviyeleri: "yüksek" (sözleşme/ihtarname/dava/karar), "orta" (ödeme/bildirim), "düşük" (diğer).
Tarih tam bilinmiyorsa "tarih": "0000-00-00", "tarih_metin": "Tarih belirsiz" yaz."""


@app.post("/api/kasam/{dava_id}/kronoloji")
def dava_kronoloji(dava_id: str, kullanici: str = Depends(require_auth)):
    """B13: Dava belgelerinden LLM ile kronoloji çıkarır."""
    from belge_rag import get_belge_chunks, belge_indeksli_mi
    import litellm

    dava = _dkdb.dava_getir(dava_id, kullanici)
    if not dava:
        raise HTTPException(404, "Dava bulunamadı.")

    belgeler = dava.get("belgeler", [])
    if not belgeler:
        raise HTTPException(400, "Bu davada henüz belge yok.")

    parcalar: list[str] = []
    for b in belgeler:
        belge_id = b["id"]
        dosya_adi = b["dosya_adi"]
        if belge_indeksli_mi(belge_id):
            chunks = get_belge_chunks(belge_id, max_chunks=10)
            metin = "\n".join(chunks)
        else:
            try:
                from pypdf import PdfReader
                reader = PdfReader(b["dosya_yolu"])
                metin = "\n".join(p.extract_text() or "" for p in reader.pages)[:8000]
            except Exception:
                metin = ""
        if metin.strip():
            parcalar.append(f"=== {dosya_adi} ===\n{metin}")

    if not parcalar:
        raise HTTPException(400, "Belgelerden metin çıkarılamadı.")

    birlesik = "\n\n".join(parcalar)[:20000]

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _KRONOLOJI_SISTEM},
                {"role": "user", "content": f"Aşağıdaki dava belgelerinden kronoloji çıkar:\n\n{birlesik}"},
            ],
            temperature=0.1,
            max_tokens=2000,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        olaylar = _json.loads(cevap)
        if not isinstance(olaylar, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    olaylar.sort(key=lambda x: x.get("tarih", "9999"))
    return {"olaylar": olaylar, "dava_adi": dava["ad"]}


# ── B14: Çapraz Belge Karşılaştırma ────────────────────────────────────────────

class _KarsilastirmaGirdi(BaseModel):
    belge1_id: str
    belge2_id: str


_KARSILASTIRMA_SISTEM = """Sen Türk hukuku konusunda uzman bir yapay zeka asistanısın.
Sana aynı davayla ilgili iki belge metni verilecek.
İki belge arasındaki çelişkileri, tutarsızlıkları ve farklı ifadeleri tespit et.

YALNIZCA aşağıdaki JSON dizisi formatında yanıt ver, başka hiçbir şey ekleme:
[
  {
    "konu": "Tutarsızlığın konusu (örn: kusur oranı, tarih, taraf adı)",
    "belge1_ifade": "1. belgede geçen ifade veya değer",
    "belge2_ifade": "2. belgede geçen ifade veya değer",
    "tutarsizlik": "Çelişkinin hukuki önemi ve açıklaması",
    "onem": "yüksek"
  }
]

Önem seviyeleri: "yüksek" (dava sonucunu etkileyebilir), "orta" (dikkat edilmeli), "düşük" (küçük farklılık).
Gerçek çelişki yoksa boş dizi [] döndür."""


@app.post("/api/kasam/{dava_id}/karsilastir")
def belge_karsilastir(
    dava_id: str,
    girdi: _KarsilastirmaGirdi,
    kullanici: str = Depends(require_auth),
):
    """B14: İki belgeyi karşılaştırıp çelişkileri döner."""
    from belge_rag import get_belge_chunks, belge_indeksli_mi
    import litellm

    dava = _dkdb.dava_getir(dava_id, kullanici)
    if not dava:
        raise HTTPException(404, "Dava bulunamadı.")

    belgeler = {b["id"]: b for b in dava.get("belgeler", [])}
    b1 = belgeler.get(girdi.belge1_id)
    b2 = belgeler.get(girdi.belge2_id)
    if not b1 or not b2:
        raise HTTPException(404, "Belge bulunamadı.")
    if girdi.belge1_id == girdi.belge2_id:
        raise HTTPException(400, "Aynı belge iki kez seçilemez.")

    def _metin_al(b: dict) -> str:
        bid = b["id"]
        if belge_indeksli_mi(bid):
            return "\n".join(get_belge_chunks(bid, max_chunks=12))
        try:
            from pypdf import PdfReader
            reader = PdfReader(b["dosya_yolu"])
            return "\n".join(p.extract_text() or "" for p in reader.pages)[:8000]
        except Exception:
            return ""

    metin1 = _metin_al(b1)
    metin2 = _metin_al(b2)
    if not metin1.strip() or not metin2.strip():
        raise HTTPException(400, "Belgelerden metin çıkarılamadı.")

    prompt = (
        f"BELGE 1 — {b1['dosya_adi']}:\n{metin1[:9000]}\n\n"
        f"BELGE 2 — {b2['dosya_adi']}:\n{metin2[:9000]}"
    )

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _KARSILASTIRMA_SISTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=2000,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        tutarsizliklar = _json.loads(cevap)
        if not isinstance(tutarsizliklar, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    return {
        "tutarsizliklar": tutarsizliklar,
        "belge1_adi": b1["dosya_adi"],
        "belge2_adi": b2["dosya_adi"],
    }


# ── B15: Karşı Taraf Dilekçesi Analizi ─────────────────────────────────────────

_KARSITARAF_SISTEM = """Sen deneyimli bir Türk avukatısın. Müvekkilin aleyhine sunulmuş bir dilekçeyi veya belgeyi inceliyorsun.
Karşı tarafın dayandığı argümanların, içtihatların ve delillerin zayıf yönlerini tespit et.

YALNIZCA aşağıdaki JSON dizisi formatında yanıt ver, başka hiçbir şey ekleme:
[
  {
    "kategori": "Usul Hatası | Hukuki Argüman Zayıflığı | Delil Yetersizliği | İçtihat Zayıflığı | Strateji",
    "iddia": "Karşı tarafın dayandığı iddia veya argüman",
    "zayiflik": "Bu iddia veya argümanın zayıf yönü",
    "karsi_arguman": "Buna karşı kullanılabilecek argüman veya savunma",
    "onem": "yüksek"
  }
]

Önem seviyeleri: "yüksek" (davayı doğrudan etkiler), "orta" (önemli husus), "düşük" (küçük açık).
Sadece gerçek zayıflıkları listele — güçlü argümanları abartma."""


@app.post("/api/kasam/{dava_id}/belge/{belge_id}/karsitaraf")
def karsitaraf_analiz(
    dava_id: str,
    belge_id: str,
    kullanici: str = Depends(require_auth),
):
    """B15: Karşı taraf dilekçesinin zayıf noktalarını analiz eder."""
    from belge_rag import get_belge_chunks, belge_indeksli_mi
    import litellm

    dava = _dkdb.dava_getir(dava_id, kullanici)
    if not dava:
        raise HTTPException(404, "Dava bulunamadı.")

    belgeler = {b["id"]: b for b in dava.get("belgeler", [])}
    belge = belgeler.get(belge_id)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")

    if belge_indeksli_mi(belge_id):
        chunks = get_belge_chunks(belge_id, max_chunks=15)
        metin = "\n".join(chunks)
    else:
        try:
            from pypdf import PdfReader
            reader = PdfReader(belge["dosya_yolu"])
            metin = "\n".join(p.extract_text() or "" for p in reader.pages)[:12000]
        except Exception:
            metin = ""

    if not metin.strip():
        raise HTTPException(400, "Belgeden metin çıkarılamadı.")

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _KARSITARAF_SISTEM},
                {"role": "user", "content": f"Aşağıdaki karşı taraf belgesini analiz et:\n\n{metin[:12000]}"},
            ],
            temperature=0.15,
            max_tokens=2500,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        zayifliklar = _json.loads(cevap)
        if not isinstance(zayifliklar, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    return {"zayifliklar": zayifliklar, "belge_adi": belge["dosya_adi"]}


# ── C24: Karşı Taraf Sorgusu ve İtiraz Hazırlığı ───────────────────────────────

_SORGULAMA_SISTEM = """Sen deneyimli bir Türk dava avukatısın. Sana karşı tarafın dilekçesi veya belgesi verilecek.
İki ayrı bölüm hazırla:

1. SORGU SORULARI: Karşı taraf tanıklarını veya karşı tarafın kendisini sorgulamak için stratejik çapraz sorgulama soruları.
   Her ana iddia için en az 3 güçlü, kaçınılması güç soru hazırla.
2. İTİRAZ HAZIRLIGI: Duruşmada karşı tarafın yapması muhtemel itirazları öngör ve her birine hazır yanıt taslağı sun.

YALNIZCA aşağıdaki JSON formatında yanıt ver, başka hiçbir şey ekleme:
{
  "sorgu_gruplari": [
    {
      "iddia": "Karşı tarafın bu gruptaki ana iddiası (kısa başlık)",
      "sorular": ["Soru 1?", "Soru 2?", "Soru 3?"],
      "amac": "Bu sorularla ulaşılmak istenen stratejik sonuç"
    }
  ],
  "itirazlar": [
    {
      "olasi_itiraz": "Karşı tarafın muhtemel itirazı",
      "yanit_taslagi": "Bu itirazı etkisiz kılmak için kullanılacak yanıt",
      "dayanak": "Hukuki dayanak, içtihat veya strateji"
    }
  ]
}

Yalnızca belgedeki somut argümanlara dayalı sorular ve itirazlar üret — genel sorular yazma."""


@app.post("/api/kasam/{dava_id}/belge/{belge_id}/sorgulama")
def sorgulama_analiz(
    dava_id: str,
    belge_id: str,
    kullanici: str = Depends(require_auth),
):
    """C24: Karşı taraf belgesi → tanık sorgu soruları + itiraz yanıt taslakları."""
    from belge_rag import get_belge_chunks, belge_indeksli_mi
    import litellm

    dava = _dkdb.dava_getir(dava_id, kullanici)
    if not dava:
        raise HTTPException(404, "Dava bulunamadı.")

    belgeler = {b["id"]: b for b in dava.get("belgeler", [])}
    belge = belgeler.get(belge_id)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")

    if belge_indeksli_mi(belge_id):
        chunks = get_belge_chunks(belge_id, max_chunks=15)
        metin = "\n".join(chunks)
    else:
        try:
            from pypdf import PdfReader
            reader = PdfReader(belge["dosya_yolu"])
            metin = "\n".join(p.extract_text() or "" for p in reader.pages)[:12000]
        except Exception:
            metin = ""

    if not metin.strip():
        raise HTTPException(400, "Belgeden metin çıkarılamadı.")

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _SORGULAMA_SISTEM},
                {"role": "user", "content": f"Aşağıdaki karşı taraf belgesini analiz et:\n\n{metin[:12000]}"},
            ],
            temperature=0.15,
            max_tokens=3000,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        veri = _json.loads(cevap)
        if not isinstance(veri, dict):
            raise ValueError("dict değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    return {
        "sorgu_gruplari": veri.get("sorgu_gruplari", []),
        "itirazlar":      veri.get("itirazlar", []),
        "belge_adi":      belge["dosya_adi"],
    }


# ── C20: Sözleşme İnceleme ve Risk Analizi ─────────────────────────────────────

_SOZLESME_SISTEM = """Sen deneyimli bir Türk sözleşme hukukçususun. Sana bir sözleşme metni verilecek.
Taraflar açısından haksız, tek taraflı veya riskli maddeleri tespit et.

YALNIZCA aşağıdaki JSON dizisi formatında yanıt ver, başka hiçbir şey ekleme:
[
  {
    "madde_no": "Madde X / Paragraf",
    "risk_turu": "Cezai Şart | Belirsiz Hüküm | Tek Taraflı Hak | Fesih Riski | Ödeme Riski | Gizlilik Açığı | Diğer",
    "metin_parcasi": "Sözleşmedeki ilgili cümle veya hüküm",
    "risk_aciklama": "Neden riskli olduğunun açıklaması",
    "oneri": "Daha dengeli bir formülasyon veya çıkarılması önerisi",
    "risk_seviyesi": "yüksek"
  }
]

Risk seviyeleri: "yüksek" (hemen düzeltilmeli), "orta" (gözden geçirilmeli), "düşük" (bilgi için).
Dengeli ve adil olan hükümleri listeleme — yalnızca gerçek riskleri raporla."""


@app.post("/api/kasam/{dava_id}/belge/{belge_id}/sozlesme")
def sozlesme_analiz(
    dava_id: str,
    belge_id: str,
    kullanici: str = Depends(require_auth),
):
    """C20: Sözleşme metnini haksız/riskli maddeler açısından analiz eder."""
    from belge_rag import get_belge_chunks, belge_indeksli_mi
    import litellm

    dava = _dkdb.dava_getir(dava_id, kullanici)
    if not dava:
        raise HTTPException(404, "Dava bulunamadı.")

    belgeler = {b["id"]: b for b in dava.get("belgeler", [])}
    belge = belgeler.get(belge_id)
    if not belge:
        raise HTTPException(404, "Belge bulunamadı.")

    if belge_indeksli_mi(belge_id):
        chunks = get_belge_chunks(belge_id, max_chunks=15)
        metin = "\n".join(chunks)
    else:
        try:
            from pypdf import PdfReader
            reader = PdfReader(belge["dosya_yolu"])
            metin = "\n".join(p.extract_text() or "" for p in reader.pages)[:12000]
        except Exception:
            metin = ""

    if not metin.strip():
        raise HTTPException(400, "Belgeden metin çıkarılamadı.")

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _SOZLESME_SISTEM},
                {"role": "user", "content": f"Aşağıdaki sözleşmeyi analiz et:\n\n{metin[:12000]}"},
            ],
            temperature=0.1,
            max_tokens=2500,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        riskler = _json.loads(cevap)
        if not isinstance(riskler, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    return {"riskler": riskler, "belge_adi": belge["dosya_adi"]}


# ── C18+C19: Şablon & Sözleşme Üreticisi ──────────────────────────────────────

class _SablonGirdi(BaseModel):
    sablon_turu: str
    alanlar: dict


_SABLON_SISTEMLER: dict[str, str] = {
    "ihtarname": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak profesyonel, hukuki dil kullanan "
        "bir İHTARNAME taslağı yaz. Tarih, taraflar, konu ve talep bölümlerini eksiksiz içer. "
        "Sonunda noter onay şablonu için boşluk bırak."
    ),
    "kira_sozlesmesi": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak Türk Borçlar Kanunu'na uygun, "
        "dengeli ve eksiksiz bir KİRA SÖZLEŞMESİ taslağı yaz. "
        "Kira bedeli, ödeme tarihi, depozito, bakım yükümlülükleri, sözleşme süresi maddelerini ekle."
    ),
    "hizmet_sozlesmesi": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak TBK'ya uygun bir "
        "HİZMET SÖZLEŞMESİ taslağı yaz. Hizmet kapsamı, ücret, süre, gizlilik, fesih maddelerini ekle."
    ),
    "gizlilik_sozlesmesi": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak kapsamlı bir "
        "GİZLİLİK SÖZLEŞMESİ (NDA) taslağı yaz. Gizli bilgi tanımı, kullanım sınırlamaları, "
        "süre, ihlal yaptırımı maddelerini ekle."
    ),
    "is_sozlesmesi": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak İş Kanunu'na uygun "
        "bir İŞ SÖZLEŞMESİ taslağı yaz. Görev tanımı, ücret, çalışma saatleri, izin, "
        "fesih ve kıdem hükümleri bölümlerini ekle."
    ),
    "tazminat_dilekce": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak mahkemeye sunulmak üzere "
        "hukuki gerekçeli bir TAZMİNAT DİLEKÇESİ taslağı yaz. "
        "HMK'ya uygun başlık, taraflar, vakıalar, hukuki gerekçe ve talep sonuç bölümlerini içer."
    ),
    "genel_dilekce": (
        "Sen uzman bir Türk avukatısın. Aşağıdaki bilgilere dayanarak ilgili makama sunulmak üzere "
        "resmi ve açık bir DİLEKÇE taslağı yaz. Tarih, hitap, konu, açıklama ve imza bölümlerini içer."
    ),
}


@app.post("/api/sablon/uret")
def sablon_uret(girdi: _SablonGirdi, _: str = Depends(require_auth)):
    """C18+C19: Şablon türü + doldurulmuş alanlar → LLM ile belge üretir."""
    import litellm

    sistem = _SABLON_SISTEMLER.get(girdi.sablon_turu)
    if not sistem:
        raise HTTPException(400, f"Bilinmeyen şablon türü: {girdi.sablon_turu}")

    alan_metni = "\n".join(f"{k}: {v}" for k, v in girdi.alanlar.items() if str(v).strip())
    if not alan_metni:
        raise HTTPException(400, "En az bir alan doldurulmalıdır.")

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": sistem},
                {"role": "user", "content": f"Belge için bilgiler:\n\n{alan_metni}"},
            ],
            temperature=0.2,
            max_tokens=2500,
        )
        metin = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    return {"metin": metin, "sablon_turu": girdi.sablon_turu}


class YenidenYazGirdi(BaseModel):
    metin:   str   # seçili paragraf
    talimat: str   # dönüşüm talimatı


@app.post("/api/ai/yeniden-yaz")
def yeniden_yaz(girdi: YenidenYazGirdi, _: str = Depends(require_auth)):
    """C21: Seçili metni verilen talimata göre LLM ile yeniden yazar."""
    import litellm

    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")
    if not girdi.talimat.strip():
        raise HTTPException(400, "Talimat boş olamaz.")

    sistem = (
        "Sen bir Türk hukuk asistanısın. "
        "Kullanıcının verdiği hukuki metni, istenen talimat doğrultusunda yeniden yaz. "
        "Yalnızca yeniden yazılmış metni döndür; açıklama, başlık veya tırnak işareti ekleme."
    )
    kullanici = f"Talimat: {girdi.talimat.strip()}\n\nMetin:\n{girdi.metin.strip()}"

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": sistem},
                {"role": "user",   "content": kullanici},
            ],
            temperature=0.3,
            max_tokens=2000,
        )
        yeni = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    return {"yeni_metin": yeni}


# ── C23: Modüler Ajan Akışları ──────────────────────────────────────────────────

class ModularMetinGirdi(BaseModel):
    metin: str


_ANTI_HAKIM_SISTEM = """\
Sen Türk yargısında Devil's Advocate Hakimsin. Verilen hukuki metni/taslağı eleştirel bir gözle incele.
En zayıf hukuki noktaları tespit et; her biri için somut iyileştirme önerisi sun.

YALNIZCA şu JSON formatında yanıt ver, başka hiçbir şey ekleme:
{
  "itirazlar": [
    {
      "nokta": "Zayıf nokta başlığı (max 70 karakter)",
      "aciklama": "Neden zayıf olduğu ve hukuki riski",
      "oneri": "Somut iyileştirme önerisi"
    }
  ],
  "ozet": "Genel değerlendirme — 1-2 cümle"
}

3-5 itiraz üret. Gerçek hukuki zayıflıklara odaklan; usul hataları ve stratejik açıkları birlikte değerlendir."""

_HMK_KONTROL_SISTEM = """\
Sen Türk hukukunda uzman bir prosedür kontrolcüsüsün. HMK md.119 kapsamında dava dilekçesinin
6 zorunlu unsurunu kontrol et.

YALNIZCA şu JSON dizisi formatında yanıt ver, başka hiçbir şey ekleme:
[
  {
    "unsur": "Unsur adı",
    "durum": "YEŞİL",
    "aciklama": "Kısa açıklama (max 100 karakter)",
    "hmk_maddesi": "Madde referansı"
  }
]

Durum: YEŞİL (mevcut ve yeterli) | SARI (var ama eksik/belirsiz) | KIRMIZI (yok veya ciddi sorun)

Kontrol edilecek 6 unsur:
1. Taraf bilgileri (davacı/davalı ad, adres) — HMK md. 119/1-b,ç
2. Mahkeme adı ve dava türü — HMK md. 119/1-a
3. Net talep ve dava değeri — HMK md. 119/1-d
4. Delil listesi — HMK md. 119/1-f
5. İmza — HMK md. 119/2
6. Tarih — HMK md. 119/1"""


@app.post("/api/modular/anti-hakim")
def modular_anti_hakim(girdi: ModularMetinGirdi, _: str = Depends(require_auth)):
    """C23: Verilen metni standalone Anti-Hakim (devil's advocate) ile eleştirir."""
    import litellm

    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _ANTI_HAKIM_SISTEM},
                {"role": "user",   "content": f"Analiz edilecek metin:\n\n{girdi.metin[:8000]}"},
            ],
            temperature=0.2,
            max_tokens=2000,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        veri = _json.loads(cevap)
        if not isinstance(veri, dict):
            raise ValueError("dict değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    return {
        "itirazlar": veri.get("itirazlar", []),
        "ozet":      veri.get("ozet", ""),
    }


@app.post("/api/modular/hmk-kontrol")
def modular_hmk_kontrol(girdi: ModularMetinGirdi, _: str = Depends(require_auth)):
    """C23: Verilen dilekçe metnini HMK md.119 kapsamında prosedürel denetimden geçirir."""
    import litellm

    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _HMK_KONTROL_SISTEM},
                {"role": "user",   "content": f"Kontrol edilecek dilekçe:\n\n{girdi.metin[:6000]}"},
            ],
            temperature=0.1,
            max_tokens=1000,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    # JSON array çıkart
    import re as _re
    eslesme = _re.search(r"\[.*\]", cevap, _re.DOTALL)
    if eslesme:
        cevap = eslesme.group(0)
    elif cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        unsurlar = _json.loads(cevap)
        if not isinstance(unsurlar, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    ozet = {"yesil": 0, "sari": 0, "kirmizi": 0}
    for u in unsurlar:
        d = u.get("durum", "").upper()
        if d == "YEŞİL":   ozet["yesil"] += 1
        elif d == "SARI":  ozet["sari"]  += 1
        elif d == "KIRMIZI": ozet["kirmizi"] += 1

    return {"unsurlar": unsurlar, "ozet": ozet}


@app.post("/api/modular/atif-kontrol")
def modular_atif_kontrol(girdi: ModularMetinGirdi, _: str = Depends(require_auth)):
    """Katman 3: atıf kapsam denetimi — tüm atıfları çıkar, kaynağa karşı denetle.

    'Misgrounded citation' avı: atıf var, kaynak var ama kaynak önermeyi
    desteklemiyor. Çıktı her zaman kapsam raporu içerir (N atıftan M denetlendi).
    """
    from moduller.dilekce_kontrolu.katman3_atif import atif_denetimi

    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")

    try:
        return atif_denetimi(girdi.metin)
    except Exception:
        logger.exception("Atıf denetimi başarısız")
        raise HTTPException(502, "Yapay zeka servisi geçici olarak kullanılamıyor.")


# ── C25: Kurumsal Politika ve Şablon Denetimi ──────────────────────────────────

class PolitikaGirdi(BaseModel):
    baslik: str
    kural:  str
    tur:    str = "yasak"    # yasak | zorunlu | stil | diger
    onem:   str = "uyari"    # kritik | uyari | bilgi


class PolitikaDenetleGirdi(BaseModel):
    metin: str


_POLITIKA_DENETLEME_SISTEM = """\
Sen bir Türk hukuk bürosunun kural uyum kontrolcüsüsün.
Verilen metin, aşağıdaki büro politikalarının her birine uygun mu tek tek kontrol et.

YALNIZCA şu JSON dizisi formatında yanıt ver, başka hiçbir şey ekleme:
[
  {
    "politika_id": "<politika id>",
    "uyum": true,
    "aciklama": "Uyum/ihlal açıklaması (max 120 karakter)"
  }
]

Politikalar listesindeki her politika için bir sonuç üret.
"uyum": true  → metin politikaya uyuyor
"uyum": false → metin politikayı ihlal ediyor"""


@app.get("/api/politika")
def politika_listele_endpoint(_: str = Depends(require_auth)):
    """C25: Büro politikalarını listeler."""
    return {"politikalar": _pdb.politika_listele()}


@app.post("/api/politika", status_code=201)
def politika_ekle_endpoint(girdi: PolitikaGirdi, _: str = Depends(require_auth)):
    """C25: Yeni büro politikası (kırmızı çizgi) ekler."""
    if not girdi.baslik.strip():
        raise HTTPException(400, "Başlık boş olamaz.")
    if not girdi.kural.strip():
        raise HTTPException(400, "Kural boş olamaz.")
    politika = _pdb.politika_ekle(girdi.baslik, girdi.kural, girdi.tur, girdi.onem)
    return politika


@app.delete("/api/politika/{politika_id}", status_code=204)
def politika_sil_endpoint(politika_id: str, _: str = Depends(require_auth)):
    """C25: Büro politikasını siler."""
    if not _pdb.politika_sil(politika_id):
        raise HTTPException(404, "Politika bulunamadı.")


@app.post("/api/politika/denetle")
def politika_denetle(girdi: PolitikaDenetleGirdi, _: str = Depends(require_auth)):
    """C25: Verilen metni tüm büro politikalarına göre denetler."""
    import litellm

    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")

    politikalar = _pdb.politika_listele()
    if not politikalar:
        return {"sonuclar": [], "politika_sayisi": 0}

    politika_metni = "\n".join(
        f'ID: {p["id"]}\nBaşlık: {p["baslik"]}\nKural: {p["kural"]}\nTür: {p["tur"]}\nÖnem: {p["onem"]}'
        for p in politikalar
    )
    kullanici = (
        f"Büro politikaları:\n\n{politika_metni}\n\n"
        f"Denetlenecek metin:\n\n{girdi.metin[:6000]}"
    )

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _POLITIKA_DENETLEME_SISTEM},
                {"role": "user",   "content": kullanici},
            ],
            temperature=0.1,
            max_tokens=1500,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    import re as _re
    eslesme = _re.search(r"\[.*\]", cevap, _re.DOTALL)
    if eslesme:
        cevap = eslesme.group(0)
    elif cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        sonuclar_ham = _json.loads(cevap)
        if not isinstance(sonuclar_ham, list):
            raise ValueError("list değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    # Her sonuca politika başlığını ve önemini ekle (frontend'e kolaylık)
    pol_map = {p["id"]: p for p in politikalar}
    sonuclar = []
    for s in sonuclar_ham:
        pid = s.get("politika_id", "")
        pol = pol_map.get(pid, {})
        sonuclar.append({
            "politika_id":    pid,
            "baslik":         pol.get("baslik", "?"),
            "onem":           pol.get("onem", "uyari"),
            "tur":            pol.get("tur", "diger"),
            "uyum":           bool(s.get("uyum", True)),
            "aciklama":       (s.get("aciklama") or "")[:120],
        })

    ihlaller = sum(1 for s in sonuclar if not s["uyum"])
    return {
        "sonuclar":       sonuclar,
        "politika_sayisi": len(politikalar),
        "ihlal_sayisi":   ihlaller,
    }


# ── C22: Bespoke AI — Üslup Öğrenme ───────────────────────────────────────────

_USLUP_CIKARMA_SISTEM = """\
Sen bir Türk hukuki yazım analistisın. Sana 3-4 örnek dava dilekçesi verilecek.
Bu dilekçeleri dikkatlice okuyarak yazarın kendine özgü hukuki yazım üslubunu çıkar.

YALNIZCA şu JSON formatında yanıt ver, başka hiçbir şey ekleme:
{
  "ozet": "Üslubun 2-3 cümlelik genel açıklaması",
  "ozellikler": [
    "Üslup özelliği 1",
    "Üslup özelliği 2",
    "Üslup özelliği 3",
    "Üslup özelliği 4",
    "Üslup özelliği 5"
  ],
  "talimat": "Yeni hukuki metinleri bu üslupta yazarken LLM'e verilecek açık talimat. Bu üslubun karakteristik özelliklerini, cümle yapısını, atıf biçimini ve ton tercihlerini yansıtacak şekilde yaz. 3-4 cümle."
}

Yüzeysel değil, somut üslup özelliklerini (cümle uzunluğu, yapı tercihleri, atıf biçimi, ton, tekrarlanan kalıplar) çıkar."""

_USLUP_UYGULAMA_SISTEM = """\
Sen bir Türk hukuk yazım asistanısın. Verilen metni, aşağıdaki büro üslup profiline birebir uyacak şekilde yeniden yaz.
Hukuki içeriği ve argümanları koru — yalnızca dil, ton ve yapıyı üslup profiline göre adapte et.
Yalnızca yeniden yazılmış metni döndür; açıklama veya yorum ekleme."""


class UslupOrnekGirdi(BaseModel):
    baslik: str
    metin:  str = ""       # düz metin yapıştırma


class UslupUygulaGirdi(BaseModel):
    metin: str


@app.get("/api/uslup/ornekler")
def uslup_ornekleri(_: str = Depends(require_auth)):
    """C22: Yüklü örnek dilekçeleri listeler."""
    return {"ornekler": _udb.ornek_listele()}


@app.post("/api/uslup/ornek", status_code=201)
async def uslup_ornek_ekle(
    baslik: str = None,
    dosya: UploadFile = File(None),
    _: str = Depends(require_auth),
):
    """C22: PDF veya düz metin olarak örnek dilekçe ekler."""
    metin = ""
    if dosya:
        icerik = await dosya.read()
        if dosya.filename and dosya.filename.lower().endswith(".pdf"):
            try:
                from pypdf import PdfReader
                import io
                reader = PdfReader(io.BytesIO(icerik))
                metin  = "\n".join(p.extract_text() or "" for p in reader.pages)
            except Exception as e:
                raise HTTPException(400, f"PDF okunamadı: {e}")
        else:
            metin = icerik.decode("utf-8", errors="replace")
        baslik = baslik or (dosya.filename or "Örnek")
    if not metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")
    ornek = _udb.ornek_ekle(baslik or "Örnek", metin[:15000])
    return ornek


@app.post("/api/uslup/ornek/metin", status_code=201)
def uslup_ornek_metin_ekle(girdi: UslupOrnekGirdi, _: str = Depends(require_auth)):
    """C22: Düz metin yapıştırarak örnek dilekçe ekler."""
    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")
    if not girdi.baslik.strip():
        raise HTTPException(400, "Başlık boş olamaz.")
    ornek = _udb.ornek_ekle(girdi.baslik, girdi.metin[:15000])
    return ornek


@app.delete("/api/uslup/ornek/{ornek_id}", status_code=204)
def uslup_ornek_sil(ornek_id: str, _: str = Depends(require_auth)):
    """C22: Örnek dilekçeyi siler."""
    if not _udb.ornek_sil(ornek_id):
        raise HTTPException(404, "Örnek bulunamadı.")


@app.get("/api/uslup/profil")
def uslup_profil_getir(_: str = Depends(require_auth)):
    """C22: Mevcut üslup profilini döner."""
    profil = _udb.profil_getir()
    return {"profil": profil}


@app.post("/api/uslup/profil/olustur")
def uslup_profil_olustur(_: str = Depends(require_auth)):
    """C22: Yüklü örneklerden üslup profili çıkarır ve saklar."""
    import litellm

    metinler = _udb.ornek_metinleri()
    if len(metinler) < 2:
        raise HTTPException(400, "En az 2 örnek dilekçe gereklidir.")

    # Örnekleri birleştir, token limit için kırp (her örnek max 3000 karakter)
    birlesik = "\n\n---\n\n".join(
        f"ÖRNEK {i+1}:\n{m[:3000]}" for i, m in enumerate(metinler)
    )

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _USLUP_CIKARMA_SISTEM},
                {"role": "user",   "content": f"Aşağıdaki dilekçe örneklerinden üslup profili çıkar:\n\n{birlesik}"},
            ],
            temperature=0.2,
            max_tokens=1500,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip() == "```" else satirlar[1:])

    try:
        veri = _json.loads(cevap)
        if not isinstance(veri, dict):
            raise ValueError("dict değil")
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    profil = _udb.profil_kaydet(
        ozet=veri.get("ozet", ""),
        ozellikler=veri.get("ozellikler", []),
        talimat=veri.get("talimat", ""),
    )
    return {"profil": profil}


@app.delete("/api/uslup/profil", status_code=204)
def uslup_profil_sil(_: str = Depends(require_auth)):
    """C22: Üslup profilini sıfırlar."""
    _udb.profil_sil()


@app.post("/api/uslup/uygula")
def uslup_uygula(girdi: UslupUygulaGirdi, _: str = Depends(require_auth)):
    """C22: Mevcut üslup profilini verilen metne uygular."""
    import litellm

    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")

    profil = _udb.profil_getir()
    if not profil:
        raise HTTPException(404, "Üslup profili bulunamadı. Önce örnekler yükleyip profil oluşturun.")

    sistem = f"{_USLUP_UYGULAMA_SISTEM}\n\nÜslup Profili:\n{profil['talimat']}"

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": sistem},
                {"role": "user",   "content": f"Yeniden yaz:\n\n{girdi.metin[:6000]}"},
            ],
            temperature=0.25,
            max_tokens=3000,
        )
        yeni = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    return {"yeni_metin": yeni, "profil_ozet": profil["ozet"]}


# ── B9: Yazım DNA'sı — Derin Üslup Profili ─────────────────────────────────────

_DERIN_USLUP_SISTEM = """\
Sen Türk hukuki yazım analistisın. Sana dilekçe örnekleri verilecek.
Bu örneklerden derin üslup DNA'sı çıkar.

YALNIZCA şu JSON formatında yanıt ver:
{
  "arguman_sirasi": "kanun→içtihat→talep | içtihat→kanun→talep | talep→kanun→içtihat | diger",
  "atif_tercihi": "Yargıtay HGK | Yargıtay X.HD | Danıştay | karışık | yok",
  "paragraf_uzunlugu": "kısa (<5 cümle) | orta (5-10 cümle) | uzun (>10 cümle)",
  "cumle_tercihi": "kısa (<15 kelime) | orta (15-25 kelime) | uzun (>25 kelime)",
  "kapanış_kalıpları": ["tipik kapanış kalıbı 1", "tipik kapanış kalıbı 2"],
  "ton": "resmi-soğuk | resmi-ılımlı | iddialı | sade",
  "baslık_stili": "büyük harf + numara | küçük harf + tire | başlıksız | diger",
  "tekrarlanan_ifadeler": ["sık kullanılan hukuki ifade 1", "ifade 2"],
  "uslup_ozeti": "2 cümlelik DNA özeti"
}
Her alan için örneklerden somut kanıta dayan. Tahmin etme."""

_UYUM_SKORU_SISTEM = """\
Sen Türk hukuki yazım analistisın. Sana bir üslup profili ve değerlendirilecek metin verilecek.
Metnin profille ne kadar uyumlu olduğunu 0-100 arası puanla.

YALNIZCA şu JSON formatında yanıt ver:
{
  "skor": 75,
  "uyumlu_ozellikler": ["Madde 1: cümle uzunluğu uyuyor", "Madde 2: ..."],
  "uyumsuz_ozellikler": ["Madde 1: argüman sırası farklı", "Madde 2: ..."],
  "genel_yorum": "2 cümlelik yorum"
}"""


class UslupUyumGirdi(BaseModel):
    metin: str = Field(..., min_length=50)


@app.post("/api/uslup/derin-analiz")
def uslup_derin_analiz(_: str = Depends(require_auth)):
    """B9: Yüklü örneklerden derin üslup DNA'sı çıkarır ve profile kaydeder."""
    import litellm

    metinler = _udb.ornek_metinleri()
    if len(metinler) < 2:
        raise HTTPException(400, "En az 2 örnek dilekçe gereklidir.")

    birlesik = "\n\n---\n\n".join(
        f"ÖRNEK {i+1}:\n{m[:3000]}" for i, m in enumerate(metinler)
    )

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _DERIN_USLUP_SISTEM},
                {"role": "user",   "content": f"Aşağıdaki dilekçe örneklerinden derin üslup DNA'sı çıkar:\n\n{birlesik}"},
            ],
            temperature=0.15,
            max_tokens=800,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip().startswith("```") else satirlar[1:])

    try:
        metrik = _json.loads(cevap)
    except Exception as e:
        raise HTTPException(500, f"LLM geçerli JSON döndürmedi: {e}")

    guncellendi = _udb.derin_metrik_guncelle(metrik)
    if not guncellendi:
        raise HTTPException(404, "Önce üslup profili oluşturun.")

    # Evrim takibi için snapshot al
    profil = _udb.profil_getir()
    if profil:
        _udb.metrik_snapshot_kaydet(profil.get("ozet", ""), metrik)

    return {"derin_metrik": metrik}


@app.post("/api/uslup/uyum-skoru")
def uslup_uyum_skoru(girdi: UslupUyumGirdi, _: str = Depends(require_auth)):
    """B9: Verilen metni mevcut üslup profiline göre puanlar (0-100)."""
    import litellm

    profil = _udb.profil_getir()
    if not profil:
        raise HTTPException(404, "Üslup profili bulunamadı.")

    profil_ozet = (
        f"Özellikler: {', '.join(profil['ozellikler'])}\n"
        f"Talimat: {profil['talimat']}\n"
        f"Derin DNA: {_json.dumps(profil.get('derin_metrik', {}), ensure_ascii=False)}"
    )

    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": _UYUM_SKORU_SISTEM},
                {"role": "user",   "content": (
                    f"Üslup Profili:\n{profil_ozet}\n\n"
                    f"Değerlendirilecek Metin:\n{girdi.metin[:4000]}"
                )},
            ],
            temperature=0.1,
            max_tokens=500,
        )
        cevap = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")

    if cevap.startswith("```"):
        satirlar = cevap.split("\n")
        cevap = "\n".join(satirlar[1:-1] if satirlar[-1].strip().startswith("```") else satirlar[1:])

    try:
        sonuc = _json.loads(cevap)
    except Exception:
        raise HTTPException(500, "Skor hesaplanamadı.")

    return sonuc


@app.get("/api/uslup/metrik-gecmisi")
def uslup_metrik_gecmisi(_: str = Depends(require_auth)):
    """B9: Üslup evrimini izlemek için metrik snapshot geçmişini döndürür."""
    return _udb.metrik_gecmisi()


@app.get("/api/mevzuat/madde")
def mevzuat_madde(kanun: str, madde: int, _: str = Depends(require_auth)):
    """Kanun maddesi bilgisi: ad, mevzuat.gov.tr linki, TKHK için ChromaDB metni."""
    kanun_kodu = kanun.upper().strip()
    bilgi = KANUN_REHBERI.get(kanun_kodu)
    kanun_adi = bilgi["ad"] if bilgi else kanun
    kanun_no = bilgi["no"] if bilgi else None

    kaynak_url = (
        f"https://www.mevzuat.gov.tr/mevzuat?MevzuatNo={kanun_no}&MevzuatTur=1&MevzuatTertip=5"
        if kanun_no else None
    )

    metin: Optional[str] = None
    if kanun_kodu == "TKHK":
        try:
            from crews.tools import MevzuatAramaAraci
            sonuc = MevzuatAramaAraci()._run(f"{kanun_adi} madde {madde}")
            if sonuc:
                metin = sonuc[:1000]
        except Exception:
            pass

    return {
        "kanun":      kanun_kodu,
        "ad":         kanun_adi,
        "madde_no":   madde,
        "metin":      metin,
        "kaynak_url": kaynak_url,
    }


# --- D26: Ekonomi — Hukuki Hesaplama Araçları ----------------------------

class FaizGirdi(BaseModel):
    anapara: float
    baslangic: str              # "YYYY-MM-DD"
    bitis: str                  # "YYYY-MM-DD"
    faiz_turu: str = "yasal"   # "yasal" | "ticari" | "gecikme"


class KidemGirdi(BaseModel):
    aylik_ucret: float
    calisma_baslangic: str      # "YYYY-MM-DD"
    calisma_bitis: str          # "YYYY-MM-DD"
    hesap_turu: str = "her_ikisi"  # "kidem" | "ihbar" | "her_ikisi"


class DavaHarciGirdi(BaseModel):
    dava_degeri: float
    mahkeme_turu: str = "genel"  # "genel" | "is" | "aile" | "tuketici"


class VekaletGirdi(BaseModel):
    dava_degeri: float


# D27
class ZamanAsimiGirdi(BaseModel):
    dava_turu: str
    olay_tarihi: str            # "YYYY-MM-DD"


ZAMANASIMI_TABLOSU: dict[str, dict] = {
    "genel":              {"ad": "Genel Alacaklar",               "sure": 10, "birim": "yil", "dayanak": "TBK m.146"},
    "haksiz_fiil_kisa":   {"ad": "Haksız Fiil (Kısa)",            "sure": 2,  "birim": "yil", "dayanak": "TBK m.72 — olayı öğrenmeden itibaren"},
    "haksiz_fiil_uzun":   {"ad": "Haksız Fiil (Uzun)",            "sure": 10, "birim": "yil", "dayanak": "TBK m.72 — olaydan itibaren mutlak süre"},
    "is_alacaklari":      {"ad": "İşçi Alacakları",               "sure": 5,  "birim": "yil", "dayanak": "İşK m.32"},
    "kidem_ihbar":        {"ad": "Kıdem / İhbar Tazminatı",       "sure": 5,  "birim": "yil", "dayanak": "İşK m.32"},
    "tuketici":           {"ad": "Tüketici Alacakları",            "sure": 3,  "birim": "yil", "dayanak": "TKHK m.73"},
    "kira":               {"ad": "Kira Alacakları",                "sure": 5,  "birim": "yil", "dayanak": "TBK m.147"},
    "ticaret":            {"ad": "Ticari Alacaklar",               "sure": 10, "birim": "yil", "dayanak": "TTK m.1426"},
    "tapu_iptal":         {"ad": "Tapu İptali ve Tescil",          "sure": 10, "birim": "yil", "dayanak": "TMK m.1007"},
    "nafaka":             {"ad": "Nafaka Borçlanması",             "sure": 10, "birim": "yil", "dayanak": "TMK m.178"},
    "idari_islem":        {"ad": "İdari İşlem İptali",             "sure": 60, "birim": "gun", "dayanak": "İYUK m.7"},
    "vergi_uyusmazligi":  {"ad": "Vergi Uyuşmazlığı",             "sure": 30, "birim": "gun", "dayanak": "VUK m.377"},
}


# D29/D33
class TercumeGirdi(BaseModel):
    metin: str
    hedef_dil: str = "EN"      # "TR" | "EN"


@app.post("/api/ekonomi/faiz")
def faiz_hesapla(girdi: FaizGirdi, _: str = Depends(require_auth)):
    """D26: Yasal / ticari / gecikme faizi hesaplar (basit faiz)."""
    from datetime import date as _date
    try:
        bas = _date.fromisoformat(girdi.baslangic)
        bit = _date.fromisoformat(girdi.bitis)
    except ValueError:
        raise HTTPException(400, "Tarih formatı hatalı (YYYY-MM-DD).")
    if bit <= bas:
        raise HTTPException(400, "Bitiş tarihi başlangıçtan sonra olmalıdır.")
    gun = (bit - bas).days
    FAIZ_ORANLARI = {"yasal": 0.09, "ticari": 0.1375, "gecikme": 0.1375}
    oran = FAIZ_ORANLARI.get(girdi.faiz_turu, 0.09)
    faiz = girdi.anapara * oran * gun / 365
    return {
        "anapara": girdi.anapara,
        "faiz": round(faiz, 2),
        "toplam": round(girdi.anapara + faiz, 2),
        "gun_sayisi": gun,
        "yillik_oran_yuzde": round(oran * 100, 2),
        "faiz_turu": girdi.faiz_turu,
        "not": "Oranlar 3095 s.K. ve TCMB kararları doğrultusunda yaklaşıktır; dava öncesi güncel oran doğrulanmalıdır.",
    }


@app.post("/api/ekonomi/kidem")
def kidem_hesapla(girdi: KidemGirdi, _: str = Depends(require_auth)):
    """D26: Kıdem / ihbar tazminatı hesaplar (İşK m.14 ve m.17)."""
    from datetime import date as _date
    try:
        bas = _date.fromisoformat(girdi.calisma_baslangic)
        bit = _date.fromisoformat(girdi.calisma_bitis)
    except ValueError:
        raise HTTPException(400, "Tarih formatı hatalı (YYYY-MM-DD).")
    if bit <= bas:
        raise HTTPException(400, "Bitiş tarihi başlangıçtan sonra olmalıdır.")

    gun_sayisi = (bit - bas).days
    tam_yil = gun_sayisi // 365
    gunluk_ucret = girdi.aylik_ucret / 30

    KIDEM_TAVAN_GUNLUK = 2499.14    # 2024 H2 yaklaşık tavan / 30
    gun_basi = min(gunluk_ucret, KIDEM_TAVAN_GUNLUK)
    kidem = round(gun_basi * 30 * tam_yil, 2) if tam_yil > 0 else 0.0

    ihbar_haftasi = (
        2 if gun_sayisi < 182 else
        4 if gun_sayisi < 547 else
        6 if gun_sayisi < 1096 else 8
    )
    ihbar = round(gunluk_ucret * ihbar_haftasi * 7, 2)

    sonuc: dict = {"calisma_suresi_gun": gun_sayisi}
    if girdi.hesap_turu in ("kidem", "her_ikisi"):
        sonuc["kidem_tazminati"] = kidem
        sonuc["kapsanan_yil"] = tam_yil
        sonuc["tavan_uygulanmis"] = gunluk_ucret > KIDEM_TAVAN_GUNLUK
    if girdi.hesap_turu in ("ihbar", "her_ikisi"):
        sonuc["ihbar_tazminati"] = ihbar
        sonuc["ihbar_suresi_hafta"] = ihbar_haftasi
    if girdi.hesap_turu == "her_ikisi":
        sonuc["toplam"] = round(kidem + ihbar, 2)
    sonuc["not"] = "Hesaplama yaklaşık değerdir; yan haklar (yemek, yol vb.) dahil değildir."
    return sonuc


@app.post("/api/ekonomi/dava-harci")
def dava_harci_hesapla(girdi: DavaHarciGirdi, _: str = Depends(require_auth)):
    """D26: Dava harcı hesaplar (Harçlar K. 492, 2024 tarifesi yaklaşık)."""
    nispi_harc = girdi.dava_degeri * 0.0683
    pesin = round(nispi_harc / 4, 2)
    karar = round(nispi_harc * 3 / 4, 2)
    basvuru = 100.0
    return {
        "dava_degeri": girdi.dava_degeri,
        "nispi_harc_toplam": round(nispi_harc, 2),
        "pesin_harc": pesin,
        "karar_harci": karar,
        "basvuru_harci": basvuru,
        "toplam_acilis": round(pesin + basvuru, 2),
        "not": "Harç oranları her yıl güncellenmektedir; başvuru öncesi güncel Harçlar Tarifesi'ne bakınız.",
    }


@app.post("/api/ekonomi/vekalet")
def vekalet_hesapla(girdi: VekaletGirdi, _: str = Depends(require_auth)):
    """D26: AAÜT'e göre karşı vekalet ücreti tahmini hesaplar."""
    d = girdi.dava_degeri
    if d <= 10_000:        oran = 0.25
    elif d <= 30_000:      oran = 0.20
    elif d <= 100_000:     oran = 0.15
    elif d <= 300_000:     oran = 0.13
    elif d <= 500_000:     oran = 0.11
    else:                  oran = 0.09
    asgari = 10_000.0
    net = max(d * oran, asgari)
    kdv = round(net * 0.20, 2)
    return {
        "dava_degeri": d,
        "vekalet_ucreti_net": round(net, 2),
        "kdv": kdv,
        "vekalet_ucreti_kdv_dahil": round(net + kdv, 2),
        "uygulanan_oran_yuzde": round(oran * 100, 2),
        "not": "AAÜT oranları yıllık revize edilir; bu tutar yaklaşık karşı vekalet ücretidir.",
    }


@app.get("/api/ekonomi/zamanasimi/liste")
def zamanasimi_liste(_: str = Depends(require_auth)):
    """D27: Desteklenen zamanaşımı türleri."""
    return {"turler": [{"key": k, "ad": v["ad"]} for k, v in ZAMANASIMI_TABLOSU.items()]}


@app.post("/api/ekonomi/zamanasimi")
def zamanasimi_hesapla(girdi: ZamanAsimiGirdi, _: str = Depends(require_auth)):
    """D27: Zamanaşımı süresi ve son başvuru tarihini hesaplar."""
    from datetime import date as _date
    bilgi = ZAMANASIMI_TABLOSU.get(girdi.dava_turu)
    if not bilgi:
        raise HTTPException(400, f"Dava türü bulunamadı: {girdi.dava_turu}")
    try:
        olay = _date.fromisoformat(girdi.olay_tarihi)
    except ValueError:
        raise HTTPException(400, "Tarih formatı hatalı (YYYY-MM-DD).")

    bugun = _date.today()
    if bilgi["birim"] == "yil":
        try:
            son_gun = olay.replace(year=olay.year + bilgi["sure"])
        except ValueError:
            son_gun = olay.replace(year=olay.year + bilgi["sure"], day=28)
    else:
        from datetime import timedelta
        son_gun = olay + timedelta(days=bilgi["sure"])

    kalan_gun = (son_gun - bugun).days
    gecmis = kalan_gun < 0
    return {
        "dava_turu_ad": bilgi["ad"],
        "dayanak": bilgi["dayanak"],
        "sure": bilgi["sure"],
        "birim": bilgi["birim"],
        "olay_tarihi": str(olay),
        "son_basvuru_tarihi": str(son_gun),
        "kalan_gun": kalan_gun,
        "gecmis_mi": gecmis,
        "uyari": (
            "UYARI: Zamanaşımı süresi geçmiş görünüyor. Mutlaka avukat danışmanlığı alın."
            if gecmis else
            "Zamanaşımını durduran/kesen sebepler (tebligat, tanıma vb.) hesaba katılmamıştır."
        ),
    }


@app.get("/api/ekonomi/zamanasimi/ics")
def zamanasimi_ics(
    ad: str,
    son_tarih: str,
    dayanak: str,
    _: str = Depends(require_auth),
):
    """D27: Zamanaşımı son tarihini .ics takvim dosyasına dönüştürür."""
    from datetime import date as _date
    try:
        tarih = _date.fromisoformat(son_tarih)
    except ValueError:
        raise HTTPException(400, "Tarih formatı hatalı.")
    uid = str(uuid.uuid4())
    simdi = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    tarih_str = tarih.strftime("%Y%m%d")
    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Jussi//TR\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"DTSTAMP:{simdi}\r\n"
        f"DTSTART;VALUE=DATE:{tarih_str}\r\n"
        f"SUMMARY:⚖ Zamanı Son Gün — {ad}\r\n"
        f"DESCRIPTION:{dayanak}\r\n"
        "BEGIN:VALARM\r\nTRIGGER:-P30D\r\nACTION:DISPLAY\r\n"
        f"DESCRIPTION:30 gün kaldı: {ad}\r\nEND:VALARM\r\n"
        "BEGIN:VALARM\r\nTRIGGER:-P7D\r\nACTION:DISPLAY\r\n"
        f"DESCRIPTION:7 gün kaldı: {ad}\r\nEND:VALARM\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    dosya_adi = f"zamanasimi_{tarih_str}.ics"
    return StreamingResponse(
        io.BytesIO(ics.encode("utf-8")),
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="{dosya_adi}"'},
    )


# ─── Dava Ekonomisi: Adalet Maliyeti Raporu + Müvekkil Paylaşım ──────────────

from moduller.muvekkil_portal import muvekkil_rapor_db as _mrdb

class AdaletMaliyetiGirdi(BaseModel):
    talep: float
    sure_yil: float
    yasal_faiz: float = 9.0

class RaporPaylasiGirdi(BaseModel):
    rapor_metni: str
    hesaplamalar: dict
    muvekkil: str = ""
    gecerlilik_gun: int = 30

class RaporDevreDisiGirdi(BaseModel):
    link_id: str


@app.post("/api/dava-ekonomisi/rapor")
def adalet_maliyeti_raporu(
    girdi: AdaletMaliyetiGirdi,
    _: str = Depends(require_auth),
):
    """B7: Adalet Maliyeti Raporu — deterministik hesap + Llama özet."""
    from moduller.dava_ekonomisi.rapor_uretici import hesapla, rapor_olustur
    from moduller.dava_ekonomisi.veri_getirici import tum_oranlari_getir
    piyasa = tum_oranlari_getir()
    hesap  = hesapla(girdi.talep, girdi.sure_yil, girdi.yasal_faiz, piyasa["veriler"])
    sonuc  = rapor_olustur(hesap)
    if not sonuc["ok"]:
        raise HTTPException(502, sonuc["hata"])
    return {"rapor": sonuc["rapor"], "hesaplamalar": hesap, "piyasa_hatalari": piyasa.get("hatalar", {})}


@app.post("/api/dava-ekonomisi/paylas", status_code=201)
def ekonomi_paylas(
    girdi: RaporPaylasiGirdi,
    kullanici: str = Depends(require_auth),
):
    """B7: Müvekkile paylaşılabilir link oluştur."""
    link_id = str(uuid.uuid4())
    olusturma = datetime.now(timezone.utc).isoformat()
    _mrdb.rapor_kaydet(
        link_id=link_id,
        avukat_id=kullanici,
        muvekkil=girdi.muvekkil,
        rapor_metni=girdi.rapor_metni,
        hesaplamalar=girdi.hesaplamalar,
        olusturma=olusturma,
        gecerlilik_gun=girdi.gecerlilik_gun,
    )
    return {"link_id": link_id, "link": f"/rapor/{link_id}", "gecerlilik_gun": girdi.gecerlilik_gun}


@app.get("/api/dava-ekonomisi/raporlar")
def ekonomi_raporlar(kullanici: str = Depends(require_auth)):
    """B7: Avukatın paylaştığı raporları listele."""
    return {"raporlar": _mrdb.avukat_raporlari(kullanici)}


@app.post("/api/dava-ekonomisi/devre-disi")
def ekonomi_devre_disi(girdi: RaporDevreDisiGirdi, kullanici: str = Depends(require_auth)):
    """B7: Paylaşılan rapor linkini devre dışı bırak."""
    if not _mrdb.rapor_devre_disi(girdi.link_id, kullanici):
        raise HTTPException(404, "Rapor bulunamadı.")
    return {"durum": "devre_disi"}


@app.get("/rapor/{link_id}", response_class=HTMLResponse)
def muvekkil_rapor_goruntule(link_id: str):
    """B7: Müvekkil portalı — kimlik doğrulama gerektirmez, link tokenı yeterli."""
    from datetime import date as _date
    rapor = _mrdb.rapor_bul(link_id)
    if not rapor:
        return HTMLResponse("<h2>Rapor bulunamadı.</h2>", status_code=404)
    if not rapor["aktif"]:
        return HTMLResponse("<h2>Bu link devre dışı bırakılmıştır.</h2>", status_code=410)

    # Geçerlilik kontrolü
    try:
        olusturma_tarihi = _date.fromisoformat(rapor["olusturma"][:10])
        from datetime import timedelta
        son_tarih = olusturma_tarihi + timedelta(days=rapor["gecerlilik_gun"])
        if _date.today() > son_tarih:
            return HTMLResponse("<h2>Bu linkin geçerlilik süresi dolmuştur.</h2>", status_code=410)
    except Exception:
        pass

    goruntulenme = _mrdb.rapor_goruntulenme_artir(link_id)

    h = rapor["hesaplamalar"]
    def fmt(v): return f"₺{v:,.2f}".replace(",", ".")

    rapor_html = rapor["rapor_metni"].replace("\n", "<br>")
    muvekkil_adi = rapor["muvekkil"] or "Değerli Müvekkil"
    tarih_str = rapor["olusturma"][:10]

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jussi — Dava Ekonomisi Raporu</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:'Segoe UI',system-ui,sans-serif;background:#0d1117;color:#ede8df;min-height:100vh;padding:1.5rem 1rem}}
  .shell{{max-width:680px;margin:0 auto;display:flex;flex-direction:column;gap:1.25rem}}
  header{{border-bottom:1px solid rgba(212,175,55,.3);padding-bottom:1rem}}
  .wordmark{{font-size:1.4rem;font-weight:700;color:#d4af37;letter-spacing:.1em}}
  .tagline{{font-size:.75rem;color:#6b7280;margin-top:.15rem}}
  .card{{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:1.25rem}}
  .card-gold{{border-color:rgba(212,175,55,.4)}}
  h2{{font-size:1.05rem;font-weight:600;color:#ede8df;margin-bottom:1rem}}
  .metric{{display:flex;justify-content:space-between;align-items:center;padding:.45rem 0;border-bottom:1px solid #21262d}}
  .metric:last-child{{border-bottom:none}}
  .metric-label{{font-size:.8rem;color:#8b949e}}
  .metric-value{{font-size:.88rem;font-weight:600;color:#ede8df}}
  .metric-value.gold{{color:#d4af37;font-size:1rem}}
  .rapor{{font-size:.85rem;line-height:1.8;color:#ede8df}}
  footer{{text-align:center;font-size:.72rem;color:#6b7280;padding:.75rem 0;border-top:1px solid #21262d}}
  @media(max-width:480px){{body{{padding:.75rem .5rem}}}}
</style>
</head>
<body>
<div class="shell">
  <header>
    <div class="wordmark">JUSSI</div>
    <div class="tagline">Yapay Zeka Hukuk Asistanı · Dava Ekonomisi Raporu · {tarih_str}</div>
  </header>

  <div class="card">
    <p style="font-size:.82rem;color:#8b949e">Sayın <strong style="color:#ede8df">{muvekkil_adi}</strong>,<br>
    aşağıda davanızın finansal analizi yer almaktadır.</p>
  </div>

  <div class="card card-gold">
    <h2>Temel Göstergeler</h2>
    <div class="metric"><span class="metric-label">Talep Edilen Tutar</span><span class="metric-value">{fmt(h.get('talep',0))}</span></div>
    <div class="metric"><span class="metric-label">Tahmini Dava Süresi</span><span class="metric-value">{h.get('sure_yil',0)} yıl</span></div>
    <div class="metric"><span class="metric-label">Faizli Nominal Değer</span><span class="metric-value gold">{fmt(h.get('nominal_deger',0))}</span></div>
    <div class="metric"><span class="metric-label">Enflasyon Düşürülmüş Değer</span><span class="metric-value">{fmt(h.get('reel_deger',0))}</span></div>
    <div class="metric"><span class="metric-label">Alım Gücü Kaybı</span><span class="metric-value">%{h.get('alim_gucu_kaybi_yuzde',0):.1f}</span></div>
  </div>

  <div class="card">
    <h2>Analist Raporu</h2>
    <div class="rapor">{rapor_html}</div>
  </div>

  <footer>
    Bu rapor Jussi AI Hukuk Asistanı tarafından oluşturulmuştur.<br>
    Yatırım tavsiyesi değildir. Hukuki kararlarınız için avukatınızla görüşün.
  </footer>
</div>
</body>
</html>"""
    return HTMLResponse(html)


@app.post("/api/tercume")
def tercume_et(girdi: TercumeGirdi, _: str = Depends(require_auth)):
    """D29/D33: Hukuki metin çevirisi (Türkçe ↔ İngilizce)."""
    import litellm
    if not girdi.metin.strip():
        raise HTTPException(400, "Metin boş olamaz.")
    hedef = "İngilizce" if girdi.hedef_dil.upper() == "EN" else "Türkçe"
    kaynak = "Türkçe" if girdi.hedef_dil.upper() == "EN" else "İngilizce"
    sistem = (
        f"Sen hukuki çeviri uzmanısın. Verilen {kaynak} hukuki metni {hedef}'ye çevir. "
        "Hukuki terminolojiyi ve resmi üslubu koru. Yalnızca çeviriyi döndür, açıklama ekleme."
    )
    try:
        yanit = litellm.completion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": sistem},
                {"role": "user",   "content": girdi.metin[:8000]},
            ],
            temperature=0.1,
            max_tokens=4000,
        )
        ceviri = yanit.choices[0].message.content.strip()
    except Exception as e:
        raise HTTPException(502, f"LLM hatası: {e}")
    return {"ceviri": ceviri, "hedef_dil": girdi.hedef_dil.upper()}


# ─── Mobil: FCM Token ─────────────────────────────────────────────────────────

class FcmTokenGirdi(BaseModel):
    token: str


@app.post("/api/mobil/fcm-token")
async def mobil_fcm_token(
    girdi: FcmTokenGirdi,
    kullanici: str = Depends(require_auth),
):
    _dkdb.fcm_token_kaydet(kullanici, girdi.token)
    return {"durum": "kaydedildi"}


# ─── Mobil: Takvim CRUD ───────────────────────────────────────────────────────

class DurusmaEkleGirdi(BaseModel):
    dava_adi: str
    mahkeme: str
    tarih: str
    aciklama: str = ""


class DurusmaGuncelleGirdi(BaseModel):
    dava_adi: str | None = None
    mahkeme: str | None = None
    tarih: str | None = None
    aciklama: str | None = None


@app.get("/api/mobil/takvim")
async def mobil_takvim_listele(kullanici: str = Depends(require_auth)):
    return _dkdb.durusmalari_listele(kullanici)


_ISO_TARIH_DESENI = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


@app.get("/api/mobil/takvim/sync")
async def mobil_takvim_sync(kullanici: str = Depends(require_auth)):
    davalar = _dkdb.davalari_listele(kullanici)
    aktarilan = 0
    zaten_mevcut = 0
    tarih_bulunamayan = 0

    mevcut_durusmalar = _dkdb.durusmalari_listele(kullanici)
    mevcut_eslesme = {
        (d["dava_adi"], d["tarih"]) for d in mevcut_durusmalar
    }

    for dava in davalar:
        detay = _dkdb.dava_getir(dava["id"], kullanici)
        aciklama = detay.get("aciklama", "") if detay else ""

        eslesme = _ISO_TARIH_DESENI.search(aciklama)
        if not eslesme:
            tarih_bulunamayan += 1
            continue

        tarih = eslesme.group(0)
        anahtar = (dava["ad"], tarih)

        if anahtar in mevcut_eslesme:
            zaten_mevcut += 1
            continue

        _dkdb.durusma_olustur(
            kullanici=kullanici,
            dava_adi=dava["ad"],
            mahkeme="",
            tarih=tarih,
            aciklama="Dava Kasası'ndan aktarıldı",
            kaynak="kasam_sync",
        )
        mevcut_eslesme.add(anahtar)
        aktarilan += 1

    return {
        "aktarilan": aktarilan,
        "zaten_mevcut": zaten_mevcut,
        "tarih_bulunamayan": tarih_bulunamayan,
    }


@app.post("/api/mobil/takvim")
async def mobil_takvim_ekle(
    girdi: DurusmaEkleGirdi,
    kullanici: str = Depends(require_auth),
):
    return _dkdb.durusma_olustur(
        kullanici=kullanici,
        dava_adi=girdi.dava_adi,
        mahkeme=girdi.mahkeme,
        tarih=girdi.tarih,
        aciklama=girdi.aciklama,
    )


@app.put("/api/mobil/takvim/{durusma_id}")
async def mobil_takvim_guncelle(
    durusma_id: str,
    girdi: DurusmaGuncelleGirdi,
    kullanici: str = Depends(require_auth),
):
    guncellendi = _dkdb.durusma_guncelle(
        durusma_id, kullanici,
        dava_adi=girdi.dava_adi,
        mahkeme=girdi.mahkeme,
        tarih=girdi.tarih,
        aciklama=girdi.aciklama,
    )
    if not guncellendi:
        raise HTTPException(status_code=404, detail="Duruşma bulunamadı.")
    return _dkdb.durusma_getir(durusma_id, kullanici)


@app.delete("/api/mobil/takvim/{durusma_id}")
async def mobil_takvim_sil(
    durusma_id: str,
    kullanici: str = Depends(require_auth),
):
    silindi = _dkdb.durusma_sil(durusma_id, kullanici)
    if not silindi:
        raise HTTPException(status_code=404, detail="Duruşma bulunamadı.")
    return {"durum": "silindi"}


# ── E37: Mobil OCR ──────────────────────────────────────────────────────────

_IZINLI_MIME = {"image/jpeg", "image/png", "image/webp"}


@app.post("/api/mobil/ocr")
async def mobil_ocr(
    request: Request,
    dosya: UploadFile = File(...),
    kullanici: str = Depends(require_auth),
):
    if dosya.content_type not in _IZINLI_MIME:
        raise HTTPException(status_code=400, detail="Desteklenmeyen format. JPEG, PNG veya WebP gönderin.")
    if not OCR_MEVCUT:
        raise HTTPException(status_code=503, detail="OCR modülü yüklü değil.")
    # Content-Length ön kontrolü: büyük dosyayı RAM'e almadan reddet
    cl = request.headers.get("content-length")
    if cl:
        try:
            if int(cl) > _OCR_MAX_BYTES + 1024:  # 1KB multipart overhead toleransı
                raise HTTPException(status_code=413, detail="Dosya 10MB sınırını aşıyor.")
        except ValueError:
            pass
    icerik = await dosya.read()
    if len(icerik) > _OCR_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Dosya 10MB sınırını aşıyor.")
    try:
        img = PilImage.open(io.BytesIO(icerik)).convert("RGB")
        maks = 1500
        if max(img.size) > maks:
            img.thumbnail((maks, maks), PilImage.LANCZOS)
        img = img.convert("L")
        img = ImageEnhance.Contrast(img).enhance(2.0)
        metin = pytesseract.image_to_string(img, lang="tur+eng")
        return {"metin": metin.strip()}
    except Exception as e:
        logging.error("OCR hatası — kullanici=%s: %s", kullanici, e)
        raise HTTPException(status_code=500, detail="Görüntü işlenemedi. Lütfen tekrar deneyin.")


# ── E39: Büro Finans & Ön Muhasebe ──────────────────────────────────────────

class MuvekkliGirdi(BaseModel):
    ad_soyad: str
    telefon: str = ""
    email: str = ""
    notlar: str = ""


class GelirGirdi(BaseModel):
    dava_adi: str
    toplam_ucret: float
    muvekkil_id: str = ""
    dava_turu: str = ""
    tahsil_edilen: float = 0.0
    durum: str = "beklemede"
    notlar: str = ""


class GelirGuncelle(BaseModel):
    dava_adi: Optional[str] = None
    toplam_ucret: Optional[float] = None
    muvekkil_id: Optional[str] = None
    dava_turu: Optional[str] = None
    tahsil_edilen: Optional[float] = None
    durum: Optional[str] = None
    notlar: Optional[str] = None


class GiderGirdi(BaseModel):
    tur: str
    tutar: float
    tarih: str
    muvekkil_id: str = ""
    aciklama: str = ""
    fatura_var: bool = False


class GiderGuncelle(BaseModel):
    tur: Optional[str] = None
    tutar: Optional[float] = None
    tarih: Optional[str] = None
    muvekkil_id: Optional[str] = None
    aciklama: Optional[str] = None
    fatura_var: Optional[bool] = None


@app.get("/api/finans/muvekkiller")
def finans_muvekkiller_listele(kullanici: str = Depends(require_auth)):
    return _fdb.muvekkilleri_listele(kullanici)


@app.post("/api/finans/muvekkiller", status_code=201)
def finans_muvekkil_olustur(girdi: MuvekkliGirdi, kullanici: str = Depends(require_auth)):
    return _fdb.muvekkil_olustur(
        kullanici, girdi.ad_soyad, girdi.telefon, girdi.email, girdi.notlar
    )


@app.put("/api/finans/muvekkiller/{muvekkil_id}")
def finans_muvekkil_guncelle(
    muvekkil_id: str, girdi: MuvekkliGirdi, kullanici: str = Depends(require_auth)
):
    guncellendi = _fdb.muvekkil_guncelle(
        kullanici, muvekkil_id,
        ad_soyad=girdi.ad_soyad, telefon=girdi.telefon,
        email=girdi.email, notlar=girdi.notlar,
    )
    if not guncellendi:
        raise HTTPException(status_code=404, detail="Müvekkil bulunamadı.")
    return {"durum": "guncellendi"}


@app.delete("/api/finans/muvekkiller/{muvekkil_id}", status_code=204)
def finans_muvekkil_sil(muvekkil_id: str, kullanici: str = Depends(require_auth)):
    if not _fdb.muvekkil_sil(kullanici, muvekkil_id):
        raise HTTPException(status_code=404, detail="Müvekkil bulunamadı.")


@app.get("/api/finans/gelirler")
def finans_gelirleri_listele(kullanici: str = Depends(require_auth)):
    return _fdb.gelirleri_listele(kullanici)


@app.post("/api/finans/gelirler", status_code=201)
def finans_gelir_olustur(girdi: GelirGirdi, kullanici: str = Depends(require_auth)):
    return _fdb.gelir_olustur(
        kullanici, girdi.dava_adi, girdi.toplam_ucret,
        girdi.muvekkil_id, girdi.dava_turu,
        girdi.tahsil_edilen, girdi.durum, girdi.notlar,
    )


@app.put("/api/finans/gelirler/{gelir_id}")
def finans_gelir_guncelle(
    gelir_id: str, girdi: GelirGuncelle, kullanici: str = Depends(require_auth)
):
    alanlar = {k: v for k, v in girdi.model_dump().items() if v is not None}
    if not _fdb.gelir_guncelle(kullanici, gelir_id, **alanlar):
        raise HTTPException(status_code=404, detail="Gelir kaydı bulunamadı.")
    return {"durum": "guncellendi"}


@app.delete("/api/finans/gelirler/{gelir_id}", status_code=204)
def finans_gelir_sil(gelir_id: str, kullanici: str = Depends(require_auth)):
    if not _fdb.gelir_sil(kullanici, gelir_id):
        raise HTTPException(status_code=404, detail="Gelir kaydı bulunamadı.")


@app.get("/api/finans/giderler")
def finans_giderleri_listele(kullanici: str = Depends(require_auth)):
    return _fdb.giderleri_listele(kullanici)


@app.post("/api/finans/giderler", status_code=201)
def finans_gider_olustur(girdi: GiderGirdi, kullanici: str = Depends(require_auth)):
    return _fdb.gider_olustur(
        kullanici, girdi.tur, girdi.tutar, girdi.tarih,
        girdi.muvekkil_id, girdi.aciklama, girdi.fatura_var,
    )


@app.put("/api/finans/giderler/{gider_id}")
def finans_gider_guncelle(
    gider_id: str, girdi: GiderGuncelle, kullanici: str = Depends(require_auth)
):
    alanlar = {k: v for k, v in girdi.model_dump().items() if v is not None}
    if not _fdb.gider_guncelle(kullanici, gider_id, **alanlar):
        raise HTTPException(status_code=404, detail="Gider kaydı bulunamadı.")
    return {"durum": "guncellendi"}


@app.delete("/api/finans/giderler/{gider_id}", status_code=204)
def finans_gider_sil(gider_id: str, kullanici: str = Depends(require_auth)):
    if not _fdb.gider_sil(kullanici, gider_id):
        raise HTTPException(status_code=404, detail="Gider kaydı bulunamadı.")


@app.get("/api/finans/rapor")
def finans_rapor(kullanici: str = Depends(require_auth)):
    return _fdb.rapor_ozet(kullanici)


@app.get("/api/finans/gider-turleri")
def finans_gider_turleri():
    return _fdb.GIDER_TURLERI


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
    """Büro profilini kısmen günceller."""
    mevcut = _bpdb.profil_getir(kullanici) or {}
    guncellenmis = {**mevcut, **{k: v for k, v in girdi.model_dump().items() if v}}
    guncellenmis.pop("kullanici", None)
    guncellenmis.pop("guncellendi", None)
    return _bpdb.profil_kaydet(kullanici, **guncellenmis)


# ── Arabuluculuk ──────────────────────────────────────────────────────────────

class ArabuluculukGirdi(BaseModel):
    taraf1: str
    taraf2: str
    anlasmazlik: str
    dal: str = "ticaret"


@app.post("/api/arabuluculuk", status_code=202)
async def yeni_arabuluculuk(
    girdi: ArabuluculukGirdi,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    """Arabuluculuk dossieri başlatır (başvuru + strateji + tutanak)."""
    if not girdi.taraf1.strip() or not girdi.anlasmazlik.strip():
        return JSONResponse(
            status_code=400,
            content={"hata": "Taraf1 ve anlaşmazlık alanları zorunludur."},
        )

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(
        f"arb:{job_id}",
        mapping={
            "durum": "isleniyor",
            "kullanici": kullanici,
            "baslangic": datetime.now(timezone.utc).isoformat(),
            "sonuc": "",
            "hata": "",
        },
    )
    await r.expire(f"arb:{job_id}", JOB_TTL_HATA)

    arq_pool = request.app.state.arq
    await arq_pool.enqueue_job(
        "process_arabuluculuk",
        job_id,
        girdi.taraf1,
        girdi.taraf2,
        girdi.anlasmazlik,
        girdi.dal,
    )
    return {"job_id": job_id}


@app.get("/api/arabuluculuk/{job_id}")
async def arabuluculuk_durum(
    job_id: str,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    """Arabuluculuk job durumunu döner."""
    r = request.app.state.redis
    veri = await r.hgetall(f"arb:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    normalized = {k.decode() if isinstance(k, bytes) else k: v.decode() if isinstance(v, bytes) else v
                  for k, v in veri.items()}
    _sahiplik_dogrula(normalized.get("kullanici"), kullanici, job_id)
    return normalized


class IcraGirdi(BaseModel):
    alacakli: str
    borclu: str
    anapara: float
    faiz_baslangic: str  # "YYYY-MM-DD"
    takip_turu: str = "ilamsiz"
    faiz_turu: str = "yasal_faiz"


@app.post("/api/icra", status_code=202)
async def yeni_icra(
    girdi: IcraGirdi,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    if not girdi.alacakli.strip() or girdi.anapara <= 0:
        return JSONResponse(status_code=400, content={"hata": "Alacaklı ve anapara zorunludur."})

    job_id = str(uuid.uuid4())
    r = request.app.state.redis
    await r.hset(f"icra:{job_id}", mapping={
        "durum": "isleniyor",
        "kullanici": kullanici,
        "baslangic": datetime.now(timezone.utc).isoformat(),
        "sonuc": "", "hata": "",
    })
    await r.expire(f"icra:{job_id}", JOB_TTL_HATA)
    await request.app.state.arq.enqueue_job(
        "process_icra", job_id,
        girdi.alacakli, girdi.borclu, girdi.anapara,
        girdi.faiz_baslangic, girdi.takip_turu, girdi.faiz_turu,
    )
    return {"job_id": job_id}


@app.get("/api/icra/{job_id}")
async def icra_durum(
    job_id: str,
    request: Request,
    kullanici: str = Depends(require_auth),
):
    r = request.app.state.redis
    veri = await r.hgetall(f"icra:{job_id}")
    if not veri:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    normalized = {k.decode() if isinstance(k, bytes) else k: v.decode() if isinstance(v, bytes) else v
                  for k, v in veri.items()}
    _sahiplik_dogrula(normalized.get("kullanici"), kullanici, job_id)
    return normalized


class RadarTakipGirdi(BaseModel):
    madde: str
    url: str = ""


@app.post("/api/radar/takip", status_code=201)
async def radar_takip_ekle(
    girdi: RadarTakipGirdi,
    kullanici: str = Depends(require_auth),
):
    if not girdi.madde.strip():
        return JSONResponse(status_code=400, content={"hata": "Madde zorunludur."})
    _radar_db.takip_ekle(kullanici, girdi.madde.strip(), girdi.url)
    return {"mesaj": f"'{girdi.madde}' takibe alındı."}


@app.get("/api/radar/takip")
async def radar_takip_listele(kullanici: str = Depends(require_auth)):
    return _radar_db.takip_listele(kullanici)


@app.delete("/api/radar/takip/{madde:path}")
async def radar_takip_sil(madde: str, kullanici: str = Depends(require_auth)):
    _radar_db.takip_sil(kullanici, madde)
    return {"mesaj": f"'{madde}' takipten çıkarıldı."}


@app.get("/api/radar/gecmis")
async def radar_gecmis(kullanici: str = Depends(require_auth)):
    return _radar_db.degisiklik_gecmisi(limit=50)


# ── Web uygulaması (self-servis beta) — /app altında SPA servis ─────────────

WEB_DIST_DIR = os.getenv(
    "WEB_DIST_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_dist"),
)


def _web_dosya_coz(tam_yol: str) -> Optional[str]:
    """/app isteğini web_dist içindeki dosyaya çözer; bilinmeyen yol → index.html.

    Kök dizin dışına çıkma (path traversal) denemeleri fallback'e düşer.
    Dist dizini yoksa None döner (web build bu sunucuda yok).
    """
    # realpath: symlink hedeflerini de çözer — web_dist içine gizlenmiş bir
    # sembolik bağ kök dışına işaret ediyorsa traversal kontrolüne takılır.
    kok = os.path.realpath(WEB_DIST_DIR)
    if not os.path.isdir(kok):
        return None
    aday = os.path.realpath(os.path.join(kok, tam_yol.lstrip("/")))
    if aday != kok and not aday.startswith(kok + os.sep):
        return os.path.join(kok, "index.html")
    if os.path.isfile(aday):
        return aday
    return os.path.join(kok, "index.html")


@app.get("/app{tam_yol:path}", include_in_schema=False)
def web_uygulama(tam_yol: str):
    dosya = _web_dosya_coz(tam_yol)
    if dosya is None or not os.path.isfile(dosya):
        raise HTTPException(
            status_code=404,
            detail="Web uygulaması bu sunucuda derlenmemiş.",
        )
    return FileResponse(dosya)


@app.get("/", response_class=HTMLResponse)
def anasayfa():
    return HTML_FORM


# --- HTML Form ------------------------------------------------------------

HTML_FORM = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Jussi</title>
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

    input[type="text"], input[type="password"] {
      width: 100%;
      background: #0f1117;
      border: 1px solid #2a2d3a;
      border-radius: 6px;
      color: #e8e6e1;
      font-family: inherit;
      font-size: 0.9rem;
      padding: 0.65rem 0.9rem;
      outline: none;
      transition: border-color 0.2s;
    }
    input[type="text"]:focus, input[type="password"]:focus { border-color: #c9a84c; }

    #login-btn {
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
    #login-btn:hover { background: #e0bf6a; }

    .auth-bar {
      display: flex;
      justify-content: flex-end;
      align-items: center;
      gap: 0.75rem;
      margin-bottom: 1.25rem;
      padding-bottom: 1rem;
      border-bottom: 1px solid #2a2d3a;
      font-size: 0.8rem;
      color: #888;
    }
    .auth-bar button {
      background: transparent;
      border: 1px solid #444;
      color: #888;
      padding: 0.3rem 0.8rem;
      border-radius: 4px;
      cursor: pointer;
      font-family: inherit;
      font-size: 0.78rem;
      transition: all 0.2s;
    }
    .auth-bar button:hover { border-color: #c9a84c; color: #c9a84c; }

    footer {
      margin-top: 3rem;
      font-size: 0.72rem;
      color: #444;
      letter-spacing: 0.05em;
    }

    /* --- Yakinda moduller --- */
    .moduller {
      width: 100%;
      max-width: 860px;
      margin-top: 2.5rem;
    }
    .moduller-baslik {
      font-size: 0.7rem;
      letter-spacing: 0.15em;
      color: #555;
      text-transform: uppercase;
      text-align: center;
      margin-bottom: 1.2rem;
    }
    .moduller-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 1rem;
    }
    @media (max-width: 600px) {
      .moduller-grid { grid-template-columns: 1fr; }
    }
    .modul-kart {
      background: #13161f;
      border: 1px solid #222533;
      border-radius: 10px;
      padding: 1.25rem 1.4rem;
      position: relative;
      overflow: hidden;
      opacity: 0;
      transform: translateY(16px);
      animation: kartGiris 0.5s ease forwards;
    }
    .modul-kart:nth-child(1) { animation-delay: 0.05s; }
    .modul-kart:nth-child(2) { animation-delay: 0.15s; }
    .modul-kart:nth-child(3) { animation-delay: 0.25s; }
    .modul-kart:nth-child(4) { animation-delay: 0.35s; }
    @keyframes kartGiris {
      to { opacity: 1; transform: translateY(0); }
    }
    .modul-kart::after {
      content: '';
      position: absolute;
      inset: 0;
      background: linear-gradient(120deg, transparent 30%, rgba(201,168,76,0.04) 50%, transparent 70%);
      background-size: 200% 100%;
      animation: shimmer 3s infinite linear;
    }
    @keyframes shimmer {
      0%   { background-position: 200% 0; }
      100% { background-position: -200% 0; }
    }
    .modul-ikon {
      font-size: 1.5rem;
      margin-bottom: 0.6rem;
      display: block;
    }
    .modul-ad {
      font-size: 0.9rem;
      font-weight: bold;
      color: #9a8060;
      margin-bottom: 0.35rem;
      letter-spacing: 0.04em;
    }
    .modul-aciklama {
      font-size: 0.78rem;
      color: #555;
      line-height: 1.55;
      font-family: 'Georgia', serif;
    }
    .modul-badge {
      position: absolute;
      top: 1rem;
      right: 1rem;
      font-size: 0.62rem;
      letter-spacing: 0.1em;
      color: #5a4a28;
      border: 1px solid #3a3020;
      border-radius: 20px;
      padding: 0.2rem 0.55rem;
      text-transform: uppercase;
      animation: nabiz 2.5s ease-in-out infinite;
    }
    @keyframes nabiz {
      0%, 100% { opacity: 0.5; }
      50%       { opacity: 1; }
    }
  </style>
</head>
<body>
  <header>
    <h1>JUSSI</h1>
    <p>Otonom Yapay Zeka Hukuk Konseyi &mdash; Türk Hukuku</p>
  </header>

  <!-- Login kartı (giriş yapılmamışsa gösterilir) -->
  <div id="login-card" class="card" style="max-width:400px">
    <div class="field">
      <label for="username">Kullanıcı Adı</label>
      <input type="text" id="username" value="jussi" autocomplete="username" />
    </div>
    <div class="field">
      <label for="sifre">Şifre</label>
      <input type="password" id="sifre" autocomplete="current-password"
             onkeydown="if(event.key==='Enter') girisYap()" />
    </div>
    <div id="login-hata" style="display:none;color:#ff7a7a;font-size:0.82rem;margin-top:0.5rem"></div>
    <button id="login-btn" onclick="girisYap()">Giriş Yap</button>
  </div>

  <!-- Ana içerik (giriş yapıldıktan sonra gösterilir) -->
  <div id="main-content" style="display:none;width:100%;display:flex;flex-direction:column;align-items:center;gap:0">

  <div class="card">
    <div class="auth-bar">
      <span id="auth-kullanici"></span>
      <button onclick="cikisYap()">Çıkış</button>
    </div>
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

  <div class="moduller">
    <p class="moduller-baslik">Yakında</p>
    <div class="moduller-grid">
      <div class="modul-kart">
        <span class="modul-badge">Yakında</span>
        <span class="modul-ikon">&#128269;</span>
        <div class="modul-ad">İçtihat Arama</div>
        <div class="modul-aciklama">Yargıtay, Danıştay ve UYAP Emsal kararlarında anlık arama — resmî içtihat kaynaklarına doğrudan bağlantı.</div>
      </div>
      <div class="modul-kart">
        <span class="modul-badge">Yakında</span>
        <span class="modul-ikon">&#128172;</span>
        <div class="modul-ad">Hukuki Asistan</div>
        <div class="modul-aciklama">Mevzuat veritabanına dayalı serbest sohbet — sorularınızı doğal dilde sorun, kaynaklı yanıt alın.</div>
      </div>
      <div class="modul-kart">
        <span class="modul-badge">Yakında</span>
        <span class="modul-ikon">&#128202;</span>
        <div class="modul-ad">Dava Ekonomisi</div>
        <div class="modul-aciklama">TÜFE, faiz, BIST100, Altın ve BTC verisiyle talep tutarının gerçek değer kaybı raporu.</div>
      </div>
      <div class="modul-kart">
        <span class="modul-badge">Yakında</span>
        <span class="modul-ikon">&#9998;</span>
        <div class="modul-ad">Dilekçe Kontrolü</div>
        <div class="modul-aciklama">HMK prosedürel denetim (Katman 1) ve Anti-Hakim stratejik analizi (Katman 2) ile dilekçenizi güçlendirin.</div>
      </div>
    </div>
  </div>

  </div><!-- /main-content -->

  <footer>Jussi &mdash; Otonom Yapay Zeka Hukuk Konseyi</footer>

  <script>
    // --- Auth yönetimi ---

    function getToken() { return localStorage.getItem('jussi_token'); }
    function getUser()  { return localStorage.getItem('jussi_user'); }

    function authHeaders() {
      return { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + getToken() };
    }

    function gosterAnaIcerik() {
      document.getElementById('login-card').style.display = 'none';
      document.getElementById('main-content').style.display = 'flex';
      document.getElementById('auth-kullanici').textContent = getUser();
    }

    function gosterLoginForm() {
      document.getElementById('login-card').style.display = 'block';
      document.getElementById('main-content').style.display = 'none';
    }

    async function girisYap() {
      const username = document.getElementById('username').value.trim();
      const password = document.getElementById('sifre').value;
      const hataEl = document.getElementById('login-hata');
      hataEl.style.display = 'none';
      try {
        const r = await fetch('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username, password }),
        });
        const data = await r.json();
        if (!r.ok) {
          hataEl.textContent = data.detail || 'Giriş başarısız.';
          hataEl.style.display = 'block';
          return;
        }
        localStorage.setItem('jussi_token', data.token);
        localStorage.setItem('jussi_user', data.username);
        gosterAnaIcerik();
      } catch (e) {
        hataEl.textContent = 'Sunucuya bağlanılamadı.';
        hataEl.style.display = 'block';
      }
    }

    async function cikisYap() {
      const token = getToken();
      if (token) {
        await fetch('/api/auth/logout', {
          method: 'POST',
          headers: { 'Authorization': 'Bearer ' + token }
        }).catch(() => {});
      }
      localStorage.removeItem('jussi_token');
      localStorage.removeItem('jussi_user');
      gosterLoginForm();
    }

    // Sayfa yüklenince token kontrolü
    if (getToken()) { gosterAnaIcerik(); } else { gosterLoginForm(); }

    // --- Form işlemleri ---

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

    async function pdfIndir() {
      const jobId = document.getElementById('pdf-btn').getAttribute('data-job');
      const r = await fetch('/api/dava/' + jobId + '/pdf', { headers: authHeaders() });
      if (!r.ok) { alert('PDF indirilemedi.'); return; }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = 'dossier-' + jobId.slice(0,8) + '.pdf'; a.click();
      URL.revokeObjectURL(url);
    }

    async function docxIndir() {
      const jobId = document.getElementById('pdf-btn').getAttribute('data-job');
      const r = await fetch('/api/dava/' + jobId + '/docx', { headers: authHeaders() });
      if (!r.ok) { alert('Word dosyası indirilemedi.'); return; }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = 'dossier-' + jobId.slice(0,8) + '.docx'; a.click();
      URL.revokeObjectURL(url);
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
          headers: authHeaders(),
          body: JSON.stringify(payload),
        });
        if (r.status === 401) { cikisYap(); return; }
        const data = await r.json();
        if (!r.ok) { throw new Error(data.hata || 'Sunucu hatası'); }
        baslatSSE(data.job_id);
      } catch (e) {
        setDurum('hata', 'Hata: ' + e.message);
        btn.disabled = false;
      }
    }

    function baslatSSE(jobId) {
      // EventSource custom header desteklemez — token query param ile geçilir
      const es = new EventSource('/api/dava/' + jobId + '/events?token=' + getToken());
      const ilerlemeEl = document.getElementById('ilerleme-mesaji');

      es.addEventListener('adim', function(e) {
        if (ilerlemeEl) ilerlemeEl.textContent = e.data;
      });

      es.addEventListener('bitti', function(e) {
        es.close();
        if (e.data === 'tamamlandi') {
          fetch('/api/dava/' + jobId, { headers: authHeaders() })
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
