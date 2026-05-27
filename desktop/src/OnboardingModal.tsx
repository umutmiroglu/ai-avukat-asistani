/**
 * OnboardingModal.tsx — İlk girişte gösterilen 4 adımlı wizard.
 * localStorage "jussi_onboarding_done" flag'i ile kontrol edilir.
 */
import { useState } from "react";
import { useMascot, MaskotTur } from "./MascotContext";

const STORAGE_KEY = "jussi_onboarding_done";

export function onboardingDone(): boolean {
    return localStorage.getItem(STORAGE_KEY) === "1";
}

interface Props {
    onClose:      () => void;
    initialStep?: 1 | 2 | 3 | 4;
}

export default function OnboardingModal({ onClose, initialStep = 1 }: Props) {
    const [adim, setAdim]         = useState<1 | 2 | 3 | 4>(initialStep);
    const [kvkkOnay, setKvkkOnay] = useState(false);
    const { maskot, setMaskot }   = useMascot();

    function tamamla() {
        localStorage.setItem(STORAGE_KEY, "1");
        onClose();
    }

    return (
        <div style={{
            position:       "fixed",
            inset:          0,
            background:     "rgba(0,0,0,0.75)",
            display:        "flex",
            alignItems:     "center",
            justifyContent: "center",
            zIndex:         1000,
            padding:        "1.5rem",
        }}>
            <div style={{
                width:        "100%",
                maxWidth:     "520px",
                background:   "var(--surface)",
                border:       "1px solid var(--border)",
                borderRadius: "14px",
                overflow:     "hidden",
            }}>
                {/* İlerleme çubuğu */}
                <div style={{ display: "flex", height: "3px" }}>
                    {[1, 2, 3, 4].map(n => (
                        <div key={n} style={{
                            flex:       1,
                            background: adim >= n ? "var(--gold)" : "var(--border)",
                            transition: "background 0.3s",
                        }} />
                    ))}
                </div>

                <div style={{ padding: "2.25rem 2rem 2rem" }}>

                    {/* ─── ADIM 1 — Hoş Geldiniz ─── */}
                    {adim === 1 && (
                        <>
                            <div style={{ textAlign: "center", marginBottom: "1.75rem" }}>
                                <div style={{
                                    fontSize:      "2rem",
                                    fontWeight:    700,
                                    color:         "var(--gold)",
                                    fontFamily:    "Georgia, serif",
                                    letterSpacing: "0.05em",
                                }}>
                                    Jussi
                                </div>
                                <div style={{ fontSize: "0.85rem", color: "var(--muted)", marginTop: "0.3rem" }}>
                                    Yapay Zeka Hukuk Asistanı
                                </div>
                            </div>

                            <p style={{ fontSize: "0.9rem", color: "var(--text)", lineHeight: 1.65, marginBottom: "1.25rem" }}>
                                Jussi; dilekçe taslağı oluşturma, içtihat arama, hukuki hesaplama ve belge analizi
                                konularında yapay zeka destekli bir araçtır.
                            </p>

                            {/* Hukuki uyarı kutusu */}
                            <div style={{
                                background:   "#2a1a00",
                                border:       "1px solid #c9a84c66",
                                borderRadius: "8px",
                                padding:      "1rem 1.1rem",
                                marginBottom: "1.5rem",
                            }}>
                                <div style={{
                                    fontSize:     "0.75rem",
                                    fontWeight:   700,
                                    color:        "var(--gold)",
                                    letterSpacing: "0.06em",
                                    marginBottom: "0.5rem",
                                    textTransform: "uppercase",
                                }}>
                                    Yasal Uyarı
                                </div>
                                <p style={{ fontSize: "0.82rem", color: "#d4a84b", lineHeight: 1.6, margin: 0 }}>
                                    Türk Avukatlık Kanunu'nun 35. maddesi uyarınca hukuki tavsiye yalnızca baroya
                                    kayıtlı avukatlar tarafından verilebilir. Jussi bir avukatın yerini tutmaz;
                                    ürettiği tüm içerikler taslak niteliğindedir ve mahkemeye sunulmadan önce
                                    bir avukat tarafından incelenmesi zorunludur.
                                </p>
                            </div>

                            <button style={btnStyle} onClick={() => setAdim(2)}>
                                Anladım, devam et →
                            </button>
                        </>
                    )}

                    {/* ─── ADIM 2 — KVKK ─── */}
                    {adim === 2 && (
                        <>
                            <h2 style={h2Style}>Gizlilik ve Veri Kullanımı</h2>

                            <div style={{
                                maxHeight:    "260px",
                                overflowY:    "auto",
                                background:   "#0f1117",
                                border:       "1px solid var(--border)",
                                borderRadius: "8px",
                                padding:      "1rem 1.1rem",
                                marginBottom: "1.25rem",
                                fontSize:     "0.8rem",
                                lineHeight:   1.7,
                                color:        "var(--muted)",
                            }}>
                                <strong style={{ color: "var(--text)" }}>KVKK Aydınlatma Metni</strong>
                                <br /><br />
                                <strong style={{ color: "var(--text)" }}>Veri Sorumlusu:</strong>{" "}
                                Jussi Hukuk Teknolojileri — api.jussi.tr
                                <br /><br />
                                <strong style={{ color: "var(--text)" }}>İşlenen Kişisel Veriler:</strong>
                                <br />• Hesap bilgileri (kullanıcı adı)
                                <br />• Dava ve dilekçe içerikleri (AI işleme tabi tutulur)
                                <br />• Kullanım istatistikleri (dava sayısı, abonelik durumu)
                                <br /><br />
                                <strong style={{ color: "var(--text)" }}>İşleme Amaçları:</strong>
                                <br />• Hizmetin sunulması ve teknik altyapının çalıştırılması
                                <br />• Tier ve abonelik yönetimi
                                <br />• Yasal zorunlulukların yerine getirilmesi
                                <br /><br />
                                <strong style={{ color: "var(--text)" }}>Veri Güvenliği:</strong>{" "}
                                Tüm veriler HTTPS şifreli bağlantı üzerinden iletilir.
                                Kişisel veriler üçüncü taraflarla reklam amacıyla paylaşılmaz.
                                <br /><br />
                                <strong style={{ color: "var(--text)" }}>Saklama Süresi:</strong>{" "}
                                İş akışı verileri 7 gün, dava geçmişi hesap aktif olduğu süre boyunca saklanır.
                                <br /><br />
                                <strong style={{ color: "var(--text)" }}>Haklarınız (KVKK md.11):</strong>{" "}
                                Verilerinize erişim, düzeltme, silme veya işlemenin kısıtlanması taleplerini
                                destek@jussi.tr adresine iletebilirsiniz.
                            </div>

                            <label style={{
                                display:    "flex",
                                alignItems: "flex-start",
                                gap:        "0.65rem",
                                cursor:     "pointer",
                                marginBottom: "1.5rem",
                                fontSize:   "0.85rem",
                                color:      "var(--text)",
                                lineHeight: 1.5,
                            }}>
                                <input
                                    type="checkbox"
                                    checked={kvkkOnay}
                                    onChange={e => setKvkkOnay(e.target.checked)}
                                    style={{ marginTop: "0.15rem", accentColor: "var(--gold)", flexShrink: 0 }}
                                />
                                Aydınlatma metnini okudum, anladım. Kişisel verilerimin
                                belirtilen amaçlarla işlenmesine onay veriyorum.
                            </label>

                            <div style={{ display: "flex", gap: "0.75rem" }}>
                                <button style={btnSecondaryStyle} onClick={() => setAdim(1)}>
                                    ← Geri
                                </button>
                                <button
                                    style={{ ...btnStyle, opacity: kvkkOnay ? 1 : 0.4, cursor: kvkkOnay ? "pointer" : "not-allowed" }}
                                    onClick={() => kvkkOnay && setAdim(3)}
                                >
                                    Onayla, devam et →
                                </button>
                            </div>
                        </>
                    )}

                    {/* ─── ADIM 3 — Sistem Turu ─── */}
                    {adim === 3 && (
                        <>
                            <h2 style={h2Style}>Neler yapabilirsiniz?</h2>

                            <div style={{
                                display:             "grid",
                                gridTemplateColumns: "1fr 1fr",
                                gap:                 "0.75rem",
                                marginBottom:        "1.75rem",
                            }}>
                                {[
                                    { ikon: "⚖️",  baslik: "Dilekçe", aciklama: "6 alan doldurun, AI adversarial pipeline ile 4 bölümlü hukuki dossier üretsin." },
                                    { ikon: "🔍", baslik: "İçtihat",  aciklama: "Yargıtay ve Danıştay kararlarını arayın, filtreleyin, atıf kopyalayın." },
                                    { ikon: "💬", baslik: "Asistan",  aciklama: "\"TMK m.166 nedir?\" gibi hukuki sorularınızı serbest metin ile sorun." },
                                    { ikon: "📊", baslik: "Ekonomi",  aciklama: "Yasal faiz, kıdem tazminatı, harç ve vekalet ücreti hesaplayın." },
                                ].map(({ ikon, baslik, aciklama }) => (
                                    <div key={baslik} style={{
                                        background:   "#0f1117",
                                        border:       "1px solid var(--border)",
                                        borderRadius: "8px",
                                        padding:      "0.9rem",
                                    }}>
                                        <div style={{ fontSize: "1.3rem", marginBottom: "0.35rem" }}>{ikon}</div>
                                        <div style={{ fontSize: "0.85rem", fontWeight: 600, color: "var(--text)", marginBottom: "0.3rem" }}>
                                            {baslik}
                                        </div>
                                        <div style={{ fontSize: "0.75rem", color: "var(--muted)", lineHeight: 1.5 }}>
                                            {aciklama}
                                        </div>
                                    </div>
                                ))}
                            </div>

                            <div style={{ display: "flex", gap: "0.75rem" }}>
                                <button style={btnSecondaryStyle} onClick={() => setAdim(2)}>
                                    ← Geri
                                </button>
                                <button style={btnStyle} onClick={() => setAdim(4)}>
                                    Devam et →
                                </button>
                            </div>
                        </>
                    )}

                    {/* ─── ADIM 4 — Asistan Seç ─── */}
                    {adim === 4 && (
                        <>
                            <h2 style={h2Style}>Asistanını seç</h2>
                            <p style={{ fontSize: "0.85rem", color: "var(--muted)", marginBottom: "1.5rem", lineHeight: 1.5 }}>
                                Jussi'nin maskotu olarak seninle çalışacak. İstediğin zaman ayarlardan değiştirebilirsin.
                            </p>

                            <div style={{ display: "flex", gap: "1rem", marginBottom: "1.75rem" }}>
                                {(["bear", "koala"] as MaskotTur[]).map(tur => {
                                    const secili = maskot === tur;
                                    return (
                                        <button
                                            key={tur}
                                            onClick={() => setMaskot(tur)}
                                            style={{
                                                flex:          1,
                                                padding:       "1.25rem 0.75rem",
                                                background:    secili ? "rgba(201,168,76,0.12)" : "#0f1117",
                                                border:        `2px solid ${secili ? "var(--gold)" : "var(--border)"}`,
                                                borderRadius:  "10px",
                                                cursor:        "pointer",
                                                display:       "flex",
                                                flexDirection: "column",
                                                alignItems:    "center",
                                                gap:           "0.75rem",
                                                transition:    "border-color 0.2s, background 0.2s",
                                            }}
                                        >
                                            {/* objectFit:"none" + objectPosition:"0 0" → 1. kare önizleme, animasyon yok */}
                                            <img
                                                src={`/mascot/${tur}-wave.png`}
                                                alt={tur === "bear" ? "Kutup Ayısı" : "Koala"}
                                                style={{
                                                    width:          "64px",
                                                    height:         "64px",
                                                    imageRendering: "pixelated",
                                                    objectFit:      "none",
                                                    objectPosition: "0 0",
                                                }}
                                            />
                                            <div style={{ fontSize: "0.88rem", fontWeight: 600, color: secili ? "var(--gold)" : "var(--text)", fontFamily: "Georgia, serif" }}>
                                                {tur === "bear" ? "Kutup Ayısı" : "Koala"}
                                            </div>
                                            <div style={{ fontSize: "0.75rem", color: "var(--muted)", textAlign: "center", lineHeight: 1.4 }}>
                                                {tur === "bear" ? "Otoriter · Kıdemli" : "Neşeli · Sıcak"}
                                            </div>
                                        </button>
                                    );
                                })}
                            </div>

                            <div style={{ display: "flex", gap: "0.75rem" }}>
                                <button style={btnSecondaryStyle} onClick={() => setAdim(3)}>
                                    ← Geri
                                </button>
                                <button style={btnStyle} onClick={tamamla}>
                                    Başlamaya Hazırım
                                </button>
                            </div>
                        </>
                    )}

                </div>

                {/* Adım sayacı */}
                <div style={{
                    textAlign:   "center",
                    paddingBottom: "1rem",
                    fontSize:    "0.75rem",
                    color:       "var(--muted)",
                }}>
                    {adim} / 4
                </div>
            </div>
        </div>
    );
}

const btnStyle: React.CSSProperties = {
    flex:          1,
    padding:       "0.7rem 1rem",
    background:    "var(--gold)",
    color:         "#0f1117",
    border:        "none",
    borderRadius:  "6px",
    fontSize:      "0.9rem",
    fontWeight:    600,
    cursor:        "pointer",
    fontFamily:    "Georgia, serif",
    letterSpacing: "0.02em",
};

const btnSecondaryStyle: React.CSSProperties = {
    padding:      "0.7rem 1rem",
    background:   "transparent",
    color:        "var(--muted)",
    border:       "1px solid var(--border)",
    borderRadius: "6px",
    fontSize:     "0.85rem",
    cursor:       "pointer",
};

const h2Style: React.CSSProperties = {
    fontSize:     "1.05rem",
    fontWeight:   700,
    color:        "var(--text)",
    fontFamily:   "Georgia, serif",
    marginBottom: "1.25rem",
    marginTop:    0,
};
