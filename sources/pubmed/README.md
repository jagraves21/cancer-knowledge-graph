# ckg_pubmed

The PubMed source. It downloads or samples PubMed's XML (bulk baseline
and update files, and E-utilities pulls), reads it, and will build an
all-papers Parquet table and an RDF graph from it. Depends only on `ckg_utils` at runtime.

Native IDs are kept everywhere: PMID, MeSH descriptor, qualifier and
supplementary concept UIs, publication type UIs, grant IDs, DOI, PMC ID.

| Subpackage | What it provides |
|---|---|
| `ckg_pubmed.models` | View classes generated from the PubMed DTD (`pubmed_250101.py`), date base classes (`CompleteDateView`, `PartialDateView`, `DateTimeView`, `DateParts`), and `yn` for `Y`/`N` attributes. |
| `ckg_pubmed.parse` | `iter_records`, `iter_articles`, `iter_deleted_pmids` stream records from a path, bytes or stream (gzip or not); `read_article_set` parses a small document whole. |
| `ckg_pubmed.helpers` | `get_*` functions that turn a `PubmedArticle` into plain values and small dataclasses: PMID, title, journal, authors, MeSH headings, chemicals, grants, identifiers, dates. |
| `ckg_pubmed.download` | `BulkClient` (NCBI's bulk site or a mirror), `fetch_mirror` (copy or sample it locally, with NCBI-identical `index.html` pages and a `manifest.json`), `EutilsClient` and `fetch_recent` (records changed since the last update file). |
| `ckg_pubmed.sample` | `keep_pmid`: deterministic PMID-hash sampling with a salt; `sample_stream` samples a file, deletions included. |
| `ckg_pubmed.files` | `ArticleSetWriter` (reproducible `.xml.gz` output) and DOCTYPE checks that warn on an unsupported DTD. |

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
with a `DeleteCitation`). A test checks them against the DTD.
