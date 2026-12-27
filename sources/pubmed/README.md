# ckg_pubmed

The PubMed source. PubMed is the National Library of Medicine's (NLM's) index of biomedical papers: about 40 million records with titles, authors, journals, MeSH headings, grants, and dates. This package helps you get those records, all of them or a sample, and gives them to you as:

- NLM's own XML files, whole or sampled, kept in NCBI's layout;
- a **Parquet table**, one row per article;
- an **RDF graph** in N-Triples files (gzipped), using public vocabularies;
- plain **Python values**, read one record at a time from a file or straight from NCBI.

Native IDs are kept everywhere: PMID, MeSH descriptor, qualifier, and supplementary concept UIs, publication type UIs, grant IDs, DOI, and PMC ID. Nothing is renamed into a private ID scheme, so the outputs join to any other data that uses those IDs.

Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`, `tzdata`.

**Contents**

1. [Quick Start](#quick-start)
2. [Ways to Access the Data](#ways-to-access-the-data)
3. [About the Data](#about-the-data)
4. [Scripts](#scripts)
5. [Using the Package from Python](#using-the-package-from-python)
6. [Output Files](#output-files)
7. [Troubleshooting](#troubleshooting)
8. [Development](#development)

## Quick Start

From the repository root, after `uv sync --all-packages`. This downloads about 60 MB, takes about a minute, and uses about 50 MB of disk.

```bash
# 1. Half of the PMIDs from the first baseline file and the first update file.
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/quick --limit 1 --rate 0.5

# 2. Build the Parquet table and the RDF.
uv run sources/pubmed/scripts/build.py --in data/pubmed/quick --out data/pubmed/quick-build
```

The first baseline file holds the oldest PMIDs, so these papers are mostly from the 1970s, plus the year's first update file. For a sample that covers every year, sample every file with `--rate` (see [`fetch.py`](#fetchpy-copy-or-sample-the-bulk-files)).

The outputs are now in `data/pubmed/quick-build/`. See [Output Files](#output-files) for what they hold.

## Ways to Access the Data

| What You Want | How to Get It |
|---|---|
| Everything | [`fetch.py`](#fetchpy-copy-or-sample-the-bulk-files) without `--rate` copies every file (about 75 GB). |
| A Sample | `fetch.py --rate 0.01` keeps 1% of all papers, from every year. `--limit 5` takes only the first files instead. |
| Certain Years | NLM's files are not split by publication year. Build the table, then filter on its `year` column (see [Read the Parquet Files](#read-the-parquet-files)). |
| The Newest Records | Run `fetch.py` again for new update files, then [`fetch_recent.py`](#fetch_recentpy-the-newest-days-through-e-utilities) for the days after the newest update file. |
| An Offline Copy | `fetch.py` keeps one, and [`serve.py`](#servepy-serve-a-local-copy-at-ncbis-url-paths) serves it at NCBI's URL paths, so other tools can use it in place of NCBI's site. |
| Ready-Made Parquet and RDF Files | [`build.py`](#buildpy-the-parquet-table-and-the-rdf-graph) writes them, from a local copy or straight from NCBI. |
| Papers on a Subject, as RDF | `build.py --mesh-filter` writes only the papers with one of the MeSH terms you list. |
| Records Straight into Python | [`iter_articles`](#read-articles-from-a-file) reads a file, or a [stream from NCBI](#stream-a-file-from-ncbi), without a build. |

## About the Data

- **Baseline and update files.** Once a year NLM publishes the *baseline*: every citation, in about 1,300 numbered files (`baseline/pubmed26n0001.xml.gz` to `pubmed26n1334.xml.gz` for 2026, about 50 GB gzipped). Through the year it adds daily *update files* (`updatefiles/pubmed26n1335.xml.gz` onward, about 24 GB by December) with new and revised records. Files are numbered in one sequence and each holds up to 30,000 records. The baseline files are in PMID order, so the first ones hold the oldest papers.
- **Newest record wins.** The same PMID can appear in the baseline and in several update files. The build keeps the record from the newest file, using the file times recorded in `manifest.json`.
- **Deletions.** An update file can carry a `DeleteCitation` list of PMIDs. If that is newer than a PMID's last record, the article is dropped.
- **E-utilities** is NCBI's web API. It covers the day or two after the newest update file, before NLM publishes it as a bulk file. It does not report deletions; those arrive with the next update file.
- **Sampling.** An article is kept when a hash of its PMID and a *salt* falls below the *rate* (0 to 1). The same PMIDs are therefore kept in the baseline, every update file, and every API pull, so the sample stays consistent as it is updated. A 1% sample is a subset of a 10% sample with the same salt, and a different salt draws an independent sample.
- **The DTD.** Every file names the DTD it follows. The 2026 and 2027 baselines both use `pubmed_250101.dtd`; the parser warns when it sees another one.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-or-sample-the-bulk-files) | Copies or samples the bulk files. |
| [`fetch_recent.py`](#fetch_recentpy-the-newest-days-through-e-utilities) | Adds the newest days, through E-utilities. |
| [`serve.py`](#servepy-serve-a-local-copy-at-ncbis-url-paths) | Serves a local copy at NCBI's URL paths. |
| [`build.py`](#buildpy-the-parquet-table-and-the-rdf-graph) | Writes the Parquet table and the RDF graph. |
| [`generate_models.py`](#generate_modelspy-regenerate-the-models-maintainers) | Regenerates the Python models from the DTD. For maintainers only. |

### `fetch.py`: Copy or Sample the Bulk Files

Copies PubMed's `baseline/` and `updatefiles/` into a local directory, whole or sampled. With `--rate`, each file is streamed from NCBI and only the sampled records are written, so full files never touch the disk (but the whole file is still downloaded). Re-running resumes where the last run stopped and adds any new files.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local directory standing for the PubMed root. |
| `--base-url` | NCBI | PubMed root to copy from, such as a mirror started by `serve.py`. |
| `--directory` | Both | `baseline` or `updatefiles`; repeat for both. |
| `--limit` | None | At most this many data files per directory (the lowest-numbered ones). |
| `--rate` | Whole Files | Keep this fraction of PMIDs, from 0 to 1. |
| `--salt` | `""` | Salt for the PMID hash; another salt gives another sample. |
| `--no-extras` | Off | Skip `README.txt` and `_stats.html` files. |
| `--overwrite` | Off | Fetch files again even if already present. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# Everything, whole files (about 75 GB):
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/raw

# A 1% sample of all of PubMed (downloads everything, keeps about 1%):
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample1 --rate 0.01

# The first 5 baseline files only, whole:
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/first5 --directory baseline --limit 5
```

A directory remembers its rate and salt; topping it up with different ones is an error, so samples never mix.

### `fetch_recent.py`: The Newest Days, Through E-utilities

Pulls every record created or modified in a date range and writes it to one `.xml.gz` file in `<out>/recent/`, recorded in `manifest.json`. The build treats it as newer than every update file. Use it only for the days after the newest update file, and with the same `--rate` and `--salt` as the directory.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local PubMed directory (as given to `fetch.py`). |
| `--since` | Required | First day, `YYYY-MM-DD`. |
| `--until` | Today (UTC) | Last day, `YYYY-MM-DD`. |
| `--rate`, `--salt` | Whole, `""` | As for the directory. |
| `--api-key` | None | NCBI API key: 10 requests a second instead of 3. |
| `--email` | None | Contact email NCBI asks clients to send. |
| `--base-url` | NCBI | E-utilities root. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
uv run sources/pubmed/scripts/fetch_recent.py --out data/pubmed/sample1 --rate 0.01 --since 2026-12-22
```

ESearch lists at most 10,000 PMIDs per query, so the range is split in half until each part fits. A single day over the limit is an error, whatever the `--rate`, and most weekdays are over it: in December 2026 a weekday had 10,000 to 21,000 changed records. Use that day's update file instead, and start `--since` on the day after the newest one.

### `serve.py`: Serve a Local Copy at NCBI's URL Paths

Serves a directory filled by `fetch.py` at `http://127.0.0.1:8002/pubmed/`, the same paths as NCBI. Anything that takes a base URL can then use it: sample a sample without downloading again, or build from it as a stream.

| Option | Default | What It Does |
|---|---|---|
| `--root` | Required | Local PubMed directory to serve. |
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

### `build.py`: The Parquet Table and the RDF Graph

Reads every input once into Parquet parts, keeps the newest record of each PMID, drops deleted PMIDs, and writes `articles.parquet`, `article_mesh.parquet`, and `rdf/*.nt.gz` (see [Output Files](#output-files)). Running it again after fetching new files only redoes what changed: unchanged inputs are not read again, and only RDF files whose chosen records changed are rewritten. Records from `fetch_recent.py` count as the newest. `--limit` reads only the lowest-numbered files of `baseline/` and `updatefiles/`, and `--rate` and `--salt` keep only the PMIDs `fetch.py` would keep, as each file is read; together they make a small build straight from NCBI with no local copy. `build.json` records `--rate` and `--salt` when they are given, and otherwise, when `--in` is a directory, the sample rate and salt from its `manifest.json`. Changing `--rate` or `--salt` makes the next run read every file again. When NLM publishes a new year's baseline, start a new directory: the build refuses to mix baseline years.

Some papers in NLM's files break the PubMed DTD, such as PMIDs 27266424 to 27266433 in `pubmed26n0870`, whose `PublicationTypeList` is empty. The build leaves these papers out of every output, prints a warning for each, and lists them in `parts/{stem}.invalid.json`. Every run also writes `logs/build_YYYY-MM-DD_HH-MM-SS.log`, named by the local time it started, even when nothing was left out or the build failed. The log has a header about the run (times, input, output, options, result, and counts) and a tab-separated table of every paper left out of the build, from every input, not only the ones read in that run.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | A directory from `fetch.py`, or a PubMed root URL (NCBI or a mirror) read as a stream. |
| `--out` | Required | Output directory. |
| `--limit` | None | Read at most this many data files per directory (the lowest-numbered ones). |
| `--rate` | Every Record | Keep this fraction of PMIDs, from 0 to 1, as `fetch.py --rate` does. |
| `--salt` | `""` | Salt for the PMID hash with `--rate`. |
| `--mesh-filter` | None | File of MeSH UIs; only articles with one of them go into the RDF. `articles.parquet` always has every article. |
| `--workers` | Up to 4 | Processes for reading and writing files. They stop with the build, even when it is killed. |
| `--no-progress` | Off | Do not draw progress bars. |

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

The inputs must include at least one baseline file. The filter file is plain text with one MeSH UI per line, such as `D009369`, and `#` starts a comment. Write one by hand, or make one for a whole branch of the MeSH tree, such as everything under C04 Neoplasms, with [`expand.py`](../mesh/README.md#expandpy-list-the-descriptors-under-a-branch) from the MeSH source.

### `generate_models.py`: Regenerate the Models (Maintainers)

Regenerates `src/ckg_pubmed/models/pubmed_250101.py` from the DTD. You need it only after changing the DTD or `models/codegen.py`; see [The DTD and the Generated Models](#the-dtd-and-the-generated-models) for the command.

| Option | Default | What It Does |
|---|---|---|
| `--dtd` | Required | PubMed DTD to read. |
| `--out` | Required | Python module to write. |

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_pubmed.models` | View classes generated from the PubMed DTD (`pubmed_250101.py`), date base classes (`CompleteDateView`, `PartialDateView`, `DateTimeView`, `DateParts`), and `yn` for `Y`/`N` attributes. |
| `ckg_pubmed.parse` | `iter_records`, `iter_articles`, and `iter_deleted_pmids` stream records from a path, bytes, or a binary stream; `read_article_set` parses a small document whole. Paths and bytes may be gzipped; a stream must already be decompressed. |
| `ckg_pubmed.helpers` | `get_*` functions that turn a `PubmedArticle` into plain values and small dataclasses: PMID, title, abstract, journal, authors, MeSH headings, chemicals, grants, identifiers, dates. |
| `ckg_pubmed.download` | `BulkClient` (NCBI's bulk site or a mirror), `fetch_mirror` (copy or sample it locally, with NCBI-identical `index.html` pages and a `manifest.json`), `EutilsClient` and `fetch_recent` (records changed since the last update file). |
| `ckg_pubmed.sample` | `keep_pmid`: deterministic PMID-hash sampling with a salt, using `ckg_utils.sample`; `sample_stream` samples a file, deletions included. |
| `ckg_pubmed.builder` | `build` (the build described below), `local_inputs` / `remote_inputs`, `load_mesh_filter`, and the per-article mappings `article_row` and `article_triples`. |
| `ckg_pubmed.files` | `ArticleSetWriter` (reproducible `.xml.gz` output) and DOCTYPE checks that warn on an unsupported DTD. |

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
day = date(2026, 12, 20)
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

## Output Files

### The Downloaded Copy (`fetch.py`, `fetch_recent.py`)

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
| `articles.parquet` | One row per article (columns below). |
| `article_mesh.parquet` | One row per article and MeSH descriptor: `pmid`, `ui`, `major`. The `mesh` column of `articles.parquet`, unnested, for joins on the descriptor UI. |
| `latest.parquet` | The record kept for each PMID: `pmid`, `source_file`, and `position` (its place in that file). |
| `rdf/{input}.nt.gz` | Gzipped N-Triples for the articles whose newest record is in that input and that pass `--mesh-filter`. |
| `parts/` | Every record of every input, as read, and the papers each input left out. Lets a rerun skip unchanged inputs. |
| `logs/` | One log per run, `build_YYYY-MM-DD_HH-MM-SS.log`, with the papers left out because they break the DTD. |
| `build.json` | What each part was made from, and a summary of the build (below). |

The `summary` in `build.json` describes the finished files, so nothing that uses them has to read the fetch directory: `built_utc`, `mapping_version`, `articles`, `min_year`, `max_year`, `newest_source_modified`, and `sample` (`{"rate": ..., "salt": ...}`, or `null` for a full copy, or a build read from a URL without `--rate`). Times are ISO 8601 in UTC.

`articles.parquet` columns:

| Column | Type | What It Holds |
|---|---|---|
| `pmid` | `BIGINT` | The PubMed ID. |
| `pmid_version` | `SMALLINT` | The version of the record; almost always 1. |
| `year` | `SMALLINT` | The publication year, or `NULL` when the record gives none. |
| `journal_nlm_id`, `journal` | `VARCHAR` | NLM's ID for the journal, and its abbreviated title. |
| `citation_status` | `VARCHAR` | NLM's status for the record, such as `MEDLINE` or `PubMed-not-MEDLINE`. |
| `languages` | `VARCHAR[]` | Language codes, such as `eng`. |
| `publication_types` | `VARCHAR[]` | MeSH UIs of the publication types, such as `D016428` (Journal Article). |
| `mesh` | `STRUCT(ui, major)[]` | MeSH descriptor UIs, and whether each is a major topic of the paper. |
| `chemicals` | `VARCHAR[]` | MeSH UIs of the chemicals named in the record. |
| `supplementary_concepts` | `VARCHAR[]` | MeSH UIs of the supplementary concepts, such as rare diseases. |
| `grants` | `STRUCT(id, acronym, agency, country)[]` | The grants the paper lists, as written in the record. |
| `source_file` | `VARCHAR` | The input file the kept record came from. |
| `source_modified` | `TIMESTAMPTZ` | When NCBI last changed that file. |

The RDF uses public vocabularies (Dublin Core terms, FaBiO, BIBO, FOAF, schema.org, NLM's MeSH RDF) and public IRIs: articles are `https://pubmed.ncbi.nlm.nih.gov/{pmid}` and descriptors `http://id.nlm.nih.gov/mesh/{ui}`, so they link to NLM's own MeSH RDF. The field-to-term mapping is in `src/ckg_pubmed/builder/triples.py`. Abstracts are not written.

### Read the Parquet Files

Any tool that reads Parquet can open the tables. These examples use DuckDB's Python package, which is already installed:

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

To count papers under a term *and every narrower one*, join `article_mesh.parquet` on `ui` with the tree numbers the [MeSH source](../mesh/README.md) builds.

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `No baseline files among the inputs` | The directory only has update files. Fetch at least one baseline file (`--directory baseline --limit 1`). |
| A sample mismatch error from `fetch.py` or `fetch_recent.py` | The directory was made with another `--rate` or `--salt`. Use the same ones, or a new directory. |
| `HTTP request failed` or timeouts | NCBI is busy or the connection dropped. Run the same command again; it resumes. For E-utilities, an `--api-key` raises the rate limit. |
| A day over the ESearch limit | More than 10,000 records changed that day. Wait for that day's update file and use `fetch.py`. |
| An unsupported DTD warning | NLM changed the DTD. The build may still work; see [Development](#development) to add the new one. |
| `BrokenProcessPool` when calling `build` from Python | Add the `if __name__ == "__main__":` guard (see [Run a Build from Code](#run-a-build-from-code)). |
| `Address already in use` from `serve.py` | Another program is using the port. Stop it, or choose another with `--port`. |

## Development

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
│   ├── parse/                   # stream records from files, bytes, or streams
│   ├── helpers/                 # plain Python values from an article
│   ├── download/                # bulk site, E-utilities, local mirrors
│   ├── sample/                  # deterministic PMID sampling
│   ├── builder/                 # the build: Parquet rows and RDF triples
│   └── files/                   # writing PubMed XML, DTD checks
└── tests/ckg_pubmed/            # mirrors src/, plus fixtures/
```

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
