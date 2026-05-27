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
    gecikti: "bg-red-900/40 text-red-300 border border-red-700",
    "2gün": "bg-red-900/30 text-red-300 border border-red-800",
    "7gün": "bg-amber-900/30 text-amber-300 border border-amber-700",
    normal: "bg-emerald-900/20 text-emerald-300 border border-emerald-800",
};

const ONCELIK_BADGE: Record<string, string> = {
    kritik: "bg-red-700 text-white text-xs px-2 py-0.5 rounded",
    onemli: "bg-amber-600 text-white text-xs px-2 py-0.5 rounded",
    bilgi: "bg-slate-600 text-slate-200 text-xs px-2 py-0.5 rounded",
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
        <div className="mb-4 p-3 rounded-lg border border-red-700 bg-red-900/20">
            <div className="flex items-center gap-2 mb-2">
                <span className="text-red-400 text-sm font-semibold">
                    ⚠️ {bekleyenler.length} tebligatta süre uyarısı
                    {kritikler.length > 0 && ` — ${kritikler.length} kritik`}
                </span>
            </div>
            <div className="flex flex-col gap-1">
                {bekleyenler.slice(0, 5).map(t => (
                    <div key={t.id} className="flex items-center gap-3 text-xs text-slate-300">
                        <UyariBadge uyari={t.son_gun_uyari} kalan={t.kalan_gun} />
                        <span className="truncate flex-1">{t.konu || "(konu yok)"}</span>
                        <span className="text-slate-500 shrink-0">{formatTarih(t.son_gün)}</span>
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
            tebligat.son_gun_uyari === "gecikti" ? "border-red-700 bg-red-900/10" :
            tebligat.son_gun_uyari === "2gün" ? "border-red-800 bg-red-900/10" :
            tebligat.son_gun_uyari === "7gün" ? "border-amber-800 bg-amber-900/10" :
            "border-slate-700 bg-slate-800/40"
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
                            <span className="text-xs text-slate-400 bg-slate-700 px-2 py-0.5 rounded">
                                {tebligat.kategori}
                            </span>
                        )}
                        {tebligat.durum === "islendi" && (
                            <span className="text-xs text-emerald-400">✓ işlendi</span>
                        )}
                    </div>
                    <p className="font-medium text-slate-200 mt-1 truncate">
                        {tebligat.konu || "(konu yok)"}
                    </p>
                    <p className="text-xs text-slate-400 mt-0.5">
                        {tebligat.yon === "gelen"
                            ? `Gönderen: ${tebligat.gonderen || "—"}`
                            : `Alıcı: ${tebligat.alici || "—"}`}
                        {" · "}
                        {formatTarih(tebligat.tebligat_tarihi)}
                    </p>
                    {tebligat.son_gün && (
                        <div className="flex items-center gap-2 mt-1">
                            <span className="text-xs text-slate-500">Son gün: {formatTarih(tebligat.son_gün)}</span>
                            <UyariBadge uyari={tebligat.son_gun_uyari} kalan={tebligat.kalan_gun} />
                        </div>
                    )}
                    {tebligat.icerik_ozet && (
                        <p className="text-xs text-slate-400 mt-1 italic">{tebligat.icerik_ozet}</p>
                    )}
                </div>
                <button
                    onClick={() => setAcik(a => !a)}
                    className="text-slate-500 hover:text-slate-300 text-xs shrink-0 mt-1"
                >
                    {acik ? "▲" : "▼"}
                </button>
            </div>

            {acik && (
                <div className="mt-3 pt-3 border-t border-slate-700 flex flex-wrap gap-2">
                    {tebligat.durum !== "islendi" && (
                        <button
                            onClick={() => onIsle(tebligat.id)}
                            className="text-xs px-3 py-1 rounded bg-emerald-700 hover:bg-emerald-600 text-white"
                        >
                            ✓ İşlendi Olarak İşaretle
                        </button>
                    )}
                    {!tebligat.kategori && (
                        <button
                            onClick={() => onSiniflandir(tebligat.id)}
                            className="text-xs px-3 py-1 rounded bg-blue-700 hover:bg-blue-600 text-white"
                        >
                            🤖 AI Sınıflandır
                        </button>
                    )}
                    {tebligat.ptt_id && (
                        <span className="text-xs text-slate-500 self-center">PTT ID: {tebligat.ptt_id}</span>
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
                <label className="text-xs text-slate-400 block mb-1">Alıcı (TC kimlik no veya vergi no)</label>
                <input
                    value={form.alici}
                    onChange={e => setForm(f => ({ ...f, alici: e.target.value }))}
                    placeholder="12345678901"
                    className="w-full bg-slate-800 border border-slate-600 rounded px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-blue-500"
                />
            </div>
            <div>
                <label className="text-xs text-slate-400 block mb-1">Konu</label>
                <input
                    value={form.konu}
                    onChange={e => setForm(f => ({ ...f, konu: e.target.value }))}
                    placeholder="Tebligat konusu"
                    className="w-full bg-slate-800 border border-slate-600 rounded px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-blue-500"
                />
            </div>
            <div>
                <label className="text-xs text-slate-400 block mb-1">İçerik</label>
                <textarea
                    value={form.icerik}
                    onChange={e => setForm(f => ({ ...f, icerik: e.target.value }))}
                    rows={6}
                    placeholder="Tebligat içeriği..."
                    className="w-full bg-slate-800 border border-slate-600 rounded px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-blue-500 resize-y"
                />
            </div>
            {mesaj && (
                <p className={`text-sm ${mesaj.tip === "ok" ? "text-emerald-400" : "text-red-400"}`}>
                    {mesaj.metin}
                </p>
            )}
            <button
                onClick={gonder}
                disabled={yukleniyor}
                className="self-start px-4 py-2 rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-sm font-medium"
            >
                {yukleniyor ? "Gönderiliyor..." : "📤 PTT ile Gönder"}
            </button>
            <p className="text-xs text-slate-500">
                PTT E-tebligat API anahtarı tanımlı değilse stub modda çalışır — gerçek gönderim yapılmaz.
            </p>
        </div>
    );
}

// ---------------------------------------------------------------------------
// Ana bileşen
// ---------------------------------------------------------------------------

const ETEBLIGAT_ACIKLAMALAR: Record<"gelen" | "giden" | "gonder", [string, string]> = {
    gelen:  ["Gelen Tebligatlar",  "PTT e-tebligatlarını gör, HMK/İİK süre takibi yap, AI ile sınıflandır"],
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

    const SEKMELER = [
        { id: "gelen" as const, label: "📬 Gelen" },
        { id: "giden" as const, label: "📤 Giden" },
        { id: "gonder" as const, label: "✉️ Gönder" },
    ];

    return (
        <div className="flex flex-col gap-4 p-4 h-full overflow-auto">
            {/* Başlık */}
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-lg font-semibold text-slate-200">E-Tebligat Yönetimi</h2>
                    <p className="text-xs text-slate-500">PTT E-tebligat entegrasyonu · HMK/İİK süre takibi</p>
                </div>
                {(altSekme === "gelen" || altSekme === "giden") && (
                    <button
                        onClick={() => setRefreshSay(n => n + 1)}
                        className="text-xs text-slate-400 hover:text-slate-200 px-3 py-1 rounded border border-slate-700 hover:border-slate-500"
                    >
                        ↻ Yenile
                    </button>
                )}
            </div>

            {/* Süre uyarıları */}
            {altSekme === "gelen" && <BekleyenUyarilar onRefresh={refreshSay} />}

            {/* Alt sekme bar */}
            <div className="flex gap-1 border-b border-slate-700">
                {SEKMELER.map(s => (
                    <button
                        key={s.id}
                        onClick={() => { setAltSekme(s.id); goster(...ETEBLIGAT_ACIKLAMALAR[s.id]); }}
                        className={`px-4 py-2 text-sm rounded-t transition-colors ${
                            altSekme === s.id
                                ? "bg-slate-800 text-blue-400 border-b-2 border-blue-500"
                                : "text-slate-400 hover:text-slate-200"
                        }`}
                    >
                        {s.label}
                    </button>
                ))}
            </div>

            {/* İçerik */}
            {altSekme === "gonder" ? (
                <GonderForm onGonderildi={() => { setAltSekme("giden"); setRefreshSay(n => n + 1); }} />
            ) : yukleniyor ? (
                <p className="text-slate-500 text-sm">Yükleniyor...</p>
            ) : tebligatlar.length === 0 ? (
                <div className="text-center text-slate-500 py-12">
                    <p className="text-4xl mb-3">📭</p>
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
