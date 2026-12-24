"""Client of the Open WebUI REST API, and the models shared by the tools."""
import logging

import requests
from pydantic import BaseModel, Field

from config import OPENWEBUI_API_KEY, OPENWEBUI_TIMEOUT, OPENWEBUI_URL


class OpenWebUIError(Exception):
    """Open WebUI could not be reached or returned an error."""


################ models ###############################################

class KnowledgeBase(BaseModel):
    """A knowledge base (document collection) hosted by Open WebUI."""
    id: str = Field(description="Unique identifier of the knowledge base. Pass it to 'search_knowledge_base' in 'knowledge_base_ids'.")
    name: str = Field(description="Human-readable name of the knowledge base.")
    description: str = Field(description="Description of the knowledge base content, as written by its owner. May be empty.")
    file_count: int | None = Field(default=None, description="Number of documents in the knowledge base, if known.")


class Passage(BaseModel):
    """A text chunk retrieved from a knowledge base document."""
    content: str = Field(description="Text of the retrieved chunk.")
    source: str | None = Field(default=None, description="Name of the source document (usually its file name).")
    file_id: str | None = Field(default=None, description="Open WebUI identifier of the source file.")
    page: int | None = Field(default=None, description="Page number in the source document when available (PDF loaders may count from 0).")
    score: float | None = Field(default=None, description="Relevance score computed by Open WebUI. Passages are sorted from most to least relevant.")


class SearchResult(BaseModel):
    """Result of a semantic search across one or more knowledge bases."""
    query: str = Field(description="The query that was searched.")
    knowledge_base_ids: list[str] = Field(description="Identifiers of the knowledge bases that were searched.")
    passages: list[Passage] = Field(description="Retrieved passages, most relevant first. Empty if nothing relevant was found.")


################ REST calls (blocking: run them with asyncio.to_thread) ##

def openwebui_request(method: str, path: str, payload: dict | None = None):
    """Call the Open WebUI REST API and return the decoded JSON body."""
    url = f"{OPENWEBUI_URL.rstrip('/')}{path}"
    headers = {"Authorization": f"Bearer {OPENWEBUI_API_KEY}"}
    logging.analyze(f"Open WebUI: {method} {path} | payload={payload}")
    try:
        response = requests.request(method, url, headers=headers, json=payload, timeout=OPENWEBUI_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as err:
        detail = err.response.text[:300]
        raise OpenWebUIError(f"Open WebUI returned HTTP {err.response.status_code} on {path}: {detail}") from err
    except requests.RequestException as err:
        raise OpenWebUIError(f"Cannot reach Open WebUI at {OPENWEBUI_URL}: {err}") from err
    except ValueError as err:  # body is not JSON
        raise OpenWebUIError(f"Open WebUI returned an invalid response on {path}: {err}") from err


def fetch_knowledge_bases() -> list[KnowledgeBase]:
    """Knowledge bases the API key can access."""
    data = openwebui_request("GET", "/api/v1/knowledge/")
    # Depending on the Open WebUI version, the list is returned directly or wrapped in {"items": [...]}
    items = data.get("items", []) if isinstance(data, dict) else data
    bases = []
    for kb in items:
        files = kb.get("files")
        file_ids = (kb.get("data") or {}).get("file_ids")
        count = len(files) if isinstance(files, list) else len(file_ids) if isinstance(file_ids, list) else None
        bases.append(KnowledgeBase(
            id=kb["id"],
            name=kb.get("name") or "",
            description=kb.get("description") or "",
            file_count=count,
        ))
    return bases


def search(query: str, knowledge_base_ids: list[str] | None, top_k: int) -> SearchResult:
    """Semantic search in the given knowledge bases (all accessible ones if None or empty)."""
    if not knowledge_base_ids:
        knowledge_base_ids = [kb.id for kb in fetch_knowledge_bases()]
    if not knowledge_base_ids:
        return SearchResult(query=query, knowledge_base_ids=[], passages=[])

    data = openwebui_request("POST", "/api/v1/retrieval/query/collection", {
        "collection_names": knowledge_base_ids,
        "query": query,
        "k": top_k,
    })

    # Open WebUI returns lists of lists (one inner list per query); we send a single query
    documents = (data.get("documents") or [[]])[0]
    metadatas = (data.get("metadatas") or [[]])[0]
    distances = (data.get("distances") or [[]])[0]

    passages = []
    for i, content in enumerate(documents[:top_k]):
        meta = metadatas[i] if i < len(metadatas) and metadatas[i] else {}
        page = meta.get("page")
        passages.append(Passage(
            content=content,
            source=meta.get("name") or meta.get("source"),
            file_id=meta.get("file_id"),
            page=page if isinstance(page, int) else None,
            score=distances[i] if i < len(distances) else None,
        ))

    logging.metric(f"Search returned {len(passages)} passages from {len(knowledge_base_ids)} knowledge base(s)")
    return SearchResult(query=query, knowledge_base_ids=knowledge_base_ids, passages=passages)
