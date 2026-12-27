# Running the Website

The website has two parts, both in [`website/`](../../website/):

- **The API** ([`website/backend/`](../../website/backend/)) is a [FastAPI](https://fastapi.tiangolo.com/) app run by [Uvicorn](https://www.uvicorn.org/). It reads the databases the other guides build and answers under `/api/v1`, for example `/api/v1/pubmed/publications-per-year?term=D008175` for papers per year about Lung Neoplasms.
- **The frontend** ([`website/frontend/`](../../website/frontend/)) is plain HTML, CSS, and JavaScript with no build step. The browser loads it and gets all its data from the API.

Each part has a config file. The API's says where the databases are, and the frontend's says where the API is. You copy a ready-made file for each, and then start the website.

See [`website/README.md`](../../website/README.md) for what each page shows, and which of the files you built the website uses.

## Before You Start

- **Other guides.** Do [Setting Up MeSH](mesh.md), [Setting Up PubMed](pubmed.md), [Setting Up RePORTER](reporter.md), and [Setting Up PubTator3](pubtator3.md) first. The website reads the DuckDB file each one makes. [Setting Up ClinicalTrials.gov](clinicaltrials.md) is optional: without its file, a notice takes the place of the trial charts, and the rest works. So is [Setting Up Drug Approvals](drugs.md): without its files, a notice takes the place of the Approved Drugs tab, and the Timeline and Genes tabs mark no approvals. If you built ChEMBL before it had drug targets, run [its steps](drugs.md#chembl) again, or the Genes tab marks none.
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). Nothing else: Java, Jena, and Fuseki are not needed.
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).

## Choose How to Run It

| Setup | How It Works | Good For |
|---|---|---|
| [One Server](#example-1-one-server) | Uvicorn serves the API and the frontend on one port. | Most people. It is the simplest. |
| [Two Servers](#example-2-two-servers) | Uvicorn serves the API on one port, and Python's built-in web server serves the frontend on another. | Seeing how the configs change when the API lives somewhere else. |

## What You End Up With

| Address | One Server | Two Servers |
|---|---|---|
| The Website | <http://127.0.0.1:8080/> | <http://127.0.0.1:8000/> |
| The API | `http://127.0.0.1:8080/api/v1` | `http://127.0.0.1:8080/api/v1` |
| The API's Documentation | <http://127.0.0.1:8080/docs> | <http://127.0.0.1:8080/docs> |

## The Config Files

### Configuring the API

The API's config file says where each database is. [`website/backend/examples/`](../../website/backend/examples/) has one for every combination of builds in the guides, so you copy one and never edit it. Most people need one of these two:

| File | PubMed | RePORTER | ClinicalTrials.gov | Good For |
|---|---|---|---|---|
| `quick.toml` | Quick Build | Quick Build | Quick Build | Trying everything out in minutes. |
| `full.toml` | 10% Sample | Full Build | Full Build | Charts close to what the full data would show. |

Every file uses the 2026 MeSH database, the two drug databases, and PubTator3, which have one build each in the guides. Copy the one for your builds to `website/backend/webapp.toml`, such as this one for the quick builds, which the examples below use:

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
```

If you mixed quick and larger builds, copy the file named for yours. The first and the last are the same as `quick.toml` and `full.toml`:

| File | PubMed | RePORTER | ClinicalTrials.gov |
|---|---|---|---|
| `2026-pubmed-quick-reporter-quick-trials-quick.toml` | Quick Build | Quick Build | Quick Build |
| `2026-pubmed-quick-reporter-quick-trials-full.toml` | Quick Build | Quick Build | Full Build |
| `2026-pubmed-quick-reporter-full-trials-quick.toml` | Quick Build | Full Build | Quick Build |
| `2026-pubmed-quick-reporter-full-trials-full.toml` | Quick Build | Full Build | Full Build |
| `2026-pubmed-10-reporter-quick-trials-quick.toml` | 10% Sample | Quick Build | Quick Build |
| `2026-pubmed-10-reporter-quick-trials-full.toml` | 10% Sample | Quick Build | Full Build |
| `2026-pubmed-10-reporter-full-trials-quick.toml` | 10% Sample | Full Build | Quick Build |
| `2026-pubmed-10-reporter-full-trials-full.toml` | 10% Sample | Full Build | Full Build |

The start commands are the same whichever file you copy. To change builds, copy another file and start the server again.

You only need to edit `webapp.toml` for something outside these guides, such as your own folder names. Paths in it are relative to the directory the server starts in, which is the repository root here. `webapp.toml` is ignored by git.

### Configuring the Frontend

The frontend reads `website/frontend/config.js`, which sets one value, `apiBase`, the address of the API. [`website/frontend/examples/`](../../website/frontend/examples/) has one for each way of running the website, so you copy one and never edit it:

| Config | `apiBase` | For |
|---|---|---|
| `one-server.js` | `/api/v1` | [Example 1](#example-1-one-server): the API on the same server that served the page |
| `two-servers.js` | `http://127.0.0.1:8080/api/v1` | [Example 2](#example-2-two-servers): the API on its own server, on port 8080 |

`config.js` is ignored by git.

## Example 1: One Server

### 1. Copy the Config Files

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/one-server.js \
	website/frontend/config.js
```

### 2. Start the Website

```bash
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--frontend website/frontend
```

Uvicorn answers `/api/v1/...` from the API and every other path from `website/frontend/`, so the page and the API share one address. It runs until you press Ctrl+C.

### 3. Check the Result

In another terminal, ask the API which databases it opened:

```bash
curl http://127.0.0.1:8080/api/v1/status
```

All seven should say `"available":true`, or `false` for `clinicaltrials`, `drugsfda`, and `chembl` if you skipped their guides:

```json
{"stores":[{"name":"pubmed","available":true},{"name":"mesh","available":true},{"name":"reporter","available":true},{"name":"clinicaltrials","available":true},{"name":"drugsfda","available":true},{"name":"chembl","available":true},{"name":"pubtator3","available":true}]}
```

Then open <http://127.0.0.1:8080/>, type `lung` in the search box, and pick **Lung Neoplasms**. A chart of papers per year appears, and **Table** above it shows the same numbers as a table. With the quick build the numbers are small and the chart is sparse, which is expected.

### Summary

Every step above, in order. The server runs in the foreground, so it comes last:

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/one-server.js \
	website/frontend/config.js
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--frontend website/frontend
```

The check, in another terminal, and then open <http://127.0.0.1:8080/>:

```bash
curl http://127.0.0.1:8080/api/v1/status
```

## Example 2: Two Servers

Here the API runs on port 8080 and the frontend on port 8000. The browser loads the page from one and calls the other, which changes two things:

- **The frontend** needs the API's full address, which is what `two-servers.js` gives it.
- **The API** has to allow calls from a page on another address. Browsers block them otherwise (this is [CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)). `--cors-origins` lists the addresses that may call it, which is the frontend's address with no trailing slash.

### 1. Copy the Config Files

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/two-servers.js \
	website/frontend/config.js
```

### 2. Start the API

In one terminal, without `--frontend`:

```bash
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--port 8080 --cors-origins http://127.0.0.1:8000
```

### 3. Start the Frontend

In a second terminal:

```bash
uv run python -m http.server 8000 --bind 127.0.0.1 \
	--directory website/frontend
```

Press Ctrl+C in each terminal to stop the servers. To go back to Example 1, copy `one-server.js` to `config.js` again. `webapp.toml` stays the same.

### 4. Check the Result

In a third terminal, ask the API which databases it opened:

```bash
curl http://127.0.0.1:8080/api/v1/status
```

All seven should say `"available":true`, or `false` for `clinicaltrials`, `drugsfda`, and `chembl` if you skipped their guides:

```json
{"stores":[{"name":"pubmed","available":true},{"name":"mesh","available":true},{"name":"reporter","available":true},{"name":"clinicaltrials","available":true},{"name":"drugsfda","available":true},{"name":"chembl","available":true},{"name":"pubtator3","available":true}]}
```

Then open <http://127.0.0.1:8000/>, type `lung` in the search box, and pick **Lung Neoplasms**. A chart of papers per year appears with a table under it. The page comes from Python's server, and its data comes from Uvicorn on port 8080.

### Summary

Every step above, in order. In the first terminal:

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/two-servers.js \
	website/frontend/config.js
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--port 8080 --cors-origins http://127.0.0.1:8000
```

In a second terminal:

```bash
uv run python -m http.server 8000 --bind 127.0.0.1 \
	--directory website/frontend
```

The check, in a third terminal, and then open <http://127.0.0.1:8000/>:

```bash
curl http://127.0.0.1:8080/api/v1/status
```

## Other Options

### Use Another Port

Add `--port` to `serve.py`. With two servers, the port in `config.js` has to match the API's, and `--cors-origins` has to match the frontend's address.

### Let Other Machines Connect

By default only this machine can reach the website. With one server, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The website has no password, so do this only on a network you trust.

## Running the Commands on Windows

In PowerShell, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line. `cp` works as it is. Use `curl.exe` in place of `curl`, or open the address in a browser.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| The page says that data is not available. | The API could not open a database. Its terminal says why when it starts, usually `no file at ...`. Check that you made the builds named in the file you copied to `webapp.toml`, up to their DuckDB steps, and that you started the server from the repository root. |
| The Genes tab says it could not load the data on drug approvals. | You skipped [Setting Up Drug Approvals](drugs.md), or built ChEMBL before it had drug targets. Run [its ChEMBL steps](drugs.md#chembl), then start the server again. |
| `serve.py` says it cannot read `webapp.toml`. | You have not copied a config file yet. See [Configuring the API](#configuring-the-api). |
| The page loads but shows no data, and the browser console mentions CORS (Example 2). | The page's address must match `--cors-origins` exactly. `http://localhost:8000` and `http://127.0.0.1:8000` are different addresses to a browser, so open the one you listed, or list both: `--cors-origins http://127.0.0.1:8000 http://localhost:8000`. |
| The page says it could not reach its server. | The API is not running, or in Example 2, `apiBase` in `config.js` has the wrong port. Opening `apiBase` plus `/status` in the browser should show the status JSON. |
| The page still calls the old address after changing `config.js`. | The browser cached the old file. Reload with Shift held down. |
| The browser console shows a 404 for `config.js`. | It was not copied from `examples/`. The page still works on one server, because `apiBase` defaults to `/api/v1`, but Example 2 needs the file. |
| `address already in use` | Another program has the port. Stop it, or [use another port](#use-another-port). |
