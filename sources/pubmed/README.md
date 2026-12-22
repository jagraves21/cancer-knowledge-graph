# ckg_pubmed

The PubMed source of the Cancer Knowledge Graph. It downloads or samples PubMed's XML (the bulk baseline and update files, and E-utilities pulls for the newest days), reads it, and turns it into two outputs:

- an all-papers **Parquet table**, one row per article;
- an **RDF graph** (gzipped N-Triples), for loading into a graph database such as Apache Jena Fuseki.

A `build.json` next to them says what they were made from. The package stops at these files: loading them into a database such as DuckDB or Fuseki is done outside the source.

Native IDs are kept everywhere: PMID, MeSH descriptor, qualifier and supplementary concept UIs, publication type UIs, grant IDs, DOI and PMC ID. Nothing is renamed into a private ID scheme, so the outputs join directly with other sources (MeSH, for names and the tree) on those IDs.

Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`, `tzdata`.

**Contents**

1. [Quick Start](#quick-start)
2. [Layout](#layout)
3. [How PubMed's Data Is Organised](#how-pubmeds-data-is-organised)
4. [Scripts](#scripts)
5. [Outputs](#outputs)
6. [Using the Package from Python](#using-the-package-from-python)
7. [Troubleshooting](#troubleshooting)
8. [Development](#development)

## Quick Start

From the repository root, after `uv sync --all-packages`. This downloads about 60 MB, takes a few minutes, and uses about 55 MB of disk.

```bash
# 1. Half of the PMIDs from the first baseline file and the first update file.
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/quick --limit 1 --rate 0.5

# 2. Build the Parquet table and the RDF.
uv run sources/pubmed/scripts/build.py --in data/pubmed/quick --out data/pubmed/quick-build
```

The first baseline file holds the oldest PMIDs, so these papers are mostly from the 1970s, plus the year's first update file. For a sample that covers every year, sample every file with `--rate` (see [`fetch.py`](#fetchpy-copy-or-sample-the-bulk-files)).

## Layout

```text
sources/pubmed/
├── README.md
├── pyproject.toml
├── dtd/
│   └── pubmed_250101.dtd        # NLM's DTD, unedited
├── scripts/                     # command-line entry points (see Scripts)
│   ├── fetch.py                 # copy or sample the bulk files
│   ├── serve.py                 # serve a local copy at NCBI's URL paths
│   ├── fetch_recent.py          # the newest days, through E-utilities
│   ├── build.py                 # Parquet table and RDF
│   └── generate_models.py       # regenerate models/ from the DTD
├── src/ckg_pubmed/
│   ├── models/                  # typed views over the XML, generated from the DTD
│   ├── parse/                   # stream records from files, bytes or streams
│   ├── helpers/                 # plain Python values from an article
│   ├── download/                # bulk site, E-utilities, local mirrors
│   ├── sample/                  # deterministic PMID sampling
│   ├── builder/                 # the build: Parquet rows and RDF triples
│   └── files/                   # writing PubMed XML, DTD checks
└── tests/ckg_pubmed/            # mirrors src/, plus fixtures/
```

| Subpackage | What It Provides |
|---|---|
| `ckg_pubmed.models` | View classes generated from the PubMed DTD (`pubmed_250101.py`), date base classes (`CompleteDateView`, `PartialDateView`, `DateTimeView`, `DateParts`), and `yn` for `Y`/`N` attributes. |
| `ckg_pubmed.parse` | `iter_records`, `iter_articles` and `iter_deleted_pmids` stream records from a path, bytes or a binary stream; `read_article_set` parses a small document whole. Paths and bytes may be gzipped; a stream must already be decompressed. |
| `ckg_pubmed.helpers` | `get_*` functions that turn a `PubmedArticle` into plain values and small dataclasses: PMID, title, abstract, journal, authors, MeSH headings, chemicals, grants, identifiers, dates. |
| `ckg_pubmed.download` | `BulkClient` (NCBI's bulk site or a mirror), `fetch_mirror` (copy or sample it locally, with NCBI-identical `index.html` pages and a `manifest.json`), `EutilsClient` and `fetch_recent` (records changed since the last update file). |
| `ckg_pubmed.sample` | `keep_pmid`: deterministic PMID-hash sampling with a salt, using `ckg_utils.sample`; `sample_stream` samples a file, deletions included. |
| `ckg_pubmed.builder` | `build` (the build described below), `local_inputs` / `remote_inputs`, `load_mesh_filter`, and the per-article mappings `article_row` and `article_triples`. |
| `ckg_pubmed.files` | `ArticleSetWriter` (reproducible `.xml.gz` output) and DOCTYPE checks that warn on an unsupported DTD. |

## How PubMed's Data Is Organised

A few PubMed ideas the rest of this README relies on.

- **Baseline and update files.** Once a year NLM publishes the *baseline*: every citation, in about 1,300 numbered files (`baseline/pubmed26n0001.xml.gz` to `pubmed26n1334.xml.gz` for 2026, about 50 GB gzipped). Through the year it adds daily *update files* (`updatefiles/pubmed26n1335.xml.gz` onward, about 24 GB by December) with new and revised records. Files are numbered in one sequence and each holds up to 30,000 records. The baseline files are in PMID order, so the first ones hold the oldest papers.
- **Newest record wins.** The same PMID can appear in the baseline and in several update files. The build keeps the record from the newest file, using the file times recorded in `manifest.json`.
- **Deletions.** An update file can carry a `DeleteCitation` list of PMIDs. If that is newer than a PMID's last record, the article is dropped.
- **E-utilities** is NCBI's web API. It covers the day or two after the newest update file, before NLM publishes it as a bulk file. It does not report deletions; those arrive with the next update file.
- **Sampling.** An article is kept when a hash of its PMID and a *salt* falls below the *rate* (0 to 1). The same PMIDs are therefore kept in the baseline, every update file and every API pull, so the sample stays consistent as it is updated. A 1% sample is a subset of a 10% sample with the same salt, and a different salt draws an independent sample.
- **The DTD.** Every file names the DTD it follows. The 2026 and 2027 baselines both use `pubmed_250101.dtd`; the parser warns when it sees another one.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

### `fetch.py`: Copy or Sample the Bulk Files

Copies PubMed's `baseline/` and `updatefiles/` into a local directory, whole or sampled. With `--rate`, each file is streamed from NCBI and only the sampled records are written, so full files never touch the disk (but the whole file is still downloaded). Re-running resumes where the last run stopped and adds any new files.

| Option | Default | Meaning |
|---|---|---|
| `--out` | required | Local directory standing for the PubMed root. |
| `--base-url` | NCBI | PubMed root to copy from, such as a mirror started by `serve.py`. |
| `--directory` | both | `baseline` or `updatefiles`; repeat for both. |
| `--limit` | none | At most this many data files per directory (the lowest-numbered ones). |
| `--rate` | whole files | Keep this fraction of PMIDs, from 0 to 1. |
| `--salt` | `""` | Salt for the PMID hash; another salt gives another sample. |
| `--no-extras` | off | Skip `README.txt` and `_stats.html` files. |
| `--overwrite` | off | Fetch files again even if already present. |
| `--no-progress` | off | Do not draw progress bars. |

```bash
# Everything, whole files (about 75 GB):
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/raw

# A 1% sample of all of PubMed (downloads everything, keeps about 1%):
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample1 --rate 0.01

# The first 5 baseline files only, whole:
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/first5 --directory baseline --limit 5
```

A directory remembers its rate and salt; topping it up with different ones is an error, so samples never mix.

### `serve.py`: Serve a Local Copy at NCBI's URL Paths

Serves a directory filled by `fetch.py` at `http://127.0.0.1:8002/pubmed/`, the same paths as NCBI. Anything that takes a base URL can then use it: sample a sample without downloading again, or build from it as a stream.

| Option | Default | Meaning |
|---|---|---|
| `--root` | required | Local PubMed directory to serve. |
| `--host` | `127.0.0.1` | Interface to bind; `0.0.0.0` lets other machines connect. |
| `--port` | `8002` | Port to bind. |

```bash
# Serve the 10% sample...
uv run sources/pubmed/scripts/serve.py --root data/pubmed/sample10

# ...and, in another terminal, draw a 1% sample from it.
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample1 --rate 0.01 \
	--base-url http://127.0.0.1:8002/pubmed/
```

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

### `fetch_recent.py`: The Newest Days, Through E-utilities

Pulls every record created or modified in a date range and writes it to one `.xml.gz` file in `<out>/recent/`, recorded in `manifest.json`. The build treats it as newer than every update file. Use it only for the days after the newest update file, and with the same `--rate` and `--salt` as the directory.

| Option | Default | Meaning |
|---|---|---|
| `--out` | required | Local PubMed directory (as given to `fetch.py`). |
| `--since` | required | First day, `YYYY-MM-DD`. |
| `--until` | today (UTC) | Last day, `YYYY-MM-DD`. |
| `--rate`, `--salt` | none, `""` | As for the directory. |
| `--api-key` | none | NCBI API key: 10 requests a second instead of 3. |
| `--email` | none | Contact email NCBI asks clients to send. |
| `--base-url` | NCBI | E-utilities root. |
| `--no-progress` | off | Do not draw progress bars. |

```bash
uv run sources/pubmed/scripts/fetch_recent.py --out data/pubmed/sample1 --rate 0.01 --since 2026-12-14
```

ESearch lists at most 10,000 PMIDs per query, so the range is split in half until each part fits. A single day over the limit is an error; use that day's update file instead.

### `build.py`: The Parquet Table and the RDF Graph

Reads every input once into Parquet parts, keeps the newest record of each PMID, drops deleted PMIDs, and writes `articles.parquet`, `article_mesh.parquet`, and `rdf/*.nt.gz` (see [Outputs](#outputs)). Running it again after fetching new files only redoes what changed: unchanged inputs are not read again, and only RDF files whose chosen records changed are rewritten. Records from `fetch_recent.py` count as the newest. `--limit` reads only the lowest-numbered files of `baseline/` and `updatefiles/`, and `--rate` and `--salt` keep only the PMIDs `fetch.py` would keep, as each file is read; together they make a small build straight from NCBI with no local copy. `build.json` records `--rate` and `--salt` when they are given, and otherwise, when `--in` is a directory, the sample rate and salt from its `manifest.json`. Changing `--rate` or `--salt` makes the next run read every file again. When NLM publishes a new year's baseline, start a new directory: the build refuses to mix baseline years.

Some papers in NLM's files break the PubMed DTD, such as PMIDs 27266424 to 27266433 in `pubmed26n0870`, whose `PublicationTypeList` is empty. The build leaves these papers out of every output, prints a warning for each, and lists them in `parts/{stem}.invalid.json`. Every run also writes `logs/build_YYYY-MM-DD_HH-MM-SS.log`, named by the local time it started, even when nothing was left out or the build failed. The log has a header about the run (times, input, output, options, result, and counts) and a tab-separated table of every paper left out of the build, from every input, not only the ones read in that run. DuckDB never sees the logs.

| Option | Default | Meaning |
|---|---|---|
| `--in` | required | A directory from `fetch.py`, or a PubMed root URL (NCBI or a mirror) read as a stream. |
| `--out` | required | Output directory. |
| `--limit` | none | Read at most this many data files per directory (the lowest-numbered ones). |
| `--rate` | every record | Keep this fraction of PMIDs, from 0 to 1, as `fetch.py --rate` does. |
| `--salt` | `""` | Salt for the PMID hash with `--rate`. |
| `--mesh-filter` | none | File of MeSH UIs; only articles with one of them go into the RDF. `articles.parquet` always has every article. |
| `--workers` | up to 4 | Processes for reading and writing files. |
| `--no-progress` | off | Do not draw progress bars. |

```bash
# Every article into the table, only cancer papers into the RDF:
uv run sources/pubmed/scripts/build.py --in data/pubmed/sample1 --out data/pubmed/build1 \
	--mesh-filter data/mesh/build2026/neoplasms.txt

# Straight from a mirror, with no local copy:
uv run sources/pubmed/scripts/build.py --in http://127.0.0.1:8002/pubmed/ --out data/pubmed/build

# A small build straight from NCBI: 10% of the first baseline file and the first update file:
uv run sources/pubmed/scripts/build.py --in https://ftp.ncbi.nlm.nih.gov/pubmed/ --out data/pubmed/build2026-quick \
	--limit 1 --rate 0.1 --mesh-filter data/mesh/build2026/neoplasms.txt
```

Sampling with the same salt nests: a 10% sample of a 10% download with the same salt is the whole download again, since every PMID in it already passed at 0.1. The rate is always a fraction of all of PubMed, so for 1% of all PubMed from a 10% download use `--rate 0.01`; a different `--salt` with `--rate 0.1` gives an independent 10% of the download instead.

The inputs must include at least one baseline file. The filter file has one MeSH UI per line and `#` starts a comment; make one with the MeSH source's `expand.py` (see `sources/mesh/README.md`), for example every descriptor under C04 Neoplasms.

### `generate_models.py`: Regenerate the Models (Maintainers)

Regenerates `src/ckg_pubmed/models/pubmed_250101.py` from the DTD. Only needed after changing the DTD or `models/codegen.py`; see [Development](#development).

## Outputs

### The Local Directory (`fetch.py`, `fetch_recent.py`)

```text
data/pubmed/sample1/
├── index.html                 # NCBI-format listing of what was fetched
├── manifest.json
├── baseline/
│   ├── index.html
│   ├── README.txt
│   ├── pubmed26n0001.xml.gz
│   └── pubmed26n0001.xml.gz.md5
├── updatefiles/               # same layout as baseline/
└── recent/                    # from fetch_recent.py
```

- **`index.html`** pages are in NCBI's exact format, listing only what was downloaded, with NCBI's times and the sizes on disk. A sampled file gets its own `.md5`; `_stats.html` pages are copied for whole files only.
- **`manifest.json`** records, for each file, NCBI's listed time and its UTC equivalent (the build uses it to decide which record is newest), its MD5, and article and deletion counts before and after sampling. It also records the sample's rate and salt.

### The Build Directory (`build.py`)

| Path | What It Holds |
|---|---|
| `articles.parquet` | One row per article (columns below). Query it with DuckDB. |
| `article_mesh.parquet` | One row per article and MeSH descriptor: `pmid`, `ui`, `major`. The `mesh` column of `articles.parquet`, unnested, for joins on the descriptor UI. |
| `latest.parquet` | PMID to the input file and record that won. |
| `rdf/{input}.nt.gz` | Gzipped N-Triples for the articles whose newest record is in that input and that pass `--mesh-filter`. |
| `parts/` | Every record of every input, as read, and the papers each input left out. Lets a rerun skip unchanged inputs. |
| `logs/` | One log per run, `build_YYYY-MM-DD_HH-MM-SS.log`, with the papers left out because they break the DTD. |
| `build.json` | What each part was made from, and a summary of the build (below). |

The `summary` in `build.json` describes the finished files, so a loader never has to read the fetch directory: `built_utc`, `mapping_version`, `articles`, `min_year`, `max_year`, `newest_source_modified`, and `sample` (`{"rate": ..., "salt": ...}`, or `null` for a full copy, or a build read from a URL without `--rate`). Times are ISO 8601 in UTC.

`articles.parquet` columns: `pmid`, `pmid_version`, `year`, `journal_nlm_id`, `journal`, `citation_status`, `languages`, `publication_types`, `mesh` (list of `{ui, major}`), `chemicals`, `supplementary_concepts`, `grants` (list of `{id, acronym, agency, country}`), `source_file`, `source_modified`.

The RDF uses public vocabularies (Dublin Core terms, FaBiO, BIBO, FOAF, schema.org, NLM's MeSH RDF) and public IRIs: articles are `https://pubmed.ncbi.nlm.nih.gov/{pmid}` and descriptors `http://id.nlm.nih.gov/mesh/{ui}`, so they link to NLM's own MeSH RDF. The field-to-term mapping is in `builder/triples.py`. Abstracts are not written.

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

### Read Articles from a File

```python
from ckg_pubmed.helpers import (
	get_authors,
	get_doi,
	get_journal,
	get_mesh_headings,
	get_pmid,
	get_publication_year,
	get_title,
)
from ckg_pubmed.parse import iter_articles, iter_deleted_pmids

for article in iter_articles("data/pubmed/raw/baseline/pubmed26n0001.xml.gz"):
	pmid = get_pmid(article)                # "73"
	year = get_publication_year(article)    # 1975
	title = get_title(article)
	journal = get_journal(article).title    # "Biochimica et biophysica acta"
	authors = [author.name for author in get_authors(article)]
	doi = get_doi(article)                  # or None
	majors = [h.descriptor_ui for h in get_mesh_headings(article) if h.is_major]

deleted = list(iter_deleted_pmids("data/pubmed/raw/updatefiles/pubmed26n1335.xml.gz"))
```

`iter_articles` clears each record once you move to the next, so read what you need from it inside the loop. The helpers return plain values and frozen dataclasses (`Author`, `Journal`, `MeshHeading`, `Grant`, ...); `ckg_pubmed.helpers` lists them all.

### Stream a File from NCBI

```python
import gzip

from ckg_pubmed.download import BulkClient
from ckg_pubmed.parse import iter_articles

client = BulkClient()                       # or BulkClient("http://127.0.0.1:8002/pubmed/")
newest = client.list_files("updatefiles")[-1]
print(newest.path, newest.modified_utc)

with client.open(newest) as response, gzip.open(response) as stream:
	count = sum(1 for _ in iter_articles(stream))
```

`client.open` yields the bytes as served, still gzipped; a stream given to `iter_articles` must already be decompressed.

### Fetch the Newest Records Through E-utilities

```python
from datetime import date

from ckg_pubmed.download import EutilsClient
from ckg_pubmed.helpers import get_pmid, get_title
from ckg_pubmed.parse import iter_articles

client = EutilsClient(api_key=None, email=None)    # rate-limited to NCBI's limits
day = date(2026, 12, 14)
print(client.count(day, day))                      # records modified that day

pmids = list(client.iter_pmids(day, day))[:100]
for document in client.iter_fetch(pmids):
	for article in iter_articles(document):
		print(get_pmid(article), get_title(article))
```

### Sample PMIDs

```python
from ckg_pubmed.sample import keep_pmid

keep_pmid("12345678", 0.01)               # same answer every time
keep_pmid("12345678", 0.01, salt="b")     # an independent sample
```

### Run a Build from Code

```python
from pathlib import Path

from ckg_pubmed.builder import build, load_mesh_filter, local_inputs
from ckg_pubmed.download import Manifest


def main():
	source = Path("data/pubmed/sample1")
	out = Path("data/pubmed/build1")

	result = build(
		local_inputs(source),
		out,
		sample=Manifest.load(source).sample,
		mesh_filter=load_mesh_filter(Path("data/mesh/build2026/neoplasms.txt")),
		workers=4,
	)
	print(result.articles, "articles,", result.rdf_articles, "in the RDF")


if __name__ == "__main__":
	main()
```

`build` uses worker processes. On macOS and Windows, Python starts them by re-importing your script, so the `if __name__ == "__main__":` guard is required; without it the build fails with `BrokenProcessPool`.

### Query the Outputs with DuckDB

```python
import duckdb

# Papers per year:
duckdb.sql("""
	SELECT year, count(*) AS papers
	FROM 'data/pubmed/build1/articles.parquet'
	GROUP BY year
	ORDER BY year
""").show()

# Papers per year indexed with Neoplasms (D009369):
duckdb.sql("""
	SELECT year, count(*) AS papers
	FROM 'data/pubmed/build1/articles.parquet'
	WHERE list_contains(list_transform(mesh, lambda m: m.ui), 'D009369')
	GROUP BY year
	ORDER BY year
""").show()
```

To count papers under a term *and every narrower one*, join with the MeSH tree.

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `No baseline files among the inputs` | The directory only has update files. Fetch at least one baseline file (`--directory baseline --limit 1`). |
| A sample mismatch error from `fetch.py` or `fetch_recent.py` | The directory was made with another `--rate` or `--salt`. Use the same ones, or a new directory. |
| `HTTP request failed` or timeouts | NCBI is busy or the connection dropped. Run the same command again; it resumes. For E-utilities, an `--api-key` raises the rate limit. |
| A day over the ESearch limit | More than 10,000 records changed that day. Wait for that day's update file and use `fetch.py`. |
| An unsupported DTD warning | NLM changed the DTD. The build may still work; see [Development](#development) to add the new one. |
| `BrokenProcessPool` when calling `build` from Python | Add the `if __name__ == "__main__":` guard (see [Run a Build from Code](#run-a-build-from-code)). |

## Development

### The DTD and the Generated Models

`dtd/pubmed_250101.dtd` is an unedited copy of NLM's DTD. `src/ckg_pubmed/models/pubmed_250101.py` is generated from it; do not edit it by hand. After changing the DTD or `models/codegen.py`, regenerate it:

```bash
uv run sources/pubmed/scripts/generate_models.py \
	--dtd sources/pubmed/dtd/pubmed_250101.dtd \
	--out sources/pubmed/src/ckg_pubmed/models/pubmed_250101.py
```

A test fails if the committed module differs from the generator's output. `ckg_dtd` is a development dependency only, used for this.

### Version Numbers

**`MAPPING_VERSION`** in `builder/pipeline.py` marks changes in the RDF. Bump it when the triples for the same record change, so the next build rewrites every RDF file. It is recorded in the `build.json` summary.

### Tests

```bash
uv run pytest sources/pubmed
```

`tests/ckg_pubmed/fixtures/` holds seven real records from the 2026 baseline and two synthetic files (a modern record and an update file with a `DeleteCitation`). `modern_article.nt` is the golden N-Triples for the modern record. A test checks them against the DTD.
