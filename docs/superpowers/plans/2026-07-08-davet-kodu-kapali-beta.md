# Davet Kodu (Kapalı Beta) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: subagent-driven-development. Steps use checkbox syntax.

**Goal:** Kapalı beta için tek kullanımlık davet kodları — admin üretir, kayıt kodla kilitlenir, admin panelinden takip edilir.

**Architecture:** `davet_kodlari` tablosu (kod + kullanan + tarihler). Kayıt akışı: `/api/auth/kayit` kodu doğrular (geçersiz/kullanılmış → 400), `/api/auth/dogrula` hesabı oluştururken kodu atomik olarak tüketir (race → 409). Admin uçları mevcut `_admin_gerektir()` ile korunur. Frontend: admin-only "Davet Kodları" sekmesi + KayitPage'e kod alanı.

**Ortam notu:** Backend pytest bu Mac'te YOK — `py_compile` + subagent'ın kendi mantık okuması; gerçek testler VPS'te. Frontend vitest/tsc çalışır.

**Kararlar (kullanıcı):** tek kullanımlık kodlar + admin paneli (UI).

---

## Dosya Haritası

| Dosya | İş |
|-------|-----|
| `db.py` | `davet_kodlari` tablosu + `davet_kodu_uret/gecerli_mi/kullan/listele` |
| `kayit.py` | KayitGirdi'ye `davet_kodu`; kayit doğrular, dogrula atomik tüketir |
| `app.py` | 2 admin ucu (üret/listele) + `/api/kullanici/ben`'e `is_admin` |
| `tests/test_kayit.py` | kod doğrulama + tüketim + admin auth testleri |
| `desktop/src/DavetKodlariSekmesi.tsx` (yeni) | admin panel: üret, listele, kopyala |
| `desktop/src/Dashboard.tsx` | is_admin çek, admin-only sekme kaydı |
| `desktop/src/KayitPage.tsx` | "Davet Kodu" alanı |
| `desktop/src/test/davet_kodlari.test.tsx` (yeni) | panel smoke |

---

### Task 1: db.py — davet_kodlari tablosu + CRUD

**Files:** Modify `db.py`

- [ ] **Step 1: _SCHEMA'ya tablo ekle** (job_history CREATE'inden sonra, INDEX'lerden önce):
```sql
CREATE TABLE IF NOT EXISTS davet_kodlari (
    kod          VARCHAR(20)  PRIMARY KEY,
    olusturan    VARCHAR(50),
    kullanan     VARCHAR(255),
    kullanildi   TIMESTAMPTZ,
    olusturuldu  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
```

- [ ] **Step 2: Fonksiyonları ekle** (dosya sonuna, Job Geçmişi bölümünden önce ya da sonra):
```python
import secrets as _secrets


def davet_kodu_uret(adet: int, olusturan: str) -> list[str]:
    """`adet` adet benzersiz tek kullanımlık davet kodu üretir ve döner."""
    adet = max(1, min(adet, 100))
    kodlar = []
    with _conn() as conn:
        with conn.cursor() as cur:
            for _ in range(adet):
                for _deneme in range(5):
                    kod = _secrets.token_hex(4).upper()  # 8 hane, örn. "A3F9C1B2"
                    try:
                        cur.execute(
                            "INSERT INTO davet_kodlari (kod, olusturan) VALUES (%s, %s)",
                            (kod, olusturan),
                        )
                        kodlar.append(kod)
                        break
                    except psycopg2.errors.UniqueViolation:
                        conn.rollback()  # çakışma — yeniden dene
                        continue
    return kodlar


def davet_kodu_gecerli_mi(kod: str) -> bool:
    """Kod var ve henüz kullanılmadıysa True."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM davet_kodlari WHERE kod = %s AND kullanan IS NULL",
                (kod,),
            )
            return cur.fetchone() is not None


def davet_kodu_kullan(kod: str, kullanan: str) -> bool:
    """Kodu atomik olarak tüketir. Bir satır güncellendiyse True (yarış-güvenli)."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE davet_kodlari SET kullanan = %s, kullanildi = NOW() "
                "WHERE kod = %s AND kullanan IS NULL RETURNING kod",
                (kullanan, kod),
            )
            return cur.fetchone() is not None


def davet_kodlari_listele() -> list[dict]:
    """Tüm kodları durumuyla döner (yeni üretilen üstte)."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT kod, olusturan, kullanan, kullanildi, olusturuldu "
                "FROM davet_kodlari ORDER BY olusturuldu DESC"
            )
            rows = cur.fetchall()
    return [{
        "kod": r[0], "olusturan": r[1], "kullanan": r[2],
        "kullanildi": r[3].isoformat() if r[3] else None,
        "olusturuldu": r[4].isoformat() if r[4] else "",
    } for r in rows]
```
Not: `_secrets` alias'ı, dosyanın başında zaten `import secrets` yoksa eklenir; varsa doğrudan `secrets` kullan. (db.py başını kontrol et.)

- [ ] **Step 3:** `python3 -m py_compile db.py` → sessiz
- [ ] **Step 4: Commit** `feat(db): davet_kodlari tablosu + tek kullanımlık kod CRUD`

---

### Task 2: kayit.py — kayıtta kod doğrula + dogrula'da tüket (TDD)

**Files:** Modify `kayit.py`, `tests/test_kayit.py`

- [ ] **Step 1: SahteDb'ye kod desteği ekle** (test) — `tests/test_kayit.py` içindeki `SahteDb`'ye:
```python
    def davet_kodu_gecerli_mi(self, kod):
        return kod in getattr(self, "gecerli_kodlar", {"BETA1234"}) and kod not in getattr(self, "kullanilan_kodlar", set())

    def davet_kodu_kullan(self, kod, kullanan):
        self.__dict__.setdefault("kullanilan_kodlar", set())
        if kod in self.kullanilan_kodlar:
            return False
        self.kullanilan_kodlar.add(kod)
        return True
```

- [ ] **Step 2: Failing testler** (test_kayit.py sonuna):
```python
def test_kayit_gecersiz_davet_kodu_400(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "a@b.com", "sifre": "gizli1234", "davet_kodu": "YANLIS"})
    assert r.status_code == 400


def test_kayit_gecerli_davet_kodu_200(kayit_client):
    r = kayit_client.post("/api/auth/kayit",
                          json={"email": "a@b.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    assert r.status_code == 200


def test_dogrula_davet_kodunu_tuketir(kayit_client):
    kayit_client.post("/api/auth/kayit",
                      json={"email": "a@b.com", "sifre": "gizli1234", "davet_kodu": "BETA1234"})
    kod = kayit_client.sahte_redis.veri["kayit:a@b.com"]["kod"]
    r = kayit_client.post("/api/auth/dogrula", json={"email": "a@b.com", "kod": kod})
    assert r.status_code == 200
    assert "BETA1234" in kayit_client.sahte_db.kullanilan_kodlar
```

- [ ] **Step 3: kayit.py — KayitGirdi + kayit + dogrula**
   - `KayitGirdi`'ye alan: `davet_kodu: str`
   - `kayit()` içinde, e-posta/şifre doğrulamasından sonra, mevcut-kullanıcı kontrolünden önce:
```python
    kod = girdi.davet_kodu.strip().upper()
    try:
        if not _db.davet_kodu_gecerli_mi(kod):
            raise HTTPException(status_code=400, detail="Geçersiz veya kullanılmış davet kodu.")
    except HTTPException:
        raise
    except Exception:
        logger.exception("Davet kodu kontrolü başarısız")
        raise HTTPException(status_code=503, detail="Kayıt şu anda yapılamıyor. Lütfen daha sonra tekrar deneyin.")
```
   - Redis pending hash'e kodu ekle: `mapping={"kod": kod_dogrulama, "sifre_hash": sifre_hash, "davet_kodu": kod}` (mevcut hset'e `davet_kodu` ekle; değişken adı çakışmasına dikkat — doğrulama kodu ile davet kodunu ayrı adlandır, örn. `dogrulama_kodu`).
   - `dogrula()` içinde, hesap oluşturmadan HEMEN ÖNCE kodu atomik tüket:
```python
    davet_kodu = kayit_verisi.get("davet_kodu", "")
    if davet_kodu and not _db.davet_kodu_kullan(davet_kodu, email):
        raise HTTPException(status_code=409, detail="Davet kodu bu sırada kullanıldı. Yeni bir kod isteyin.")
```
   (Sonra `create_deneme_kullanici` çağrısı gelir.)

- [ ] **Step 4:** pytest varsa çalıştır; yoksa `python3 -m py_compile kayit.py tests/test_kayit.py`
- [ ] **Step 5: Commit** `feat(kayit): kayıt davet koduyla kilitlendi (tek kullanımlık, atomik tüketim)`

---

### Task 3: app.py — admin uçları + is_admin

**Files:** Modify `app.py`

- [ ] **Step 1: /api/kullanici/ben'e is_admin ekle** — dönüş dict'ine `"is_admin": user.get("is_admin", False),` (ve user None dalındaki dict'e de `"is_admin": False`).

- [ ] **Step 2: Admin uçları** (diğer `/api/admin/` uçlarının yanına):
```python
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
```
Not: `BaseModel` app.py'de zaten import'lu (diğer Girdi modelleri var); değilse `from pydantic import BaseModel`.

- [ ] **Step 3:** `python3 -m py_compile app.py`
- [ ] **Step 4: Commit** `feat(app): admin davet kodu üret/listele uçları + kullanici/ben'e is_admin`

---

### Task 4: Frontend — KayitPage kod alanı + admin sekme + DavetKodlariSekmesi (vitest)

**Files:** Modify `KayitPage.tsx`, `Dashboard.tsx`; Create `DavetKodlariSekmesi.tsx`, `test/davet_kodlari.test.tsx`

- [ ] **Step 1: KayitPage — "Davet Kodu" alanı**
   - state: `const [davetKodu, setDavetKodu] = useState("");`
   - E-posta alanının ÜSTÜNE bir `login-field` ekle: label "Davet Kodu", input required, placeholder "Size gönderilen kod", `value={davetKodu}`.
   - `kodGonder`'deki fetch body'sine ekle: `body: JSON.stringify({ email, sifre, davet_kodu: davetKodu })`

- [ ] **Step 2: DavetKodlariSekmesi.tsx (yeni)** — admin panel:
```tsx
/**
 * DavetKodlariSekmesi.tsx — Admin: tek kullanımlık davet kodu üret + takip.
 */
import { useState, useEffect, useCallback } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { Ikon } from "./icons";

interface Kod {
    kod: string; olusturan: string | null; kullanan: string | null;
    kullanildi: string | null; olusturuldu: string;
}

export default function DavetKodlariSekmesi() {
    const { token } = useAuth();
    const [kodlar, setKodlar] = useState<Kod[]>([]);
    const [adet, setAdet]     = useState(5);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata]     = useState<string | null>(null);
    const [kopyalanan, setKopyalanan] = useState<string | null>(null);

    const h = { Authorization: `Bearer ${token}` };

    const yukle = useCallback(async () => {
        try {
            const r = await fetch(`${API_BASE}/api/admin/davet-kodlari`, { headers: h });
            if (r.ok) setKodlar(await r.json());
        } catch { /* sessiz */ }
    }, [token]);

    useEffect(() => { yukle(); }, [yukle]);

    async function uret() {
        setYukleniyor(true); setHata(null);
        try {
            const r = await fetch(`${API_BASE}/api/admin/davet-kodu`, {
                method: "POST",
                headers: { ...h, "Content-Type": "application/json" },
                body: JSON.stringify({ adet }),
            });
            if (!r.ok) throw new Error("Kod üretilemedi.");
            await yukle();
        } catch (e) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally { setYukleniyor(false); }
    }

    const kullanilmayan = kodlar.filter(k => !k.kullanan).length;

    return (
        <div style={{ padding: 24, maxWidth: 720, margin: "0 auto" }}>
            <h2 style={{ color: "var(--gold)", fontSize: "1.25rem", fontWeight: 600, display: "flex", alignItems: "center", gap: 6 }}>
                <Ikon name="anahtar" size={16} /> Davet Kodları
            </h2>
            <p style={{ color: "var(--silver-dim)", fontSize: "0.85rem", marginTop: 4 }}>
                Kapalı beta için tek kullanımlık kodlar. {kullanilmayan} kullanılmamış kod var.
            </p>

            <div style={{ display: "flex", alignItems: "center", gap: 8, margin: "16px 0" }}>
                <input type="number" min={1} max={100} value={adet}
                    onChange={e => setAdet(Math.max(1, Math.min(100, Number(e.target.value) || 1)))}
                    style={{ width: 72, background: "var(--bg-1)", border: "1px solid var(--border-silver)", borderRadius: 6, padding: "8px 10px", color: "var(--text)" }} />
                <button onClick={uret} disabled={yukleniyor}
                    style={{ background: "var(--gold-dim)", color: "var(--bg)", border: "none", borderRadius: 6, padding: "8px 16px", fontWeight: 600, cursor: yukleniyor ? "not-allowed" : "pointer" }}>
                    {yukleniyor ? "Üretiliyor…" : "Kod Üret"}
                </button>
            </div>
            {hata && <div style={{ color: "var(--error-text)", fontSize: "0.85rem", marginBottom: 8 }}>{hata}</div>}

            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {kodlar.length === 0 ? (
                    <div style={{ color: "var(--silver-dim)", fontSize: "0.9rem", padding: "24px 0", textAlign: "center" }}>
                        Henüz kod üretilmedi.
                    </div>
                ) : kodlar.map(k => (
                    <div key={k.kod} style={{
                        display: "flex", alignItems: "center", justifyContent: "space-between",
                        background: "var(--bg-1)", border: "1px solid var(--border-silver)", borderRadius: 8, padding: "10px 14px",
                        opacity: k.kullanan ? 0.55 : 1,
                    }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                            <code style={{ color: "var(--gold)", fontSize: "0.95rem", letterSpacing: "0.08em" }}>{k.kod}</code>
                            {k.kullanan
                                ? <span style={{ fontSize: "0.78rem", color: "var(--silver-dim)" }}>· {k.kullanan} ({(k.kullanildi || "").slice(0, 10)})</span>
                                : <span style={{ fontSize: "0.72rem", color: "var(--success)", border: "1px solid var(--success-border)", borderRadius: 4, padding: "1px 6px" }}>kullanılmadı</span>}
                        </div>
                        {!k.kullanan && (
                            <button onClick={() => { navigator.clipboard.writeText(k.kod); setKopyalanan(k.kod); }}
                                style={{ background: "transparent", border: "none", color: kopyalanan === k.kod ? "var(--success)" : "var(--silver-dim)", cursor: "pointer", fontSize: "0.78rem", display: "inline-flex", alignItems: "center", gap: 4 }}>
                                <Ikon name="kopyala" size={13} /> {kopyalanan === k.kod ? "Kopyalandı" : "Kopyala"}
                            </button>
                        )}
                    </div>
                ))}
            </div>
        </div>
    );
}
```
   Not: `anahtar` ikonu yoksa `Ikon`'da mevcut bir ada düş (örn. `kilit`/`liste`) — `icons.tsx`'te kontrol et.

- [ ] **Step 3: Dashboard — is_admin çek + admin-only sekme**
   - Yeni state: `const [isAdmin, setIsAdmin] = useState(false);`
   - `useEffect` ile bir kez `/api/kullanici/ben` çek, `setIsAdmin(d.is_admin === true)`.
   - `import DavetKodlariSekmesi from "./DavetKodlariSekmesi";`
   - SEKMELER'e admin sekmesini yalnızca isAdmin ise ekle. En temiz: `SEKMELER` sabit kalır; render/görünür-sekme listesini `const gorunurSekmeler = isAdmin ? [...SEKMELER, ADMIN_SEKME] : SEKMELER;` gibi türet. `ADMIN_SEKME = { id: "davet_kodlari", label: "Davet Kodları", Icon: Icons.Abonelik, aciklama: "Kapalı beta davet kodları" }`.
   - Grup/sidebar render'ında `gorunurSekmeler` kullan; içerik render'ına `{aktifSekme === "davet_kodlari" && isAdmin && <DavetKodlariSekmesi />}` ekle.
   - Grup yapısı (`GRUPLAR`) kullanılıyorsa admin sekmesini "Büro" grubuna koşullu ekle veya ayrı satır olarak göster — mevcut yapıya uydur (Dashboard'ı oku).

- [ ] **Step 4: KayitPage testini güncelle** — `test/kayit_page.test.tsx`'te "Davet Kodu" alanının varlığını doğrula (yeni assertion) ve mevcut alan sayımı kırılıyorsa uzlaştır.

- [ ] **Step 5: DavetKodlariSekmesi smoke test** — `test/davet_kodlari.test.tsx`:
```tsx
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import DavetKodlariSekmesi from "../DavetKodlariSekmesi";

vi.mock("../AuthContext", () => ({
    API_BASE: "http://test",
    useAuth: () => ({ token: "t" }),
}));

beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve([]) })));
});

describe("DavetKodlariSekmesi", () => {
    it("hatasız render + Kod Üret butonu", () => {
        render(<DavetKodlariSekmesi />);
        expect(screen.getByRole("button", { name: /kod üret/i })).toBeInTheDocument();
    });
    it("kod listesi için fetch çağrılır", () => {
        render(<DavetKodlariSekmesi />);
        expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/api/admin/davet-kodlari"), expect.any(Object));
    });
});
```

- [ ] **Step 6:** `cd desktop && npx vitest run` (hepsi yeşil) + `npx tsc --noEmit 2>&1 | wc -l` (872 — yeni hata yok)
- [ ] **Step 7: Commit** `feat(web): davet kodu alanı + admin Davet Kodları paneli`

---

## Deploy Sonrası (VPS)
1. `davet_kodlari` tablosu `_SCHEMA` ile idempotent oluşur — ayrı migration yok.
2. Kendinize admin verin: DB'de `UPDATE users SET is_admin=true WHERE username='<siz>'` (veya mevcut admin ucu).
3. Dashboard'da "Davet Kodları" sekmesinden kod üretip beta kullanıcılarına gönderin.
4. Landing "14 GÜN ÜCRETSİZ BAŞLA" CTA'sı `/app/kayit`'e gidiyor; artık kod da isteniyor.
