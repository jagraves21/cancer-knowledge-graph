# Running the Website

The website has two parts, both in [`website/`](../../website/):

- **The API** ([`website/backend/`](../../website/backend/)) is a [FastAPI](https://fastapi.tiangolo.com/) app run by [Uvicorn](https://www.uvicorn.org/). It reads the MeSH and PubMed DuckDB files and answers under `/api/v1`, for example `/api/v1/pubmed/publications-per-year?term=D008175` for papers per year about Lung Neoplasms.
- **The frontend** ([`website/frontend/`](../../website/frontend/)) is plain HTML, CSS, and JavaScript with no build step. The browser loads it and gets all its data from the API.

Each part has a config file. The API's says where the databases are, and the frontend's says where the API is. This guide shows two ways to run them:

- **[One Server](#example-1-one-server)**: Uvicorn serves both the API and the frontend on one port. This is the simplest way.
- **[Two Servers](#example-2-two-servers)**: Uvicorn serves the API on one port, and Python's built-in web server serves the frontend on another. This shows how the configs change when the API lives somewhere else.

Every command runs from the repository root.

## Before You Start

Do these guides first. The website reads the DuckDB file each one makes:

| Guide | Makes | The Website Reads |
|---|---|---|
| [Setting Up MeSH](mesh.md) | `data/mesh/build2026/mesh.duckdb` | Term names and the MeSH tree |
| [Setting Up PubMed](pubmed.md) | `data/pubmed/build2026-quick/pubmed.duckdb` or `data/pubmed/build2026-10/pubmed.duckdb` | Papers, their years, and their MeSH terms |

The website does not use Fuseki yet, so it does not need to be running.

## Configuring the API

Copy the example config:

```bash
cp website/backend/webapp.example.toml website/backend/webapp.toml
```

`webapp.toml` has one `[stores.<name>]` table per database. The example points at the quick PubMed build:

```toml
[stores.pubmed]
kind = "duckdb"
path = "data/pubmed/build2026-quick/pubmed.duckdb"

[stores.mesh]
kind = "duckdb"
path = "data/mesh/build2026/mesh.duckdb"
```

If you built the 10% sample, change the PubMed `path` to `data/pubmed/build2026-10/pubmed.duckdb`. Paths are relative to the directory the server starts in, which is the repository root here. `webapp.toml` is ignored by git, so your paths stay on your machine.

The API opens each database read-only. A file that is missing or cannot be opened does not stop the server: [`/api/v1/status`](#checking-it-works) says which store is unavailable and why.

## Configuring the Frontend

Copy the example config:

```bash
cp website/frontend/config.example.js website/frontend/config.js
```

`config.js` sets one value, `apiBase`, the address of the API:

```js
window.CKG_CONFIG = {
	apiBase: "/api/v1",
};
```

`/api/v1` means the API on the same server that served the page, which is what Example 1 needs. Example 2 changes it. `config.js` is ignored by git too.

## Example 1: One Server

Start the API and the frontend together:

```bash
uv run website/backend/scripts/serve.py --config website/backend/webapp.toml --frontend website/frontend
```

Open <http://127.0.0.1:8080/>. Uvicorn answers `/api/v1/...` from the API and every other path from `website/frontend/`, so the page and the API share one address and `apiBase` stays `/api/v1`. The API documentation is at <http://127.0.0.1:8080/docs>.

Press Ctrl+C to stop the server. `--port` picks another port, and `--host 0.0.0.0` lets other machines on your network connect.

## Example 2: Two Servers

Here the API runs on port 8080 and the frontend on port 8000. The browser loads the page from one and calls the other, which changes two things:

- **The frontend** needs the API's full address. Edit `website/frontend/config.js`:

  ```js
  window.CKG_CONFIG = {
  	apiBase: "http://127.0.0.1:8080/api/v1",
  };
  ```

- **The API** has to allow calls from a page on another address. Browsers block them otherwise (this is [CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)). `--cors-origins` lists the addresses that may call it, which is the frontend's address with no trailing slash.

In one terminal, start the API without `--frontend`:

```bash
uv run website/backend/scripts/serve.py --config website/backend/webapp.toml --port 8080 --cors-origins http://127.0.0.1:8000
```

In a second terminal, serve the frontend:

```bash
uv run python -m http.server 8000 --bind 127.0.0.1 --directory website/frontend
```

Open <http://127.0.0.1:8000/>. The page comes from Python's server, and its data comes from Uvicorn on port 8080. The page's API documentation link follows `apiBase`, so it goes to <http://127.0.0.1:8080/docs>.

Press Ctrl+C in each terminal to stop the servers. To go back to Example 1, set `apiBase` to `/api/v1` again.

## Checking It Works

Ask the API which databases it opened:

```bash
curl http://127.0.0.1:8080/api/v1/status
```

`"ready": true` means every store opened. Each store has `"available": true` and its `info`, such as the number of articles and the MeSH year. On Windows, open the same address in a browser if `curl` is not installed.

Then, on the page, type `lung` in the search box, pick **Lung Neoplasms**, and a chart of papers per year appears with a table under it. With the quick build the numbers are small and the chart is sparse, which is expected.

## Troubleshooting

- **The page says the server is missing data.** A store is unavailable. The message and `/api/v1/status` give the reason, usually `No file at ...`: check the `path` in `webapp.toml` and that you started the server from the repository root.
- **The page loads but shows no data, and the browser console mentions CORS (Example 2).** The page's address must match `--cors-origins` exactly. `http://localhost:8000` and `http://127.0.0.1:8000` are different addresses to a browser, so open the one you listed, or list both: `--cors-origins http://127.0.0.1:8000 http://localhost:8000`.
- **The page shows a network error (Example 2).** The API is not running, or `apiBase` in `config.js` has the wrong port. Opening `apiBase` plus `/status` in the browser should show the status JSON.
- **The page still calls the old address after editing `config.js`.** The browser cached the old file. Reload with Shift held down.
- **The browser console shows a 404 for `config.js`.** It was not copied from `config.example.js`. The page still works on one server, because `apiBase` defaults to `/api/v1`, but Example 2 needs the file.
- **`address already in use`.** Another program has the port. Stop it, or pick another port: `--port` for the API, the number after `http.server` for the frontend. Change `apiBase` and `--cors-origins` to match.

## Summary

Every step above, from the repository root. Copy the configs once:

```bash
cp website/backend/webapp.example.toml website/backend/webapp.toml
cp website/frontend/config.example.js website/frontend/config.js
```

Example 1, one server, with `apiBase: "/api/v1"` in `config.js`, then open <http://127.0.0.1:8080/>:

```bash
uv run website/backend/scripts/serve.py --config website/backend/webapp.toml --frontend website/frontend
```

Example 2, two servers, with `apiBase: "http://127.0.0.1:8080/api/v1"` in `config.js`, each command in its own terminal, then open <http://127.0.0.1:8000/>:

```bash
uv run website/backend/scripts/serve.py --config website/backend/webapp.toml --port 8080 --cors-origins http://127.0.0.1:8000
uv run python -m http.server 8000 --bind 127.0.0.1 --directory website/frontend
```

The check, for either example:

```bash
curl http://127.0.0.1:8080/api/v1/status
```
