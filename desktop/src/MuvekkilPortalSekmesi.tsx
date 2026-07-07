/**
 * MuvekkilPortalSekmesi.tsx — A4: Müvekkil Portal (Avukat Yönetim Paneli)
 *
 * 3 alt sekme:
 *   Müvekkiller  — davet et, listele, durumu gör
 *   Davalar      — seçili müvekkile dava ata / listele
 *   Belgeler     — müvekkile belge gönder / listesi
 */

import { useState, useEffect, useRef } from "react";
import { useAuth } from "./AuthContext";
import { useModulBanner } from "./BannerContext";
import { Ikon } from "./icons";

const API = (window as any).__TAURI__ ? "https://api.jussi.tr" : "";

type AltSekme = "muvekkillerr" | "davalar" | "belgeler";

interface Muvekkil {
    id: string;
    isim: string;
    email: string;
    davet_kullanildi: number;
    dava_sayisi: number;
    son_giris?: string;
    olusturuldu: string;
}

interface Dava {
    id: string;
    dava_adi: string;
    dava_no: string;
    mahkeme: string;
    durum: string;
    durum_notu: string;
    ai_aciklama?: string;
    guncellendi: string;
}

interface Belge {
    id: string;
    dosya_adi: string;
    dosya_boyutu: number;
    aciklama: string;
    goruntulenme: number;
    indirildi: number;
    yuklenme_tarihi: string;
}

const DURUM_LABEL: Record<string, string> = {
    devam: "Devam Ediyor", kazanildi: "Kazanıldı",
    kaybedildi: "Kaybedildi", uzlasma: "Uzlaşma",
};
const DURUM_RENK: Record<string, string> = {
    devam: "var(--blue)", kazanildi: "var(--success)",
    kaybedildi: "var(--error-text)", uzlasma: "var(--warn)",
};

function DurumBadge({ durum }: { durum: string }) {
    return (
        <span style={{
            background: `color-mix(in srgb, ${DURUM_RENK[durum]} 13%, transparent)`,
            color: DURUM_RENK[durum] || "var(--muted)",
            border: `1px solid color-mix(in srgb, ${DURUM_RENK[durum] || "var(--border)"} 27%, transparent)`,
            borderRadius: 99, fontSize: "0.72rem", fontWeight: 600,
            padding: "2px 10px",
        }}>
            {DURUM_LABEL[durum] || durum}
        </span>
    );
}

function tarihFmt(iso?: string): string {
    if (!iso) return "—";
    return new Date(iso).toLocaleDateString("tr-TR", { day: "numeric", month: "short", year: "numeric" });
}

/* ── Müvekkiller sekmesi ─────────────────────────────────────────────────── */

function MuvekkillerSekmesi({
    onSecim,
}: {
    onSecim: (m: Muvekkil) => void;
}) {
    const { token } = useAuth();
    const [liste, setListe] = useState<Muvekkil[]>([]);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata] = useState("");
    const [davetFormu, setDavetFormu] = useState(false);
    const [isim, setIsim] = useState("");
    const [email, setEmail] = useState("");
    const [davetLink, setDavetLink] = useState("");
    const [gonderiyor, setGonderiyor] = useState(false);

    const yukle = async () => {
        setYukleniyor(true);
        setHata("");
        try {
            const r = await fetch(`${API}/api/muvekkil/listele`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const d = await r.json();
            setListe(d.muvekkillerr || []);
        } catch {
            setHata("Müvekkiller yüklenemedi.");
        } finally {
            setYukleniyor(false);
        }
    };

    useEffect(() => { yukle(); }, []);

    const davetGonder = async () => {
        if (!isim.trim() || !email.trim()) return;
        setGonderiyor(true);
        setDavetLink("");
        try {
            const r = await fetch(`${API}/api/muvekkil/davet`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
                body: JSON.stringify({ isim: isim.trim(), email: email.trim() }),
            });
            if (!r.ok) throw new Error(await r.text());
            const d = await r.json();
            setDavetLink(d.davet_link || "");
            setIsim(""); setEmail("");
            yukle();
        } catch (e: any) {
            setHata(e.message || "Davet gönderilemedi.");
        } finally {
            setGonderiyor(false);
        }
    };

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            {/* Davet formu */}
            <div style={{
                background: "var(--bg-1)", border: "1px solid var(--border-gold)",
                borderRadius: 10, padding: "1rem",
            }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.75rem" }}>
                    <span style={{ fontWeight: 600, color: "var(--gold)", fontSize: "0.88rem" }}>Yeni Müvekkil Davet Et</span>
                    <button
                        data-tur="muvekkil_portal-davet"
                        onClick={() => { setDavetFormu(v => !v); setDavetLink(""); }}
                        style={{
                            background: davetFormu ? "var(--blue)" : "transparent",
                            border: "1px solid var(--gold)", borderRadius: 6,
                            color: davetFormu ? "#fff" : "var(--gold)",
                            fontSize: "0.78rem", padding: "3px 12px", cursor: "pointer",
                        }}
                    >
                        {davetFormu ? "Kapat" : "+ Davet"}
                    </button>
                </div>
                {davetFormu && (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                        <input
                            data-tur="muvekkil_portal-isim"
                            value={isim} onChange={e => setIsim(e.target.value)}
                            placeholder="Müvekkil adı soyadı"
                            style={{
                                background: "var(--surface)", border: "1px solid var(--border-silver)",
                                borderRadius: 6, padding: "0.45rem 0.75rem", color: "var(--text)",
                                fontSize: "0.85rem", outline: "none", width: "100%", boxSizing: "border-box",
                            }}
                        />
                        <input
                            value={email} onChange={e => setEmail(e.target.value)}
                            placeholder="E-posta adresi"
                            type="email"
                            style={{
                                background: "var(--surface)", border: "1px solid var(--border-silver)",
                                borderRadius: 6, padding: "0.45rem 0.75rem", color: "var(--text)",
                                fontSize: "0.85rem", outline: "none", width: "100%", boxSizing: "border-box",
                            }}
                        />
                        <button
                            onClick={davetGonder}
                            disabled={gonderiyor || !isim.trim() || !email.trim()}
                            style={{
                                background: "var(--blue)", color: "#fff", border: "none",
                                borderRadius: 6, padding: "0.5rem", fontWeight: 600,
                                fontSize: "0.85rem", cursor: "pointer", opacity: gonderiyor ? 0.6 : 1,
                            }}
                        >
                            {gonderiyor ? "Oluşturuluyor…" : "Davet Linki Oluştur"}
                        </button>
                        {davetLink && (
                            <div style={{
                                background: "var(--surface)", border: "1px solid var(--border-gold)",
                                borderRadius: 6, padding: "0.6rem 0.75rem",
                                display: "flex", alignItems: "center", gap: "0.5rem",
                            }}>
                                <span style={{ fontSize: "0.78rem", color: "var(--gold)", flex: 1, wordBreak: "break-all" }}>
                                    {davetLink}
                                </span>
                                <button
                                    onClick={() => navigator.clipboard.writeText(davetLink)}
                                    style={{
                                        background: "transparent", border: "1px solid var(--border-gold)",
                                        borderRadius: 5, color: "var(--gold)", fontSize: "0.72rem",
                                        padding: "2px 8px", cursor: "pointer", whiteSpace: "nowrap",
                                    }}
                                >
                                    Kopyala
                                </button>
                            </div>
                        )}
                    </div>
                )}
            </div>

            {hata && <div style={{ color: "var(--error-text)", fontSize: "0.82rem" }}>{hata}</div>}

            {/* Müvekkil listesi */}
            {yukleniyor ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Yükleniyor…</div>
            ) : liste.length === 0 ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem", textAlign: "center", padding: "2rem 0" }}>
                    Henüz müvekkil eklenmemiş.
                </div>
            ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                    {liste.map(m => (
                        <button
                            key={m.id}
                            onClick={() => onSecim(m)}
                            style={{
                                background: "var(--bg-1)", border: "1px solid var(--border-silver)",
                                borderRadius: 8, padding: "0.75rem 1rem", cursor: "pointer",
                                display: "flex", alignItems: "center", justifyContent: "space-between",
                                textAlign: "left", transition: "border-color 0.15s",
                            }}
                            onMouseEnter={e => (e.currentTarget.style.borderColor = "var(--gold)")}
                            onMouseLeave={e => (e.currentTarget.style.borderColor = "var(--border-silver)")}
                        >
                            <div>
                                <div style={{ fontWeight: 600, color: "var(--text)", fontSize: "0.88rem" }}>{m.isim}</div>
                                <div style={{ color: "var(--muted)", fontSize: "0.75rem", marginTop: 2 }}>{m.email}</div>
                            </div>
                            <div style={{ textAlign: "right" }}>
                                <div style={{ fontSize: "0.78rem", color: m.davet_kullanildi ? "var(--success)" : "var(--muted)", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                    {m.davet_kullanildi ? <><Ikon name="check" size={13} /> Aktif</> : "Bekliyor"}
                                </div>
                                <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 2 }}>
                                    {m.dava_sayisi} dava · {tarihFmt(m.olusturuldu)}
                                </div>
                            </div>
                        </button>
                    ))}
                </div>
            )}
        </div>
    );
}

/* ── Davalar sekmesi ─────────────────────────────────────────────────────── */

function DavalarSekmesi({ muvekkil, token }: { muvekkil: Muvekkil | null; token: string }) {
    const [davalar, setDavalar] = useState<Dava[]>([]);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata] = useState("");
    const [form, setForm] = useState(false);
    const [f, setF] = useState({ dava_adi: "", dava_no: "", mahkeme: "", durum: "devam", durum_notu: "" });
    const [gonderiyor, setGonderiyor] = useState(false);

    const yukle = async () => {
        if (!muvekkil) return;
        setYukleniyor(true);
        try {
            const r = await fetch(`${API}/api/muvekkil/${muvekkil.id}/davalar`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const d = await r.json();
            setDavalar(d.davalar || []);
        } catch { setHata("Davalar yüklenemedi."); }
        finally { setYukleniyor(false); }
    };

    useEffect(() => { yukle(); }, [muvekkil?.id]);

    const davaEkle = async () => {
        if (!muvekkil || !f.dava_adi.trim()) return;
        setGonderiyor(true);
        try {
            const r = await fetch(`${API}/api/muvekkil/dava-ata`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
                body: JSON.stringify({ muvekkil_id: muvekkil.id, ...f }),
            });
            if (!r.ok) throw new Error(await r.text());
            setForm(false);
            setF({ dava_adi: "", dava_no: "", mahkeme: "", durum: "devam", durum_notu: "" });
            yukle();
        } catch (e: any) { setHata(e.message || "Dava eklenemedi."); }
        finally { setGonderiyor(false); }
    };

    const inputStyle: React.CSSProperties = {
        background: "var(--surface)", border: "1px solid var(--border-silver)",
        borderRadius: 6, padding: "0.45rem 0.75rem", color: "var(--text)",
        fontSize: "0.85rem", outline: "none", width: "100%", boxSizing: "border-box",
    };

    if (!muvekkil) return (
        <div style={{ color: "var(--muted)", fontSize: "0.85rem", textAlign: "center", padding: "3rem 0" }}>
            Önce Müvekkiller sekmesinden bir müvekkil seçin.
        </div>
    );

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{
                display: "flex", alignItems: "center", justifyContent: "space-between",
                paddingBottom: "0.75rem", borderBottom: "1px solid var(--border)",
            }}>
                <div>
                    <span style={{ fontWeight: 600, color: "var(--gold)" }}>{muvekkil.isim}</span>
                    <span style={{ color: "var(--muted)", fontSize: "0.8rem", marginLeft: 8 }}>davaları</span>
                </div>
                <button
                    onClick={() => setForm(v => !v)}
                    style={{
                        background: "transparent", border: "1px solid var(--gold)",
                        borderRadius: 6, color: "var(--gold)", fontSize: "0.78rem",
                        padding: "3px 12px", cursor: "pointer",
                    }}
                >
                    + Dava Ekle
                </button>
            </div>

            {form && (
                <div style={{
                    background: "var(--bg-1)", border: "1px solid var(--border-gold)",
                    borderRadius: 10, padding: "1rem", display: "flex", flexDirection: "column", gap: "0.6rem",
                }}>
                    <input value={f.dava_adi} onChange={e => setF(p => ({ ...p, dava_adi: e.target.value }))}
                        placeholder="Dava adı (örn. Müvekkil vs. Karşı Taraf)" style={inputStyle} />
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.6rem" }}>
                        <input value={f.dava_no} onChange={e => setF(p => ({ ...p, dava_no: e.target.value }))}
                            placeholder="Esas no" style={inputStyle} />
                        <input value={f.mahkeme} onChange={e => setF(p => ({ ...p, mahkeme: e.target.value }))}
                            placeholder="Mahkeme" style={inputStyle} />
                    </div>
                    <select value={f.durum} onChange={e => setF(p => ({ ...p, durum: e.target.value }))} style={inputStyle}>
                        <option value="devam">Devam Ediyor</option>
                        <option value="kazanildi">Kazanıldı</option>
                        <option value="kaybedildi">Kaybedildi</option>
                        <option value="uzlasma">Uzlaşma</option>
                    </select>
                    <textarea value={f.durum_notu} onChange={e => setF(p => ({ ...p, durum_notu: e.target.value }))}
                        placeholder="Müvekkile gösterilecek durum notu (opsiyonel)" rows={2}
                        style={{ ...inputStyle, resize: "vertical" }} />
                    <button onClick={davaEkle} disabled={gonderiyor || !f.dava_adi.trim()}
                        style={{
                            background: "var(--blue)", color: "#fff", border: "none",
                            borderRadius: 6, padding: "0.5rem", fontWeight: 600,
                            fontSize: "0.85rem", cursor: "pointer", opacity: gonderiyor ? 0.6 : 1,
                        }}>
                        {gonderiyor ? "Ekleniyor…" : "Davayı Ata"}
                    </button>
                </div>
            )}

            {hata && <div style={{ color: "var(--error-text)", fontSize: "0.82rem" }}>{hata}</div>}

            {yukleniyor ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Yükleniyor…</div>
            ) : davalar.length === 0 ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem", textAlign: "center", padding: "2rem 0" }}>
                    Bu müvekkile henüz dava eklenmemiş.
                </div>
            ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                    {davalar.map(d => (
                        <div key={d.id} style={{
                            background: "var(--bg-1)", border: "1px solid var(--border-silver)",
                            borderRadius: 8, padding: "0.75rem 1rem",
                        }}>
                            <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: "0.5rem" }}>
                                <div>
                                    <div style={{ fontWeight: 600, color: "var(--text)", fontSize: "0.88rem" }}>{d.dava_adi}</div>
                                    {(d.mahkeme || d.dava_no) && (
                                        <div style={{ color: "var(--muted)", fontSize: "0.75rem", marginTop: 2 }}>
                                            {d.mahkeme}{d.dava_no ? ` · Esas: ${d.dava_no}` : ""}
                                        </div>
                                    )}
                                </div>
                                <DurumBadge durum={d.durum} />
                            </div>
                            {d.durum_notu && (
                                <div style={{ color: "var(--muted)", fontSize: "0.78rem", marginTop: "0.4rem" }}>{d.durum_notu}</div>
                            )}
                            {d.ai_aciklama && (
                                <div style={{
                                    marginTop: "0.5rem", background: "var(--surface)",
                                    borderRadius: 5, padding: "0.4rem 0.6rem",
                                    fontSize: "0.78rem", color: "var(--gold-dim)",
                                    borderLeft: "2px solid var(--gold)",
                                }}>
                                    {d.ai_aciklama}
                                </div>
                            )}
                            <div style={{ fontSize: "0.7rem", color: "var(--muted)", marginTop: "0.4rem" }}>
                                Güncelleme: {tarihFmt(d.guncellendi)}
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

/* ── Belgeler sekmesi ────────────────────────────────────────────────────── */

function BelgelerSekmesi({ muvekkil, token }: { muvekkil: Muvekkil | null; token: string }) {
    const [belgeler, setBelgeler] = useState<Belge[]>([]);
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata] = useState("");
    const [gonderiyor, setGonderiyor] = useState(false);
    const [aciklama, setAciklama] = useState("");
    const fileRef = useRef<HTMLInputElement>(null);

    const yukle = async () => {
        if (!muvekkil) return;
        setYukleniyor(true);
        try {
            const r = await fetch(`${API}/api/muvekkil/${muvekkil.id}/belgeler`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const d = await r.json();
            setBelgeler(d.belgeler || []);
        } catch { setHata("Belgeler yüklenemedi."); }
        finally { setYukleniyor(false); }
    };

    useEffect(() => { yukle(); }, [muvekkil?.id]);

    const belgeGonder = async () => {
        if (!muvekkil || !fileRef.current?.files?.[0]) return;
        setGonderiyor(true);
        const fd = new FormData();
        fd.append("muvekkil_id", muvekkil.id);
        fd.append("aciklama", aciklama);
        fd.append("dosya", fileRef.current.files[0]);
        try {
            const r = await fetch(`${API}/api/muvekkil/belge-gonder`, {
                method: "POST",
                headers: { Authorization: `Bearer ${token}` },
                body: fd,
            });
            if (!r.ok) throw new Error(await r.text());
            setAciklama("");
            if (fileRef.current) fileRef.current.value = "";
            yukle();
        } catch (e: any) { setHata(e.message || "Belge gönderilemedi."); }
        finally { setGonderiyor(false); }
    };

    const boyutFmt = (b: number) => b < 1024 ? `${b} B` : b < 1024 * 1024 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`;

    if (!muvekkil) return (
        <div style={{ color: "var(--muted)", fontSize: "0.85rem", textAlign: "center", padding: "3rem 0" }}>
            Önce Müvekkiller sekmesinden bir müvekkil seçin.
        </div>
    );

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div style={{ fontWeight: 600, color: "var(--gold)", paddingBottom: "0.75rem", borderBottom: "1px solid var(--border)" }}>
                {muvekkil.isim} · Belgeler
            </div>

            {/* Belge gönder */}
            <div style={{
                background: "var(--bg-1)", border: "1px solid var(--border-gold)",
                borderRadius: 10, padding: "1rem", display: "flex", flexDirection: "column", gap: "0.6rem",
            }}>
                <div style={{ fontSize: "0.82rem", color: "var(--gold)", fontWeight: 600 }}>Belge Gönder</div>
                <input ref={fileRef} type="file"
                    style={{
                        background: "var(--surface)", border: "1px solid var(--border-silver)",
                        borderRadius: 6, padding: "0.4rem", color: "var(--text)",
                        fontSize: "0.82rem", cursor: "pointer",
                    }} />
                <input value={aciklama} onChange={e => setAciklama(e.target.value)}
                    placeholder="Açıklama (opsiyonel)"
                    style={{
                        background: "var(--surface)", border: "1px solid var(--border-silver)",
                        borderRadius: 6, padding: "0.45rem 0.75rem", color: "var(--text)",
                        fontSize: "0.85rem", outline: "none",
                    }} />
                <button onClick={belgeGonder} disabled={gonderiyor}
                    style={{
                        background: "var(--blue)", color: "#fff", border: "none",
                        borderRadius: 6, padding: "0.5rem", fontWeight: 600,
                        fontSize: "0.85rem", cursor: "pointer", opacity: gonderiyor ? 0.6 : 1,
                    }}>
                    {gonderiyor ? "Gönderiliyor…" : "Müvekkile Gönder"}
                </button>
            </div>

            {hata && <div style={{ color: "var(--error-text)", fontSize: "0.82rem" }}>{hata}</div>}

            {/* Belge listesi */}
            {yukleniyor ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem" }}>Yükleniyor…</div>
            ) : belgeler.length === 0 ? (
                <div style={{ color: "var(--muted)", fontSize: "0.85rem", textAlign: "center", padding: "1.5rem 0" }}>
                    Henüz belge paylaşılmamış.
                </div>
            ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                    {belgeler.map(b => (
                        <div key={b.id} style={{
                            background: "var(--bg-1)", border: "1px solid var(--border-silver)",
                            borderRadius: 8, padding: "0.6rem 0.9rem",
                            display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem",
                        }}>
                            <div>
                                <div style={{ fontWeight: 500, color: "var(--text)", fontSize: "0.85rem" }}>{b.dosya_adi}</div>
                                <div style={{ color: "var(--muted)", fontSize: "0.72rem", marginTop: 2 }}>
                                    {boyutFmt(b.dosya_boyutu)}
                                    {b.aciklama ? ` · ${b.aciklama}` : ""}
                                    {" · "}
                                    {tarihFmt(b.yuklenme_tarihi)}
                                </div>
                            </div>
                            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexShrink: 0 }}>
                                <span style={{
                                    fontSize: "0.7rem", color: b.indirildi ? "var(--success)" : "var(--muted)",
                                    background: b.indirildi ? "var(--success-bg)" : "transparent",
                                    border: `1px solid ${b.indirildi ? "var(--success-border)" : "transparent"}`,
                                    borderRadius: 99, padding: "1px 6px",
                                    display: "inline-flex", alignItems: "center", gap: "0.25rem",
                                }}>
                                    {b.indirildi ? <><Ikon name="check" size={13} /> İndirildi ({b.goruntulenme}x)</> : "Bekleniyor"}
                                </span>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

/* ── Ana bileşen ─────────────────────────────────────────────────────────── */

const MUVEKKIL_ACIKLAMALAR: Record<AltSekme, string> = {
    muvekkillerr: "Müvekkil listesini yönet, portal daveti gönder ve iletişim bilgilerini güncelle",
    davalar:      "Müvekkile atanan davaları görüntüle ve portal üzerinden durumunu paylaş",
    belgeler:     "Müvekkille belge paylaş — portal üzerinden güvenli erişim bağlantısı oluştur",
};

export default function MuvekkilPortalSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();
    const [altSekme, setAltSekme] = useState<AltSekme>("muvekkillerr");
    const [seciliMuvekkil, setSeciliMuvekkil] = useState<Muvekkil | null>(null);

    const tabStyle = (id: AltSekme): React.CSSProperties => ({
        padding: "0.52rem 1.1rem",
        background: "transparent",
        border: "none",
        borderBottom: altSekme === id ? "2px solid var(--gold)" : "2px solid transparent",
        color: altSekme === id ? "var(--gold)" : "var(--muted)",
        fontSize: "0.82rem",
        fontWeight: altSekme === id ? 600 : 400,
        cursor: "pointer",
        fontFamily: "var(--font-body)",
        transition: "color 0.15s, border-color 0.15s",
    });

    const handleMuvekkilSecim = (m: Muvekkil) => {
        setSeciliMuvekkil(m);
        setAltSekme("davalar");
    };

    return (
        <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
            {/* Sekme barı */}
            <div data-tur="muvekkil_portal-nav" style={{
                display: "flex", borderBottom: "1px solid var(--border)",
                marginBottom: "1.25rem", gap: "0.25rem",
            }}>
                <button style={tabStyle("muvekkillerr")} onClick={() => { setAltSekme("muvekkillerr"); goster("Müvekkiller", MUVEKKIL_ACIKLAMALAR.muvekkillerr); }}>
                    Müvekkiller
                    {seciliMuvekkil && altSekme !== "muvekkillerr" && (
                        <span style={{
                            marginLeft: 6, background: "var(--blue)", color: "#fff",
                            borderRadius: 99, fontSize: "0.65rem", padding: "0 5px", fontWeight: 700,
                        }}>
                            {seciliMuvekkil.isim.split(" ")[0]}
                        </span>
                    )}
                </button>
                <button style={tabStyle("davalar")} data-tur-tetik="muvekkil_portal:davalar" onClick={() => { setAltSekme("davalar"); goster("Davalar", MUVEKKIL_ACIKLAMALAR.davalar); }}>Davalar</button>
                <button style={tabStyle("belgeler")} data-tur-tetik="muvekkil_portal:belgeler" onClick={() => { setAltSekme("belgeler"); goster("Belgeler", MUVEKKIL_ACIKLAMALAR.belgeler); }}>Belgeler</button>
            </div>

            {/* İçerik */}
            <div style={{ flex: 1, overflowY: "auto" }}>
                {altSekme === "muvekkillerr" && (
                    <MuvekkillerSekmesi onSecim={handleMuvekkilSecim} />
                )}
                {altSekme === "davalar" && (
                    <div data-tur="muvekkil_portal-davalar-panel"><DavalarSekmesi muvekkil={seciliMuvekkil} token={token || ""} /></div>
                )}
                {altSekme === "belgeler" && (
                    <div data-tur="muvekkil_portal-belgeler-panel"><BelgelerSekmesi muvekkil={seciliMuvekkil} token={token || ""} /></div>
                )}
            </div>
        </div>
    );
}
