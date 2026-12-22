# Setting Up MeSH

[MeSH (Medical Subject Headings)](https://www.nlm.nih.gov/mesh/meshhome.html) is the National Library of Medicine's vocabulary for indexing biomedical papers. Every [PubMed](https://pubmed.ncbi.nlm.nih.gov/) article lists the MeSH descriptors it is indexed with, and the descriptors sit in a [tree](https://www.nlm.nih.gov/mesh/intro_trees.html): [*Lung Neoplasms*](https://meshb.nlm.nih.gov/record/ui?ui=D008175) ([D008175](https://id.nlm.nih.gov/mesh/D008175.html)) is under *Neoplasms by Site*, which is under [*Neoplasms*](https://meshb.nlm.nih.gov/record/ui?ui=D009369) ([D009369](https://id.nlm.nih.gov/mesh/D009369.html), tree number [C04](https://id.nlm.nih.gov/mesh/C04)).

Each descriptor has two kinds of ID:

- Its **unique ID** (UI), such as D008175, names the descriptor itself. It never changes, and it is what PubMed records list.
- Its **tree numbers**, such as [C04.588.894.797.520](https://id.nlm.nih.gov/mesh/C04.588.894.797.520), say where it sits in the tree. They can change from one MeSH year to the next, and a descriptor can have several: *Lung Neoplasms* is also [C08.381.540](https://id.nlm.nih.gov/mesh/C08.381.540) and [C08.785.520](https://id.nlm.nih.gov/mesh/C08.785.520), under [*Respiratory Tract Diseases*](https://meshb.nlm.nih.gov/record/ui?ui=D012140).

The filter file this guide makes turns a place in the tree, "C04 and everything below it", into the list of UIs that papers are indexed with.

The [MeSH Browser](https://meshb.nlm.nih.gov/) shows any descriptor's names and places in the tree, for the newest MeSH year; [the previous year's browser](https://meshb-prev.nlm.nih.gov/) shows the one before. The project uses MeSH for two things:

- **A filter file** of every descriptor under C04 Neoplasms. The PubMed build uses it to keep only cancer papers in its RDF.
- **A DuckDB file** of descriptor names and tree numbers. The webapp uses it to search terms, to count papers under a term, to draw the Tree page and the cancer map, and to trace NIH's dollars to cancer terms.

This guide takes you from nothing to both files. Do it before [Setting Up PubMed](pubmed.md), which needs the filter file.

## What You End Up With

| Path | What It Holds | Used By |
|---|---|---|
| `data/mesh/raw/xmlmesh/desc2026.gz` | NLM's Descriptor File, as Downloaded | The steps below |
| `data/mesh/build2026/` | Parquet Files and `build.json` | The DuckDB step below |
| `data/mesh/build2026/neoplasms.txt` | Descriptor UIs Under C04 Neoplasms | PubMed's `build.py --mesh-filter` |
| `data/mesh/build2026/mesh.duckdb` | The `descriptors`, `tree_numbers`, and `database_info` Tables | The webapp's `[stores.mesh]` |

Every command runs from the repository root. `data/` is git-ignored, and every script takes its paths as arguments, so you can put the files anywhere; these are the paths the other guides and the webapp's example configs expect.

The commands are written for macOS and Linux. In PowerShell on Windows, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line.

## 1. Download the Descriptor File

```bash
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026
```

This writes `data/mesh/raw/xmlmesh/desc2026.gz`. Running it again does nothing if the file is already there; add `--overwrite` to fetch NLM's latest refresh of it.

- **Which year.** Choose the MeSH year that matches the PubMed records you will build, so the descriptor UIs in the papers are in your tree. The current PubMed baseline is 2026 (files `pubmed26n…`), indexed with MeSH 2026. When NLM publishes the 2027 baseline (`pubmed27n…`), move both to 2027 together. Without `--year`, `fetch.py` gets the newest year NLM lists, which from about November is next year's, so always give `--year`.
- **File size.** `desc2026.gz` is about 17 MB. NLM sometimes lists a year's `.gz` before serving it, as with 2027 in December 2026; `fetch.py` then downloads the plain `.xml` (about 315 MB) and gzips it on the way to disk, so the local file is `desc{year}.gz` either way. When a new MeSH year comes out, NLM moves the old year's files to a folder named for that year, as it had done with 2026 by December 2026. `fetch.py` looks there too, so `--year 2026` keeps working.
- **Offline.** `uv run sources/mesh/scripts/serve.py --root data/mesh/raw` serves a downloaded copy at `http://127.0.0.1:8001/projects/mesh/MESH_FILES/`, with the same paths as NLM, until you press Ctrl+C. Give that address to `fetch.py --base-url` to copy from it. By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

If you use another year, replace `2026` in every command and path in this guide, and in the MeSH paths in [Setting Up PubMed](pubmed.md). For the website, copy one of the configs in [`website/backend/examples/`](../../website/backend/examples/) to `website/backend/webapp.toml`, change the MeSH path there, and start the server with that config (see [Configuring the API](website.md#configuring-the-api)).

## 2. Build the Parquet Files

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

## 3. Make the Neoplasms Filter File

```bash
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --out data/mesh/build2026/neoplasms.txt
```

This writes `neoplasms.txt` next to the Parquet files: every descriptor under C04 Neoplasms, sorted, one UI per line with its name as a comment, under a header that names the root and the input file. For MeSH 2026 it lists 703 descriptors:

```text
# MeSH descriptors under C04 (Neoplasms)
# From desc2026.gz: ...
...
D008175  # Lung Neoplasms
D009369  # Neoplasms
...
```

A descriptor counts when any of its tree numbers is C04 or below it, so *Lung Neoplasms*, which is also in C08 Respiratory Tract Diseases, is included. `--root` can be repeated, and also takes a deeper tree number such as `C04.588.894` or a descriptor UI such as `D009369`; a root that is not in the file is an error.

[Setting Up PubMed](pubmed.md) passes this file to `build.py --mesh-filter`. The DuckDB step below loads only the Parquet files, so it leaves this file out.

## 4. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2026 \
	--out data/mesh/build2026/mesh.duckdb --overwrite
```

Each Parquet file becomes a table named after it, and the `summary` in `build.json` becomes a one-row `database_info` table, so the database has `descriptors`, `tree_numbers`, and `database_info`. The database goes in the build directory with the files it was made from; `load.py` reads only `*.parquet`, so it never loads the database or `neoplasms.txt` as a table. The tables are copies, so rebuilding the Parquet files does not change the database until you load it again; `--overwrite` replaces the old one.

## 5. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/mesh/build2026/mesh.duckdb', read_only=True)
print(db.sql('SELECT mesh_year, descriptors, tree_numbers FROM database_info'))
print(db.sql('SELECT ui, name FROM tree_numbers JOIN descriptors USING (ui) WHERE tree_number = ?', params=['C04']))
"
```

The first table shows MeSH year 2026 with 31,110 descriptors and 65,360 tree numbers, and the second shows D009369 Neoplasms. The numbers can differ a little if NLM has refreshed the file since December 2026.

## Summary

Every step above, in order, from the repository root. Each command can be run again: `fetch.py` skips a file it already has, `build.py` and `expand.py` replace their outputs, and `load.py` has `--overwrite`. The last command is the check from step 5.

```bash
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--out data/mesh/build2026
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2026.gz \
	--root C04 --out data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2026 \
	--out data/mesh/build2026/mesh.duckdb --overwrite
uv run python -c "
import duckdb
db = duckdb.connect('data/mesh/build2026/mesh.duckdb', read_only=True)
print(db.sql('SELECT mesh_year, descriptors, tree_numbers FROM database_info'))
print(db.sql('SELECT ui, name FROM tree_numbers JOIN descriptors USING (ui) WHERE tree_number = ?', params=['C04']))
"
```

## Troubleshooting

- **`fetch.py` fails or saves nothing.** A download is kept only if it is gzip, decompresses to the end, and holds a `DescriptorRecordSet`, so a truncated file or an error page is refused rather than saved. Run it again; if NLM is down, try later or copy the file from a machine that has it, through `serve.py`.
- **`expand.py` says a root is not in the file.** Check the tree number or UI for a typo; tree numbers change between MeSH years, so a deep one may not exist in the year you downloaded.
- **`load.py` says the output exists.** Add `--overwrite` to replace it.
