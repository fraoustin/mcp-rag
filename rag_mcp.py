import asyncio
import logging
import time

from mcp.server.mcpserver import MCPServer

from config import KB_CACHE_TTL
from tools.providers import KnowledgeBase, fetch_knowledge_bases

KB_AWARE_TOOLS = ("list_knowledge_bases", "search_knowledge_base")


class RagMCP(MCPServer):
    """MCPServer whose tool descriptions include the current list of knowledge bases."""

    _kb_cache: list[KnowledgeBase] | None = None
    _kb_cache_time: float = 0.0
    _base_descriptions: dict[str, str] = {}

    async def _knowledge_bases_block(self) -> str:
        """Text block listing the knowledge bases, refreshed from Open WebUI every KB_CACHE_TTL seconds."""
        now = time.monotonic()
        if self._kb_cache is None or now - self._kb_cache_time > KB_CACHE_TTL:
            try:
                self._kb_cache = await asyncio.to_thread(fetch_knowledge_bases)
                self._kb_cache_time = now
                logging.audit(f"Knowledge bases updated: {len(self._kb_cache)} available")
            except Exception as err:
                logging.warning(f"Knowledge bases not injected in tool descriptions: {err}")
                if self._kb_cache is None:
                    return ""
        if not self._kb_cache:
            return "\n\nNo knowledge base is currently available."
        lines = []
        for kb in self._kb_cache:
            line = f"- {kb.name} (id: {kb.id})"
            if kb.description:
                line += f": {kb.description}"
            lines.append(line)
        return "\n\nAvailable knowledge bases (name, id, description):\n" + "\n".join(lines)

    async def list_tools(self):
        """Called on every MCP 'tools/list': append the current knowledge bases to the tool descriptions."""
        block = await self._knowledge_bases_block()
        for tool in self._tool_manager.list_tools():
            if tool.name in KB_AWARE_TOOLS:
                base = self._base_descriptions.setdefault(tool.name, tool.description.strip())
                tool.description = base + block
        return await super().list_tools()
