# The Website

The website that explores the project's data, in two parts:

| Directory | What It Holds |
|---|---|
| [`backend/`](backend/) | The `ckg_webapp` package: a FastAPI app that reads the databases built from the sources and serves the API under `/api/v1`. Its README covers the API, the config file, and the code layout. |
| [`frontend/`](frontend/) | The website itself: plain HTML, CSS, and JavaScript with no build step, which gets all its data from the API. |

The backend can serve both, from the repository root, once the databases are built ([`docs/local-setup/`](../docs/local-setup/) covers it all):

```bash
cp website/frontend/examples/one-server.js website/frontend/config.js
uv run website/backend/scripts/serve.py --config website/backend/examples/build2026-quick.toml --frontend website/frontend
```

Then open <http://127.0.0.1:8080/>.
