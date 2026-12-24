"""Entry point: python main.py"""
import logging

import uvicorn
from pratical.mcp import build_app, mask, setup_logging, uvicorn_log_config

import config
from rag_mcp import RagMCP
from tools import add_tools
from tools.providers import fetch_knowledge_bases

mcp = RagMCP(config.MCP_NAME, version=config.__version__)
add_tools(mcp)


def main():
    setup_logging(config.LOG_LEVEL, config.LOG_FORMAT, config.DATE_FORMAT, rich_output=(config.ENV == 'dev'))

    if not config.OPENWEBUI_API_KEY:
        logging.critical("OPENWEBUI_API_KEY is not set: refusing to start without access to Open WebUI.")
        raise SystemExit(1)

    logging.info(f"Starting {config.MCP_NAME} v{config.__version__} on http://{config.MCP_HOST}:{config.MCP_PORT}/mcp")
    if len(config.MCP_TOKEN) > 0:
        logging.security(f"Authentication by token {mask(config.MCP_TOKEN)}")
    else:
        logging.warning("MCP_TOKEN is empty: authentication is disabled, anyone who can reach the port can read the documents.")

    # Not fatal: Open WebUI may start after this server; the tools report the error until it is reachable
    try:
        bases = fetch_knowledge_bases()
        logging.info(f"Connected to Open WebUI {config.OPENWEBUI_URL}: {len(bases)} knowledge base(s) available")
    except Exception as err:
        logging.warning(f"Open WebUI not reachable at startup: {err}")

    # Token authentication is enabled only when MCP_TOKEN is not empty
    app = build_app(mcp, token=config.MCP_TOKEN, host=config.MCP_HOST, env=config.ENV, log_level=config.LOG_LEVEL,
                    cors_origins=config.CORS_ORIGINS)
    uvicorn.run(app,
                host=config.MCP_HOST,
                port=config.MCP_PORT,
                log_config=uvicorn_log_config(config.LOG_LEVEL, config.LOG_FORMAT, config.DATE_FORMAT))


if __name__ == "__main__":
    main()
