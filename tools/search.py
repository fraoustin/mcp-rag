"""The 'search_knowledge_base' tool."""
import asyncio
import logging
from typing import Annotated

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from config import RAG_TOP_K, RAG_TOP_K_LIMIT
from .providers import SearchResult, search


@logging.metric
async def search_knowledge_base(
        query: Annotated[str, Field(
            min_length=2,
            description="Natural-language search query describing the information you need, e.g. 'vitamin D daily intake recommendations'. "
                        "Rephrase the user's question into a self-contained query; do not include instructions or formatting requests."
        )],
        knowledge_base_ids: Annotated[list[str] | None, Field(
            default=None,
            description="Identifiers of the knowledge bases to search, as returned by 'list_knowledge_bases'. "
                        "Leave empty to search every accessible knowledge base."
        )] = None,
        top_k: Annotated[int, Field(
            default=RAG_TOP_K,
            ge=1,
            le=RAG_TOP_K_LIMIT,
            description=f"Maximum number of passages to return, between 1 and {RAG_TOP_K_LIMIT}. Defaults to {RAG_TOP_K}. "
                        "Increase it for broad questions."
        )] = RAG_TOP_K
    ) -> SearchResult:
    """
    Performs a semantic search in one or more Open WebUI knowledge bases and returns the most relevant text passages,
    each with its source document, page (when available) and relevance score.
    Use this tool whenever the user's question may be answered by internal documents, and base your answer on the returned passages,
    citing the 'source' of each passage you use.
    If no passage is relevant, say that the knowledge bases do not contain the answer instead of guessing.
    The tool returns excerpts only, not full documents. For a different angle, call it again with a reformulated query.
    """
    try:
        return await asyncio.to_thread(search, query, knowledge_base_ids, top_k)
    except Exception as err:
        raise ToolError(f"Search failed for '{query}': {err}")
