# ckg_utils

Generic utilities shared by CKG sources. Nothing in this package knows about a specific data source; source-specific logic and schemas belong in `sources/`.

| Subpackage | What it provides |
|---|---|
| `ckg_utils.http` | `HTTPTransport`: GET/POST (form or JSON bodies, and `post_json`), streaming and file downloads with rate limiting, retries with exponential backoff, optional gzipped replies, and a `User-Agent` header. `HTTPError`, `TransportError`. |
| `ckg_utils.xml` | Typed accessors for `xml.etree.ElementTree` elements: `get`/`find` (required/optional) for elements, strings, ints, floats, bools and attributes; `element_text`; `pretty_xml`. |
| `ckg_utils.xml.view` | Lazy, read-only object views over XML elements: `XmlView`, `TextView`, `CollectionView`, and the `child` / `attribute` descriptors. Generated view classes (see `ckg_dtd.codegen`) build on these. |
| `ckg_utils.io` | `open_input` / `read_input`: open a path, bytes or stream, detecting gzip from the content. `write_text_atomic`: write a text file that is never left partial. `work_directory`: a locked directory for a run's temporary files, which also deletes what a killed run left behind. |
| `ckg_utils.download` | `download_file`: atomic download with MD5 verification (from a digest or a `.md5` URL) and optional gunzip. MD5 helpers. |
| `ckg_utils.rdf` | `IRI`, `Literal`, `literal()` (Python values to typed literals), `Namespace`, and `NTriplesWriter`, which streams N-Triples (gzipped for a `.gz` name, byte-for-byte reproducible) with correct escaping. |
| `ckg_utils.parquet` | `ParquetWriter`: write dict rows with DuckDB column types to a Parquet file, atomically, with flat memory use. Needs `duckdb`, imported only when used. |
| `ckg_utils.processes` | `worker_pool`: a `ProcessPoolExecutor` whose workers stop when the process that started them does, even when it is force-killed. |
| `ckg_utils.sample` | `sample_fraction` and `keep`: deterministic sampling by a salted hash of an ID, such as a PMID or a grant number. The same key, rate, and salt always give the same answer; a smaller rate keeps a subset of a larger one. |
| `ckg_utils.filters` | `load_mesh_filter`: read a file of MeSH UIs, one per line with an optional `#` comment, such as the one `sources/mesh/scripts/expand.py` writes. |
| `ckg_utils.progress` | `Progress`, a do-nothing reporter that library code takes (an outer count of files or records, and an inner count per item), and `TqdmProgress`, which draws it as `tqdm` bars. `tqdm` is imported only by `TqdmProgress`, so it is not a dependency here. |
| `ckg_utils.mirror` | Parse Apache-style directory listings and render them byte for byte as Apache does (`render_index`, `format_size`), write `.md5` sidecars, and `MirrorServer`, a local HTTP server that mimics a bulk-download site (optionally under a URL prefix such as `/pubmed/`, serving `index.html` pages as they are) for tests and offline work. |

## Example: test against a local mirror

```python
from ckg_utils.download import download_file
from ckg_utils.http import HTTPTransport
from ckg_utils.mirror import MirrorServer, parse_listing, write_md5_sidecars

write_md5_sidecars("mirror/")

with MirrorServer("mirror/") as server:
	http = HTTPTransport()
	files = parse_listing(http.get_text(server.url + "baseline/"))
	download_file(
		http,
		server.url + "baseline/" + files[0].name,
		"out/" + files[0].name,
		md5_url=server.url + "baseline/" + files[0].name + ".md5",
	)
```

## Tests

```
uv run pytest libs/ckg_utils
```

Tests live in `tests/ckg_utils/`, mirroring `src/ckg_utils/`. Every test directory has an `__init__.py`, so test files with the same name in different folders do not clash.
