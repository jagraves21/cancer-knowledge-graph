# ckg_mesh

The MeSH source. MeSH (Medical Subject Headings) is the vocabulary the U.S. National Library of Medicine (NLM) uses to index biomedical papers: about 31,000 *descriptors*, such as *Lung Neoplasms*, arranged in a tree from broad to narrow. This package helps you get that vocabulary and gives it to you as:

- NLM's own descriptor file, checked and kept as NLM published it;
- two **Parquet tables**, one of descriptors and one of their places in the tree;
- **term lists**: plain text files of every descriptor under a branch of the tree, such as everything under C04 Neoplasms;
- plain **Python objects**, one per descriptor.

Native IDs are kept: the descriptor UI (such as `D009369`) and the tree number (such as `C04`). The outputs therefore join to any other data that keeps MeSH UIs, such as PubMed's.

Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`.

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

From the repository root, after `uv sync --all-packages`. This downloads about 17 MB and takes under a minute.

```bash
# 1. Download the 2026 descriptor file:
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026

# 2. Build the Parquet tables:
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2026.gz --out data/mesh/build2026
```

The tables are now in `data/mesh/build2026/`. See [Output Files](#output-files) for what they hold.

## Ways to Access the Data

| What You Want | How to Get It |
|---|---|
| Everything | [`fetch.py`](#fetchpy-download-the-descriptor-file) downloads one year's whole vocabulary. It is small, so there is no sampling. |
| One Branch of the Tree | [`expand.py`](#expandpy-list-the-descriptors-under-a-branch) writes the descriptors under one or more branches to a text file. |
| A Certain Year | `fetch.py --year 2026`. |
| The Newest Records | `fetch.py` without `--year` gets the newest year NLM lists. Add `--overwrite` to pick up NLM's weekday refresh of a file you already have. |
| An Offline Copy | `fetch.py` keeps one, and [`serve.py`](#servepy-serve-a-local-copy-at-nlms-url-paths) serves it at NLM's URL paths, so other tools can use it in place of NLM's site. |
| Ready-Made Parquet Files | [`build.py`](#buildpy-the-parquet-tables) writes them, and [Read the Parquet Files](#read-the-parquet-files) shows how to use them. |
| Records Straight into Python | [`read_descriptors`](#read-descriptors-from-a-file) reads the downloaded file without a build. |

## About the Data

- **One file per year.** NLM publishes each MeSH year as one XML file of every descriptor, `desc{year}.gz`, at `https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/`. It refreshes the current year's file on weekdays.
- **Two years at once.** From about November the next MeSH year sits beside the current one. PubMed's records move to the new year around the turn of the year, so pick the year that matches the records you use it with.
- **Past years.** Once a year leaves `MESH_FILES`, NLM keeps its files in a folder named for the year, such as `https://nlmpubs.nlm.nih.gov/projects/mesh/2026/xmlmesh/desc2026.gz`. In December 2026 `MESH_FILES` had only 2027. `fetch.py` looks in that folder when `MESH_FILES` does not have the year.
- **Files listed before they are served.** In December 2026 `desc2027.gz` was listed but redirected to a "URL Not Found" page, and only the 314 MB `desc2027.xml` was served. When the `.gz` is not served, `fetch.py` downloads the `.xml` and gzips it on the way to disk, so the local file is `desc{year}.gz` either way.
- **No checksums.** NLM publishes none for these files, so a download is kept only if it is gzip, decompresses to the end (gzip's own check catches truncation), and holds a `DescriptorRecordSet`. A web page sent in its place is an error, not a saved file.
- **The tree.** A tree number spells out a path: `C04.588` is under `C04`, which is in category `C` (Diseases). A descriptor can sit in several places, and has a tree number for each: *Lung Neoplasms* is in both C04 (Neoplasms) and C08 (Respiratory Tract Diseases). A few descriptors, such as *Male* and *Female*, have none.
- **What is read.** Each descriptor's UI, name, class, the year it joined MeSH, and tree numbers. The scope notes, entry terms, and other details stay in the XML file. NLM's separate files of qualifiers and supplementary concepts are not downloaded.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-download-the-descriptor-file) | Downloads one year's descriptor file. |
| [`serve.py`](#servepy-serve-a-local-copy-at-nlms-url-paths) | Serves a local copy at NLM's URL paths. |
| [`build.py`](#buildpy-the-parquet-tables) | Writes the Parquet tables. |
| [`expand.py`](#expandpy-list-the-descriptors-under-a-branch) | Lists the descriptors under a branch of the tree. |

### `fetch.py`: Download the Descriptor File

Downloads one year's descriptor file to `xmlmesh/desc{year}.gz` in a local directory, and checks it before keeping it. A file that is already there is not downloaded again unless you ask.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local directory standing for NLM's `MESH_FILES`. |
| `--base-url` | NLM | `MESH_FILES` root to copy from, such as a mirror started by `serve.py`. |
| `--year` | Newest Listed | MeSH year to download. |
| `--overwrite` | Off | Download again even if the file is present. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# The newest year NLM lists:
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw

# A given year, downloaded again to pick up NLM's latest changes:
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026 --overwrite
```

### `serve.py`: Serve a Local Copy at NLM's URL Paths

Serves a directory filled by `fetch.py` at `http://127.0.0.1:8001/projects/mesh/MESH_FILES/`, the same paths as NLM. Anything that takes a base URL can then use it.

| Option | Default | What It Does |
|---|---|---|
| `--root` | Required | Local MeSH directory to serve, as given to `fetch.py --out`. |
| `--host` | `127.0.0.1` | Interface to bind; `0.0.0.0` lets other machines connect. |
| `--port` | `8001` | Port to bind. |

```bash
# Serve the local copy...
uv run sources/mesh/scripts/serve.py --root data/mesh/raw

# ...and, in another terminal, fetch from it instead of NLM.
uv run sources/mesh/scripts/fetch.py --out data/mesh/copy --year 2026 \
	--base-url http://127.0.0.1:8001/projects/mesh/MESH_FILES/
```

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

### `build.py`: The Parquet Tables

Reads a descriptor file and writes `descriptors.parquet`, `tree_numbers.parquet`, and `build.json` (see [Output Files](#output-files)).

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | MeSH descriptor file, `desc{year}.gz` or `.xml`. |
| `--out` | Required | Output directory. |

```bash
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2026.gz --out data/mesh/build2026
```

The whole descriptor file is read before anything is written, so a file that does not parse leaves the output directory as it was. Each file is written to a temporary name and moved into place, and `build.json` is written last.

### `expand.py`: List the Descriptors Under a Branch

Writes every descriptor under one or more branches of the tree to a text file, one UI per line. Use it to pick out papers on a subject: the PubMed source's `build.py --mesh-filter` reads this file, and so can anything that reads plain text.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | MeSH descriptor file, `desc{year}.gz` or `.xml`. |
| `--root` | Required | Tree number (`C04`, `C04.588.180`), category letter (`C`), or descriptor UI (`D009369`, meaning all of its tree numbers); repeat for several. |
| `--out` | Required | Text file to write. |

```bash
# Everything under C04 Neoplasms:
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --out data/mesh/build2026/neoplasms.txt

# Two branches in one list, one by tree number and one by UI (Lung Diseases):
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --root D008171 --out data/mesh/build2026/neoplasms-lung.txt
```

- A descriptor is listed when any of its tree numbers is the root or below it. *Lung Neoplasms* is in C04 and C08, so it is listed for either.
- A root that is not in the file is an error, so a typo never gives an empty or partial list.

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_mesh.models` | `Descriptor`: UI, preferred name, tree numbers, class, and the year it joined MeSH. |
| `ckg_mesh.parse` | `iter_descriptors` streams descriptors from a path, bytes, or a binary stream, gzipped or not; `read_descriptors` returns them as `{ui: Descriptor}`. |
| `ckg_mesh.tree` | `resolve_roots` (a tree number, category letter, or descriptor UI to tree numbers), `descriptors_under`, `is_under`, and `parent`. |
| `ckg_mesh.filters` | `write_mesh_filter`: writes a term list, one UI per line with the name as a `#` comment. |
| `ckg_mesh.download` | `MeshClient` (NLM's `MESH_FILES` or a mirror) and `fetch_descriptors`. |
| `ckg_mesh.builder` | `build`: a descriptor file into Parquet tables and `build.json`. |

### Read Descriptors from a File

```python
from ckg_mesh.parse import read_descriptors

descriptors = read_descriptors("data/mesh/raw/xmlmesh/desc2026.gz")

lung = descriptors["D008175"]
print(lung.name)            # "Lung Neoplasms"
print(lung.tree_numbers)    # one for each place in the tree
```

`read_descriptors` holds them all in memory. To go through them one at a time, use `iter_descriptors`.

### Find Everything Under a Branch

```python
from ckg_mesh.parse import read_descriptors
from ckg_mesh.tree import descriptors_under, parent, resolve_roots

descriptors = read_descriptors("data/mesh/raw/xmlmesh/desc2026.gz")

roots = resolve_roots(descriptors, ["C04"])        # also takes "C" or "D009369"
neoplasms = descriptors_under(descriptors, roots)
print(len(neoplasms), "descriptors under", roots[0].label)

parent("C04.588")                                  # "C04"
```

### Write a Term List

```python
from ckg_mesh.filters import write_mesh_filter
from ckg_mesh.parse import iter_descriptors

# Every descriptor with "Carcinoma" in its name:
found = [d for d in iter_descriptors("data/mesh/raw/xmlmesh/desc2026.gz") if "Carcinoma" in d.name]
write_mesh_filter("data/mesh/carcinomas.txt", found, header=["Names with Carcinoma"])
```

### Download a Descriptor File

```python
from ckg_mesh.download import MeshClient, fetch_descriptors

client = MeshClient()       # or MeshClient("http://127.0.0.1:8001/projects/mesh/MESH_FILES/")
print(client.list_years())  # the years listed now

year, path = fetch_descriptors(client, "data/mesh/raw", year=2026)
print(year, path)
```

### Run a Build from Code

```python
from ckg_mesh.builder import build

result = build("data/mesh/raw/xmlmesh/desc2026.gz", "data/mesh/build2026")
print(result.descriptors, "descriptors,", result.tree_numbers, "tree numbers")
```

## Output Files

### The Downloaded Copy (`fetch.py`)

```text
data/mesh/raw/
└── xmlmesh/
    └── desc2026.gz              # one file per MeSH year fetched
```

The layout is the same as NLM's `MESH_FILES`, so `serve.py` can stand in for it.

### The Build Directory (`build.py`)

| Path | What It Holds |
|---|---|
| `descriptors.parquet` | One row per descriptor, sorted by `ui`. |
| `tree_numbers.parquet` | One row per descriptor and tree number, sorted by `tree_number`. A descriptor in several places has a row for each. |
| `build.json` | A `summary` of the build: `built_utc`, `source_file`, `mesh_year`, `descriptors`, and `tree_numbers` (the last two are row counts). |

`descriptors.parquet` columns:

| Column | Type | What It Holds |
|---|---|---|
| `ui` | `VARCHAR` | The descriptor's UI, such as `D009369`. |
| `name` | `VARCHAR` | Its preferred name, such as `Neoplasms`. |
| `descriptor_class` | `VARCHAR` | `1` topical, `2` publication type, `3` check tag, or `4` geographic. |
| `year_introduced` | `SMALLINT` | The year it joined MeSH, such as 2014 for *Triple Negative Breast Neoplasms*; `NULL` when the record has no `DateIntroduced`. |

`tree_numbers.parquet` columns:

| Column | Type | What It Holds |
|---|---|---|
| `ui` | `VARCHAR` | The descriptor's UI. |
| `tree_number` | `VARCHAR` | One of its tree numbers, such as `C04.588`. |
| `parent` | `VARCHAR` | The tree number one step up, such as `C04`; `NULL` at the top. |

`mesh_year` comes from the file name (`desc2026.gz` gives 2026), and is `null` for a file named otherwise.

### The Term List (`expand.py`)

One UI per line, sorted, each followed by `#` and the descriptor's name. `#` lines at the top name the roots, the input file, and the counts.

### Read the Parquet Files

Any tool that reads Parquet can open the tables. This example uses DuckDB's Python package, which is already installed:

```python
import duckdb

# Everything under C04 Neoplasms, the same rule as expand.py:
duckdb.sql("""
	SELECT DISTINCT d.ui, d.name
	FROM 'data/mesh/build2026/tree_numbers.parquet' AS t
	JOIN 'data/mesh/build2026/descriptors.parquet' AS d USING (ui)
	WHERE t.tree_number = 'C04' OR t.tree_number LIKE 'C04.%'
	ORDER BY d.name
""").show()

# The terms one step below Neoplasms:
duckdb.sql("""
	SELECT t.tree_number, d.name
	FROM 'data/mesh/build2026/tree_numbers.parquet' AS t
	JOIN 'data/mesh/build2026/descriptors.parquet' AS d USING (ui)
	WHERE t.parent = 'C04'
	ORDER BY t.tree_number
""").show()
```

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP request failed` or timeouts | NLM is busy or the connection dropped. Run the same command again. |
| `No desc{year}.gz files listed at` an address | `--base-url` does not point at a `MESH_FILES` directory, or the mirror has no files. Check the address. |
| `did not send a gzip file` or `does not hold a MeSH DescriptorRecordSet` | The site sent a web page instead of the file, or the year does not exist. Check `--year`, or run the command again later. |
| `is truncated or corrupt` | The download was cut short. Run the command again. |
| `Invalid MeSH XML in` a file | The input is damaged or is not a descriptor file. Fetch it again with `--overwrite`. |
| `No descriptor has tree number`, `No tree numbers in category`, or `No descriptor with UI` from `expand.py` | The root is not in this MeSH year. Check it in NLM's [MeSH Browser](https://meshb.nlm.nih.gov/); tree numbers can change from year to year, but UIs rarely do. |
| `has no tree numbers` from `expand.py` | That descriptor is not in the tree, so nothing is under it. |
| `Address already in use` from `serve.py` | Another program is using the port. Stop it, or choose another with `--port`. |

## Development

```text
sources/mesh/
├── README.md
├── pyproject.toml
├── scripts/                     # command-line entry points (see Scripts)
│   ├── fetch.py                 # download the descriptor file
│   ├── serve.py                 # serve a local copy at NLM's URL paths
│   ├── build.py                 # Parquet tables of descriptors and tree numbers
│   └── expand.py                # list the descriptors under a branch
├── src/ckg_mesh/
│   ├── models.py                # the Descriptor dataclass
│   ├── parse/                   # stream descriptors from the XML
│   ├── tree/                    # tree numbers and branches
│   ├── filters.py               # writing term lists
│   ├── download/                # NLM client, checks on downloads
│   └── builder/                 # the build: Parquet tables
└── tests/ckg_mesh/              # mirrors src/, plus fixtures/
```

### Tests

```bash
uv run pytest sources/mesh
```

`tests/ckg_mesh/fixtures/desc_sample.xml` is a small synthetic file in the descriptor format: nine records modeled on real ones (UIs and names are real; tree numbers and nested elements are trimmed), with concept, term, and see-related names nested inside records, as in the real file.
