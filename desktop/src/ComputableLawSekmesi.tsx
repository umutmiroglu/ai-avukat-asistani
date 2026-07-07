/**
 * ComputableLawSekmesi.tsx — B1: Computable Law Stüdyosu
 *
 * 3 alt sekme:
 *   studio   — kanun maddesi gir → karar ağacı oluştur → React Flow görsel
 *   library  — kayıtlı karar ağaçları
 *   evaluate — seçili ağaçta davayı adım adım değerlendir
 */

import { useState, useEffect } from "react";
import { Ikon } from "./icons";
import {
    ReactFlow,
    Background,
    Controls,
    MiniMap,
    useNodesState,
    useEdgesState,
    addEdge,
    Position,
    Handle,
    type Node,
    type Edge,
    type Connection,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useAuth } from "./AuthContext";
import { useJobStatus } from "./hooks/useJobStatus";
import { useModulBanner } from "./BannerContext";

const API = import.meta.env.VITE_API_BASE ?? "https://api.jussi.tr";

/* ── Tip tanımları ────────────────────────────────────────────────────────── */
interface Dugum {
    id: string;
    soru: string;
    evet: string;
    hayir: string;
    kaynak?: string;
}
interface Sonuc {
    id: string;
    karar: string;
    dayanak?: string;
    tip?: string;
}
interface KararAgaci {
    id: string;
    ad: string;
    kanun: string;
    madde: string;
    madde_metni?: string;
    dugumler: Dugum[];
    sonuclar: Sonuc[];
    tarih: string;
}
interface AgacOzet {
    id: string;
    ad: string;
    kanun: string;
    madde: string;
    tarih: string;
}
interface DegerlendirmeSonuc {
    gecilen_yol: { dugum_id: string; soru: string; cevap: string }[];
    mevcut_dugum: Dugum | null;
    sonuc: Sonuc | null;
    tamamlandi: boolean;
}

type AltSekme = "studio" | "library" | "evaluate";

/* ── Custom React Flow node tipleri ─────────────────────────────────────── */
function SoruNode({ data }: { data: { soru: string; kaynak?: string } }) {
    return (
        <div style={{
            background: "var(--surface)",
            border: "1.5px solid var(--border-blue)",
            borderRadius: 10,
            padding: "10px 14px",
            maxWidth: 240,
            fontSize: "0.78rem",
            color: "var(--text)",
            boxShadow: "0 2px 8px rgba(0,0,0,0.3)",
        }}>
            <Handle type="target" position={Position.Top} style={{ background: "var(--blue)" }} />
            <div style={{ fontWeight: 600, marginBottom: 4, color: "var(--blue)" }}>?</div>
            <div style={{ lineHeight: 1.4 }}>{data.soru}</div>
            {data.kaynak && (
                <div style={{ marginTop: 6, fontSize: "0.68rem", color: "var(--muted)", fontStyle: "italic" }}>
                    {data.kaynak}
                </div>
            )}
            <Handle type="source" position={Position.Bottom} id="evet"
                style={{ background: "var(--success)", left: "30%" }} />
            <Handle type="source" position={Position.Bottom} id="hayir"
                style={{ background: "var(--error-text)", left: "70%" }} />
        </div>
    );
}

function SonucNode({ data }: { data: { karar: string; dayanak?: string; tip?: string } }) {
    const renk = data.tip === "gecersizlik" ? "var(--error-text)"
               : data.tip === "hak"         ? "var(--success)"
               : "var(--gold)";
    return (
        <div style={{
            background: "var(--surface)",
            border: `1.5px solid ${renk}`,
            borderRadius: 10,
            padding: "10px 14px",
            maxWidth: 240,
            fontSize: "0.78rem",
            color: "var(--text)",
            boxShadow: "0 2px 8px rgba(0,0,0,0.3)",
        }}>
            <Handle type="target" position={Position.Top} style={{ background: renk }} />
            <div style={{ fontWeight: 700, marginBottom: 4, color: renk }}>SONUÇ</div>
            <div style={{ lineHeight: 1.4 }}>{data.karar}</div>
            {data.dayanak && (
                <div style={{ marginTop: 6, fontSize: "0.68rem", color: "var(--muted)" }}>
                    {data.dayanak}
                </div>
            )}
        </div>
    );
}

const NODE_TYPES = { soru: SoruNode, sonuc: SonucNode };

/* ── Ağaçtan React Flow nodes/edges üret ─────────────────────────────────── */
function agacToFlow(agac: KararAgaci): { nodes: Node[]; edges: Edge[] } {
    const nodes: Node[] = [];
    const edges: Edge[] = [];

    // Düğümleri yerleştir (basit yatay ağaç layoutu)
    const dugumMap = new Map<string, Dugum>(agac.dugumler.map(d => [d.id, d]));
    const sonucMap = new Map<string, Sonuc>(agac.sonuclar.map(s => [s.id, s]));

    // BFS ile derinlik/sütun hesapla
    const pos = new Map<string, { depth: number; col: number }>();
    const queue: { id: string; depth: number; col: number }[] = [{ id: "D1", depth: 0, col: 0 }];
    const visited = new Set<string>();
    const colCounter: Record<number, number> = {};

    while (queue.length > 0) {
        const { id, depth } = queue.shift()!;
        if (visited.has(id)) continue;
        visited.add(id);
        if (!(depth in colCounter)) colCounter[depth] = 0;
        const col = colCounter[depth]++;
        pos.set(id, { depth, col });

        const dugum = dugumMap.get(id);
        if (dugum) {
            if (dugum.evet && !visited.has(dugum.evet)) queue.push({ id: dugum.evet, depth: depth + 1, col: 0 });
            if (dugum.hayir && !visited.has(dugum.hayir)) queue.push({ id: dugum.hayir, depth: depth + 1, col: 0 });
        }
    }

    // Max cols per depth
    const maxCol: Record<number, number> = {};
    pos.forEach(({ depth, col }) => {
        maxCol[depth] = Math.max(maxCol[depth] ?? 0, col);
    });

    const X_GAP = 280, Y_GAP = 160;

    pos.forEach(({ depth, col }, id) => {
        const totalCols = (maxCol[depth] ?? 0) + 1;
        const x = (col - (totalCols - 1) / 2) * X_GAP;
        const y = depth * Y_GAP;

        if (dugumMap.has(id)) {
            const d = dugumMap.get(id)!;
            nodes.push({
                id,
                type: "soru",
                position: { x, y },
                data: { soru: d.soru, kaynak: d.kaynak },
            });
        } else if (sonucMap.has(id)) {
            const s = sonucMap.get(id)!;
            nodes.push({
                id,
                type: "sonuc",
                position: { x, y },
                data: { karar: s.karar, dayanak: s.dayanak, tip: s.tip },
            });
        }
    });

    // Sonuç düğümlerini de ekle (BFS'e girmeyen varsa)
    agac.sonuclar.forEach(s => {
        if (!nodes.find(n => n.id === s.id)) {
            nodes.push({
                id: s.id,
                type: "sonuc",
                position: { x: 0, y: (Object.keys(maxCol).length + 1) * Y_GAP },
                data: { karar: s.karar, dayanak: s.dayanak, tip: s.tip },
            });
        }
    });

    // Edges
    agac.dugumler.forEach(d => {
        if (d.evet) edges.push({
            id: `${d.id}-evet-${d.evet}`,
            source: d.id,
            sourceHandle: "evet",
            target: d.evet,
            label: "Evet",
            style: { stroke: "var(--success)" },
            labelStyle: { fill: "var(--success)", fontWeight: 600, fontSize: 11 },
        });
        if (d.hayir) edges.push({
            id: `${d.id}-hayir-${d.hayir}`,
            source: d.id,
            sourceHandle: "hayir",
            target: d.hayir,
            label: "Hayır",
            style: { stroke: "var(--error-text)" },
            labelStyle: { fill: "var(--error-text)", fontWeight: 600, fontSize: 11 },
        });
    });

    return { nodes, edges };
}

/* ── Alt bileşen: React Flow Görsel ─────────────────────────────────────── */
function AgacFlow({ agac }: { agac: KararAgaci }) {
    const { nodes: initNodes, edges: initEdges } = agacToFlow(agac);
    const [nodes, , onNodesChange] = useNodesState(initNodes);
    const [edges, , onEdgesChange] = useEdgesState(initEdges);

    return (
        <div style={{ width: "100%", height: 480, borderRadius: 10, overflow: "hidden",
                      border: "1px solid var(--border)" }}>
            <ReactFlow
                nodes={nodes}
                edges={edges}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                nodeTypes={NODE_TYPES}
                fitView
                proOptions={{ hideAttribution: true }}
                colorMode="dark"
            >
                <Background color="var(--border)" />
                <Controls />
                <MiniMap nodeColor={n => n.type === "sonuc" ? "var(--gold)" : "var(--blue)"} />
            </ReactFlow>
        </div>
    );
}

/* ── Ana bileşen ─────────────────────────────────────────────────────────── */
const CL_ACIKLAMALAR: Record<AltSekme, [string, string]> = {
    studio:   ["Stüdyo",          "Kanun maddesini karar ağacına dönüştür — adım adım evet/hayır dalları"],
    library:  ["Kütüphane",       "Kayıtlı karar ağaçlarını incele, karşılaştır ve seç"],
    evaluate: ["Dava Değerlendir", "Seçili karar ağacını bir davaya uygula — adım adım sonuca ulaş"],
};

export default function ComputableLawSekmesi() {
    const { token } = useAuth();
    const { goster } = useModulBanner();
    const [altSekme, setAltSekme] = useState<AltSekme>("studio");

    // Studio state
    const [maddeMetni, setMaddeMetni] = useState("");
    const [kanun, setKanun]           = useState("TBK");
    const [maddeNo, setMaddeNo]       = useState("");
    const [agacAd, setAgacAd]         = useState("");
    const [hata, setHata]             = useState("");
    const [jobId, setJobId]           = useState("");
    const [agac, setAgac]             = useState<KararAgaci | null>(null);

    const { state: jobState, baslat: jobBaslat, sifirla: jobSifirla } = useJobStatus(
        "/api/computable-law/sonuc",
        {
            headers: { Authorization: `Bearer ${token}` },
            onError: (err) => setHata(err),
        }
    );
    const yukleniyor = jobState.durum === "isleniyor";

    // Library state
    const [agaclar, setAgaclar]                 = useState<AgacOzet[]>([]);
    const [libYukleniyor, setLibYukleniyor]     = useState(false);
    const [secilenAgac, setSecilenAgac]         = useState<KararAgaci | null>(null);

    // Evaluate state
    const [evalAgac, setEvalAgac]       = useState<KararAgaci | null>(null);
    const [cevaplar, setCevaplar]       = useState<Record<string, string>>({});
    const [evalSonuc, setEvalSonuc]     = useState<DegerlendirmeSonuc | null>(null);
    const [evalYukleniyor, setEvalYukleniyor] = useState(false);

    const headers = { "Content-Type": "application/json", "Authorization": `Bearer ${token}` };

    /* -- Tamamlandığında agac'ı sonuç endpoint'inden çek -- */
    useEffect(() => {
        if (jobState.durum !== "tamamlandi" || !jobId) return;
        // useJobStatus agac alanını parse etmez; tamamlanınca bir kez daha fetch yapıyoruz
        fetch(`${API}/api/computable-law/sonuc/${jobId}`, { headers: { Authorization: `Bearer ${token}` } })
            .then(r => r.json())
            .then(d => { if (d.agac) setAgac(d.agac); })
            .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [jobState.durum, jobId]);

    /* -- Studio: analiz başlat -- */
    async function analizBaslat() {
        if (maddeMetni.trim().length < 20) { setHata("Kanun maddesi en az 20 karakter olmalı."); return; }
        setHata(""); setAgac(null); jobSifirla();

        try {
            const res = await fetch(`${API}/api/computable-law/madde-analiz`, {
                method: "POST",
                headers,
                body: JSON.stringify({ madde_metni: maddeMetni, kanun, madde_no: maddeNo, ad: agacAd }),
            });
            if (!res.ok) throw new Error(await res.text());
            const data = await res.json();
            setJobId(data.job_id);
            jobBaslat(data.job_id);
        } catch (e: any) {
            setHata(e.message);
        }
    }

    /* -- Library: listele -- */
    async function listeYukle() {
        setLibYukleniyor(true);
        try {
            const res = await fetch(`${API}/api/computable-law/agaclar`, { headers });
            setAgaclar(await res.json());
        } finally { setLibYukleniyor(false); }
    }

    async function agacYukle(id: string) {
        const res = await fetch(`${API}/api/computable-law/agac/${id}`, { headers });
        const d: KararAgaci = await res.json();
        setSecilenAgac(d);
    }

    async function agacSil(id: string) {
        await fetch(`${API}/api/computable-law/agac/${id}`, { method: "DELETE", headers });
        setAgaclar(prev => prev.filter(a => a.id !== id));
        if (secilenAgac?.id === id) setSecilenAgac(null);
    }

    // Library sekmesine geçince otomatik yükle
    useEffect(() => {
        if (altSekme === "library") listeYukle();
    }, [altSekme]);

    /* -- Evaluate -- */
    async function degerlendirmeYap() {
        if (!evalAgac) return;
        setEvalYukleniyor(true);
        try {
            const res = await fetch(`${API}/api/computable-law/dava-degerlendir`, {
                method: "POST",
                headers,
                body: JSON.stringify({ agac_id: evalAgac.id, cevaplar }),
            });
            setEvalSonuc(await res.json());
        } finally { setEvalYukleniyor(false); }
    }

    function evalAgacSec(agac: KararAgaci) {
        setEvalAgac(agac);
        setCevaplar({});
        setEvalSonuc(null);
        // İlk soruyu tetikle
        setTimeout(() => degerlendirmeYap(), 100);
    }

    async function evalAgacYukleVeSec(id: string) {
        const res = await fetch(`${API}/api/computable-law/agac/${id}`, { headers });
        const d: KararAgaci = await res.json();
        evalAgacSec(d);
    }

    function cevapVer(dugumId: string, cevap: "evet" | "hayir") {
        const yeniCevaplar = { ...cevaplar, [dugumId]: cevap };
        setCevaplar(yeniCevaplar);
        // Hemen evaluate et
        setEvalYukleniyor(true);
        fetch(`${API}/api/computable-law/dava-degerlendir`, {
            method: "POST", headers,
            body: JSON.stringify({ agac_id: evalAgac!.id, cevaplar: yeniCevaplar }),
        }).then(r => r.json()).then(d => {
            setEvalSonuc(d);
            setEvalYukleniyor(false);
        });
    }

    /* ── Tab stili ── */
    const tabBtn = (id: AltSekme): React.CSSProperties => ({
        padding: "0.5rem 1.1rem",
        background: "transparent",
        border: "none",
        borderBottom: altSekme === id ? "2px solid var(--blue)" : "2px solid transparent",
        color: altSekme === id ? "var(--blue)" : "var(--muted)",
        fontSize: "0.82rem",
        fontWeight: altSekme === id ? 600 : 400,
        cursor: "pointer",
        fontFamily: "var(--font-body)",
        transition: "color 0.15s, border-color 0.15s",
    });

    const inp: React.CSSProperties = {
        width: "100%", padding: "0.55rem 0.8rem",
        background: "var(--surface)", border: "1px solid var(--border)",
        borderRadius: 8, color: "var(--text)", fontSize: "0.85rem",
        fontFamily: "var(--font-body)", boxSizing: "border-box",
    };

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem", height: "100%" }}>
            {/* Alt sekme nav */}
            <div style={{ display: "flex", borderBottom: "1px solid var(--border)", gap: 4 }}>
                <button style={tabBtn("studio")}   onClick={() => { setAltSekme("studio");   goster(...CL_ACIKLAMALAR.studio);   }}>Stüdyo</button>
                <button style={tabBtn("library")}  data-tur-tetik="computable_law:kutuphane" onClick={() => { setAltSekme("library");  goster(...CL_ACIKLAMALAR.library);  }}>Kütüphane</button>
                <button style={tabBtn("evaluate")} data-tur-tetik="computable_law:degerlendir" onClick={() => { setAltSekme("evaluate"); goster(...CL_ACIKLAMALAR.evaluate); }}>Dava Değerlendir</button>
            </div>

            {/* ═══ STÜDYo ════════════════════════════════════════════════════ */}
            {altSekme === "studio" && (
                <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "0.75rem" }}>
                        <div>
                            <label style={{ fontSize: "0.75rem", color: "var(--muted)", display: "block", marginBottom: 4 }}>
                                Kanun
                            </label>
                            <select data-tur="computable_law-kanun" value={kanun} onChange={e => setKanun(e.target.value)} style={inp}>
                                {["TBK", "HMK", "TTK", "TMK", "TCK", "CMK", "İİK", "TKHK", "KMK", "Diğer"].map(k => (
                                    <option key={k} value={k}>{k}</option>
                                ))}
                            </select>
                        </div>
                        <div>
                            <label style={{ fontSize: "0.75rem", color: "var(--muted)", display: "block", marginBottom: 4 }}>
                                Madde No
                            </label>
                            <input value={maddeNo} onChange={e => setMaddeNo(e.target.value)}
                                   placeholder="27, 347/1 ..." style={inp} />
                        </div>
                        <div>
                            <label style={{ fontSize: "0.75rem", color: "var(--muted)", display: "block", marginBottom: 4 }}>
                                Kaydedilecek Ad
                            </label>
                            <input value={agacAd} onChange={e => setAgacAd(e.target.value)}
                                   placeholder={`${kanun} md.${maddeNo || "?"}`} style={inp} />
                        </div>
                    </div>

                    <div>
                        <label style={{ fontSize: "0.75rem", color: "var(--muted)", display: "block", marginBottom: 4 }}>
                            Kanun Maddesi Tam Metni
                        </label>
                        <textarea
                            data-tur="computable_law-metin"
                            value={maddeMetni}
                            onChange={e => setMaddeMetni(e.target.value)}
                            rows={6}
                            placeholder="Kanun maddesinin tam metnini yapıştırın..."
                            style={{ ...inp, resize: "vertical", lineHeight: 1.6 }}
                        />
                    </div>

                    {hata && (
                        <div style={{ background: "var(--error-bg)", border: "1px solid var(--error-text)",
                                      borderRadius: 8, padding: "0.7rem 1rem", color: "var(--error-text)", fontSize: "0.83rem" }}>
                            {hata}
                        </div>
                    )}

                    <button
                        data-tur="computable_law-olustur"
                        onClick={analizBaslat}
                        disabled={yukleniyor || maddeMetni.trim().length < 20}
                        style={{
                            padding: "0.65rem 1.4rem", background: "var(--blue)",
                            border: "none", borderRadius: 8, color: "#fff",
                            fontWeight: 600, fontSize: "0.87rem", cursor: yukleniyor ? "not-allowed" : "pointer",
                            opacity: yukleniyor || maddeMetni.trim().length < 20 ? 0.6 : 1,
                            alignSelf: "flex-start",
                        }}
                    >
                        {yukleniyor
                            ? <><Ikon name="bekle" size={14} /> Ağaç oluşturuluyor...</>
                            : <><Ikon name="filtre" size={14} /> Karar Ağacı Oluştur</>
                        }
                    </button>

                    {yukleniyor && (
                        <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>
                            Yapay zeka kanun maddesini analiz ediyor, karar ağacı çıkarılıyor...
                        </div>
                    )}

                    {agac && (
                        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
                                <div>
                                    <span style={{ fontWeight: 700, color: "var(--gold)", fontSize: "1rem" }}>
                                        {agac.ad || `${agac.kanun} md.${agac.madde}`}
                                    </span>
                                    <span style={{ marginLeft: 10, fontSize: "0.78rem", color: "var(--muted)" }}>
                                        {agac.dugumler.length} düğüm · {agac.sonuclar.length} sonuç
                                    </span>
                                </div>
                                <div style={{ display: "flex", gap: "0.5rem" }}>
                                    <button
                                        onClick={() => window.open(`${API}/api/computable-law/agac/${agac.id}/export?format=json`, "_blank")}
                                        style={{ padding: "0.4rem 0.8rem", background: "transparent",
                                                 border: "1px solid var(--border-silver)", borderRadius: 7,
                                                 color: "var(--silver)", fontSize: "0.75rem", cursor: "pointer" }}
                                    >
                                        JSON
                                    </button>
                                    <button
                                        onClick={() => window.open(`${API}/api/computable-law/agac/${agac.id}/export?format=yaml`, "_blank")}
                                        style={{ padding: "0.4rem 0.8rem", background: "transparent",
                                                 border: "1px solid var(--border-silver)", borderRadius: 7,
                                                 color: "var(--silver)", fontSize: "0.75rem", cursor: "pointer" }}
                                    >
                                        YAML
                                    </button>
                                    <button
                                        onClick={() => { setEvalAgac(agac); setCevaplar({}); setEvalSonuc(null); setAltSekme("evaluate"); }}
                                        style={{ padding: "0.45rem 0.9rem", background: "transparent",
                                                 border: "1px solid var(--gold)", borderRadius: 7,
                                                 color: "var(--gold)", fontSize: "0.8rem", cursor: "pointer" }}
                                    >
                                        Davayı Değerlendir →
                                    </button>
                                </div>
                            </div>
                            <AgacFlow agac={agac} />
                        </div>
                    )}
                </div>
            )}

            {/* ═══ KÜTÜPHane ════════════════════════════════════════════════ */}
            {altSekme === "library" && (
                <div data-tur="computable_law-kutuphane-panel" style={{ display: "flex", gap: "1rem", height: "100%" }}>
                    {/* Sol: liste */}
                    <div style={{ width: 280, flexShrink: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                        {libYukleniyor && <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>Yükleniyor...</div>}
                        {!libYukleniyor && agaclar.length === 0 && (
                            <div style={{ color: "var(--muted)", fontSize: "0.82rem" }}>
                                Henüz karar ağacı oluşturulmamış.
                            </div>
                        )}
                        {agaclar.map(a => (
                            <div
                                key={a.id}
                                onClick={() => agacYukle(a.id)}
                                style={{
                                    padding: "0.7rem 0.9rem",
                                    background: secilenAgac?.id === a.id ? "var(--surface-2)" : "var(--surface)",
                                    border: `1px solid ${secilenAgac?.id === a.id ? "var(--blue)" : "var(--border)"}`,
                                    borderRadius: 8, cursor: "pointer",
                                    transition: "border-color 0.15s",
                                }}
                            >
                                <div style={{ fontWeight: 600, fontSize: "0.85rem", color: "var(--text)" }}>{a.ad}</div>
                                <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginTop: 3 }}>
                                    {a.kanun}{a.madde ? ` md.${a.madde}` : ""} · {a.tarih.slice(0, 10)}
                                </div>
                                <div style={{ display: "flex", gap: "0.4rem", marginTop: 6 }}>
                                    <button
                                        onClick={e => { e.stopPropagation(); evalAgacYukleVeSec(a.id); setAltSekme("evaluate"); }}
                                        style={{ fontSize: "0.72rem", background: "transparent", border: "1px solid var(--gold)",
                                                 borderRadius: 5, color: "var(--gold)", padding: "2px 6px", cursor: "pointer" }}
                                    >
                                        Değerlendir
                                    </button>
                                    <button
                                        onClick={e => { e.stopPropagation(); if (confirm("Ağacı sil?")) agacSil(a.id); }}
                                        style={{ fontSize: "0.72rem", background: "transparent", border: "1px solid var(--error-text)",
                                                 borderRadius: 5, color: "var(--error-text)", padding: "2px 6px", cursor: "pointer" }}
                                    >
                                        Sil
                                    </button>
                                </div>
                            </div>
                        ))}
                    </div>

                    {/* Sağ: seçilen ağaç görsel */}
                    <div style={{ flex: 1, minWidth: 0 }}>
                        {secilenAgac ? (
                            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                                    <div style={{ fontWeight: 700, color: "var(--gold)", fontSize: "1rem" }}>
                                        {secilenAgac.ad}
                                        <span style={{ fontWeight: 400, fontSize: "0.78rem", color: "var(--muted)", marginLeft: 10 }}>
                                            {secilenAgac.dugumler.length} düğüm · {secilenAgac.sonuclar.length} sonuç
                                        </span>
                                    </div>
                                    <div style={{ display: "flex", gap: "0.4rem" }}>
                                        <button onClick={() => window.open(`${API}/api/computable-law/agac/${secilenAgac.id}/export?format=json`, "_blank")}
                                            style={{ fontSize: "0.72rem", background: "transparent", border: "1px solid var(--border-silver)",
                                                     borderRadius: 5, color: "var(--silver)", padding: "2px 8px", cursor: "pointer" }}>
                                            JSON
                                        </button>
                                        <button onClick={() => window.open(`${API}/api/computable-law/agac/${secilenAgac.id}/export?format=yaml`, "_blank")}
                                            style={{ fontSize: "0.72rem", background: "transparent", border: "1px solid var(--border-silver)",
                                                     borderRadius: 5, color: "var(--silver)", padding: "2px 8px", cursor: "pointer" }}>
                                            YAML
                                        </button>
                                    </div>
                                </div>
                                <AgacFlow agac={secilenAgac} />
                            </div>
                        ) : (
                            <div style={{ color: "var(--muted)", fontSize: "0.85rem", paddingTop: "2rem" }}>
                                Sol taraftan bir karar ağacı seçin.
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* ═══ DEĞERLENDİR ══════════════════════════════════════════════ */}
            {altSekme === "evaluate" && (
                <div data-tur="computable_law-degerlendir-panel" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                    {!evalAgac && (
                        <div>
                            <div style={{ color: "var(--muted)", fontSize: "0.85rem", marginBottom: "0.75rem" }}>
                                Değerlendirmek istediğiniz karar ağacını seçin:
                            </div>
                            {agaclar.length === 0 && (
                                <button onClick={listeYukle} style={{
                                    padding: "0.5rem 1rem", background: "var(--surface)",
                                    border: "1px solid var(--border)", borderRadius: 7,
                                    color: "var(--text)", cursor: "pointer", fontSize: "0.83rem",
                                }}>
                                    Ağaçları Yükle
                                </button>
                            )}
                            <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", maxWidth: 400 }}>
                                {agaclar.map(a => (
                                    <button
                                        key={a.id}
                                        onClick={() => evalAgacYukleVeSec(a.id)}
                                        style={{
                                            padding: "0.6rem 0.9rem", textAlign: "left",
                                            background: "var(--surface)", border: "1px solid var(--border)",
                                            borderRadius: 8, color: "var(--text)", cursor: "pointer",
                                            fontSize: "0.83rem", transition: "border-color 0.15s",
                                        }}
                                    >
                                        <strong>{a.ad}</strong>
                                        <span style={{ color: "var(--muted)", marginLeft: 8, fontSize: "0.75rem" }}>
                                            {a.kanun}{a.madde ? ` md.${a.madde}` : ""}
                                        </span>
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}

                    {evalAgac && (
                        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
                                <div style={{ fontWeight: 700, color: "var(--gold)", fontSize: "0.95rem" }}>
                                    {evalAgac.ad}
                                </div>
                                <button
                                    onClick={() => { setEvalAgac(null); setCevaplar({}); setEvalSonuc(null); }}
                                    style={{ fontSize: "0.75rem", background: "transparent", border: "1px solid var(--border)",
                                             borderRadius: 6, color: "var(--muted)", padding: "3px 8px", cursor: "pointer" }}
                                >
                                    Değiştir
                                </button>
                            </div>

                            {/* Geçilen yol */}
                            {evalSonuc && evalSonuc.gecilen_yol.length > 0 && (
                                <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                                    <div style={{ fontSize: "0.75rem", color: "var(--muted)", fontWeight: 600 }}>GEÇİLEN YOL</div>
                                    {evalSonuc.gecilen_yol.map((adim, i) => (
                                        <div key={i} style={{
                                            display: "flex", alignItems: "center", gap: "0.75rem",
                                            padding: "0.5rem 0.8rem",
                                            background: "var(--surface)", borderRadius: 8,
                                            borderLeft: `3px solid ${adim.cevap === "evet" ? "var(--success)" : "var(--error-text)"}`,
                                            fontSize: "0.82rem",
                                        }}>
                                            <span style={{ color: "var(--muted)", minWidth: 24 }}>{adim.dugum_id}</span>
                                            <span style={{ flex: 1 }}>{adim.soru}</span>
                                            <span style={{
                                                fontWeight: 700,
                                                color: adim.cevap === "evet" ? "var(--success)" : "var(--error-text)",
                                                minWidth: 48,
                                                display: "inline-flex", alignItems: "center", gap: "0.25rem",
                                            }}>
                                                {adim.cevap === "evet"
                                                    ? <><Ikon name="check" size={13} /> Evet</>
                                                    : <><Ikon name="x" size={13} /> Hayır</>
                                                }
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            )}

                            {/* Mevcut soru */}
                            {evalSonuc && !evalSonuc.tamamlandi && evalSonuc.mevcut_dugum && (
                                <div style={{
                                    background: "var(--surface)",
                                    border: "2px solid var(--blue)",
                                    borderRadius: 12, padding: "1.1rem 1.3rem",
                                }}>
                                    <div style={{ fontSize: "0.72rem", color: "var(--blue)", fontWeight: 700, marginBottom: 8, letterSpacing: 1 }}>
                                        SORU — {evalSonuc.mevcut_dugum.id}
                                    </div>
                                    <div style={{ fontSize: "1rem", fontWeight: 600, marginBottom: 14, lineHeight: 1.5 }}>
                                        {evalSonuc.mevcut_dugum.soru}
                                    </div>
                                    {evalSonuc.mevcut_dugum.kaynak && (
                                        <div style={{ fontSize: "0.72rem", color: "var(--muted)", marginBottom: 14 }}>
                                            {evalSonuc.mevcut_dugum.kaynak}
                                        </div>
                                    )}
                                    <div style={{ display: "flex", gap: "0.75rem" }}>
                                        <button
                                            onClick={() => cevapVer(evalSonuc.mevcut_dugum!.id, "evet")}
                                            style={{ padding: "0.6rem 1.4rem", background: "var(--success-border)",
                                                     border: "1px solid var(--success)", borderRadius: 8,
                                                     color: "var(--success)", fontWeight: 700, cursor: "pointer", fontSize: "0.9rem",
                                                     display: "inline-flex", alignItems: "center", gap: "0.25rem" }}
                                        >
                                            <Ikon name="check" size={15} /> Evet
                                        </button>
                                        <button
                                            onClick={() => cevapVer(evalSonuc.mevcut_dugum!.id, "hayir")}
                                            style={{ padding: "0.6rem 1.4rem", background: "var(--error-bg)",
                                                     border: "1px solid var(--error-text)", borderRadius: 8,
                                                     color: "var(--error-text)", fontWeight: 700, cursor: "pointer", fontSize: "0.9rem",
                                                     display: "inline-flex", alignItems: "center", gap: "0.25rem" }}
                                        >
                                            <Ikon name="x" size={15} /> Hayır
                                        </button>
                                        {Object.keys(cevaplar).length > 0 && (
                                            <button
                                                onClick={() => {
                                                    const yeniC = { ...cevaplar };
                                                    const sonId = evalSonuc.gecilen_yol[evalSonuc.gecilen_yol.length - 1]?.dugum_id;
                                                    if (sonId) delete yeniC[sonId];
                                                    setCevaplar(yeniC);
                                                    // Re-evaluate
                                                    fetch(`${API}/api/computable-law/dava-degerlendir`, {
                                                        method: "POST", headers,
                                                        body: JSON.stringify({ agac_id: evalAgac!.id, cevaplar: yeniC }),
                                                    }).then(r => r.json()).then(setEvalSonuc);
                                                }}
                                                style={{ padding: "0.6rem 1rem", background: "transparent",
                                                         border: "1px solid var(--border)", borderRadius: 8,
                                                         color: "var(--muted)", cursor: "pointer", fontSize: "0.83rem" }}
                                            >
                                                ← Geri
                                            </button>
                                        )}
                                    </div>
                                </div>
                            )}

                            {/* Sonuç */}
                            {evalSonuc?.tamamlandi && evalSonuc.sonuc && (
                                <div style={{
                                    background: "var(--success-bg)",
                                    border: "2px solid var(--success)",
                                    borderRadius: 12, padding: "1.2rem 1.4rem",
                                }}>
                                    <div style={{ fontSize: "0.72rem", color: "var(--success)", fontWeight: 700, marginBottom: 8, letterSpacing: 1 }}>
                                        HUKUK SONUCU
                                    </div>
                                    <div style={{ fontSize: "1.05rem", fontWeight: 700, color: "var(--text)", marginBottom: 8 }}>
                                        {evalSonuc.sonuc.karar}
                                    </div>
                                    {evalSonuc.sonuc.dayanak && (
                                        <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                                            Dayanak: {evalSonuc.sonuc.dayanak}
                                        </div>
                                    )}
                                    <button
                                        onClick={() => { setCevaplar({}); setEvalSonuc(null); }}
                                        style={{ marginTop: 14, padding: "0.5rem 1rem", background: "transparent",
                                                 border: "1px solid var(--border)", borderRadius: 7,
                                                 color: "var(--muted)", cursor: "pointer", fontSize: "0.8rem" }}
                                    >
                                        Yeni Değerlendirme
                                    </button>
                                </div>
                            )}

                            {/* Sıfırla */}
                            {evalSonuc && (
                                <button
                                    onClick={() => { setCevaplar({}); setEvalSonuc(null); }}
                                    style={{ alignSelf: "flex-start", padding: "0.4rem 0.8rem", background: "transparent",
                                             border: "1px solid var(--border)", borderRadius: 6,
                                             color: "var(--muted)", cursor: "pointer", fontSize: "0.78rem" }}
                                >
                                    Sıfırla
                                </button>
                            )}

                            {!evalSonuc && (
                                <button
                                    onClick={degerlendirmeYap}
                                    style={{ alignSelf: "flex-start", padding: "0.55rem 1.1rem", background: "var(--blue)",
                                             border: "none", borderRadius: 8, color: "#fff",
                                             fontWeight: 600, cursor: "pointer", fontSize: "0.83rem" }}
                                >
                                    Değerlendirmeyi Başlat
                                </button>
                            )}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
