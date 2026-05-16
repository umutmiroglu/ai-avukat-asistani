"""
Jussi — Hukuki Mütalaa Orchestrator

`/mutalaa-yaz` slash komutunun Python tarafı: Yargıtay'da arama yapar,
en alakalı kararı seçer, Notion'a "Hukuki Mütalaa" sayfası olarak yazar.

Kullanım (CLI):
    python -m moduller.ictihat_motoru.jussi_mutalaa \\
        --sorgu "kıdem tazminatı zamanaşımı" \\
        --daire "9. Hukuk Dairesi" --karar-yil 2024 \\
        --parent-page-id <NOTION_PAGE_ID>

Gereken ortam değişkenleri:
    NOTION_TOKEN          Notion internal integration token (secret_xxx)
    NOTION_PARENT_PAGE    (opsiyonel) --parent-page-id verilmediyse kullanılır
    NOTION_DATABASE_ID    (opsiyonel) --database-id verilmediyse kullanılır
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Proje kökündeki .env'i otomatik yükle (cwd'ye bakmadan).
_PROJE_KOKU = Path(__file__).resolve().parents[2]
load_dotenv(_PROJE_KOKU / ".env")

from moduller.ictihat_motoru.yargi_arama import emsal_getir
from moduller.ictihat_motoru.notion_yazici import mutalaa_yaz_notion, notion_parent_kesfet


def main(argv: list[str] | None = None) -> int:
    logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)

    p = argparse.ArgumentParser(prog="jussi_mutalaa")
    p.add_argument("--sorgu", default="", help="Serbest metin sorgu")
    p.add_argument("--daire", default=None, help="Yargıtay dairesi (ör. '9. Hukuk Dairesi')")
    p.add_argument("--esas-yil", default=None)
    p.add_argument("--karar-yil", default=None)
    p.add_argument("--baslangic", default=None, help="DD.MM.YYYY")
    p.add_argument("--bitis", default=None, help="DD.MM.YYYY")
    p.add_argument("--sayfa-boyutu", type=int, default=3)
    p.add_argument("--parent-page-id", default=os.getenv("NOTION_PARENT_PAGE_ID") or os.getenv("NOTION_PARENT_PAGE"))
    p.add_argument("--database-id", default=os.getenv("NOTION_DATABASE_ID"))
    p.add_argument("--dry-run", action="store_true",
                   help="Yargıtay'dan çek ama Notion'a yazma; ne yazılacağını göster.")
    args = p.parse_args(argv)

    print(f"[Jussi] Sorgu: {args.sorgu!r} | Daire: {args.daire!r} | Karar Yılı: {args.karar_yil!r}")

    rapor = emsal_getir(
        sorgu=args.sorgu,
        daire=args.daire,
        esas_yil=args.esas_yil,
        karar_yil=args.karar_yil,
        baslangic_tarihi=args.baslangic,
        bitis_tarihi=args.bitis,
        sayfa_boyutu=args.sayfa_boyutu,
        sikilastirma=True,
    )

    if not rapor["ok"]:
        print(f"[Jussi] HATA: {rapor['hata']}")
        return 1
    if rapor["kayit_sayisi"] == 0:
        print("[Jussi] Sonuç yok — sorguyu/filtreyi gevşet.")
        return 2

    karar = rapor["kararlar"][0]
    print(f"[Jussi] Seçilen karar: {karar['daire']} • E. {karar['esas_no']} / K. {karar['karar_no']}")

    if args.dry_run:
        print("\n[Jussi] DRY RUN — Notion'a yazılmadı. İçerik:")
        print(json.dumps({
            "baslik_onerisi": f"Hukuki Mütalaa — {args.sorgu or 'içtihat'} • E. {karar['esas_no']} / K. {karar['karar_no']}",
            "ozet": karar["ozet"],
            "link": karar["orijinal_link"],
        }, ensure_ascii=False, indent=2))
        return 0

    # Parent/DB auto-discovery: env'de yoksa entegrasyonla paylaşılmış bir sayfa/db ara.
    database_id = args.database_id or None
    parent_page_id = args.parent_page_id or None
    if not (database_id or parent_page_id):
        token = os.getenv("NOTION_TOKEN")
        if not token:
            print("[Jussi] HATA: NOTION_TOKEN .env'de bulunamadı.")
            return 4
        print("[Jussi] Parent page/db belirtilmedi; entegrasyona paylaşılmış kaynak aranıyor...")
        kesif = notion_parent_kesfet(token)
        if kesif["tip"] == "database":
            database_id = kesif["id"]
            print(f"[Jussi] Auto-discovery: database bulundu → {kesif['baslik']!r}")
        elif kesif["tip"] == "page":
            parent_page_id = kesif["id"]
            print(f"[Jussi] Auto-discovery: page bulundu → {kesif['baslik']!r}")
        else:
            print("[Jussi] HATA: Entegrasyona paylaşılmış sayfa/database bulunamadı.")
            print("         Notion'da bir sayfa aç → \"...\" → Connect to integration → ilgili entegrasyonu seç.")
            return 5

    sonuc = mutalaa_yaz_notion(
        karar,
        sorgu=args.sorgu,
        meta=rapor["meta"],
        database_id=database_id,
        parent_page_id=parent_page_id,
    )

    print(f"[Jussi] KVKK son kontrol: {sonuc.get('kvkk_son_kontrol')}")
    if sonuc["ok"]:
        print(f"[Jussi] OK — Notion sayfası oluşturuldu: {sonuc['url']}")
        return 0
    print(f"[Jussi] Notion HATA: {sonuc['hata']}")
    return 3


if __name__ == "__main__":
    sys.exit(main())
