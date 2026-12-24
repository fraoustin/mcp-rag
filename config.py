import logging
import os

from dotenv import load_dotenv

import pratical   # noqa: F401  (custom levels must exist before LOG_LEVEL is checked)

__version__ = "2.1.0"

load_dotenv(override=True)

MCP_NAME = "MCP Server RAG"
# Bearer token required on every request; empty = authentication disabled
MCP_TOKEN = os.getenv('MCP_TOKEN', '')
MCP_HOST = os.getenv('MCP_HOST', '0.0.0.0')
MCP_PORT = int(os.getenv('MCP_PORT', 8000))
LOG_LEVEL = os.getenv('MCP_LEVEL', 'METRIC')
LOG_FORMAT = os.getenv('MCP_LOG_FORMAT', '%(asctime)s %(levelname)-8s %(message)s')
DATE_FORMAT = os.getenv('MCP_DATE_FORMAT', '%Y/%m/%d %H:%M:%S')
ENV = os.getenv('MCP_ENV', 'dev')
# Origins allowed to call the server from a browser: "*" = every origin, "https://a, https://b" = only these,
# "" = CORS disabled (enough when the server is only called by other servers)
CORS_ORIGINS = os.getenv('MCP_CORS_ORIGINS', '*')

if LOG_LEVEL not in logging.getLevelNamesMapping():
    LOG_LEVEL = 'INFO'

# Open WebUI instance that hosts the knowledge bases.
# The API key is created in Open WebUI (Settings > Account > API keys); it defaults to MCP_TOKEN.
OPENWEBUI_URL = os.getenv('OPENWEBUI_URL', 'http://127.0.0.1')
OPENWEBUI_API_KEY = os.getenv('OPENWEBUI_API_KEY', MCP_TOKEN)
OPENWEBUI_TIMEOUT = float(os.getenv('OPENWEBUI_TIMEOUT', 30))

# Seconds during which the list of knowledge bases injected in the tool descriptions is kept in cache.
KB_CACHE_TTL = float(os.getenv('KB_CACHE_TTL', 300))
# Number of passages returned by default, and maximum the model can ask for.
RAG_TOP_K = int(os.getenv('RAG_TOP_K', 5))
RAG_TOP_K_LIMIT = int(os.getenv('RAG_TOP_K_LIMIT', 20))
