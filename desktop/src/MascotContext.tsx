import { createContext, useContext, useState, useCallback, ReactNode } from "react";

export type MaskotTur = "bear" | "koala";
export type MaskotAnim = "run" | "work" | "think" | "celebrate" | "wave" | "talk" | "idle";

const STORAGE_KEY = "jussi_mascot";

interface MascotCtx {
    maskot:    MaskotTur;
    setMaskot: (m: MaskotTur) => void;
    spriteUrl: (anim: MaskotAnim) => string;
}

const MascotContext = createContext<MascotCtx>({
    maskot:    "bear",
    setMaskot: () => {},
    spriteUrl: (anim) => `/mascot/bear-${anim}.png`,
});

export function MascotProvider({ children }: { children: ReactNode }) {
    const [maskot, setMaskotState] = useState<MaskotTur>(
        () => (localStorage.getItem(STORAGE_KEY) as MaskotTur | null) ?? "bear"
    );

    const setMaskot = useCallback((m: MaskotTur) => {
        localStorage.setItem(STORAGE_KEY, m);
        setMaskotState(m);
    }, []);

    const spriteUrl = useCallback(
        (anim: MaskotAnim) => `/mascot/${maskot}-${anim}.png`,
        [maskot]
    );

    return (
        <MascotContext.Provider value={{ maskot, setMaskot, spriteUrl }}>
            {children}
        </MascotContext.Provider>
    );
}

export const useMascot = () => useContext(MascotContext);
