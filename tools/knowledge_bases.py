"""The 'list_knowledge_bases' tool."""
import asyncio
import logging

from mcp.server.mcpserver.exceptions import ToolError

from .providers import KnowledgeBase, fetch_knowledge_bases


@logging.metric
async def list_knowledge_bases() -> list[KnowledgeBase]:
    """
    Returns the knowledge bases (document collections) available for search, with their id, name, description and number of documents.
    Call this tool first when you need to decide which knowledge base is relevant to the user's question,
    or when the user asks which documents or knowledge sources are available.
    Use the returned 'id' values as 'knowledge_base_ids' in 'search_knowledge_base'.
    This tool takes no parameters and does not return document content.
    """
    try:
        return await asyncio.to_thread(fetch_knowledge_bases)
    except Exception as err:
        raise ToolError(f"Knowledge bases unavailable: {err}")
