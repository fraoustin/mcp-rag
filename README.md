# MCP Server RAG

**English** | [Français](README.fr.md)

An [MCP](https://modelcontextprotocol.io) server that lets an AI assistant (Claude, or any MCP client) search the knowledge bases of an [Open WebUI](https://openwebui.com) instance.

The documents are stored, split and indexed by Open WebUI. This server exposes two tools to the model: one lists the knowledge bases, the other runs a semantic search and returns the most relevant passages with their source. When the client lists the tools, the server adds the current list of knowledge bases (name, id, description) to the tool descriptions. The model then knows which base to search without calling `list_knowledge_bases` first.

- Semantic search in one, several or all knowledge bases, with source document, page and relevance score.
- The list of knowledge bases is refreshed automatically (cached for `KB_CACHE_TTL` seconds).
- Streamable HTTP transport (stateless), protected by a Bearer token.
- Structured logs with custom levels (`ANALYZE`, `METRIC`, `AUDIT`, `SECURITY`).

Requires Python 3.12, the MCP Python SDK 2.x (`mcp>=2`) and an Open WebUI instance with an API key.

## Project layout

```
mcp-rag/
├── main.py                  Entry point: creates the server, registers the tools, starts uvicorn
├── config.py                All settings, read from the environment / .env file
├── rag_mcp.py               RagMCP: injects the list of knowledge bases into the tool descriptions
├── tools/
│   ├── __init__.py          add_tools(mcp): the list of exposed tools
│   ├── providers.py         Open WebUI REST client and the shared models
│   ├── knowledge_bases.py   The `list_knowledge_bases` tool
│   └── search.py            The `search_knowledge_base` tool
├── requirements.txt
├── Dockerfile
└── .dockerignore            Keeps .env, caches and .git out of the image
```

The HTTP layer (`/mcp`, `/version`, `/health`, CORS, token authentication), the logging setup and the custom log levels come from the [`pratical[mcp]`](https://pypi.org/project/pratical/) package.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file next to `main.py`:

```dotenv
OPENWEBUI_URL=http://openwebui-host:8080
OPENWEBUI_API_KEY=sk-xxxxxxxxxxxxxxxx
MCP_TOKEN=change-me-to-a-long-random-string
```

Start the server:

```bash
python main.py
```

The MCP endpoint is `http://<host>:8000/mcp`.

## Configuration

Every setting is an environment variable. A `.env` file is loaded at startup, and its values override the ones already set in the environment.

### Server

| Variable | Default | Description |
|---|---|---|
| `MCP_TOKEN` | *(empty)* | Bearer token required on every request. **If empty, authentication is disabled.** |
| `MCP_HOST` | `0.0.0.0` | Listening address. |
| `MCP_PORT` | `8000` | Listening port. |
| `MCP_ENV` | `dev` | `dev` gives colored logs (Rich), any other value gives plain text logs. |
| `MCP_LEVEL` | `METRIC` | Log level (see [Logging](#logging)). |
| `MCP_LOG_FORMAT` | `%(asctime)s %(levelname)-8s %(message)s` | Log line format (plain text mode). |
| `MCP_DATE_FORMAT` | `%Y/%m/%d %H:%M:%S` | Date format in the logs. |
| `MCP_CORS_ORIGINS` | `*` | Origins allowed to call the server from a browser: `*` for every origin, `https://a.example.com, https://b.example.com` for only these, empty to disable CORS. |

### Open WebUI

| Variable | Default | Description |
|---|---|---|
| `OPENWEBUI_URL` | `http://127.0.0.1` | Base URL of the Open WebUI instance. |
| `OPENWEBUI_API_KEY` | value of `MCP_TOKEN` | Open WebUI API key. The server refuses to start without one. |
| `OPENWEBUI_TIMEOUT` | `30` | Timeout of each call to Open WebUI, in seconds. |
| `KB_CACHE_TTL` | `300` | Seconds during which the list of knowledge bases injected into the tool descriptions is cached. |
| `RAG_TOP_K` | `5` | Default number of passages returned by a search. |
| `RAG_TOP_K_LIMIT` | `20` | Maximum value the model can ask for in `top_k`. |

### Open WebUI API key

Create the key in Open WebUI: **Settings → Account → API keys** (an administrator may first need to allow API keys in **Admin Panel → Settings → General**).

The server sees exactly the knowledge bases that the key's owner can see in Open WebUI. To limit what the model can search, create a dedicated user and give it access only to the knowledge bases you want to expose.

If Open WebUI cannot be reached at startup, the server logs a warning and starts anyway. The tools return an error until Open WebUI is available.

## The tools

### `list_knowledge_bases`

No parameters. Returns the accessible knowledge bases, each with `id`, `name`, `description` and `file_count`.

### `search_knowledge_base`

| Parameter | Type | Description |
|---|---|---|
| `query` | string | Natural-language search query (at least 2 characters). |
| `knowledge_base_ids` | list of strings | Knowledge bases to search, as returned by `list_knowledge_bases`. Empty: all accessible bases. |
| `top_k` | integer | Maximum number of passages (default `RAG_TOP_K`, at most `RAG_TOP_K_LIMIT`). |

The result contains the `query`, the `knowledge_base_ids` that were searched and the `passages`, most relevant first. Each passage has its `content`, `source` (document name), `file_id`, `page` (when available) and `score`.

The search uses the embedding model, the hybrid search and the reranking settings configured in Open WebUI. Change them in Open WebUI to change the quality of the results.

When Open WebUI returns an error, its message is sent back to the model.

## Writing good knowledge base descriptions

The model chooses where to search from the name and description of each knowledge base, as written in Open WebUI. A clear description gives better searches, for example:

> *HR policies: remote work, leave, expense claims, onboarding. Updated in 2026.*

rather than *HR docs*.

## Connecting a client

Any MCP client that supports the Streamable HTTP transport can connect to `http://<host>:8000/mcp` with the header `Authorization: Bearer <MCP_TOKEN>`.

Example with Claude Code:

```bash
claude mcp add --transport http rag http://localhost:8000/mcp \
  --header "Authorization: Bearer <MCP_TOKEN>"
```

## HTTP endpoints

| Path | Auth | Description |
|---|---|---|
| `/mcp` | Bearer token | MCP endpoint (Streamable HTTP, stateless). |
| `/health` | public | Returns `{"status": "ok"}`. Used by the Docker healthcheck. |
| `/version` | public | Server name, version, environment and log level. |

## Docker

```bash
docker build -t mcp-rag .

docker run -d --name mcp-rag -p 8000:8000 \
  -e OPENWEBUI_URL="http://openwebui-host:8080" \
  -e OPENWEBUI_API_KEY="sk-xxxxxxxxxxxxxxxx" \
  -e MCP_TOKEN="change-me-to-a-long-random-string" \
  mcp-rag
```

The image runs as a non-root user, uses `MCP_ENV=prod` (plain text logs) and checks `/health` every 30 seconds.

The `.dockerignore` file keeps `.env` out of the image, so pass the settings with `-e` or `--env-file`:

```bash
docker run -d --name mcp-rag -p 8000:8000 --env-file .env mcp-rag
```

When Open WebUI runs in another container, put both containers on the same Docker network and use the container name in `OPENWEBUI_URL` (for example `http://open-webui:8080`). `127.0.0.1` inside the container points to the container itself, not to the host.

## Logging

On top of the standard levels, the server adds four custom levels:

| Level | Value | Content |
|---|---|---|
| `ANALYZE` | 15 | Calls to Open WebUI and MCP request bodies (debugging). |
| `METRIC` | 16 | Tool durations, number of passages returned. |
| `AUDIT` | 60 | Refreshes of the list of knowledge bases. |
| `SECURITY` | 80 | Successful and failed authentications. |

`MCP_LEVEL` sets the minimum level shown: `DEBUG`, `ANALYZE`, `METRIC`, `INFO`, `WARNING`, `ERROR`... `AUDIT` and `SECURITY` are above `CRITICAL`, so they are always written. Tokens are masked in the logs (only the last 5 characters are kept).

## Security

- Always set `MCP_TOKEN` when the server can be reached from the network. Without it, anyone who can reach the port can read your documents. When a token is set, the startup log shows `Authentication by token ****xxxxx`; otherwise it logs a warning that authentication is disabled.
- Use a dedicated Open WebUI API key with access only to the knowledge bases you want to expose, and preferably different from `MCP_TOKEN`.
- Put the server behind a reverse proxy with HTTPS: the token travels in a header.
- CORS accepts every origin (`*`) by default. Restrict it with `MCP_CORS_ORIGINS`, or set it empty if no browser calls the server.
