import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
    children: ReactNode;
}

interface State {
    hata: Error | null;
}

/**
 * Bir sekme render sırasında hata fırlatırsa tüm uygulamayı beyaz ekrana
 * düşürmek yerine yalnızca kendi alanında bir hata paneli gösterir.
 * Dashboard'da `key={aktifSekme}` ile sarıldığı için sekme değişince sıfırlanır.
 */
export default class ErrorBoundary extends Component<Props, State> {
    state: State = { hata: null };

    static getDerivedStateFromError(hata: Error): State {
        return { hata };
    }

    componentDidCatch(hata: Error, info: ErrorInfo) {
        console.error("Sekme render hatası:", hata, info.componentStack);
    }

    render() {
        if (this.state.hata) {
            return (
                <div style={{
                    padding: "2rem",
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    borderRadius: "8px",
                    maxWidth: "640px",
                    margin: "2rem auto",
                }}>
                    <h3 style={{ color: "var(--gold)", marginBottom: "0.75rem" }}>
                        Bu sekme görüntülenirken bir hata oluştu
                    </h3>
                    <p style={{ fontSize: "0.85rem", color: "var(--muted)", lineHeight: 1.6 }}>
                        Başka bir sekmeye geçebilir veya buraya tekrar dönebilirsiniz.
                    </p>
                    <pre style={{
                        marginTop: "1rem",
                        padding: "0.75rem",
                        background: "var(--bg-1, rgba(0,0,0,0.2))",
                        borderRadius: "6px",
                        fontSize: "0.72rem",
                        color: "var(--muted)",
                        whiteSpace: "pre-wrap",
                        wordBreak: "break-word",
                    }}>
                        {this.state.hata.message}
                    </pre>
                    <button
                        onClick={() => this.setState({ hata: null })}
                        style={{
                            marginTop: "1rem",
                            padding: "0.5rem 1rem",
                            background: "var(--gold-dim, #b9975b)",
                            color: "#1a1a1a",
                            border: "none",
                            borderRadius: "6px",
                            cursor: "pointer",
                            fontSize: "0.82rem",
                        }}
                    >
                        Tekrar dene
                    </button>
                </div>
            );
        }
        return this.props.children;
    }
}
