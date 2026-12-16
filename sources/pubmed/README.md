# ckg_pubmed

The PubMed source. It downloads or samples PubMed's XML (bulk baseline
and update files, and E-utilities pulls), reads it, and builds an
all-papers Parquet table and an RDF graph from it. Runtime dependencies:
`ckg_utils`, `duckdb`, `tqdm`, `tzdata`.

Native IDs are kept everywhere: PMID, MeSH descriptor, qualifier and
supplementary concept UIs, publication type UIs, grant IDs, DOI, PMC ID.

| Subpackage | What it provides |
|---|---|
| `ckg_pubmed.models` | View classes generated from the PubMed DTD (`pubmed_250101.py`), date base classes (`CompleteDateView`, `PartialDateView`, `DateTimeView`, `DateParts`), and `yn` for `Y`/`N` attributes. |
| `ckg_pubmed.parse` | `iter_records`, `iter_articles`, `iter_deleted_pmids` stream records from a path, bytes or stream (gzip or not); `read_article_set` parses a small document whole. |
| `ckg_pubmed.helpers` | `get_*` functions that turn a `PubmedArticle` into plain values and small dataclasses: PMID, title, journal, authors, MeSH headings, chemicals, grants, identifiers, dates. |
| `ckg_pubmed.download` | `BulkClient` (NCBI's bulk site or a mirror), `fetch_mirror` (copy or sample it locally, with NCBI-identical `index.html` pages and a `manifest.json`), `EutilsClient` and `fetch_recent` (records changed since the last update file). |
| `ckg_pubmed.sample` | `keep_pmid`: deterministic PMID-hash sampling with a salt; `sample_stream` samples a file, deletions included. |
| `ckg_pubmed.builder` | `build` (the two-pass build below), `local_inputs` / `remote_inputs`, `load_mesh_filter`, and the per-article mappings `article_triples` and `article_row`. |
| `ckg_pubmed.files` | `ArticleSetWriter` (reproducible `.xml.gz` output) and DOCTYPE checks that warn on an unsupported DTD. |
| `ckg_pubmed.database` | `make_database`: a DuckDB file from a build's `articles.parquet`, for the webapp and ad hoc queries. |

## Getting the data

All paths are arguments; nothing assumes the `data/` layout.

```bash
# A 10% sample of all of PubMed, streamed: full files never touch the disk.
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample10 --rate 0.1

# Serve it at the same URL paths as NCBI (http://127.0.0.1:8000/pubmed/).
uv run sources/pubmed/scripts/serve.py --root data/pubmed/sample10

# Anything that takes a base URL can now use the mirror, e.g. a 1% sample of the 10%:
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample1 --rate 0.01 \
	--base-url http://127.0.0.1:8000/pubmed/

# Records changed since the newest update file (same --rate and --salt as the mirror).
uv run sources/pubmed/scripts/fetch_recent.py --out data/pubmed/sample10 --rate 0.1 --since 2026-12-14
```

- **Layout.** The output directory mirrors `/pubmed/`: `baseline/`,
  `updatefiles/`, `.md5` sidecars, `README.txt`, and `index.html` pages in
  NCBI's exact format listing only what was downloaded, with NCBI's
  times and the sizes on disk. `fetch_recent.py` adds `recent/`.
- **Sampling.** An article is kept when a hash of its PMID (and the
  `--salt`) falls below `--rate`, so the same PMIDs are kept in the
  baseline, every update file and every API pull, and a 1% sample is a
  subset of the 10% one. Deletions follow the same rule. A sampled file
  gets its own `.md5`; `_stats.html` pages are only copied for whole files.
- **`manifest.json`** records each file's NCBI time and its UTC
  equivalent, which the build uses to decide which version of an article
  is newest, and the sample settings, so a directory is never topped up
  with a different rate or salt. Re-running `fetch.py` resumes.
- **E-utilities** is for the day or two after the newest update file
  only. ESearch lists at most 10,000 PMIDs per query, so the date range
  is split in half until each part fits; a single day over the limit is
  an error (use that day's update file). Deletions are not reported by
  the API; they arrive with the next update file.
- **Progress.** Both scripts draw `tqdm` bars: `fetch.py` one for files
  and one for the bytes of the current file, `fetch_recent.py` one for
  PMIDs. `--no-progress` turns them off. The library functions take a
  `ckg_utils.progress.Progress` and report nothing by default.

## Building the table and the graph

```bash
uv run sources/pubmed/scripts/build.py --in data/pubmed/sample10 --out data/pubmed/build10 \
	--mesh-filter data/mesh/neoplasms.txt --workers 4
```

`--in` is a directory from `fetch.py` or a PubMed root URL (NCBI or a
mirror), read as a stream. The output directory gets:

| Path | What it holds |
|---|---|
| `articles.parquet` | One row per article: PMID, year, journal, languages, publication types, MeSH UIs with major flags, chemicals, supplementary concepts, grants, and the input it came from. Query it with DuckDB. |
| `latest.parquet` | PMID to the input file and record that won. |
| `rdf/{input}.nt.gz` | Gzipped N-Triples for the articles whose newest record is in that input and that have a descriptor from `--mesh-filter` (every article without it). Jena's `tdb2.xloader` loads them as they are. |
| `parts/` | Every record of every input, as read. |
| `build.json` | What each part was made from. |

- **Updates.** Each input carries the UTC time its contents date from
  (`manifest.json`). For every PMID the newest record wins, and a
  `DeleteCitation` newer than it drops the article. `recent/` pulls
  count as the newest inputs. To update a build, fetch the new files and
  run the build again: unchanged inputs are not read again, and only RDF
  files whose chosen records changed are rewritten.
- **Filter file.** One MeSH UI per line; `#` starts a comment. The build
  only compares UIs; make a list such as "every descriptor under C04"
  with `sources/mesh/scripts/expand.py` (see `sources/mesh/README.md`).
- **Terms.** The field-to-term mapping is in the ckg_pubmed plan doc and
  `builder/triples.py`. Abstracts are not written. Change
  `MAPPING_VERSION` in `builder/pipeline.py` when the triples for the same
  record change, so a rerun rewrites every RDF file.

## Making the database

```bash
uv run sources/pubmed/scripts/make_db.py --build data/pubmed/build10 \
	--source data/pubmed/sample10 --out data/pubmed/pubmed10.duckdb
```

`make_db.py` turns a build's `articles.parquet` into a DuckDB database
file, the store the webapp reads. It holds PubMed data only, keyed by
native IDs; MeSH names and the tree come from the MeSH source's own
database.

| Table | One row per | Columns |
|---|---|---|
| `articles` | article | `pmid` (primary key), `pmid_version`, `year`, `journal_nlm_id`, `journal`, `citation_status`, `languages`, `publication_types`, `chemicals`, `supplementary_concepts`, `source_file`, `source_modified` |
| `article_mesh` | article and MeSH descriptor | `pmid`, `ui`, `major`; sorted by `ui` |
| `article_grants` | article and grant | `pmid`, `grant_id`, `acronym`, `agency`, `country` |
| `database_info` | database (one row) | `schema_version`, `created_utc`, `build_dir`, `articles`, `min_year`, `max_year`, `newest_source_modified`, `sample_rate`, `sample_salt` |

- **`--source`** is the local directory the build read. Its
  `manifest.json` sample settings go into `database_info`, so a reader
  can label sample counts as such; without it they are `NULL`.
- **Atomic.** The file is written as `<out>.part` and moved into place,
  so a reader never sees a half-written database. Rerun the script
  after every build; it takes seconds.
- **`SCHEMA_VERSION`** in `database/make.py` (and `database_info`)
  changes whenever a table or column does.

## Example

```python
from ckg_pubmed.helpers import get_mesh_headings, get_pmid, get_publication_year
from ckg_pubmed.parse import iter_articles

for article in iter_articles("pubmed26n0001.xml.gz"):
	pmid = get_pmid(article)
	year = get_publication_year(article)
	majors = [h.descriptor_ui for h in get_mesh_headings(article) if h.is_major]
```

`iter_articles` clears each record once you move to the next one, so
read what you need from it inside the loop.

## The DTD and the generated models

`dtd/pubmed_250101.dtd` is an unedited copy of NLM's DTD. The 2026 and
2027 baselines both use it. `src/ckg_pubmed/models/pubmed_250101.py` is
generated from it; do not edit it by hand. After changing the DTD or
`models/codegen.py`, regenerate it:

```bash
uv run sources/pubmed/scripts/generate_models.py \
	--dtd sources/pubmed/dtd/pubmed_250101.dtd \
	--out sources/pubmed/src/ckg_pubmed/models/pubmed_250101.py
```

A test fails if the committed module differs from the generator's
output. `ckg_dtd` is a development dependency only, used for this.

## Tests

```bash
uv run pytest sources/pubmed
```

`tests/ckg_pubmed/fixtures/` holds seven real records from the 2026
baseline and two synthetic files (a modern record and an update file
with a `DeleteCitation`). `modern_article.nt` is the golden N-Triples
for the modern record. A test checks them against the DTD.
