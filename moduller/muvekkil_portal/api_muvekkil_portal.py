"""
moduller/muvekkil_portal/api_muvekkil_portal.py — A4: Müvekkil Portal

Avukat endpoint'leri (require_auth):
  POST /api/muvekkil/davet              → müvekkil davet et (davet linki döner)
  GET  /api/muvekkil/listele            → avukatın tüm müvekkilleri
  POST /api/muvekkil/dava-ata           → müvekkile dava ata
  GET  /api/muvekkil/{mid}/davalar      → müvekkilin davaları (avukat görünümü)
  PATCH /api/muvekkil/dava/{did}        → dava bilgisi güncelle
  POST /api/muvekkil/belge-gonder       → müvekkile belge gönder
  GET  /api/muvekkil/{mid}/belgeler     → müvekkilin belge listesi (avukat görünümü)

Müvekkil endpoint'leri (require_muvekkil_auth):
  POST /api/muvekkil/auth/giris         → magic link token → JWT döner
  GET  /api/muvekkil/ben                → kendi profili
  GET  /api/muvekkil/davalarim          → kendi davaları
  GET  /api/muvekkil/dava/{did}/durum  → AI açıklamalı dava durumu
  GET  /api/muvekkil/belgelerim         → paylaşılan belgeler
  GET  /api/muvekkil/belge/{bid}/indir → belge indir (sayaç artar)
  POST /api/muvekkil/soru               → AI asistan (hukuki olmayan Türkçe)

Web Portal (Jinja2 HTML):
  GET  /portal/giris/{token}            → magic link → JWT cookie → redirect
  GET  /portal/davalar                  → HTML dava listesi (müvekkil)
  GET  /portal/dava/{did}              → HTML dava detay
"""

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

router = APIRouter()
logger = logging.getLogger(__name__)

_UPLOAD_DIR = Path("uploads/muvekkil_belgeler")
_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Lazy importlar
# ---------------------------------------------------------------------------

def _auth():
    from app import require_auth
    return require_auth


def _db():
    from moduller.muvekkil_portal import muvekkil_db
    return muvekkil_db


# ---------------------------------------------------------------------------
# Müvekkil JWT (avukat JWT'sinden ayrı)
# ---------------------------------------------------------------------------

_JWT_SECRET = os.getenv("JWT_SECRET", "degistir-bunu-production-da")
_ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


def _muvekkil_token_olustur(muvekkil_id: str, avukat_id: str) -> str:
    payload = {
        "sub": muvekkil_id,
        "rol": "muvekkil",
        "avukat_id": avukat_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=30),
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm=_ALGORITHM)


async def require_muvekkil_auth(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """Müvekkil JWT doğrulama — avukat JWT'sinden bağımsız."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Müvekkil girişi gerekli.")
    try:
        payload = jwt.decode(credentials.credentials, _JWT_SECRET, algorithms=[_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Oturum süresi doldu.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Geçersiz token.")
    if payload.get("rol") != "muvekkil":
        raise HTTPException(status_code=403, detail="Bu işlem için müvekkil hesabı gerekli.")
    return {"muvekkil_id": payload["sub"], "avukat_id": payload["avukat_id"]}


def _muvekkil_cookie_dogrula(request: Request) -> Optional[dict]:
    """Web portal için cookie'den müvekkil JWT doğrula."""
    token = request.cookies.get("muvekkil_jwt")
    if not token:
        return None
    try:
        payload = jwt.decode(token, _JWT_SECRET, algorithms=[_ALGORITHM])
        if payload.get("rol") != "muvekkil":
            return None
        return {"muvekkil_id": payload["sub"], "avukat_id": payload["avukat_id"]}
    except jwt.PyJWTError:
        return None


# ---------------------------------------------------------------------------
# Pydantic modeller
# ---------------------------------------------------------------------------

class DavetGirdi(BaseModel):
    isim: str
    email: str


class DavaAtaGirdi(BaseModel):
    muvekkil_id: str
    dava_adi: str
    dava_no: str = ""
    mahkeme: str = ""
    durum: str = "devam"
    durum_notu: str = ""


class DavaGuncelleGirdi(BaseModel):
    dava_adi: Optional[str] = None
    dava_no: Optional[str] = None
    mahkeme: Optional[str] = None
    durum: Optional[str] = None
    durum_notu: Optional[str] = None


class SoruGirdi(BaseModel):
    soru: str
    dava_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Yardımcı — AI açıklama
# ---------------------------------------------------------------------------

async def _ai_aciklama_uret(dava: dict) -> str:
    """Dava bilgilerinden müvekkile yönelik sade Türkçe açıklama üretir (70B)."""
    try:
        import litellm
        durum_tr = {"devam": "devam ediyor", "kazanildi": "kazanıldı",
                    "kaybedildi": "kaybedildi", "uzlasma": "uzlaşmayla sonuçlandı"}.get(
                        dava.get("durum", "devam"), dava.get("durum", "devam"))
        prompt = (
            f"Bir avukat müvekkeline dava hakkında bilgi vermek istiyor.\n\n"
            f"Dava adı: {dava.get('dava_adi', '')}\n"
            f"Mahkeme: {dava.get('mahkeme', 'Belirtilmemiş')}\n"
            f"Esas no: {dava.get('dava_no', 'Belirtilmemiş')}\n"
            f"Durum: {durum_tr}\n"
            f"Avukat notu: {dava.get('durum_notu', '')}\n\n"
            f"Lütfen bu davayı müvekkile hitap ederek, hukuki jargon kullanmadan, "
            f"2-3 cümleyle açıkla. 'Davanız...' diye başla."
        )
        resp = await litellm.acompletion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("AI açıklama üretilemedi: %s", e)
        return ""


# ---------------------------------------------------------------------------
# Avukat endpoint'leri
# ---------------------------------------------------------------------------

@router.post("/api/muvekkil/davet", status_code=201)
def muvekkil_davet_et(
    girdi: DavetGirdi,
    kullanici: str = Depends(_auth()),
):
    """Yeni müvekkil oluşturur ve davet linki döner."""
    db = _db()
    db.init_db()
    kayit = db.muvekkil_olustur(
        avukat_id=kullanici,
        isim=girdi.isim,
        email=girdi.email,
    )
    # Gerçek SMTP entegrasyonu VPS'te yapılacak; şimdi link döndürüyoruz
    base = os.getenv("API_BASE_URL", "https://api.jussi.tr")
    davet_link = f"{base}/portal/giris/{kayit['davet_token']}"
    return {
        "muvekkil_id": kayit["id"],
        "isim": kayit["isim"],
        "email": kayit["email"],
        "davet_link": davet_link,
        "mesaj": f"{girdi.isim} için davet linki oluşturuldu.",
    }


@router.get("/api/muvekkil/listele")
def muvekkil_listele(kullanici: str = Depends(_auth())):
    """Avukatın tüm müvekkilleri."""
    db = _db()
    db.init_db()
    return {"muvekkillerr": db.muvekkil_listele(kullanici)}


@router.post("/api/muvekkil/dava-ata", status_code=201)
def dava_ata(
    girdi: DavaAtaGirdi,
    kullanici: str = Depends(_auth()),
):
    """Müvekkile dava atar."""
    db = _db()
    db.init_db()
    # Müvekkil bu avukata ait mi?
    muvekkil = db.muvekkil_getir(girdi.muvekkil_id)
    if not muvekkil or muvekkil["avukat_id"] != kullanici:
        raise HTTPException(404, "Müvekkil bulunamadı.")
    dava = db.dava_ata(
        muvekkil_id=girdi.muvekkil_id,
        avukat_id=kullanici,
        dava_adi=girdi.dava_adi,
        dava_no=girdi.dava_no,
        mahkeme=girdi.mahkeme,
        durum=girdi.durum,
        durum_notu=girdi.durum_notu,
    )
    return dava


@router.get("/api/muvekkil/{muvekkil_id}/davalar")
def avukat_muvekkil_davaları(
    muvekkil_id: str,
    kullanici: str = Depends(_auth()),
):
    """Avukatın belirli müvekkilinin dava listesi."""
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_getir(muvekkil_id)
    if not muvekkil or muvekkil["avukat_id"] != kullanici:
        raise HTTPException(404, "Müvekkil bulunamadı.")
    return {"davalar": db.dava_listele(muvekkil_id)}


@router.patch("/api/muvekkil/dava/{dava_id}")
def dava_guncelle(
    dava_id: str,
    girdi: DavaGuncelleGirdi,
    kullanici: str = Depends(_auth()),
):
    """Dava bilgilerini günceller."""
    db = _db()
    db.init_db()
    guncel = {k: v for k, v in girdi.model_dump().items() if v is not None}
    basari = db.dava_guncelle(dava_id, kullanici, **guncel)
    if not basari:
        raise HTTPException(404, "Dava bulunamadı veya yetki yok.")
    return {"mesaj": "Dava güncellendi."}


@router.post("/api/muvekkil/belge-gonder", status_code=201)
async def belge_gonder(
    muvekkil_id: str = Form(...),
    dava_id: Optional[str] = Form(None),
    aciklama: str = Form(""),
    dosya: UploadFile = File(...),
    kullanici: str = Depends(_auth()),
):
    """Müvekkile belge paylaşır."""
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_getir(muvekkil_id)
    if not muvekkil or muvekkil["avukat_id"] != kullanici:
        raise HTTPException(404, "Müvekkil bulunamadı.")

    # Dosyayı kaydet
    bid = str(uuid.uuid4())
    uzanti = Path(dosya.filename).suffix if dosya.filename else ""
    kayit_yolu = _UPLOAD_DIR / f"{bid}{uzanti}"
    icerik = await dosya.read()
    kayit_yolu.write_bytes(icerik)

    kayit = db.belge_ekle(
        muvekkil_id=muvekkil_id,
        avukat_id=kullanici,
        dava_id=dava_id if dava_id else None,
        dosya_adi=dosya.filename or f"belge{uzanti}",
        dosya_yolu=str(kayit_yolu),
        dosya_boyutu=len(icerik),
        aciklama=aciklama,
    )
    return {"belge_id": kayit["id"], "dosya_adi": kayit["dosya_adi"]}


@router.get("/api/muvekkil/{muvekkil_id}/belgeler")
def avukat_muvekkil_belgeleri(
    muvekkil_id: str,
    kullanici: str = Depends(_auth()),
):
    """Belirli müvekkile paylaşılan belgeler (avukat görünümü)."""
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_getir(muvekkil_id)
    if not muvekkil or muvekkil["avukat_id"] != kullanici:
        raise HTTPException(404, "Müvekkil bulunamadı.")
    return {"belgeler": db.belge_listele(muvekkil_id)}


# ---------------------------------------------------------------------------
# Müvekkil auth endpoint'i
# ---------------------------------------------------------------------------

@router.post("/api/muvekkil/auth/giris")
def muvekkil_giris(token: str):
    """Magic link token → müvekkil JWT döner (tek kullanımlık)."""
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_token_dogrula(token)
    if not muvekkil:
        raise HTTPException(401, "Geçersiz veya süresi dolmuş davet linki.")
    jwt_token = _muvekkil_token_olustur(muvekkil["id"], muvekkil["avukat_id"])
    return {
        "access_token": jwt_token,
        "token_type": "bearer",
        "isim": muvekkil["isim"],
    }


# ---------------------------------------------------------------------------
# Müvekkil endpoint'leri
# ---------------------------------------------------------------------------

@router.get("/api/muvekkil/ben")
def muvekkil_ben(auth: dict = Depends(require_muvekkil_auth)):
    """Müvekkil kendi profilini görür."""
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_getir(auth["muvekkil_id"])
    if not muvekkil:
        raise HTTPException(404, "Profil bulunamadı.")
    # Hassas alanları çıkar
    muvekkil.pop("davet_token", None)
    return muvekkil


@router.get("/api/muvekkil/davalarim")
def muvekkil_davalarim(auth: dict = Depends(require_muvekkil_auth)):
    """Müvekkilin dava listesi."""
    db = _db()
    db.init_db()
    return {"davalar": db.dava_listele(auth["muvekkil_id"])}


@router.get("/api/muvekkil/dava/{dava_id}/durum")
async def muvekkil_dava_durum(
    dava_id: str,
    auth: dict = Depends(require_muvekkil_auth),
):
    """AI açıklamalı dava durumu. Cache 24 saat geçerliyse yeniden üretmez."""
    db = _db()
    db.init_db()
    dava = db.dava_getir(dava_id)
    if not dava or dava["muvekkil_id"] != auth["muvekkil_id"]:
        raise HTTPException(404, "Dava bulunamadı.")

    # AI açıklama cache kontrolü (24 saat)
    aciklama = dava.get("ai_aciklama", "")
    aciklama_tar = dava.get("ai_aciklama_tar")
    if aciklama_tar:
        try:
            tar = datetime.fromisoformat(aciklama_tar)
            if (datetime.now(timezone.utc) - tar).total_seconds() < 86400 and aciklama:
                return {"dava": dava, "ai_aciklama": aciklama}
        except ValueError:
            pass

    # Yeni açıklama üret
    yeni_aciklama = await _ai_aciklama_uret(dava)
    if yeni_aciklama:
        db.dava_guncelle(
            dava_id, dava["avukat_id"],
            ai_aciklama=yeni_aciklama,
            ai_aciklama_tar=datetime.now(timezone.utc).isoformat(),
        )
        dava["ai_aciklama"] = yeni_aciklama

    return {"dava": dava, "ai_aciklama": dava.get("ai_aciklama", "")}


@router.get("/api/muvekkil/belgelerim")
def muvekkil_belgelerim(auth: dict = Depends(require_muvekkil_auth)):
    """Müvekkile paylaşılan belgeler."""
    db = _db()
    db.init_db()
    return {"belgeler": db.belge_listele(auth["muvekkil_id"])}


@router.get("/api/muvekkil/belge/{belge_id}/indir")
def muvekkil_belge_indir(
    belge_id: str,
    auth: dict = Depends(require_muvekkil_auth),
):
    """Belge indirir, görüntülenme sayacını artırır."""
    db = _db()
    db.init_db()
    belge = db.belge_getir(belge_id)
    if not belge or belge["muvekkil_id"] != auth["muvekkil_id"]:
        raise HTTPException(404, "Belge bulunamadı.")
    yol = Path(belge["dosya_yolu"])
    if not yol.exists():
        raise HTTPException(404, "Dosya sunucuda bulunamadı.")
    db.belge_indirildi_isaretele(belge_id)
    return FileResponse(
        path=str(yol),
        filename=belge["dosya_adi"],
        media_type="application/octet-stream",
    )


@router.post("/api/muvekkil/soru")
async def muvekkil_soru(
    girdi: SoruGirdi,
    auth: dict = Depends(require_muvekkil_auth),
):
    """AI müvekkil asistanı — hukuki olmayan sade Türkçe yanıt."""
    try:
        import litellm
        db = _db()
        db.init_db()

        baglam = ""
        if girdi.dava_id:
            dava = db.dava_getir(girdi.dava_id)
            if dava and dava["muvekkil_id"] == auth["muvekkil_id"]:
                baglam = (
                    f"Dava: {dava.get('dava_adi', '')}, "
                    f"Durum: {dava.get('durum', '')}, "
                    f"Not: {dava.get('durum_notu', '')}\n\n"
                )

        system = (
            "Sen bir hukuk bürosunun müvekkil asistanısın. "
            "Müvekkile davasıyla ilgili soruları ANLAŞILIR, teknik olmayan sade Türkçeyle yanıtla. "
            "KESİNLİKLE hukuki tavsiye verme. "
            "Avukatlık yorumu gerektiren sorularda: 'Bu soruyu avukatınıza iletebilirsiniz.' de. "
            "Kısa ve net yanıtlar ver."
        )
        prompt = baglam + girdi.soru

        resp = await litellm.acompletion(
            model="together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            max_tokens=400,
            temperature=0.3,
        )
        yanit = resp.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("Müvekkil asistan hatası: %s", e)
        yanit = "Şu an bu soruya yanıt veremiyorum. Lütfen avukatınızla iletişime geçin."

    return {"yanit": yanit}


# ---------------------------------------------------------------------------
# Web Portal (Jinja2) — portal.jussi.tr/portal/
# ---------------------------------------------------------------------------

@router.get("/portal/giris/{token}", response_class=HTMLResponse)
async def portal_giris(token: str, request: Request):
    """Magic link → JWT cookie set eder → /portal/davalar'a yönlendirir."""
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_token_dogrula(token)
    if not muvekkil:
        return HTMLResponse(
            content=_portal_hata_html("Geçersiz veya kullanılmış davet linki."),
            status_code=400,
        )
    jwt_token = _muvekkil_token_olustur(muvekkil["id"], muvekkil["avukat_id"])
    resp = RedirectResponse(url="/portal/davalar", status_code=302)
    resp.set_cookie(
        "muvekkil_jwt", jwt_token,
        max_age=30 * 24 * 3600,
        httponly=True,
        samesite="lax",
    )
    return resp


@router.get("/portal/davalar", response_class=HTMLResponse)
async def portal_davalar(request: Request):
    """Web portal — müvekkilin dava listesi."""
    auth = _muvekkil_cookie_dogrula(request)
    if not auth:
        return HTMLResponse(content=_portal_hata_html("Oturum açmanız gerekiyor."), status_code=401)
    db = _db()
    db.init_db()
    muvekkil = db.muvekkil_getir(auth["muvekkil_id"])
    davalar = db.dava_listele(auth["muvekkil_id"])
    return HTMLResponse(content=_portal_davalar_html(muvekkil, davalar))


@router.get("/portal/dava/{dava_id}", response_class=HTMLResponse)
async def portal_dava_detay(dava_id: str, request: Request):
    """Web portal — dava detay sayfası."""
    auth = _muvekkil_cookie_dogrula(request)
    if not auth:
        return HTMLResponse(content=_portal_hata_html("Oturum açmanız gerekiyor."), status_code=401)
    db = _db()
    db.init_db()
    dava = db.dava_getir(dava_id)
    if not dava or dava["muvekkil_id"] != auth["muvekkil_id"]:
        return HTMLResponse(content=_portal_hata_html("Dava bulunamadı."), status_code=404)
    belgeler = [b for b in db.belge_listele(auth["muvekkil_id"]) if b.get("dava_id") == dava_id]
    return HTMLResponse(content=_portal_dava_detay_html(dava, belgeler))


# ---------------------------------------------------------------------------
# HTML şablonları (inline, Tailwind CDN)
# ---------------------------------------------------------------------------

_PORTAL_CSS = """
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script src="https://cdn.tailwindcss.com"></script>
<style>body{font-family:system-ui,sans-serif;background:#0d1117;color:#e6edf3}</style>
"""

_PORTAL_HEADER = """
<header class="bg-gray-900 border-b border-gray-700 px-4 py-3 flex items-center gap-3">
  <span class="text-amber-400 font-bold text-lg">⚖️ Jussi</span>
  <span class="text-gray-400 text-sm">Müvekkil Portalı</span>
</header>
"""


def _portal_hata_html(mesaj: str) -> str:
    return f"""<!DOCTYPE html><html><head>{_PORTAL_CSS}<title>Hata</title></head>
<body>{_PORTAL_HEADER}
<div class="max-w-lg mx-auto mt-16 p-6 bg-gray-900 rounded-xl border border-red-800 text-center">
  <div class="text-red-400 text-4xl mb-4">⚠️</div>
  <p class="text-gray-300">{mesaj}</p>
  <p class="text-gray-500 text-sm mt-3">Lütfen avukatınızla iletişime geçin.</p>
</div></body></html>"""


def _durum_badge(durum: str) -> str:
    renk = {"devam": "bg-blue-900 text-blue-300", "kazanildi": "bg-green-900 text-green-300",
             "kaybedildi": "bg-red-900 text-red-300", "uzlasma": "bg-amber-900 text-amber-300"}
    ad = {"devam": "Devam Ediyor", "kazanildi": "Kazanıldı",
          "kaybedildi": "Kaybedildi", "uzlasma": "Uzlaşma"}
    cls = renk.get(durum, "bg-gray-800 text-gray-300")
    return f'<span class="px-2 py-0.5 rounded-full text-xs font-medium {cls}">{ad.get(durum, durum)}</span>'


def _portal_davalar_html(muvekkil: dict, davalar: list) -> str:
    isim = muvekkil.get("isim", "") if muvekkil else ""
    dava_html = ""
    if not davalar:
        dava_html = '<p class="text-gray-500 text-center py-8">Henüz dava eklenmemiş.</p>'
    else:
        for d in davalar:
            badge = _durum_badge(d.get("durum", "devam"))
            dava_html += f"""
<a href="/portal/dava/{d['id']}" class="block bg-gray-800 hover:bg-gray-750 border border-gray-700
   hover:border-amber-600 rounded-xl p-4 transition-colors">
  <div class="flex items-start justify-between gap-2">
    <div>
      <div class="font-semibold text-white">{d.get('dava_adi','')}</div>
      <div class="text-gray-400 text-sm mt-0.5">{d.get('mahkeme','') or 'Mahkeme belirtilmemiş'}
        {(' · Esas: ' + d['dava_no']) if d.get('dava_no') else ''}</div>
    </div>
    {badge}
  </div>
  {('<p class="text-amber-300 text-sm mt-2">' + d['ai_aciklama'][:120] + '…</p>') if d.get('ai_aciklama') else ''}
</a>"""

    return f"""<!DOCTYPE html><html><head>{_PORTAL_CSS}<title>Davalarım — Jussi</title></head>
<body>{_PORTAL_HEADER}
<div class="max-w-2xl mx-auto px-4 py-8">
  <h1 class="text-xl font-bold text-amber-400 mb-1">Merhaba, {isim}</h1>
  <p class="text-gray-400 text-sm mb-6">Dava takip panelinize hoş geldiniz.</p>
  <div class="flex flex-col gap-3">{dava_html}</div>
</div></body></html>"""


def _portal_dava_detay_html(dava: dict, belgeler: list) -> str:
    badge = _durum_badge(dava.get("durum", "devam"))
    aciklama = dava.get("ai_aciklama", "")
    belge_html = ""
    if belgeler:
        for b in belgeler:
            boy_kb = round(b.get("dosya_boyutu", 0) / 1024, 1)
            belge_html += f"""
<div class="flex items-center justify-between bg-gray-800 rounded-lg px-4 py-3 border border-gray-700">
  <div>
    <div class="text-white font-medium text-sm">{b.get('dosya_adi','')}</div>
    <div class="text-gray-500 text-xs">{boy_kb} KB · {b.get('aciklama','') or 'Açıklama yok'}</div>
  </div>
  <a href="/api/muvekkil/belge/{b['id']}/indir"
     class="px-3 py-1 text-xs bg-amber-700 hover:bg-amber-600 text-white rounded-lg transition-colors">
    İndir
  </a>
</div>"""

    return f"""<!DOCTYPE html><html><head>{_PORTAL_CSS}<title>{dava.get('dava_adi','Dava')} — Jussi</title></head>
<body>{_PORTAL_HEADER}
<div class="max-w-2xl mx-auto px-4 py-8">
  <a href="/portal/davalar" class="text-gray-400 hover:text-amber-400 text-sm mb-4 inline-block">← Tüm davalar</a>
  <div class="bg-gray-900 rounded-xl border border-gray-700 p-6 mb-6">
    <div class="flex items-start justify-between gap-2 mb-3">
      <h1 class="text-xl font-bold text-white">{dava.get('dava_adi','')}</h1>
      {badge}
    </div>
    <div class="text-gray-400 text-sm mb-4">
      {dava.get('mahkeme','') or 'Mahkeme belirtilmemiş'}
      {(' · Esas: ' + dava['dava_no']) if dava.get('dava_no') else ''}
    </div>
    {('<div class="bg-amber-950 border border-amber-800 rounded-lg p-4"><p class="text-amber-200 text-sm">' + aciklama + '</p></div>') if aciklama else ''}
    {('<p class="text-gray-400 text-sm mt-3">' + dava['durum_notu'] + '</p>') if dava.get('durum_notu') else ''}
  </div>
  {('<div><h2 class="text-base font-semibold text-gray-300 mb-3">Paylaşılan Belgeler</h2><div class="flex flex-col gap-2">' + belge_html + '</div></div>') if belgeler else ''}
</div></body></html>"""
