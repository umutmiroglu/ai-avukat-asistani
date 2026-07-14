/**
 * EtebligatSekmesi.tsx — A6: E-Tebligat Yönetimi
 *
 * 3 alt sekme:
 *   Gelen      — gelen tebligatlar, süre uyarıları
 *   Giden      — gönderilen tebligatlar
 *   Gönder     — yeni PTT tebligatı gönderme formu
 */

import { useState, useEffect, useCallback } from "react";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

const API = (import.meta as any).env?.VITE_API_URL ?? "https://api.jussi.tr";

function authHeader(): Record<string, string> {
    const token = localStorage.getItem("token");
    return token ? { Authorization: `Bearer ${token}` } : {};
}

// ---------------------------------------------------------------------------
// Tipler
// ---------------------------------------------------------------------------

interface Tebligat {
    id: string;
    yon: string;
    durum: string;
    konu: string;
    gonderen: string;
    alici: string;
    kategori: string;
    oncelik: string;
    icerik_ozet: string;
    tebligat_tarihi: string;
    son_gün: string;
    son_gun_uyari: string;
    ptt_id: string;
    kalan_gun?: number;
    uyari_renk?: string;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const UYARI_STILI: Record<string, string> = {
    gecikti: "bg-[var(--error-bg)] text-[var(--error-text)] border border-[var(--error-border)]",
    "2gün": "bg-[var(--error-bg)] text-[var(--error-text)] border border-[var(--error-border)]",
    "7gün": "bg-[var(--warn-bg)] text-[var(--warn)] border border-[var(--warn-border)]",
    normal: "bg-[var(--success-bg)] text-[var(--success)] border border-[var(--success-border)]",
};

const ONCELIK_BADGE: Record<string, string> = {
    kritik: "bg-[var(--error-text)] text-white text-xs px-2 py-0.5 rounded",
    onemli: "bg-[var(--warn)] text-white text-xs px-2 py-0.5 rounded",
    bilgi: "bg-[var(--surface-2)] text-[var(--text-2)] text-xs px-2 py-0.5 rounded",
};

function formatTarih(iso: string): string {
    if (!iso) return "—";
    try {
        return new Date(iso).toLocaleDateString("tr-TR", {
            day: "2-digit", month: "2-digit", year: "numeric",
        });
    } catch {
        return iso.slice(0, 10);
    }
}

function UyariBadge({ uyari, kalan }: { uyari: string; kalan?: number }) {
    if (!uyari) return null;
    const label =
        uyari === "gecikti" ? "Süre Geçti!" :
        uyari === "2gün" ? `${kalan ?? "≤2"} gün kaldı` :
        uyari === "7gün" ? `${kalan ?? "≤7"} gün kaldı` :
        kalan !== undefined ? `${kalan} gün` : "Normal";
    return (
        <span className={`text-xs px-2 py-0.5 rounded ${UYARI_STILI[uyari] ?? UYARI_STILI.normal}`}>
            {label}
        </span>
    );
}

// ---------------------------------------------------------------------------
// BekleyenUyarilar — üst kart
// ---------------------------------------------------------------------------

function BekleyenUyarilar({ onRefresh }: { onRefresh: number }) {
    const [bekleyenler, setBekleyenler] = useState<Tebligat[]>([]);

    useEffect(() => {
        fetch(`${API}/api/etebligat/bekleyen-sureler`, { headers: authHeader() })
            .then(r => r.json())
            .then(d => setBekleyenler(d.bekleyenler ?? []))
            .catch(() => {});
    }, [onRefresh]);

    if (!bekleyenler.length) return null;

    const kritikler = bekleyenler.filter(t => t.son_gun_uyari === "gecikti" || t.son_gun_uyari === "2gün");

    return (
        <div className="mb-4 p-3 rounded-lg border border-[var(--error-border)] bg-[var(--error-bg)]">
            <div className="flex items-center gap-2 mb-2">
                <span className="text-[var(--error-text)] text-sm font-semibold inline-flex items-center gap-1">
                    <Ikon name="warn" size={14} /> {bekleyenler.length} tebligatta süre uyarısı
                    {kritikler.length > 0 && ` — ${kritikler.length} kritik`}
                </span>
            </div>
            <div className="flex flex-col gap-1">
                {bekleyenler.slice(0, 5).map(t => (
                    <div key={t.id} className="flex items-center gap-3 text-xs text-[var(--text-2)]">
                        <UyariBadge uyari={t.son_gun_uyari} kalan={t.kalan_gun} />
                        <span className="truncate flex-1">{t.konu || "(konu yok)"}</span>
                        <span className="text-[var(--text-muted)] shrink-0">{formatTarih(t.son_gün)}</span>
                    </div>
                ))}
            </div>
        </div>
    );
}

// ---------------------------------------------------------------------------
// TebligatKart
// ---------------------------------------------------------------------------

function TebligatKart({
    tebligat,
    onIsle,
    onSiniflandir,
}: {
    tebligat: Tebligat;
    onIsle: (tid: string) => void;
    onSiniflandir: (tid: string) => void;
}) {
    const [acik, setAcik] = useState(false);

    return (
        <div className={`rounded-lg border p-3 text-sm transition-colors ${
            tebligat.son_gun_uyari === "gecikti" ? "border-[var(--error-border)] bg-[var(--error-bg)]" :
            tebligat.son_gun_uyari === "2gün" ? "border-[var(--error-border)] bg-[var(--error-bg)]" :
            tebligat.son_gun_uyari === "7gün" ? "border-[var(--warn-border)] bg-[var(--warn-bg)]" :
            "border-[var(--border)] bg-[var(--surface-2)]"
        }`}>
            <div className="flex items-start justify-between gap-2">
                <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                        {tebligat.oncelik && (
                            <span className={ONCELIK_BADGE[tebligat.oncelik] ?? ONCELIK_BADGE.bilgi}>
                                {tebligat.oncelik}
                            </span>
                        )}
                        {tebligat.kategori && (
                            <span className="text-xs text-[var(--text-2)] bg-[var(--surface-2)] px-2 py-0.5 rounded">
                                {tebligat.kategori}
                            </span>
                        )}
                        {tebligat.durum === "islendi" && (
                            <span className="text-xs text-[var(--success)] inline-flex items-center gap-1"><Ikon name="check" size={13} /> işlendi</span>
                        )}
                    </div>
                    <p className="font-medium text-[var(--text)] mt-1 truncate">
                        {tebligat.konu || "(konu yok)"}
                    </p>
                    <p className="text-xs text-[var(--text-2)] mt-0.5">
                        {tebligat.yon === "gelen"
                            ? `Gönderen: ${tebligat.gonderen || "—"}`
                            : `Alıcı: ${tebligat.alici || "—"}`}
                        {" · "}
                        {formatTarih(tebligat.tebligat_tarihi)}
                    </p>
                    {tebligat.son_gün && (
                        <div className="flex items-center gap-2 mt-1">
                            <span className="text-xs text-[var(--text-muted)]">Son gün: {formatTarih(tebligat.son_gün)}</span>
                            <UyariBadge uyari={tebligat.son_gun_uyari} kalan={tebligat.kalan_gun} />
                        </div>
                    )}
                    {tebligat.icerik_ozet && (
                        <p className="text-xs text-[var(--text-2)] mt-1 italic">{tebligat.icerik_ozet}</p>
                    )}
                </div>
                <button
                    onClick={() => setAcik(a => !a)}
                    className="text-[var(--text-muted)] hover:text-[var(--text-2)] text-xs shrink-0 mt-1"
                >
                    {acik ? "▲" : "▼"}
                </button>
            </div>

            {acik && (
                <div className="mt-3 pt-3 border-t border-[var(--border)] flex flex-wrap gap-2">
                    {tebligat.durum !== "islendi" && (
                        <button
                            onClick={() => onIsle(tebligat.id)}
                            className="text-xs px-3 py-1 rounded bg-[var(--success)] hover:opacity-90 text-white inline-flex items-center gap-1"
                        >
                            <Ikon name="check" size={13} /> İşlendi Olarak İşaretle
                        </button>
                    )}
                    {!tebligat.kategori && (
                        <button
                            onClick={() => onSiniflandir(tebligat.id)}
                            className="text-xs px-3 py-1 rounded bg-[var(--blue)] hover:bg-[var(--blue-hover)] text-white inline-flex items-center gap-1"
                        >
                            <Ikon name="ai" size={13} /> Yapay Zeka ile Sınıflandır
                        </button>
                    )}
                    {tebligat.ptt_id && (
                        <span className="text-xs text-[var(--text-muted)] self-center">PTT ID: {tebligat.ptt_id}</span>
                    )}
                </div>
            )}
        </div>
    );
}

// ---------------------------------------------------------------------------
// GonderForm
// ---------------------------------------------------------------------------

function GonderForm({ onGonderildi }: { onGonderildi: () => void }) {
    const [form, setForm] = useState({ alici: "", konu: "", icerik: "" });
    const [yukleniyor, setYukleniyor] = useState(false);
    const [mesaj, setMesaj] = useState<{ tip: "ok" | "hata"; metin: string } | null>(null);

    async function gonder() {
        if (!form.alici.trim() || !form.konu.trim()) {
            setMesaj({ tip: "hata", metin: "Alıcı ve konu zorunlu." });
            return;
        }
        setYukleniyor(true);
        setMesaj(null);
        try {
            const r = await fetch(`${API}/api/etebligat/gonder`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeader() },
                body: JSON.stringify(form),
            });
            const d = await r.json();
            if (r.ok) {
                setMesaj({ tip: "ok", metin: d.ptt_id ? `Gönderildi — PTT ID: ${d.ptt_id}` : "Gönderildi (stub mod)." });
                setForm({ alici: "", konu: "", icerik: "" });
                onGonderildi();
            } else {
                setMesaj({ tip: "hata", metin: d.detail ?? "Gönderilemedi." });
            }
        } catch {
            setMesaj({ tip: "hata", metin: "Bağlantı hatası." });
        } finally {
            setYukleniyor(false);
        }
    }

    return (
        <div className="flex flex-col gap-3 max-w-xl">
            <div>
                <label className="text-xs text-[var(--text-2)] block mb-1">Alıcı (TC kimlik no veya vergi no)</label>
                <input
                    data-tur="etebligat-alici"
                    value={form.alici}
                    onChange={e => setForm(f => ({ ...f, alici: e.target.value }))}
                    placeholder="12345678901"
                    className="w-full rounded px-3 py-2 text-sm"
                />
            </div>
            <div>
                <label className="text-xs text-[var(--text-2)] block mb-1">Konu</label>
                <input
                    value={form.konu}
                    onChange={e => setForm(f => ({ ...f, konu: e.target.value }))}
                    placeholder="Tebligat konusu"
                    className="w-full rounded px-3 py-2 text-sm"
                />
            </div>
            <div>
                <label className="text-xs text-[var(--text-2)] block mb-1">İçerik</label>
                <textarea
                    value={form.icerik}
                    onChange={e => setForm(f => ({ ...f, icerik: e.target.value }))}
                    rows={6}
                    placeholder="Tebligat içeriği..."
                    className="w-full rounded px-3 py-2 text-sm resize-y"
                />
            </div>
            {mesaj && (
                <p className={`text-sm ${mesaj.tip === "ok" ? "text-[var(--success)]" : "text-[var(--error-text)]"}`}>
                    {mesaj.metin}
                </p>
            )}
            <button
                data-tur="etebligat-gonder"
                onClick={gonder}
                disabled={yukleniyor}
                className="self-start px-4 py-2 rounded bg-[var(--blue)] hover:bg-[var(--blue-hover)] disabled:opacity-50 text-white text-sm font-medium inline-flex items-center gap-1"
            >
                {yukleniyor ? "Gönderiliyor..." : <><Ikon name="gonder" size={14} /> PTT ile Gönder</>}
            </button>
            <p className="text-xs text-[var(--text-muted)]">
                PTT E-tebligat API anahtarı tanımlı değilse deneme modunda çalışır — gerçek gönderim yapılmaz.
            </p>
        </div>
    );
}

// ---------------------------------------------------------------------------
// Ana bileşen
// ---------------------------------------------------------------------------

const ETEBLIGAT_ACIKLAMALAR: Record<"gelen" | "giden" | "gonder", [string, string]> = {
    gelen:  ["Gelen Tebligatlar",  "PTT e-tebligat yönetimi, HMK/İİK süre takibi ve yapay zeka sınıflandırması"],
    giden:  ["Giden Tebligatlar",  "Gönderdiğiniz tebligatların durumunu ve teslimat bilgilerini takip edin"],
    gonder: ["Tebligat Gönder",    "Yeni PTT e-tebligatı oluştur ve gönder"],
};

export default function EtebligatSekmesi() {
    const { goster } = useModulBanner();
    const [altSekme, setAltSekme] = useState<"gelen" | "giden" | "gonder">("gelen");
    const [tebligatlar, setTebligatlar] = useState<Tebligat[]>([]);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [refreshSay, setRefreshSay] = useState(0);

    const yukle = useCallback(async (yon: "gelen" | "giden") => {
        setYukleniyor(true);
        try {
            const r = await fetch(`${API}/api/etebligat/liste?yon=${yon}&limit=100`, {
                headers: authHeader(),
            });
            const d = await r.json();
            setTebligatlar(d.tebligatlar ?? []);
        } catch {
            setTebligatlar([]);
        } finally {
            setYukleniyor(false);
        }
    }, []);

    useEffect(() => {
        if (altSekme === "gelen" || altSekme === "giden") {
            yukle(altSekme);
        }
    }, [altSekme, refreshSay, yukle]);

    async function isle(tid: string) {
        await fetch(`${API}/api/etebligat/${tid}/isle`, {
            method: "POST",
            headers: { "Content-Type": "application/json", ...authHeader() },
            body: JSON.stringify({ ilgili_dava_id: "" }),
        });
        setRefreshSay(n => n + 1);
    }

    async function siniflandir(tid: string) {
        await fetch(`${API}/api/etebligat/${tid}/siniflandir`, {
            method: "POST",
            headers: authHeader(),
        });
        setRefreshSay(n => n + 1);
    }

    const SEKMELER: { id: "gelen" | "giden" | "gonder"; ikon: string; label: string }[] = [
        { id: "gelen",  ikon: "mektup", label: "Gelen" },
        { id: "giden",  ikon: "gonder", label: "Giden" },
        { id: "gonder", ikon: "mektup", label: "Gönder" },
    ];

    return (
        <div className="flex flex-col gap-4 p-4 h-full overflow-auto">
            {/* Başlık */}
            <div className="flex items-center justify-between">
                <div>
                    <h2 data-tur="etebligat-baslik" className="text-lg font-semibold text-[var(--text)]">E-Tebligat Yönetimi</h2>
                    <p className="text-xs text-[var(--text-muted)]">PTT E-tebligat entegrasyonu · HMK/İİK süre takibi</p>
                </div>
                {(altSekme === "gelen" || altSekme === "giden") && (
                    <button
                        onClick={() => setRefreshSay(n => n + 1)}
                        className="text-xs text-[var(--text-2)] hover:text-[var(--text)] px-3 py-1 rounded border border-[var(--border)] hover:border-[var(--border-strong)]"
                    >
                        ↻ Yenile
                    </button>
                )}
            </div>

            {/* Süre uyarıları */}
            {altSekme === "gelen" && <BekleyenUyarilar onRefresh={refreshSay} />}

            {/* Alt sekme bar */}
            <div data-tur="etebligat-nav" className="flex gap-1 border-b border-[var(--border)]">
                {SEKMELER.map(s => (
                    <button
                        key={s.id}
                        data-tur-tetik={`etebligat:${s.id}`}
                        onClick={() => { setAltSekme(s.id); goster(...ETEBLIGAT_ACIKLAMALAR[s.id]); }}
                        className={`px-5 py-3 text-[0.95rem] font-medium rounded-t transition-colors inline-flex items-center gap-2 ${
                            altSekme === s.id
                                ? "bg-[var(--blue-surface)] text-[var(--blue)] border-b-2 border-[var(--blue)]"
                                : "text-[var(--text-2)] hover:text-[var(--text)]"
                        }`}
                    >
                        <Ikon name={s.ikon} size={16} /> {s.label}
                    </button>
                ))}
            </div>

            {/* İçerik */}
            {altSekme === "gonder" ? (
                <GonderForm onGonderildi={() => { setAltSekme("giden"); setRefreshSay(n => n + 1); }} />
            ) : yukleniyor ? (
                <p className="text-[var(--text-muted)] text-sm">Yükleniyor...</p>
            ) : tebligatlar.length === 0 ? (
                <div className="text-center text-[var(--text-muted)] py-12">
                    <div className="mb-3 flex justify-center"><Ikon name="mektup" size={36} /></div>
                    <p>{altSekme === "gelen" ? "Gelen tebligat yok." : "Gönderilen tebligat yok."}</p>
                </div>
            ) : (
                <div className="flex flex-col gap-2">
                    {tebligatlar.map(t => (
                        <TebligatKart
                            key={t.id}
                            tebligat={t}
                            onIsle={isle}
                            onSiniflandir={siniflandir}
                        />
                    ))}
                </div>
            )}
        </div>
    );
}
