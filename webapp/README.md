# ckg_webapp

The webapp. It reads the databases the sources build, links them on
their native IDs, and serves an API (FastAPI) and a website (plain
HTML, CSS and JavaScript). It never builds data itself: each source's
`make_db.py` does that. Runtime dependencies: `duckdb`, `fastapi`,
`uvicorn`.

```mermaid
flowchart LR
    A["Browser"] -->|HTTP| B["api/"]
    B --> C["services/"]
    C --> D["stores.Database"]
    D --> E["pubmed.duckdb"]
    D --> F["mesh.duckdb"]
```

## Running it

```bash
# Build the stores (see sources/pubmed and sources/mesh).
uv run sources/pubmed/scripts/make_db.py --build data/pubmed/build10 \
	--source data/pubmed/sample10 --out data/pubmed/pubmed10.duckdb
uv run sources/mesh/scripts/make_db.py --in data/mesh/raw/xmlmesh/desc2027.gz \
	--out data/mesh/mesh2027.duckdb

# Say where they are, then serve the API and the website.
cp webapp/webapp.example.toml webapp/webapp.toml
uv run webapp/scripts/serve.py --config webapp/webapp.toml --frontend webapp/frontend
```

Then open <http://127.0.0.1:8080/>. The interactive API documentation
is at `/docs`, and the machine-readable schema at `/openapi.json`.

| Option | Default | Meaning |
| --- | --- | --- |
| `--config` | required | The config file. |
| `--host` | `127.0.0.1` | Address to listen on. |
| `--port` | `8080` | Port to listen on. |
| `--frontend` | none | Website directory to serve at `/`. Without it only the API is served. |
| `--cors-origins` | none | Origins allowed to call the API from a page served elsewhere. Not needed when the website is served by the same server. |

## Config

`webapp.toml` (git-ignored; start from `webapp.example.toml`) has one
`[stores.<name>]` table per data store:

```toml
[stores.pubmed]
kind = "duckdb"
path = "data/pubmed/pubmed10.duckdb"
```

- **`kind`** is `duckdb` for now. A SPARQL store such as Fuseki will be
  another kind with an `endpoint` instead of a `path`.
- **`path`** is relative to the directory the server is started from.
- **The name** is how services refer to the store. DuckDB stores are
  attached read-only to one connection under their names, so a query
  can join them: `pubmed.article_mesh` to `mesh.tree_numbers`.
- **A missing or unreadable store** does not stop the server. It shows
  as unavailable in `/api/v1/status`, and routes that need it answer
  `503`.

## API

All routes live under `/api/v1`.

### `GET /api/v1/status`

Which stores are configured, whether each could be opened, and the
`database_info` row its source wrote.

```bash
curl http://127.0.0.1:8080/api/v1/status
```

```json
{
  "version": "0.1.0",
  "ready": true,
  "stores": [
    {"name": "pubmed", "kind": "duckdb", "location": "data/pubmed/pubmed10.duckdb",
     "available": true, "error": null,
     "info": {"schema_version": 1, "articles": 3712345, "sample_rate": 0.1, "...": "..."}},
    {"name": "mesh", "kind": "duckdb", "location": "data/mesh/mesh2027.duckdb",
     "available": true, "error": null,
     "info": {"schema_version": 1, "mesh_year": 2027, "...": "..."}}
  ]
}
```

### Errors

| Status | When |
| --- | --- |
| `503` | A store the route needs is not configured or could not be opened. |

## Code layout

| Path | Purpose |
| --- | --- |
| `scripts/serve.py` | Command line options; loads the config and calls `main.run`. |
| `src/ckg_webapp/main.py` | `create_app` (routers under `/api/v1`, the website at `/`, CORS, the `503` handler) and `run`. |
| `src/ckg_webapp/config.py` | `load_settings`: the config file into `Settings`. |
| `src/ckg_webapp/stores/` | `Database`: the DuckDB stores attached read-only to one connection, with a status per store. |
| `src/ckg_webapp/api/` | One router per area. Routes are thin: they call a service and turn its errors into status codes. `dependencies.py` hands routes the `Database`. |
| `src/ckg_webapp/models/` | Request and response models (pydantic), with descriptions and examples for the documentation. |
| `src/ckg_webapp/services/` | The work behind the routes, with no HTTP in it. |
| `src/ckg_webapp/exceptions.py` | `StoreUnavailableError`, answered with `503`. |
| `src/ckg_webapp/openapi.py` | Version, description and tags for the API documentation. |
| `frontend/` | The website, served at `/`. |

## Tests

```bash
uv run pytest webapp
```

Tests build small DuckDB stores in a temporary directory and call the
app through FastAPI's `TestClient`.
