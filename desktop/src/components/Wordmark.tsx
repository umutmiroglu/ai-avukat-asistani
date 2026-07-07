/**
 * Wordmark — JUSSI. İki "SS" çelik mavisi (aksan); ortasından silik yatay çizgi geçer.
 * Login wordmark'ında ve sidebar'da kullanılır; boyut/font dış className'den gelir.
 */
export default function Wordmark({ className }: { className?: string }) {
    // translate="no": tarayıcı çevirisi marka adını bozmasın (JUSSI → "SADECE" vb.)
    return (
        <span className={className} translate="no">
            JU<span className="wm-ss">SS</span>I
        </span>
    );
}
