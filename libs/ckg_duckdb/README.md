# ckg_duckdb

Loads Parquet files into a DuckDB file, one table per file. It is how a source's build directory, such as `data/mesh/build2027`, becomes a database the webapp can read. Nothing in this package knows about a specific data source: the tables are whatever Parquet files it is given. Runtime dependency: `duckdb`.

## Loading a Build Directory

```bash
uv run libs/ckg_duckdb/scripts/load.py --in data/mesh/build2027 --out data/mesh/mesh2027.duckdb
```

Every `*.parquet` directly in the directory becomes a table named after the file, and the `summary` in its `build.json` becomes a one-row `database_info` table, one column per key. Subdirectories, such as `rdf/`, and other files are ignored. For the MeSH build above, the database has `descriptors`, `tree_numbers`, and `database_info`.

## Loading Other Files

```bash
# Each file is a table named after the file:
uv run libs/ckg_duckdb/scripts/load.py --out data/test.duckdb data/mesh/build2027/descriptors.parquet

# Choose the table names:
uv run libs/ckg_duckdb/scripts/load.py --out data/test.duckdb \
	--table names=data/mesh/build2027/descriptors.parquet \
	--table tree=data/mesh/build2027/tree_numbers.parquet
```

These write no `database_info` table.

| Option | Default | What It Does |
|---|---|---|
| `--in` | none | Build Directory to Load |
| `FILE` | none | Parquet Files, Each Named After Its File |
| `--table` | none | Parquet File With a Table Name (`NAME=FILE`), Repeatable |
| `--out` | required | DuckDB File to Write |
| `--overwrite` | off | Replace the output file if it already exists. |

Give exactly one of `--in`, `FILE`, or `--table`.

- **Table names** are letters, digits, and `_`, not starting with a digit. A file whose name gives anything else is an error, and so are two files with the same name.
- **The output** is written to `<out>.part` and moved into place, so the webapp never sees a half-written database. Without `--overwrite`, an existing file is left alone and the script stops with an error.
- **The tables are copies**, not views of the Parquet files, so the database works after the build directory is moved or deleted.

## Using the Package from Python

There are three functions, each turning its input into the one below it, so the checks and the atomic write live in `load_tables` alone:

| Function | Takes | Then |
|---|---|---|
| `load_tables(tables, out_path, *, info=None, overwrite=False)` | `{table name: Parquet file}` | Writes the DuckDB file, plus `database_info` when `info` is a `dict`. |
| `load_files(paths, out_path, *, info=None, overwrite=False)` | A list of Parquet files | Names each table after its file and calls `load_tables`. |
| `load(build_dir, out_path, *, overwrite=False)` | A build directory | Finds its Parquet files and the `build.json` summary and calls `load_files`. |

```python
from pathlib import Path

from ckg_duckdb import load, load_tables

load("data/mesh/build2027", "data/mesh/mesh2027.duckdb")

build = Path("data/mesh/build2027")
load_tables(
	{"names": build / "descriptors.parquet", "tree": build / "tree_numbers.parquet"},
	"data/test.duckdb",
	info={"note": "a test database"},
	overwrite=True,
)
```

Each returns the table names it wrote. Errors are `FileExistsError` (the output exists), `FileNotFoundError` (a missing file or `build.json`), `ValueError` (a bad table name, duplicate names, no files, or a `build.json` without a `summary`), and `duckdb.Error` (a file DuckDB cannot read).

## Tests

```bash
uv run pytest libs/ckg_duckdb
```
