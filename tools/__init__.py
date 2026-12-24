from mcp.server.mcpserver import MCPServer

from .knowledge_bases import list_knowledge_bases
from .search import search_knowledge_base


def add_tools(mcp: MCPServer) -> None:
    mcp.add_tool(list_knowledge_bases, name="list_knowledge_bases", title="List Knowledge Bases")
    mcp.add_tool(search_knowledge_base, name="search_knowledge_base", title="Search Knowledge Base")
