# ckg_mesh

The MeSH source. It downloads NLM's MeSH descriptor file and turns branches of the MeSH tree, such as "everything under C04 Neoplasms", into the list of descriptor UIs that `ckg_pubmed`'s `build.py --mesh-filter` reads, and writes the descriptors and tree as Parquet files. The package stops at these files: loading them into a database such as DuckDB is done outside the source. Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`.

| Module | What It Provides |
|---|---|
| `ckg_mesh.models` | `Descriptor`: UI, preferred name, tree numbers, `DescriptorClass`. |
| `ckg_mesh.parse` | `iter_descriptors` streams descriptors from `desc{year}.xml` or `.gz` (a path, bytes or stream); `read_descriptors` returns them as `{ui: Descriptor}`. |
| `ckg_mesh.tree` | `resolve_roots` (tree number, category letter or descriptor UI to tree numbers), `descriptors_under`, `is_under`, `parent`. |
| `ckg_mesh.filters` | `write_mesh_filter`: one UI per line with the name as a `#` comment, written atomically. |
| `ckg_mesh.download` | `MeshClient` (NLM's `MESH_FILES` or a mirror) and `fetch_descriptors`. |
| `ckg_mesh.builder` | `build`: Parquet files of descriptors and tree numbers, and a `build.json` summary, each written atomically. |

## Getting the Data

```bash
# The newest MeSH year NLM lists, to data/mesh/raw/xmlmesh/desc2027.gz.
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw

# A given year; --overwrite to pick up NLM's weekday refresh of the file.
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026

# Serve it at NLM's URL paths (http://127.0.0.1:8001/projects/mesh/MESH_FILES/).
uv run sources/mesh/scripts/serve.py --root data/mesh/raw
```

- **Source.** `https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc{year}.gz`. From about November the next MeSH year sits beside the current one; without `--year` the newest listed is fetched. Pick the year whose vocabulary matches the PubMed records you build from (MEDLINE moves to the new MeSH year around the turn of the year).
- **No checksums.** NLM publishes none for these files, so a download is kept only if it is gzip, decompresses to the end (gzip's CRC catches truncation) and holds a `DescriptorRecordSet`. A web page sent in its place is an error, not a saved file.
- **`.xml` fallback.** NLM can list a file before serving it: in December 2026 `desc2027.gz` and `.zip` were listed but redirected to a "URL Not Found" page, and only the 314 MB `desc2027.xml` was served (`desc2026.gz` was 17 MB). When the `.gz` is not served, `fetch.py` downloads the `.xml` and gzips it on the way to disk, so the local file is `desc{year}.gz` either way.
- **Past years.** Once a year leaves `MESH_FILES`, NLM keeps its files in a folder named for the year beside it, such as `https://nlmpubs.nlm.nih.gov/projects/mesh/2026/xmlmesh/desc2026.gz`: in December 2026 `MESH_FILES` had only 2027. When neither the `.gz` nor the `.xml` is in `MESH_FILES`, `fetch.py` tries that folder (`MeshClient.archive_url`), so `--year 2026` keeps working after 2027 arrives.

`serve.py` takes these options:

| Option | Default | What It Does |
|---|---|---|
| `--root` | Required | Local MeSH directory to serve, as given to `fetch.py --out`. |
| `--host` | `127.0.0.1` | Interface to bind; `0.0.0.0` lets other machines connect. |
| `--port` | `8001` | Port to bind. |

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

## Making a Filter File

```bash
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2027.gz \
	--root C04 --out data/mesh/build2027/neoplasms.txt

uv run sources/pubmed/scripts/build.py --in data/pubmed/sample10 --out data/pubmed/build10 \
	--mesh-filter data/mesh/build2027/neoplasms.txt
```

- **Roots.** `--root` takes a tree number (`C04`, `C04.588.180`), a category letter (`C`) or a descriptor UI (`D009369`, meaning all of its tree numbers). Repeat it for a union. A root that is not in the file is an error, so a typo never silently gives an empty or partial list.
- **What is under a root.** A descriptor is kept when any of its tree numbers is the root or below it (`C04.557` is under `C04`; `C040` would not be). Descriptors sit in several places in the tree: *Lung Neoplasms* is in C04 and C08, and is kept for C04.
- **Output.** UIs sorted, one per line, each followed by `# <name>`, under a `#` header naming the roots, the input file and the counts. `load_mesh_filter` reads it; a test checks that.

## Building the Parquet Files

```bash
uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2027.gz \
	--out data/mesh/build2027
```

`build.py` writes the descriptor file out as Parquet. The files hold MeSH data only, keyed by descriptor UI, so they join to any source that keeps MeSH UIs (the `ui` in the `mesh` column of PubMed's `articles.parquet`).

| Path | One Row Per | Columns |
|---|---|---|
| `descriptors.parquet` | Descriptor | `ui`, `name`, `descriptor_class` (`1` topical, `2` publication type, `3` check tag, `4` geographic); sorted by `ui` |
| `tree_numbers.parquet` | Descriptor and tree number | `ui`, `tree_number`, `parent` (`null` at the top); sorted by `tree_number` |
| `build.json` | Build (one `summary`) | `built_utc`, `source_file`, `mesh_year`, `descriptors`, `tree_numbers` |

- **Under a branch.** Everything under C04 is `tree_number = 'C04' OR tree_number LIKE 'C04.%'`, the same rule as `expand.py`. A descriptor in several places has a row for each.
- **Year.** `mesh_year` comes from the file name (`desc2027.gz` gives 2027), and is `null` for a file named otherwise.
- **Atomic.** The whole descriptor file is read before anything is written, so a file that does not parse leaves the output directory as it was. Each file is written to a temporary name and moved into place, and `build.json` is written last.

## Tests

```bash
uv run pytest sources/mesh
```

`tests/ckg_mesh/fixtures/desc_sample.xml` is a small synthetic file in the descriptor format: nine records modelled on real ones (UIs and names are real; tree numbers and nested elements are trimmed), with concept, term and see-related names nested inside records, as in the real file.
