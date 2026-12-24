"""HTTP layer: public endpoints, token authentication, and assembly of the Starlette app around the MCP server."""
import hmac
import logging

from mcp.server.mcpserver import MCPServer
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from config import ENV, LOG_LEVEL, MCP_HOST, MCP_NAME, MCP_TOKEN, PUBLIC_PATHS, __version__
from pratical.logs import clean_log

################ HTTP endpoints #######################################

async def version_endpoint(request: Request) -> JSONResponse:
    return JSONResponse({
        "name": MCP_NAME,
        "version": __version__,
        "env": ENV,
        "log": LOG_LEVEL
    })


async def health_endpoint(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


################ authentication #######################################

def mask(secret: str) -> str:
    """Never write a token in the logs: keep only its last 5 characters."""
    return f"****{secret[-5:]}" if len(secret) > 10 else "*"*10


class TokenAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)
        if request.method == "OPTIONS":
            return await call_next(request)

        call = f"{request.method} {request.url.path}"

        auth = request.headers.get("Authorization", "")
        if not hmac.compare_digest(auth.encode(), f"Bearer {MCP_TOKEN}".encode()):
            logging.security(f"Error Authentification {call} ({mask(auth)})")
            return JSONResponse(
                {"error": "Unauthorized"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )

        if request.headers.get("content-type", "").startswith("application/json"):
            try:
                body = await request.json()
                logging.analyze(body)
                call = body.get('method', 'unknown')
                if isinstance(body.get('params'), dict) and 'name' in body['params']:
                    call = body['params']['name']
            except Exception:
                pass

        logging.security(f"Authentification valided {call}")
        return await call_next(request)


################ app ##################################################

def build_app(mcp: MCPServer, authentification: bool = True) -> Starlette:
    """Streamable HTTP app of the MCP server, plus /version, /health, CORS and token authentication."""
    app = mcp.streamable_http_app(stateless_http=True, host=MCP_HOST)

    app.routes.append(Route("/version", version_endpoint, methods=["GET"]))
    app.routes.append(Route("/health", health_endpoint, methods=["GET"]))

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["mcp-session-id"],
        allow_credentials=False,
    )
    if authentification is True:
        app.add_middleware(TokenAuthMiddleware)
    return app

################ formatting log##########################################

def uvicorn_log_config(level: str, fmt: str, datefmt: str) -> dict:
    """log_config for uvicorn.run(): uvicorn and mcp loggers propagate to the root handler."""
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {"format": fmt, "datefmt": datefmt},
        },
        "loggers": {
            "uvicorn": {"handlers": [], "level": level, "propagate": True},
            "mcp": {"handlers": [], "level": level, "propagate": True},
        },
    }


def setup_logging(level: str, fmt: str, datefmt: str, rich_output: bool = False):
    """Single root handler: Rich in dev, plain text otherwise."""
    root = logging.getLogger()
    root.handlers.clear()
    clean_log(root)
    if rich_output:
        from rich.logging import RichHandler
        root.addHandler(RichHandler(
            show_time=True,
            show_level=True,
            show_path=True,
            log_time_format=datefmt,
            omit_repeated_times=False,))
    else:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(fmt=fmt, datefmt=datefmt))
        root.addHandler(handler)
    root.setLevel(logging.getLevelNamesMapping().get(level, logging.INFO))
