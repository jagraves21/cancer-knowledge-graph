# Setting Up RePORTER

[NIH RePORTER](https://reporter.nih.gov/) is NIH's database of the research it funds: every award since FY1985, with its cost, the institutes that paid for it, the organization that received it, its principal investigators, and NIH's spending categories, such as `Cancer` and `Lung`. Each award has a **core project number**, such as `R01CA123456`, which stays the same across the years of a project. NIH publishes all of it for download through [ExPORTER](https://reporter.nih.gov/exporter) as zipped CSV files, one per fiscal year, along with link tables that say which papers (PMIDs) each project lists. ExPORTER lags a year or more behind, so the newest fiscal years come from the [RePORTER API](https://api.reporter.nih.gov/) instead.

The project uses RePORTER for **a DuckDB file** of NIH's awards and the papers that list them. Its `project_publications` table joins to PubMed on `pmid`, which is how a paper's funding is found. The website's API reads it for NIH's dollars per year (the configs in [Running the Website](website.md) point at both builds), but no page shows them yet, so the website runs without it.

RePORTER needs nothing from the other guides, and nothing outside Python. See [`sources/reporter/README.md`](../../sources/reporter/README.md) for every option and every column, including how to take a sample of the projects.

There are two ways through this guide:

- **[A Quick Build](#a-quick-build)** takes under a minute and keeps no copy of NIH's files: every FY2024 award, about 83,000 rows, and the 2024 link table.
- **[A Full Build](#a-full-build)** downloads every ExPORTER project file and link table (about 1.2 GB on disk, plus about 620 MB for the build), adds the newest fiscal years from the API, and builds all of it. It takes about 10 minutes.

## What You End Up With

| Path | What It Holds | Used By |
|---|---|---|
| `data/reporter/raw/` | A Copy of ExPORTER's Files and the API's Newest Years (full build only) | The build |
| `data/reporter/build/` | Parquet Files and `build.json` | The DuckDB step |
| `data/reporter/build/reporter.duckdb` | The `projects`, `project_publications`, and `database_info` Tables | Queries, and the webapp |

The quick build has the same files in `data/reporter/build-quick/` and has no `raw` directory. Folder names are up to you; these are the paths this guide uses. Every command runs from the repository root.

The build directory holds:

| File | One Row Per | What It Holds |
|---|---|---|
| `projects.parquet` | Award and Fiscal Year | Core project number, fiscal year, costs, institutes, organization, PIs, spending categories, and title |
| `project_publications.parquet` | Paper and Project | `pmid` and `core_project_num`, from the link tables |
| `build.json` | Build | The input files, and a `summary` that becomes `database_info` |

## A Quick Build

### 1. Build the Parquet Files

```bash
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ \
	--out data/reporter/build-quick --first-year 2024 --last-year 2024
```

This downloads the FY2024 project file and the 2024 link table from NIH (about 70 MB) into a temporary directory inside `--out`, builds, and deletes the downloads.

### 2. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick --out data/reporter/build-quick/reporter.duckdb --overwrite
```

### 3. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build-quick/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, core_projects, min_fiscal_year, max_fiscal_year, publications FROM database_info'))
print(db.sql(\"SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, 'Cancer') GROUP BY ALL ORDER BY ALL\"))
"
```

The first table shows 83,314 projects from FY2024. The second shows about $7.0 billion of cancer research, NIH's yearly cancer spending.

## A Full Build

### 1. Download ExPORTER's Files

```bash
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw
```

This downloads every project file (FY1985 onward), the corrected funding for FY1985 to FY1999, and every link table, about 1.2 GB in all. It takes 2 to 4 minutes. It can be stopped and run again: it picks up where it stopped, and later runs fetch only the files NIH has added or rebuilt.

### 2. Add the Newest Fiscal Years

```bash
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw
```

This pulls every fiscal year after the newest ExPORTER project file, through the current one, from the RePORTER API, and writes each into the directory as one more project file. NIH asks for at most one request a second, so a full year takes about 5 minutes. Run it again to refresh those years; once ExPORTER publishes a year, `fetch.py` fetches it and the build uses it instead of the API's copy. The API gives no paper links, so the newest years have projects but few papers.

### 3. Serve the Copy as a Mirror

This step is optional. In its own terminal:

```bash
uv run sources/reporter/scripts/serve.py --root data/reporter/raw
```

This serves the copy at `http://127.0.0.1:8003/`, with the same paths as RePORTER, until you press Ctrl+C. Anything that reads ExPORTER from a URL can then read the copy instead, for example `fetch.py --base-url`. The build can read `data/reporter/raw` directly, as the next step does.

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

### 4. Build the Parquet Files

```bash
uv run sources/reporter/scripts/build.py --in data/reporter/raw --out data/reporter/build
```

The build reads every file again on each run; it takes about a minute and a half. After fetching again, run it again.

### 5. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build --out data/reporter/build/reporter.duckdb --overwrite
```

### 6. Check the Result

Run the check from the quick build with `build-quick` changed to `build`. It shows about 3 million projects from FY1985 through the current fiscal year, and $6 billion to $7 billion of cancer research a year since FY2020.

## Troubleshooting

- **`HTTP request failed`, timeouts, or `did not send a ZIP file`.** RePORTER is busy or down for maintenance. Run the same command again later; it resumes.
- **`The API listed N projects but returned M` from `fetch_recent.py`.** NIH changed records while the year was being pulled. Run it again.
- **`serve.py` says the address is in use.** Another mirror is already running on port 8003; stop it, or add `--port 8004`.
- **The newest fiscal year has few papers.** The link tables cover papers through the end of the calendar year before each release, and the API's years have none. This is expected.

See [Troubleshooting](../../sources/reporter/README.md#troubleshooting) in the source's README for the rest.

## Summary

Every step above, in order, from the repository root. Each command can be run again: `fetch.py` and `fetch_recent.py` pick up new and changed data, `build.py` rebuilds from scratch, and `load.py` has `--overwrite`.

The quick build:

```bash
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ --out data/reporter/build-quick --first-year 2024 --last-year 2024
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick --out data/reporter/build-quick/reporter.duckdb --overwrite
```

The full build:

```bash
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw
uv run sources/reporter/scripts/build.py --in data/reporter/raw --out data/reporter/build
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build --out data/reporter/build/reporter.duckdb --overwrite
```

The check (for the full build, change `build-quick` to `build`):

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build-quick/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, core_projects, min_fiscal_year, max_fiscal_year, publications FROM database_info'))
print(db.sql(\"SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, 'Cancer') GROUP BY ALL ORDER BY ALL\"))
"
```
