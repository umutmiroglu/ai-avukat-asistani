import { useMascot, MaskotAnim } from "../MascotContext";

interface Props {
    anim:       MaskotAnim;
    size?:      number;
    className?: string;
    style?:     React.CSSProperties;
}

/**
 * MascotSprite — Seçili maskotun sprite sheet animasyonunu oynatır.
 *
 * Kullanım:
 *   <MascotSprite anim="run" size={128} />
 *
 * size=128 → CSS transform: scale(2) kullanır (64px × 2 = 128px görünür).
 * Asıl DOM boyutu her zaman 64×64'tür; scale ile büyütülür.
 */
export default function MascotSprite({ anim, size = 64, className, style }: Props) {
    const { spriteUrl } = useMascot();
    const scale = size / 64;

    return (
        <div
            className={`maskot-sprite${className ? ` ${className}` : ""}`}
            data-anim={anim}
            style={{
                backgroundImage: `url(${spriteUrl(anim)})`,
                transform:       scale !== 1 ? `scale(${scale})` : undefined,
                transformOrigin: "top left",
                ...style,
            }}
            aria-hidden="true"
        />
    );
}
