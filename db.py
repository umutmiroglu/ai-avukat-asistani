"""
db.py — PostgreSQL kullanıcı ve job geçmişi yönetimi.

Ortam değişkenleri:
  POSTGRES_HOST      (varsayılan: localhost)
  POSTGRES_PORT      (varsayılan: 5432)
  POSTGRES_DB        (varsayılan: jussi)
  POSTGRES_USER      (varsayılan: jussi)
  POSTGRES_PASSWORD  — zorunlu production'da
"""
from __future__ import annotations

import logging
import os
import secrets as _secrets
from contextlib import contextmanager
from typing import Optional

import bcrypt
import psycopg2
import psycopg2.pool

logger = logging.getLogger(__name__)

# ── Bağlantı havuzu ───────────────────────────────────────────────────────────

_pool: Optional[psycopg2.pool.ThreadedConnectionPool] = None


def _dsn() -> str:
    password = os.getenv("POSTGRES_PASSWORD", "degistir")
    if password == "degistir":
        logger.warning(
            "POSTGRES_PASSWORD varsayılan 'degistir' değerinde! "
            "Production'da güçlü bir şifre kullanın."
        )
    return (
        f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
        f"port={os.getenv('POSTGRES_PORT', '5432')} "
        f"dbname={os.getenv('POSTGRES_DB', 'jussi')} "
        f"user={os.getenv('POSTGRES_USER', 'jussi')} "
        f"password={password}"
    )


def init_db() -> None:
    """Bağlantı havuzunu başlatır ve şemayı oluşturur. Lifespan'de çağrılır."""
    global _pool
    _pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=10, dsn=_dsn())
    _create_schema()


@contextmanager
def _conn():
    """Thread-safe bağlantı context manager'ı."""
    assert _pool is not None, "db.init_db() çağrılmamış."
    conn = _pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        _pool.putconn(conn)


# ── Şema ──────────────────────────────────────────────────────────────────────

TIERS = ("stajyer", "solo_pro", "buro_standard", "buro_pro", "deneme")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              SERIAL PRIMARY KEY,
    username        VARCHAR(50)  UNIQUE NOT NULL,
    email           VARCHAR(255) UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    tier            VARCHAR(20)  NOT NULL DEFAULT 'stajyer',
    is_active       BOOLEAN      NOT NULL DEFAULT true,
    is_admin        BOOLEAN      NOT NULL DEFAULT false,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
-- Mevcut tablolara is_admin sütununu ekle (yeni kurulumda zaten var)
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_admin BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE users ADD COLUMN IF NOT EXISTS deneme_bitis TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS paddle_subscriptions (
    id                      SERIAL PRIMARY KEY,
    user_id                 INTEGER REFERENCES users(id) ON DELETE CASCADE,
    paddle_subscription_id  VARCHAR(100) UNIQUE NOT NULL,
    paddle_customer_id      VARCHAR(100),
    tier                    VARCHAR(20)  NOT NULL,
    status                  VARCHAR(30)  NOT NULL,
    current_period_end      TIMESTAMPTZ,
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS job_history (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    job_id      VARCHAR(36) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS davet_kodlari (
    kod          VARCHAR(20)  PRIMARY KEY,
    olusturan    VARCHAR(50),
    kullanan     VARCHAR(255),
    kullanildi   TIMESTAMPTZ,
    olusturuldu  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_job_history_user ON job_history(user_id);
CREATE INDEX IF NOT EXISTS idx_paddle_sub_user  ON paddle_subscriptions(user_id);
"""


def _create_schema() -> None:
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(_SCHEMA)


# ── Kullanıcı CRUD ────────────────────────────────────────────────────────────

def get_user(username: str) -> Optional[dict]:
    """username'e göre kullanıcı satırını döner; yoksa None."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, email, password_hash, tier, is_active, is_admin, created_at, deneme_bitis "
                "FROM users WHERE username = %s",
                (username,),
            )
            row = cur.fetchone()
    if row is None:
        return None
    return {
        "id": row[0], "username": row[1], "email": row[2],
        "password_hash": row[3], "tier": row[4], "is_active": row[5],
        "is_admin": row[6], "created_at": row[7].isoformat() if row[7] else "",
        "deneme_bitis": row[8].isoformat() if row[8] else None,
    }


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_user(username: str, password: str, email: str = "",
                tier: str = "stajyer", is_admin: bool = False) -> dict:
    """Yeni kullanıcı oluşturur; username meşgulse ValueError fırlatır."""
    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with _conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO users (username, email, password_hash, tier, is_admin) "
                    "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                    (username, email or None, pw_hash, tier, is_admin),
                )
                user_id = cur.fetchone()[0]
            except psycopg2.errors.UniqueViolation:
                raise ValueError(f"Kullanıcı adı veya e-posta zaten alınmış: {username}")
    return {"id": user_id, "username": username, "tier": tier, "is_admin": is_admin}


def update_user_tier(username: str, tier: str) -> None:
    """Kullanıcının tier'ını günceller."""
    assert tier in TIERS, f"Geçersiz tier: {tier}"
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET tier = %s WHERE username = %s", (tier, username))


def set_admin(username: str, is_admin: bool) -> None:
    """Kullanıcının admin bayrağını günceller."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET is_admin = %s WHERE username = %s", (is_admin, username))


def create_deneme_kullanici(email: str, password_hash: str) -> dict:
    """14 günlük deneme hesabı açar; e-posta hem username hem email olur.

    password_hash bcrypt ile önceden hash'lenmiş olmalıdır (kayıt akışında
    şifre Redis'te yalnızca hash olarak bekletilir).
    """
    with _conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO users (username, email, password_hash, tier, deneme_bitis) "
                    "VALUES (%s, %s, %s, 'deneme', NOW() + INTERVAL '14 days') "
                    "RETURNING id, deneme_bitis",
                    (email, email, password_hash),
                )
                row = cur.fetchone()
            except psycopg2.errors.UniqueViolation:
                raise ValueError(f"E-posta zaten kayıtlı: {email}")
    return {"id": row[0], "username": email, "tier": "deneme",
            "deneme_bitis": row[1].isoformat()}


def update_password(username: str, yeni_sifre: str) -> None:
    """Kullanıcının şifresini günceller (şifre sıfırlama akışı)."""
    pw_hash = bcrypt.hashpw(yeni_sifre.encode(), bcrypt.gensalt()).decode()
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE username = %s",
                (pw_hash, username),
            )


# ── Paddle Abonelik ───────────────────────────────────────────────────────────

def upsert_paddle_subscription(
    user_id: int,
    paddle_subscription_id: str,
    paddle_customer_id: str,
    tier: str,
    status: str,
    current_period_end=None,
) -> None:
    sql = """
        INSERT INTO paddle_subscriptions
            (user_id, paddle_subscription_id, paddle_customer_id, tier, status, current_period_end, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (paddle_subscription_id) DO UPDATE SET
            paddle_customer_id = EXCLUDED.paddle_customer_id,
            tier = EXCLUDED.tier,
            status = EXCLUDED.status,
            current_period_end = EXCLUDED.current_period_end,
            updated_at = NOW()
    """
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (user_id, paddle_subscription_id, paddle_customer_id, tier, status, current_period_end))


# ── Job Geçmişi ───────────────────────────────────────────────────────────────

def kaydet_job(username: str, job_id: str) -> None:
    """Job başlatıldığında kullanıcıyla ilişkilendirir."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username = %s", (username,))
            row = cur.fetchone()
            if row is None:
                import logging
                logging.warning("kaydet_job: kullanıcı bulunamadı — username=%s", username)
                return
            cur.execute(
                "INSERT INTO job_history (user_id, job_id) VALUES (%s, %s)",
                (row[0], job_id),
            )


def kullanici_job_gecmisi(username: str, limit: int = 50) -> list[dict]:
    """Kullanıcının son N job kaydını döner."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT jh.job_id, jh.created_at
                FROM job_history jh
                JOIN users u ON u.id = jh.user_id
                WHERE u.username = %s
                ORDER BY jh.created_at DESC
                LIMIT %s
                """,
                (username, limit),
            )
            rows = cur.fetchall()
    return [{"job_id": r[0], "tarih": r[1].isoformat()} for r in rows]


def aylik_kullanim(username: str) -> int:
    """Bu ayki job sayısını döner (tier limit kontrolü için)."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM job_history jh
                JOIN users u ON u.id = jh.user_id
                WHERE u.username = %s
                  AND jh.created_at >= date_trunc('month', NOW())
                """,
                (username,),
            )
            return cur.fetchone()[0]


# ── Davet Kodları (kapalı beta) ────────────────────────────────────────────────

def davet_kodu_uret(adet: int, olusturan: str) -> list[str]:
    """`adet` adet benzersiz tek kullanımlık davet kodu üretir ve döner."""
    adet = max(1, min(adet, 100))
    kodlar = []
    with _conn() as conn:
        with conn.cursor() as cur:
            for _ in range(adet):
                for _deneme in range(5):
                    kod = _secrets.token_hex(4).upper()  # 8 hane, örn. "A3F9C1B2"
                    # ON CONFLICT DO NOTHING: çakışma istisna fırlatmaz, transaction
                    # bozulmaz — aynı toplu üretimdeki önceki kodlar korunur.
                    cur.execute(
                        "INSERT INTO davet_kodlari (kod, olusturan) VALUES (%s, %s) "
                        "ON CONFLICT DO NOTHING RETURNING kod",
                        (kod, olusturan),
                    )
                    if cur.fetchone():
                        kodlar.append(kod)
                        break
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
