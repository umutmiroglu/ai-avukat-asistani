/**
 * Wordmark — JUSSI. İki "SS" çelik mavisi (aksan); ortasından silik yatay çizgi geçer.
 * Login wordmark'ında ve sidebar'da kullanılır; boyut/font dış className'den gelir.
 */
export default function Wordmark({ className }: { className?: string }) {
    return (
        <span className={className}>
            JU<span className="wm-ss">SS</span>I
        </span>
    );
}
