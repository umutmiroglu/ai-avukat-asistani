#!/usr/bin/env bash
# infra/backup_db.sh — Jussi PostgreSQL günlük yedekleme
#
# VPS kurulum:
#   sudo cp infra/backup_db.sh /opt/scripts/backup_jussi_db.sh
#   sudo chmod +x /opt/scripts/backup_jussi_db.sh
#   sudo mkdir -p /var/backups/jussi
#   crontab -e   →   0 2 * * * /opt/scripts/backup_jussi_db.sh >> /var/log/jussi_backup.log 2>&1
#
# Opsiyonel S3:
#   S3_BACKUP_BUCKET=bucket-adiniz /opt/scripts/backup_jussi_db.sh
#   veya /etc/environment'a S3_BACKUP_BUCKET=bucket-adiniz ekleyin
#
# Elle geri yükleme:
#   gunzip -c /var/backups/jussi/jussi_YYYYMMDD_HHMMSS.sql.gz | \
#     docker exec -i $(docker ps --filter name=postgres --format "{{.Names}}" | head -1) \
#     psql -U jussi jussi
set -euo pipefail

# ── Konfigürasyon ─────────────────────────────────────────────────────────────
BACKUP_DIR="/var/backups/jussi"
DB_NAME="jussi"
DB_USER="jussi"
KEEP_DAYS=14
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/jussi_${TIMESTAMP}.sql.gz"
S3_BUCKET="${S3_BACKUP_BUCKET:-}"

# ── Hazırlık ──────────────────────────────────────────────────────────────────
mkdir -p "$BACKUP_DIR"

CONTAINER=$(docker ps --filter "name=postgres" --format "{{.Names}}" | head -1)
if [ -z "$CONTAINER" ]; then
    echo "[$(date)] HATA: PostgreSQL container bulunamadı." >&2
    exit 1
fi

# ── pg_dump ───────────────────────────────────────────────────────────────────
echo "[$(date)] Yedek başlıyor — container: $CONTAINER"
docker exec "$CONTAINER" pg_dump -U "$DB_USER" "$DB_NAME" | gzip > "$BACKUP_FILE"
SIZE=$(du -sh "$BACKUP_FILE" | cut -f1)
echo "[$(date)] Yedek tamamlandı: $BACKUP_FILE ($SIZE)"

# ── Eski yedekleri temizle ────────────────────────────────────────────────────
find "$BACKUP_DIR" -name "*.sql.gz" -mtime +"$KEEP_DAYS" -delete
echo "[$(date)] $KEEP_DAYS günden eski yedekler silindi."

# ── S3 yükleme (opsiyonel) ────────────────────────────────────────────────────
if [ -n "$S3_BUCKET" ] && command -v aws &>/dev/null; then
    aws s3 cp "$BACKUP_FILE" "s3://${S3_BUCKET}/jussi-db/$(basename "$BACKUP_FILE")"
    echo "[$(date)] S3 yükleme tamamlandı: s3://${S3_BUCKET}/jussi-db/"
fi
