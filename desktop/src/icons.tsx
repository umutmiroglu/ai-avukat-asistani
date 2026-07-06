import {
    Check, X, AlertTriangle, ArrowRight, BarChart3, Users, User, Coins,
    Wallet, ClipboardList, Target, FileText, Search, Sparkles, Scale,
    Gavel, Folder, Calendar, Pencil, Trash2, Download, Upload, Send,
    Plus, Info, Clock, Link2, Copy, MessageSquare, ShieldCheck,
    TrendingUp, BookOpen, Bell, Filter, Eye, Save, RefreshCw,
    Dna, Hourglass, Mail, Home, Handshake, Lock, Briefcase,
    type LucideIcon,
} from "lucide-react";

/**
 * Sekme içi ikonlar için tek erişim noktası. Sidebar'ın kendi Icons seti ayrıdır.
 * Renk currentColor'dan gelir; semantik adlar (check/x/warn) sabit renk alır.
 */
const HARITA: Record<string, LucideIcon> = {
    check: Check, x: X, warn: AlertTriangle, ok: ArrowRight,
    grafik: BarChart3, trend: TrendingUp, kisiler: Users, kisi: User,
    para: Coins, cuzdan: Wallet, liste: ClipboardList, hedef: Target,
    belge: FileText, arama: Search, ai: Sparkles, terazi: Scale,
    tokmak: Gavel, klasor: Folder, takvim: Calendar, kalem: Pencil,
    cop: Trash2, indir: Download, yukle: Upload, gonder: Send,
    ekle: Plus, bilgi: Info, saat: Clock, baglanti: Link2, kopyala: Copy,
    sohbet: MessageSquare, kalkan: ShieldCheck, kitap: BookOpen,
    zil: Bell, filtre: Filter, goz: Eye, kaydet: Save, yenile: RefreshCw,
    dna: Dna, bekle: Hourglass, mektup: Mail, ev: Home,
    elsikisma: Handshake, kilit: Lock, canta: Briefcase,
};

const SEMANTIK_RENK: Record<string, string> = {
    check: "var(--success, #4caf50)",
    x:     "var(--danger, #e05252)",
    warn:  "var(--warning, #d6a638)",
};

export type IkonAdi = keyof typeof HARITA;

export function Ikon({
    name, size = 16, color, className, strokeWidth = 1.75,
}: {
    name: IkonAdi | string;
    size?: number;
    color?: string;
    className?: string;
    strokeWidth?: number;
}) {
    const C = HARITA[name] ?? Info;               // bilinmeyen ad → Info (çökmez)
    const renk = color ?? SEMANTIK_RENK[name];    // undefined ise currentColor
    return (
        <C
            size={size}
            color={renk}
            strokeWidth={strokeWidth}
            className={className}
            style={{ flexShrink: 0, verticalAlign: "-0.15em", display: "inline-block" }}
        />
    );
}
