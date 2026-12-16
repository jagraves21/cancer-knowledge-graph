# ckg_mesh

The MeSH source. It downloads NLM's MeSH descriptor file and turns
branches of the MeSH tree, such as "everything under C04 Neoplasms",
into the list of descriptor UIs that `ckg_pubmed`'s `build.py
--mesh-filter` reads. Runtime dependencies: `ckg_utils`, `tqdm`.

| Module | What it provides |
|---|---|
| `ckg_mesh.models` | `Descriptor`: UI, preferred name, tree numbers, `DescriptorClass`. |
| `ckg_mesh.parse` | `iter_descriptors` streams descriptors from `desc{year}.xml` or `.gz` (a path, bytes or stream); `read_descriptors` returns them as `{ui: Descriptor}`. |
| `ckg_mesh.tree` | `resolve_roots` (tree number, category letter or descriptor UI to tree numbers), `descriptors_under`, `is_under`, `parent`. |
| `ckg_mesh.filters` | `write_mesh_filter`: one UI per line with the name as a `#` comment, written atomically. |
| `ckg_mesh.download` | `MeshClient` (NLM's `MESH_FILES` or a mirror) and `fetch_descriptors`. |

## Getting the data

```bash
# The newest MeSH year NLM lists, to data/mesh/raw/xmlmesh/desc2027.gz.
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw

# A given year; --overwrite to pick up NLM's weekday refresh of the file.
uv run sources/mesh/scripts/fetch.py --out data/mesh/raw --year 2026

# Serve it at NLM's URL paths (http://127.0.0.1:8001/projects/mesh/MESH_FILES/).
uv run sources/mesh/scripts/serve.py --root data/mesh/raw
```

- **Source.** `https://nlmpubs.nlm.nih.gov/projects/mesh/MESH_FILES/xmlmesh/desc{year}.gz`.
  From about November the next MeSH year sits beside the current one;
  without `--year` the newest listed is fetched. Pick the year whose
  vocabulary matches the PubMed records you build from (MEDLINE moves
  to the new MeSH year around the turn of the year).
- **No checksums.** NLM publishes none for these files, so a download
  is kept only if it is gzip, decompresses to the end (gzip's CRC
  catches truncation) and holds a `DescriptorRecordSet`. A web page sent
  in its place is an error, not a saved file.
- **`.xml` fallback.** NLM can list a file before serving it: in
  December 2026 `desc2027.gz` and `.zip` were listed but redirected to a
  "URL Not Found" page, and only the 314 MB `desc2027.xml` was served
  (`desc2026.gz` was 17 MB). When the `.gz` is not served, `fetch.py`
  downloads the `.xml` and gzips it on the way to disk, so the local
  file is `desc{year}.gz` either way.

## Making a filter file

```bash
uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2027.gz \
	--root C04 --out data/mesh/neoplasms.txt

uv run sources/pubmed/scripts/build.py --in data/pubmed/sample10 --out data/pubmed/build10 \
	--mesh-filter data/mesh/neoplasms.txt
```

- **Roots.** `--root` takes a tree number (`C04`, `C04.588.180`), a
  category letter (`C`) or a descriptor UI (`D009369`, meaning all of its
  tree numbers). Repeat it for a union. A root that is not in the file
  is an error, so a typo never silently gives an empty or partial list.
- **What is under a root.** A descriptor is kept when any of its tree
  numbers is the root or below it (`C04.557` is under `C04`; `C040`
  would not be). Descriptors sit in several places in the tree:
  *Lung Neoplasms* is in C04 and C08, and is kept for C04.
- **Output.** UIs sorted, one per line, each followed by
  `# <name>`, under a `#` header naming the roots, the input file and
  the counts. `load_mesh_filter` reads it; a test checks that.

## Tests

```bash
uv run pytest sources/mesh
```

`tests/ckg_mesh/fixtures/desc_sample.xml` is a small synthetic file in
the descriptor format: nine records modelled on real ones (UIs and names
are real; tree numbers and nested elements are trimmed), with concept,
term and see-related names nested inside records, as in the real file.
