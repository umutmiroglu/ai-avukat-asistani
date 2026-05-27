/**
 * BannerContext.tsx — Modül ve alt-sekme giriş bandı için merkezi context.
 *
 * Kullanım (alt-sekme içeren her component'te):
 *   const { goster } = useModulBanner();
 *   // sekme değişiminde:
 *   goster("Sekme Adı", "Sekme açıklaması");
 */
import { createContext, useContext, useState, useCallback, useRef, ReactNode } from "react";

interface BannerEntry {
    label:    string;
    aciklama: string;
    Icon?:    () => React.ReactElement;
    id:       number;
}

interface BannerCtx {
    banner: BannerEntry | null;
    goster: (label: string, aciklama: string, Icon?: () => React.ReactElement) => void;
}

const BannerContext = createContext<BannerCtx>({ banner: null, goster: () => {} });

export function BannerProvider({ children }: { children: ReactNode }) {
    const [banner, setBanner] = useState<BannerEntry | null>(null);
    const counter = useRef(0);

    const goster = useCallback((
        label:    string,
        aciklama: string,
        Icon?:    () => React.ReactElement,
    ) => {
        counter.current += 1;
        setBanner({ label, aciklama, Icon, id: counter.current });
    }, []);

    return (
        <BannerContext.Provider value={{ banner, goster }}>
            {children}
        </BannerContext.Provider>
    );
}

export const useModulBanner = () => useContext(BannerContext);
