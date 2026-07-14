// desktop/src/WhatsAppSekmesi.tsx
import { useState, useRef, useEffect, useCallback } from "react";
import { API_BASE, useAuth } from "./AuthContext";
import { Ikon } from "./icons";

type Konusma = {
    id: string;
    ad: string;
    telefon: string;
    son_mesaj: string;
    son_tarih: string;
    bekleyen_sayisi: number;
};

type Mesaj = {
    id: string;
    yon: "gelen" | "giden";
    icerik: string;
    ai_onerisi: string;
    durum: "bekliyor" | "gonderildi" | "iptal" | "otomatik";
    tarih: string;
};

type Durum = {
    bagli: boolean;
    bekleyen: number;
    otomatik_mod: boolean;
};

export default function WhatsAppSekmesi() {
    const { token } = useAuth();

    // Polling refs
    const durumPollRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const mesajPollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    // Cleanup on unmount
    useEffect(() => () => {
        if (durumPollRef.current) clearInterval(durumPollRef.current);
        if (mesajPollRef.current) clearInterval(mesajPollRef.current);
    }, []);

    const [durum, setDurum] = useState<Durum>({ bagli: false, bekleyen: 0, otomatik_mod: false });
    const [konusmalar, setKonusmalar] = useState<Konusma[]>([]);
    const [seciliId, setSeciliId] = useState<string | null>(null);
    const [mesajlar, setMesajlar] = useState<Mesaj[]>([]);
    const [duzenlenenId, setDuzenlenenId] = useState<string | null>(null);
    const [duzenlenenIcerik, setDuzenlenenIcerik] = useState<string>("");
    const [yukleniyor, setYukleniyor] = useState(false);
    const [hata, setHata] = useState<string | null>(null);
    const [toggleYukleniyor, setToggleYukleniyor] = useState(false);

    const authHeaders = { Authorization: `Bearer ${token}` };

    // ── API çağrıları ────────────────────────────────────────────────────────

    const durumGetir = useCallback(async () => {
        try {
            const r = await fetch(`${API_BASE}/api/whatsapp/durum`, { headers: authHeaders });
            if (r.ok) {
                const d: Durum = await r.json();
                setDurum(d);
            }
        } catch {
            // geçici hata — sessiz geç
        }
    }, [token]);

    const konusmalarGetir = useCallback(async () => {
        try {
            const r = await fetch(`${API_BASE}/api/whatsapp/konusmalar`, { headers: authHeaders });
            if (r.ok) {
                const data: Konusma[] = await r.json();
                setKonusmalar(data);
            }
        } catch {
            // geçici hata — sessiz geç
        }
    }, [token]);

    const mesajlarGetir = useCallback(async (id: string) => {
        try {
            const r = await fetch(`${API_BASE}/api/whatsapp/konusmalar/${id}/mesajlar`, {
                headers: authHeaders,
            });
            if (r.ok) {
                const data: Mesaj[] = await r.json();
                setMesajlar(data);
            }
        } catch {
            // geçici hata — sessiz geç
        }
    }, [token]);

    // ── İlk yükleme ──────────────────────────────────────────────────────────

    useEffect(() => {
        durumGetir();
        konusmalarGetir();

        // 10 sn'de bir durum + konuşma listesi yenile
        durumPollRef.current = setInterval(() => {
            durumGetir();
            konusmalarGetir();
        }, 10000);

        return () => {
            if (durumPollRef.current) clearInterval(durumPollRef.current);
        };
    }, [durumGetir, konusmalarGetir]);

    // ── Konuşma seçilince mesaj polling başlat ───────────────────────────────

    useEffect(() => {
        if (mesajPollRef.current) {
            clearInterval(mesajPollRef.current);
            mesajPollRef.current = null;
        }

        if (!seciliId) {
            setMesajlar([]);
            return;
        }

        mesajlarGetir(seciliId);

        // 5 sn'de bir mesajları yenile
        mesajPollRef.current = setInterval(() => {
            mesajlarGetir(seciliId);
        }, 5000);

        return () => {
            if (mesajPollRef.current) clearInterval(mesajPollRef.current);
        };
    }, [seciliId, mesajlarGetir]);

    // ── Otomatik mod toggle ───────────────────────────────────────────────────

    async function otomatikModDegistir() {
        setToggleYukleniyor(true);
        try {
            const r = await fetch(`${API_BASE}/api/whatsapp/ayarlar`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({ otomatik_mod: !durum.otomatik_mod }),
            });
            if (r.ok) {
                setDurum((prev) => ({ ...prev, otomatik_mod: !prev.otomatik_mod }));
            } else {
                setHata("Otomatik mod güncellenemedi.");
            }
        } catch {
            setHata("Bağlantı hatası.");
        } finally {
            setToggleYukleniyor(false);
        }
    }

    // ── Mesaj gönder ─────────────────────────────────────────────────────────

    async function mesajGonder(mesajId: string, icerik: string) {
        setYukleniyor(true);
        setHata(null);
        try {
            const r = await fetch(`${API_BASE}/api/whatsapp/mesaj/gonder`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({ mesaj_id: mesajId, icerik }),
            });
            if (!r.ok) {
                const err = await r.json().catch(() => ({}));
                throw new Error((err as { hata?: string }).hata ?? "Gönderme hatası.");
            }
            setDuzenlenenId(null);
            if (seciliId) await mesajlarGetir(seciliId);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        } finally {
            setYukleniyor(false);
        }
    }

    // ── Mesaj iptal ──────────────────────────────────────────────────────────

    async function mesajIptal(mesajId: string) {
        setHata(null);
        try {
            const r = await fetch(`${API_BASE}/api/whatsapp/mesaj/iptal`, {
                method: "POST",
                headers: { "Content-Type": "application/json", ...authHeaders },
                body: JSON.stringify({ mesaj_id: mesajId }),
            });
            if (!r.ok) {
                const err = await r.json().catch(() => ({}));
                throw new Error((err as { hata?: string }).hata ?? "İptal hatası.");
            }
            if (seciliId) await mesajlarGetir(seciliId);
        } catch (e: unknown) {
            setHata(e instanceof Error ? e.message : "Bağlantı hatası.");
        }
    }

    // ── Yardımcılar ──────────────────────────────────────────────────────────

    function isimBasHarfi(ad: string): string {
        return ad
            .split(" ")
            .slice(0, 2)
            .map((s) => s[0]?.toUpperCase() ?? "")
            .join("");
    }

    function saatiFormatla(tarih: string): string {
        try {
            return new Date(tarih).toLocaleTimeString("tr-TR", {
                hour: "2-digit",
                minute: "2-digit",
            });
        } catch {
            return tarih;
        }
    }

    function tarihiFormatla(tarih: string): string {
        try {
            return new Date(tarih).toLocaleDateString("tr-TR", {
                day: "2-digit",
                month: "short",
            });
        } catch {
            return tarih;
        }
    }

    const seciliKonusma = konusmalar.find((k) => k.id === seciliId) ?? null;

    // ── Render ───────────────────────────────────────────────────────────────

    return (
        <div
            style={{
                display: "flex",
                height: "100%",
                background: "var(--bg)",
                color: "var(--text)",
                fontFamily: "var(--font-body)",
                overflow: "hidden",
            }}
        >
            {/* ── Sol Panel ── */}
            <div
                style={{
                    width: "280px",
                    minWidth: "280px",
                    borderRight: "1px solid var(--border)",
                    display: "flex",
                    flexDirection: "column",
                    background: "var(--bg-1)",
                }}
            >
                {/* Bağlantı durumu */}
                <div
                    data-tur="whatsapp-durum"
                    style={{
                        padding: "14px 16px",
                        borderBottom: "1px solid var(--border)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 8,
                    }}
                >
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <span style={{ fontSize: 14 }}>{durum.bagli ? <Ikon name="check" size={14} /> : <Ikon name="x" size={14} />}</span>
                        <span
                            style={{
                                fontSize: 13,
                                fontWeight: 600,
                                color: durum.bagli ? "var(--success)" : "var(--error-text)",
                            }}
                        >
                            {durum.bagli ? "WhatsApp Bağlı" : "Bağlantı Yok"}
                        </span>
                    </div>
                    {durum.bekleyen > 0 && (
                        <span
                            style={{
                                background: "var(--gold-dim)",
                                color: "var(--gold-bright)",
                                borderRadius: 12,
                                padding: "1px 8px",
                                fontSize: 11,
                                fontWeight: 700,
                            }}
                        >
                            {durum.bekleyen}
                        </span>
                    )}
                </div>

                {/* Otomatik Mod toggle */}
                <div
                    data-tur="whatsapp-otomod"
                    style={{
                        padding: "10px 16px",
                        borderBottom: "1px solid var(--border-subtle)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                    }}
                >
                    <span style={{ fontSize: 12, color: "var(--silver)", display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="ai" size={13} /> Otomatik Mod</span>
                    <button
                        onClick={otomatikModDegistir}
                        disabled={toggleYukleniyor}
                        title={durum.otomatik_mod ? "Otomatik modu kapat" : "Otomatik modu aç"}
                        style={{
                            width: 38,
                            height: 20,
                            borderRadius: 10,
                            border: "none",
                            cursor: toggleYukleniyor ? "not-allowed" : "pointer",
                            background: durum.otomatik_mod ? "var(--blue)" : "var(--surface-raised)",
                            position: "relative",
                            transition: "background 0.2s",
                            opacity: toggleYukleniyor ? 0.6 : 1,
                        }}
                    >
                        <span
                            style={{
                                position: "absolute",
                                top: 3,
                                left: durum.otomatik_mod ? 20 : 3,
                                width: 14,
                                height: 14,
                                borderRadius: "50%",
                                background: durum.otomatik_mod ? "var(--bg)" : "var(--silver-dim)",
                                transition: "left 0.2s",
                            }}
                        />
                    </button>
                </div>

                {/* Konuşma listesi */}
                <div data-tur="whatsapp-listesi" style={{ flex: 1, overflowY: "auto" }}>
                    {konusmalar.length === 0 ? (
                        <div
                            style={{
                                padding: "32px 16px",
                                textAlign: "center",
                                color: "var(--text-2)",
                                fontSize: 13,
                            }}
                        >
                            Henüz konuşma yok
                        </div>
                    ) : (
                        konusmalar.map((k) => (
                            <button
                                key={k.id}
                                onClick={() => setSeciliId(k.id)}
                                style={{
                                    width: "100%",
                                    textAlign: "left",
                                    background:
                                        seciliId === k.id
                                            ? "var(--surface-hover)"
                                            : "transparent",
                                    border: "none",
                                    borderLeft:
                                        seciliId === k.id
                                            ? "3px solid var(--gold)"
                                            : "3px solid transparent",
                                    padding: "10px 14px",
                                    cursor: "pointer",
                                    display: "flex",
                                    alignItems: "center",
                                    gap: 10,
                                    transition: "background 0.15s",
                                }}
                            >
                                {/* Avatar */}
                                <div
                                    style={{
                                        width: 38,
                                        height: 38,
                                        borderRadius: "50%",
                                        background:
                                            seciliId === k.id
                                                ? "var(--gold-dim)"
                                                : "var(--surface-raised)",
                                        display: "flex",
                                        alignItems: "center",
                                        justifyContent: "center",
                                        fontSize: 12,
                                        fontWeight: 700,
                                        color:
                                            seciliId === k.id
                                                ? "var(--gold-bright)"
                                                : "var(--silver)",
                                        flexShrink: 0,
                                    }}
                                >
                                    {isimBasHarfi(k.ad)}
                                </div>

                                {/* Metin */}
                                <div style={{ flex: 1, minWidth: 0 }}>
                                    <div
                                        style={{
                                            display: "flex",
                                            alignItems: "center",
                                            justifyContent: "space-between",
                                            gap: 4,
                                        }}
                                    >
                                        <span
                                            style={{
                                                fontSize: 13,
                                                fontWeight: 600,
                                                color:
                                                    seciliId === k.id
                                                        ? "var(--gold)"
                                                        : "var(--text)",
                                                overflow: "hidden",
                                                textOverflow: "ellipsis",
                                                whiteSpace: "nowrap",
                                            }}
                                        >
                                            {k.ad}
                                        </span>
                                        <span
                                            style={{
                                                fontSize: 10,
                                                color: "var(--text-2)",
                                                flexShrink: 0,
                                            }}
                                        >
                                            {tarihiFormatla(k.son_tarih)}
                                        </span>
                                    </div>
                                    <div
                                        style={{
                                            display: "flex",
                                            alignItems: "center",
                                            justifyContent: "space-between",
                                            gap: 4,
                                            marginTop: 2,
                                        }}
                                    >
                                        <span
                                            style={{
                                                fontSize: 12,
                                                color: "var(--text-2)",
                                                overflow: "hidden",
                                                textOverflow: "ellipsis",
                                                whiteSpace: "nowrap",
                                            }}
                                        >
                                            {k.son_mesaj}
                                        </span>
                                        {k.bekleyen_sayisi > 0 && (
                                            <span
                                                style={{
                                                    background: "var(--blue)",
                                                    color: "var(--bg)",
                                                    borderRadius: 10,
                                                    padding: "0px 6px",
                                                    fontSize: 10,
                                                    fontWeight: 700,
                                                    flexShrink: 0,
                                                }}
                                            >
                                                {k.bekleyen_sayisi}
                                            </span>
                                        )}
                                    </div>
                                </div>
                            </button>
                        ))
                    )}
                </div>
            </div>

            {/* ── Sağ Panel ── */}
            <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
                {!seciliKonusma ? (
                    /* Placeholder */
                    <div
                        style={{
                            flex: 1,
                            display: "flex",
                            flexDirection: "column",
                            alignItems: "center",
                            justifyContent: "center",
                            color: "var(--text-2)",
                            gap: 12,
                        }}
                    >
                        {!durum.bagli ? (
                            <>
                                <Ikon name="baglanti" size={40} />
                                <p
                                    style={{
                                        fontSize: 15,
                                        fontWeight: 600,
                                        color: "var(--error-text)",
                                        margin: 0,
                                    }}
                                >
                                    WhatsApp bağlantısı kurulamadı
                                </p>
                                <p
                                    style={{
                                        fontSize: 13,
                                        color: "var(--text-2)",
                                        margin: 0,
                                        textAlign: "center",
                                        maxWidth: 340,
                                    }}
                                >
                                    API henüz yapılandırılmadı. <code>WHATSAPP_TOKEN</code>{" "}
                                    değişkenini <code>.env</code> dosyasına ekleyin ve sunucuyu
                                    yeniden başlatın.
                                </p>
                            </>
                        ) : (
                            <>
                                <Ikon name="sohbet" size={40} />
                                <p style={{ fontSize: 14, margin: 0 }}>
                                    Sol panelden bir konuşma seçin
                                </p>
                            </>
                        )}
                    </div>
                ) : (
                    <>
                        {/* Üst bar */}
                        <div
                            style={{
                                padding: "12px 20px",
                                borderBottom: "1px solid var(--border)",
                                display: "flex",
                                alignItems: "center",
                                gap: 10,
                                background: "var(--bg-1)",
                            }}
                        >
                            <div
                                style={{
                                    width: 36,
                                    height: 36,
                                    borderRadius: "50%",
                                    background: "var(--gold-dim)",
                                    display: "flex",
                                    alignItems: "center",
                                    justifyContent: "center",
                                    fontSize: 13,
                                    fontWeight: 700,
                                    color: "var(--gold-bright)",
                                }}
                            >
                                {isimBasHarfi(seciliKonusma.ad)}
                            </div>
                            <div>
                                <div
                                    style={{
                                        fontSize: 14,
                                        fontWeight: 600,
                                        color: "var(--text)",
                                    }}
                                >
                                    {seciliKonusma.ad}
                                </div>
                                <div style={{ fontSize: 12, color: "var(--silver-dim)" }}>
                                    {seciliKonusma.telefon}
                                </div>
                            </div>
                        </div>

                        {/* Hata banner */}
                        {hata && (
                            <div
                                style={{
                                    padding: "8px 20px",
                                    background: "var(--error-bg)",
                                    borderBottom: "1px solid var(--error-border)",
                                    fontSize: 12,
                                    color: "var(--error-text)",
                                    display: "flex",
                                    alignItems: "center",
                                    justifyContent: "space-between",
                                }}
                            >
                                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="warn" size={13} /> {hata}</span>
                                <button
                                    onClick={() => setHata(null)}
                                    style={{
                                        background: "none",
                                        border: "none",
                                        color: "var(--error-text)",
                                        cursor: "pointer",
                                        fontSize: 14,
                                        padding: "0 4px",
                                    }}
                                >
                                    <Ikon name="x" size={14} />
                                </button>
                            </div>
                        )}

                        {/* Mesaj alanı */}
                        <div
                            style={{
                                flex: 1,
                                overflowY: "auto",
                                padding: "16px 20px",
                                display: "flex",
                                flexDirection: "column",
                                gap: 12,
                            }}
                        >
                            {mesajlar.length === 0 ? (
                                <div
                                    style={{
                                        textAlign: "center",
                                        color: "var(--text-2)",
                                        fontSize: 13,
                                        marginTop: 32,
                                    }}
                                >
                                    Henüz mesaj yok
                                </div>
                            ) : (
                                mesajlar.map((m) => {
                                    const gelenMi = m.yon === "gelen";
                                    const bekliyorMu = m.durum === "bekliyor";
                                    const otomatikMi = m.durum === "otomatik";
                                    const duzenleniyor = duzenlenenId === m.id;

                                    // Bekliyor → AI önerisi kutusu (tam genişlik)
                                    if (bekliyorMu) {
                                        return (
                                            <div key={m.id} style={{ width: "100%" }}>
                                                {/* Gelen mesaj önce göster */}
                                                {m.icerik && (
                                                    <div
                                                        style={{
                                                            display: "flex",
                                                            justifyContent: "flex-start",
                                                            marginBottom: 8,
                                                        }}
                                                    >
                                                        <div
                                                            style={{
                                                                maxWidth: "70%",
                                                                background: "var(--surface-raised)",
                                                                border: "1px solid var(--border)",
                                                                borderRadius: "4px 14px 14px 14px",
                                                                padding: "8px 12px",
                                                                fontSize: 13,
                                                                color: "var(--text)",
                                                                lineHeight: 1.5,
                                                            }}
                                                        >
                                                            {m.icerik}
                                                            <div
                                                                style={{
                                                                    fontSize: 10,
                                                                    color: "var(--text-2)",
                                                                    marginTop: 4,
                                                                    textAlign: "right",
                                                                }}
                                                            >
                                                                {saatiFormatla(m.tarih)}
                                                            </div>
                                                        </div>
                                                    </div>
                                                )}

                                                {/* AI önerisi kutusu */}
                                                <div
                                                    style={{
                                                        border: "1px solid var(--border-gold)",
                                                        borderRadius: 10,
                                                        background: "var(--gold-glow)",
                                                        padding: "12px 16px",
                                                    }}
                                                >
                                                    <div
                                                        style={{
                                                            fontSize: 12,
                                                            fontWeight: 600,
                                                            color: "var(--gold)",
                                                            marginBottom: 8,
                                                            display: "flex",
                                                            alignItems: "center",
                                                            gap: 6,
                                                        }}
                                                    >
                                                        <Ikon name="ai" size={13} />
                                                        <span>Yapay Zeka Önerisi — Onay Bekliyor</span>
                                                    </div>

                                                    {duzenleniyor ? (
                                                        <textarea
                                                            autoFocus
                                                            value={duzenlenenIcerik}
                                                            onChange={(e) =>
                                                                setDuzenlenenIcerik(e.target.value)
                                                            }
                                                            rows={4}
                                                            style={{
                                                                width: "100%",
                                                                background: "var(--surface)",
                                                                border: "1px solid var(--border-gold)",
                                                                borderRadius: 6,
                                                                padding: "8px 10px",
                                                                fontSize: 13,
                                                                color: "var(--text)",
                                                                resize: "vertical",
                                                                outline: "none",
                                                                fontFamily: "var(--font-body)",
                                                                lineHeight: 1.5,
                                                                boxSizing: "border-box",
                                                            }}
                                                        />
                                                    ) : (
                                                        <p
                                                            style={{
                                                                fontSize: 13,
                                                                color: "var(--text)",
                                                                lineHeight: 1.6,
                                                                margin: 0,
                                                                marginBottom: 10,
                                                                whiteSpace: "pre-wrap",
                                                            }}
                                                        >
                                                            {m.ai_onerisi}
                                                        </p>
                                                    )}

                                                    <div
                                                        style={{
                                                            display: "flex",
                                                            gap: 8,
                                                            marginTop: 10,
                                                        }}
                                                    >
                                                        {/* Gönder */}
                                                        <button
                                                            onClick={() =>
                                                                mesajGonder(
                                                                    m.id,
                                                                    duzenleniyor
                                                                        ? duzenlenenIcerik
                                                                        : m.ai_onerisi
                                                                )
                                                            }
                                                            disabled={yukleniyor}
                                                            style={{
                                                                background: "var(--gold-dim)",
                                                                border: "1px solid var(--border-gold)",
                                                                borderRadius: 6,
                                                                padding: "5px 14px",
                                                                fontSize: 12,
                                                                color: "var(--gold-bright)",
                                                                cursor: yukleniyor
                                                                    ? "not-allowed"
                                                                    : "pointer",
                                                                opacity: yukleniyor ? 0.6 : 1,
                                                                fontWeight: 600,
                                                            }}
                                                        >
                                                            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="check" size={13} /> Gönder</span>
                                                        </button>

                                                        {/* Düzenle / Kaydet */}
                                                        {duzenleniyor ? (
                                                            <button
                                                                onClick={() =>
                                                                    setDuzenlenenId(null)
                                                                }
                                                                style={{
                                                                    background: "var(--surface-raised)",
                                                                    border: "1px solid var(--border-strong)",
                                                                    borderRadius: 6,
                                                                    padding: "5px 14px",
                                                                    fontSize: 12,
                                                                    color: "var(--silver)",
                                                                    cursor: "pointer",
                                                                }}
                                                            >
                                                                ← Geri
                                                            </button>
                                                        ) : (
                                                            <button
                                                                onClick={() => {
                                                                    setDuzenlenenId(m.id);
                                                                    setDuzenlenenIcerik(m.ai_onerisi);
                                                                }}
                                                                style={{
                                                                    background: "var(--surface-raised)",
                                                                    border: "1px solid var(--border-strong)",
                                                                    borderRadius: 6,
                                                                    padding: "5px 14px",
                                                                    fontSize: 12,
                                                                    color: "var(--silver)",
                                                                    cursor: "pointer",
                                                                }}
                                                            >
                                                                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="kalem" size={13} /> Düzenle</span>
                                                            </button>
                                                        )}

                                                        {/* İptal */}
                                                        <button
                                                            onClick={() => mesajIptal(m.id)}
                                                            style={{
                                                                background: "var(--error-bg)",
                                                                border: "1px solid var(--error-border)",
                                                                borderRadius: 6,
                                                                padding: "5px 14px",
                                                                fontSize: 12,
                                                                color: "var(--error-text)",
                                                                cursor: "pointer",
                                                            }}
                                                        >
                                                            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><Ikon name="x" size={13} /> İptal</span>
                                                        </button>
                                                    </div>
                                                </div>
                                            </div>
                                        );
                                    }

                                    // Normal mesaj balonu
                                    return (
                                        <div
                                            key={m.id}
                                            style={{
                                                display: "flex",
                                                justifyContent: gelenMi ? "flex-start" : "flex-end",
                                            }}
                                        >
                                            <div
                                                style={{
                                                    maxWidth: "70%",
                                                    padding: "8px 12px",
                                                    borderRadius: gelenMi
                                                        ? "4px 14px 14px 14px"
                                                        : "14px 4px 14px 14px",
                                                    fontSize: 13,
                                                    lineHeight: 1.5,
                                                    color: gelenMi
                                                        ? "var(--text)"
                                                        : "var(--bg)",
                                                    background: gelenMi
                                                        ? "var(--surface-raised)"
                                                        : otomatikMi
                                                        ? "var(--silver)"
                                                        : "var(--gold)",
                                                    border: gelenMi
                                                        ? "1px solid var(--border)"
                                                        : otomatikMi
                                                        ? "1px solid var(--border-silver)"
                                                        : "1px solid var(--border-gold)",
                                                    opacity:
                                                        m.durum === "iptal" ? 0.45 : 1,
                                                    textDecoration:
                                                        m.durum === "iptal"
                                                            ? "line-through"
                                                            : "none",
                                                }}
                                            >
                                                {otomatikMi && (
                                                    <div
                                                        style={{
                                                            fontSize: 10,
                                                            marginBottom: 4,
                                                            opacity: 0.7,
                                                            fontWeight: 600,
                                                            display: "flex",
                                                            alignItems: "center",
                                                            gap: 4,
                                                        }}
                                                    >
                                                        <Ikon name="ai" size={10} /> Otomatik
                                                    </div>
                                                )}
                                                {m.durum === "iptal" && (
                                                    <div
                                                        style={{
                                                            fontSize: 10,
                                                            marginBottom: 4,
                                                            color: "var(--error-text)",
                                                            fontWeight: 600,
                                                            display: "flex",
                                                            alignItems: "center",
                                                            gap: 4,
                                                        }}
                                                    >
                                                        <Ikon name="x" size={10} /> İptal edildi
                                                    </div>
                                                )}
                                                {m.icerik}
                                                <div
                                                    style={{
                                                        fontSize: 10,
                                                        opacity: 0.6,
                                                        marginTop: 4,
                                                        textAlign: "right",
                                                    }}
                                                >
                                                    {saatiFormatla(m.tarih)}
                                                </div>
                                            </div>
                                        </div>
                                    );
                                })
                            )}
                        </div>
                    </>
                )}
            </div>
        </div>
    );
}
