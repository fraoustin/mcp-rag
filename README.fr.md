# MCP Server RAG

[English](README.md) | **Français**

Un serveur [MCP](https://modelcontextprotocol.io) qui permet à un assistant IA (Claude ou tout autre client MCP) de chercher dans les bases de connaissances d'une instance [Open WebUI](https://openwebui.com).

Les documents sont stockés, découpés et indexés par Open WebUI. Ce serveur expose deux tools au modèle : l'un liste les bases de connaissances, l'autre lance une recherche sémantique et renvoie les passages les plus pertinents avec leur source. Quand le client liste les tools, le serveur ajoute à leur description la liste à jour des bases (nom, id, description). Le modèle sait ainsi dans quelle base chercher sans devoir appeler `list_knowledge_bases` d'abord.

- Recherche sémantique dans une, plusieurs ou toutes les bases, avec document source, page et score de pertinence.
- La liste des bases est rafraîchie automatiquement (mise en cache pendant `KB_CACHE_TTL` secondes).
- Transport Streamable HTTP (sans état), protégé par un token Bearer.
- Logs structurés avec des niveaux personnalisés (`ANALYZE`, `METRIC`, `AUDIT`, `SECURITY`).

Nécessite Python 3.12, le SDK Python MCP 2.x (`mcp>=2`) et une instance Open WebUI avec une clé d'API.

## Organisation du projet

```
mcp-rag/
├── main.py                  Point d'entrée : crée le serveur, enregistre les tools, lance uvicorn
├── config.py                Tous les réglages, lus depuis l'environnement / le fichier .env
├── rag_mcp.py               RagMCP : injecte la liste des bases dans la description des tools
├── tools/
│   ├── __init__.py          add_tools(mcp) : la liste des tools exposés
│   ├── providers.py         Client de l'API REST Open WebUI et modèles partagés
│   ├── knowledge_bases.py   Le tool `list_knowledge_bases`
│   └── search.py            Le tool `search_knowledge_base`
├── requirements.txt
├── Dockerfile
└── .dockerignore            Exclut .env, les caches et .git de l'image
```

La couche HTTP (`/mcp`, `/version`, `/health`, CORS, authentification par token), la configuration des logs et les niveaux de log personnalisés viennent du paquet [`pratical[mcp]`](https://pypi.org/project/pratical/).

## Démarrage rapide

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Créez un fichier `.env` à côté de `main.py` :

```dotenv
OPENWEBUI_URL=http://openwebui-host:8080
OPENWEBUI_API_KEY=sk-xxxxxxxxxxxxxxxx
MCP_TOKEN=remplacez-par-une-longue-chaine-aleatoire
```

Lancez le serveur :

```bash
python main.py
```

Le point d'accès MCP est `http://<hôte>:8000/mcp`.

## Configuration

Chaque réglage est une variable d'environnement. Un fichier `.env` est chargé au démarrage, et ses valeurs remplacent celles déjà définies dans l'environnement.

### Serveur

| Variable | Défaut | Description |
|---|---|---|
| `MCP_TOKEN` | *(vide)* | Token Bearer exigé sur chaque requête. **S'il est vide, l'authentification est désactivée.** |
| `MCP_HOST` | `0.0.0.0` | Adresse d'écoute. |
| `MCP_PORT` | `8000` | Port d'écoute. |
| `MCP_ENV` | `dev` | `dev` donne des logs en couleur (Rich), toute autre valeur des logs en texte brut. |
| `MCP_LEVEL` | `METRIC` | Niveau de log (voir [Logs](#logs)). |
| `MCP_LOG_FORMAT` | `%(asctime)s %(levelname)-8s %(message)s` | Format des lignes de log (mode texte brut). |
| `MCP_DATE_FORMAT` | `%Y/%m/%d %H:%M:%S` | Format des dates dans les logs. |
| `MCP_CORS_ORIGINS` | `*` | Origines autorisées à appeler le serveur depuis un navigateur : `*` pour toutes, `https://a.example.com, https://b.example.com` pour celles-ci uniquement, vide pour désactiver le CORS. |

### Open WebUI

| Variable | Défaut | Description |
|---|---|---|
| `OPENWEBUI_URL` | `http://127.0.0.1` | URL de base de l'instance Open WebUI. |
| `OPENWEBUI_API_KEY` | valeur de `MCP_TOKEN` | Clé d'API Open WebUI. Le serveur refuse de démarrer sans clé. |
| `OPENWEBUI_TIMEOUT` | `30` | Délai maximal de chaque appel à Open WebUI, en secondes. |
| `KB_CACHE_TTL` | `300` | Durée en secondes pendant laquelle la liste des bases injectée dans les descriptions est gardée en cache. |
| `RAG_TOP_K` | `5` | Nombre de passages renvoyés par défaut. |
| `RAG_TOP_K_LIMIT` | `20` | Valeur maximale que le modèle peut demander dans `top_k`. |

### Clé d'API Open WebUI

Créez la clé dans Open WebUI : **Paramètres → Compte → Clés d'API** (un administrateur doit parfois d'abord autoriser les clés d'API dans **Panneau d'administration → Paramètres → Général**).

Le serveur voit exactement les bases de connaissances que le propriétaire de la clé voit dans Open WebUI. Pour limiter ce que le modèle peut consulter, créez un utilisateur dédié et donnez-lui accès uniquement aux bases à exposer.

Si Open WebUI est injoignable au démarrage, le serveur l'indique dans les logs et démarre quand même. Les tools renvoient une erreur tant qu'Open WebUI n'est pas disponible.

## Les tools

### `list_knowledge_bases`

Sans paramètre. Renvoie les bases accessibles, chacune avec `id`, `name`, `description` et `file_count`.

### `search_knowledge_base`

| Paramètre | Type | Description |
|---|---|---|
| `query` | string | Requête de recherche en langage naturel (au moins 2 caractères). |
| `knowledge_base_ids` | liste de strings | Bases à interroger, telles que renvoyées par `list_knowledge_bases`. Vide : toutes les bases accessibles. |
| `top_k` | integer | Nombre maximal de passages (défaut `RAG_TOP_K`, au plus `RAG_TOP_K_LIMIT`). |

Le résultat contient la `query`, les `knowledge_base_ids` interrogées et les `passages`, du plus pertinent au moins pertinent. Chaque passage a son `content`, sa `source` (nom du document), son `file_id`, sa `page` (si disponible) et son `score`.

La recherche utilise le modèle d'embedding, la recherche hybride et le reranking configurés dans Open WebUI. C'est là qu'il faut les régler pour changer la qualité des résultats.

Quand Open WebUI renvoie une erreur, son message est transmis au modèle.

## Bien décrire les bases de connaissances

Le modèle choisit où chercher à partir du nom et de la description de chaque base, tels qu'ils sont saisis dans Open WebUI. Une description précise donne de meilleures recherches, par exemple :

> *Politiques RH : télétravail, congés, notes de frais, intégration. Mis à jour en 2026.*

plutôt que *Docs RH*.

## Connecter un client

Tout client MCP compatible avec le transport Streamable HTTP peut se connecter à `http://<hôte>:8000/mcp` avec l'en-tête `Authorization: Bearer <MCP_TOKEN>`.

Exemple avec Claude Code :

```bash
claude mcp add --transport http rag http://localhost:8000/mcp \
  --header "Authorization: Bearer <MCP_TOKEN>"
```

## Points d'accès HTTP

| Chemin | Auth | Description |
|---|---|---|
| `/mcp` | token Bearer | Point d'accès MCP (Streamable HTTP, sans état). |
| `/health` | public | Renvoie `{"status": "ok"}`. Utilisé par le healthcheck Docker. |
| `/version` | public | Nom du serveur, version, environnement et niveau de log. |

## Docker

```bash
docker build -t mcp-rag .

docker run -d --name mcp-rag -p 8000:8000 \
  -e OPENWEBUI_URL="http://openwebui-host:8080" \
  -e OPENWEBUI_API_KEY="sk-xxxxxxxxxxxxxxxx" \
  -e MCP_TOKEN="remplacez-par-une-longue-chaine-aleatoire" \
  mcp-rag
```

L'image tourne avec un utilisateur non-root, utilise `MCP_ENV=prod` (logs en texte brut) et interroge `/health` toutes les 30 secondes.

Le fichier `.dockerignore` exclut `.env` de l'image : passez donc les réglages avec `-e` ou `--env-file` :

```bash
docker run -d --name mcp-rag -p 8000:8000 --env-file .env mcp-rag
```

Si Open WebUI tourne dans un autre conteneur, placez les deux conteneurs sur le même réseau Docker et utilisez le nom du conteneur dans `OPENWEBUI_URL` (par exemple `http://open-webui:8080`). Dans un conteneur, `127.0.0.1` désigne le conteneur lui-même, pas la machine hôte.

## Logs

En plus des niveaux standards, le serveur ajoute quatre niveaux personnalisés :

| Niveau | Valeur | Contenu |
|---|---|---|
| `ANALYZE` | 15 | Appels à Open WebUI et corps des requêtes MCP (débogage). |
| `METRIC` | 16 | Durées des tools, nombre de passages renvoyés. |
| `AUDIT` | 60 | Rafraîchissements de la liste des bases. |
| `SECURITY` | 80 | Authentifications réussies et échouées. |

`MCP_LEVEL` fixe le niveau minimal affiché : `DEBUG`, `ANALYZE`, `METRIC`, `INFO`, `WARNING`, `ERROR`... `AUDIT` et `SECURITY` sont au-dessus de `CRITICAL` : ils sont donc toujours écrits. Les tokens sont masqués dans les logs (seuls les 5 derniers caractères sont conservés).

## Sécurité

- Définissez toujours `MCP_TOKEN` quand le serveur est accessible depuis le réseau. Sans token, quiconque atteint le port peut lire vos documents. Quand un token est défini, le log de démarrage affiche `Authentication by token ****xxxxx` ; sinon, il signale par un warning que l'authentification est désactivée.
- Utilisez une clé d'API Open WebUI dédiée, qui n'a accès qu'aux bases à exposer, et de préférence différente de `MCP_TOKEN`.
- Placez le serveur derrière un reverse proxy en HTTPS : le token circule dans un en-tête.
- Le CORS accepte toutes les origines (`*`) par défaut. Restreignez-le avec `MCP_CORS_ORIGINS`, ou videz-le si aucun navigateur n'appelle le serveur.
