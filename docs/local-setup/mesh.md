# Setting Up MeSH

[MeSH (Medical Subject Headings)](https://www.nlm.nih.gov/mesh/meshhome.html) is the National Library of Medicine's vocabulary for indexing biomedical papers. Every [PubMed](https://pubmed.ncbi.nlm.nih.gov/) article lists the MeSH descriptors it is indexed with, and the descriptors sit in a [tree](https://www.nlm.nih.gov/mesh/intro_trees.html): [*Lung Neoplasms*](https://meshb.nlm.nih.gov/record/ui?ui=D008175) ([D008175](https://id.nlm.nih.gov/mesh/D008175.html)) is under *Neoplasms by Site*, which is under [*Neoplasms*](https://meshb.nlm.nih.gov/record/ui?ui=D009369) ([D009369](https://id.nlm.nih.gov/mesh/D009369.html), tree number [C04](https://id.nlm.nih.gov/mesh/C04)).

Each descriptor has two kinds of ID:

- Its **unique ID** (UI), such as D008175, names the descriptor itself. It never changes, and it is what PubMed records list.
- Its **tree numbers**, such as [C04.588.894.797.520](https://id.nlm.nih.gov/mesh/C04.588.894.797.520), say where it sits in the tree. They can change from one MeSH year to the next, and a descriptor can have several: *Lung Neoplasms* is also [C08.381.540](https://id.nlm.nih.gov/mesh/C08.381.540) and [C08.785.520](https://id.nlm.nih.gov/mesh/C08.785.520), under [*Respiratory Tract Diseases*](https://meshb.nlm.nih.gov/record/ui?ui=D012140).

The [MeSH Browser](https://meshb.nlm.nih.gov/) shows any descriptor's names and places in the tree, for the newest MeSH year; [the previous year's browser](https://meshb-prev.nlm.nih.gov/) shows the one before.

This guide makes two things from MeSH:

- **A DuckDB file** of descriptor names and tree numbers.
- **A filter file** of every descriptor under C04 Neoplasms. It turns a place in the tree, "C04 and everything below it", into the list of UIs that papers are indexed with, which is how the PubMed build picks out cancer papers.

See [`sources/mesh/README.md`](../../sources/mesh/README.md) for every option and every column.

## Before You Start

- **Other guides.** This one comes first. [Setting Up PubMed](pubmed.md) needs its filter file.
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). Nothing else.
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).
- **Time and space.** It takes a minute or two and uses about 20 MB of disk.

## What You End Up With

| Path | What It Holds | Used By |
|---|---|---|
| `data/mesh/raw/xmlmesh/desc2026.gz` | NLM's Descriptor File, as Downloaded | The steps below |
| `data/mesh/build2026/*.parquet` and `build.json` | The Descriptors, the Tree Numbers, and a Record of the Build | The DuckDB step |
| `data/mesh/build2026/neoplasms.txt` | Descriptor UIs Under C04 Neoplasms | The PubMed build |
| `data/mesh/build2026/mesh.duckdb` | The `descriptors`, `tree_numbers`, and `database_info` Tables | The website's config files |

`data/` is git-ignored, and every script takes its paths as arguments, so you can put the files anywhere. These are the paths the other guides and the website's example configs expect.

## Building MeSH

### 1. Download the Descriptor File

```bash
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026
```

This downloads about 17 MB to `data/mesh/raw/xmlmesh/desc2026.gz`. Running it again does nothing if the file is already there; add `--overwrite` to fetch NLM's latest refresh of it.

The year has to match the PubMed records you will build, so that the descriptor UIs in the papers are in your tree. The current PubMed baseline is 2026 (files `pubmed26n…`), indexed with MeSH 2026. Always give `--year`: without it, `fetch.py` gets the newest year NLM lists, which from about November is next year's.

### 2. Build the Parquet Files

```bash
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--out data/mesh/build2026
```

This writes three files to `data/mesh/build2026/`:

| File | One Row Per | Columns |
|---|---|---|
| `descriptors.parquet` | Descriptor | `ui`, `name`, `descriptor_class` |
| `tree_numbers.parquet` | Descriptor and Tree Number | `ui`, `tree_number`, `parent` |
| `build.json` | Build | `built_utc`, `source_file`, `mesh_year`, `descriptors`, `tree_numbers` (under `summary`) |

### 3. Make the Neoplasms Filter File

```bash
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --out data/mesh/build2026/neoplasms.txt
```

This writes every descriptor under C04 Neoplasms, sorted, one UI per line with its name as a comment, under a header that names the root and the input file. For MeSH 2026 it lists 703 descriptors:

```text
# MeSH descriptors under C04 (Neoplasms)
# From desc2026.gz: ...
...
D008175  # Lung Neoplasms
D009369  # Neoplasms
...
```

A descriptor counts when any of its tree numbers is C04 or below it, so *Lung Neoplasms*, which is also in C08 Respiratory Tract Diseases, is included.

### 4. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2026 \
	--out data/mesh/build2026/mesh.duckdb --overwrite
```

Each Parquet file becomes a table named after it, and the `summary` in `build.json` becomes a one-row `database_info` table. The filter file is not loaded. The tables are copies, so after rebuilding the Parquet files, run this again; `--overwrite` replaces the old database.

### 5. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/mesh/build2026/mesh.duckdb', read_only=True)
print(db.sql('SELECT mesh_year, descriptors, tree_numbers FROM database_info'))
print(db.sql('SELECT ui, name FROM tree_numbers JOIN descriptors USING (ui) WHERE tree_number = ?', params=['C04']))
"
```

The first table shows MeSH year 2026 with 31,110 descriptors and 65,360 tree numbers, and the second shows D009369 Neoplasms. The numbers can differ a little if NLM has refreshed the file since December 2026.

### Summary

Every step above, in order. Each command can be run again.

```bash
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--out data/mesh/build2026
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --out data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2026 \
	--out data/mesh/build2026/mesh.duckdb --overwrite
```

The check:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/mesh/build2026/mesh.duckdb', read_only=True)
print(db.sql('SELECT mesh_year, descriptors, tree_numbers FROM database_info'))
print(db.sql('SELECT ui, name FROM tree_numbers JOIN descriptors USING (ui) WHERE tree_number = ?', params=['C04']))
"
```

## Other Options

### Use Another MeSH Year

When NLM publishes the 2027 PubMed baseline (`pubmed27n…`), move MeSH and PubMed to 2027 together:

1. Replace `2026` in every command and path in this guide, and in the MeSH paths in [Setting Up PubMed](pubmed.md).
2. Copy one of the configs in [`website/backend/examples/`](../../website/backend/examples/) to `website/backend/webapp.toml` and change the MeSH path there.
3. Start the website with that config (see [Configuring the API](website.md#configuring-the-api)).

Old years keep working. When a new MeSH year comes out, NLM moves the old year's files to a folder named for that year, and `fetch.py` looks there too.

### Make a List for Another Part of the Tree

`expand.py --root` also takes a deeper tree number, such as `C04.588.894`, or a descriptor UI, such as `D009369`, and can be repeated.

### Serve the File as a Mirror

```bash
uv run sources/mesh/scripts/serve.py --root data/mesh/raw
```

This serves the downloaded copy at `http://127.0.0.1:8001/projects/mesh/MESH_FILES/`, with the same paths as NLM, until you press Ctrl+C. Give that address to `fetch.py --base-url` to copy from it.

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

## Running the Commands on Windows

In PowerShell, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| `fetch.py` fails or saves nothing. | The download was cut short, or NLM sent an error page, which `fetch.py` refuses to save. Run it again. If NLM is down, try later. |
| `fetch.py` downloads about 315 MB. | NLM lists next year's `.gz` before serving it, so `fetch.py` downloads the plain `.xml` and gzips it. The local file is the same. If you did not want next year's file, add `--year 2026`. |
| `expand.py` says a root is not in the file. | Check the tree number or UI for a typo. Tree numbers change between MeSH years, so a deep one may not exist in the year you downloaded. |
| `load.py` says the output exists. | Add `--overwrite` to replace it. |
| `serve.py` says the address is in use. | Another program has port 8001. Stop it, or add `--port 8004`. |

See [Troubleshooting](../../sources/mesh/README.md#troubleshooting) in the source's README for the rest.
