"""
crews/common.py — Tüm crew'lar tarafından paylaşılan yardımcı fonksiyonlar.

Bu modülden import et:
    from crews.common import bekle, yargi_mcp_baglanti
"""


def bekle(_):
    """No-op callback — Groq TPM limiti için gerekliydi; Together AI'da rate limit yok."""
    pass


def yargi_mcp_baglanti(tool_names: list[str]):
    """
    Yargi-MCP STDIO sunucusuna bağlanır, istenen araçları döndürür.
    Başarısız olursa boş liste döndürür (ChromaDB fallback).

    Dönen: (adapter | None, [tool, ...])
    """
    try:
        from mcp import StdioServerParameters
        from crewai_tools import MCPServerAdapter
        adapter = MCPServerAdapter(
            StdioServerParameters(command="yargi-mcp", args=[]),
            *tool_names,
            connect_timeout=30,
        )
        araclar = adapter.tools
        print(f"[Yargi MCP] {len(araclar)} canli mahkeme karari araci baglandi.")
        return adapter, araclar
    except Exception as hata:
        print(f"[UYARI] Yargi MCP baglanamadi ({hata}) — sadece ChromaDB kullaniliyor.")
        return None, []
