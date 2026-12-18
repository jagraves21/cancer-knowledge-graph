# Setting Up RePORTER

[NIH RePORTER](https://reporter.nih.gov/) is NIH's database of the research it funds: every award since FY1985, with its cost, the institutes that paid for it, the organization that received it, its principal investigators, and NIH's spending categories, such as `Cancer` and `Lung`. Each award has a **core project number**, such as `R01CA123456`, which stays the same across the years of a project. NIH publishes all of it for download through [ExPORTER](https://reporter.nih.gov/exporter) as zipped CSV files, one per fiscal year, along with link tables that say which papers (PMIDs) each project lists. ExPORTER lags a year or more behind, so the newest fiscal years come from the [RePORTER API](https://api.reporter.nih.gov/) instead.

The project uses RePORTER for **a DuckDB file** of NIH's awards and the papers that list them. Its `project_publications` table joins to PubMed on `pmid`, which is how a paper's funding is found. The website does not read it yet, so this guide is only needed to work with the funding data.

RePORTER needs nothing from the other guides, and nothing outside Python. See [`sources/reporter/README.md`](../../sources/reporter/README.md) for every option and every column.

There are two ways through this guide:

- **[A Quick Build](#a-quick-build)** takes under a minute and keeps no copy of NIH's files: 10% of the FY2024 awards, about 8,300 rows, and the whole FY2024 link table.
- **[A 10% Sample](#a-10-sample)** downloads every ExPORTER project file and link table (about 1.3 GB), keeps 10% of the projects and every link (about 180 MB on disk), and adds the newest fiscal years from the API. It takes about 15 minutes.

## What You End Up With

| Path | What It Holds | Used By |
|---|---|---|
| `data/reporter/raw-10/` | The 10% Sample of ExPORTER's Files and the API's Newest Years (10% only) | The build |
| `data/reporter/build-10/` | Parquet Files and `build.json` | The DuckDB step |
| `data/reporter/build-10/reporter.duckdb` | The `projects`, `project_publications`, and `database_info` Tables | Queries, and the webapp later |

The quick build has the same files in `data/reporter/build-quick/` and has no `raw` directory. Folder names are up to you; these say the share of projects, and are the paths this guide uses. Every command runs from the repository root.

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
	--out data/reporter/build-quick --rate 0.1 --first-year 2024 --last-year 2024
```

This downloads the FY2024 project file and the 2024 link table from NIH (about 70 MB) into a temporary directory inside `--out`, keeps 10% of the projects, builds, and deletes the downloads.

### 2. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick --out data/reporter/build-quick/reporter.duckdb --overwrite
```

### 3. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build-quick/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, core_projects, min_fiscal_year, max_fiscal_year, publications, sample FROM database_info'))
print(db.sql(\"SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, 'Cancer') GROUP BY ALL ORDER BY ALL\"))
"
```

The first table shows about 8,300 projects from FY2024 and the sample settings. The second shows about $0.6 billion of cancer research in the sample, close to a tenth of the roughly $7 billion NIH spends on cancer a year.

## A 10% Sample

### 1. Download a 10% Sample

```bash
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw-10 --rate 0.1
```

This downloads every project file (FY1985 onward), the corrected funding for FY1985 to FY1999, and every link table, and writes 10% of the projects and every link. It can be stopped and run again: it picks up where it stopped, and later runs fetch only the files NIH has added or rebuilt. A directory remembers its rate and salt, so a different `--rate` there is an error.

### 2. Add the Newest Fiscal Years

```bash
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw-10 --rate 0.1
```

This pulls every fiscal year after the newest ExPORTER project file, through the current one, from the RePORTER API, and writes each into the directory as one more project file. NIH asks for at most one request a second, so a full year takes about 5 minutes. Give it the directory's `--rate` and `--salt`. Run it again to refresh those years; once ExPORTER publishes a year, `fetch.py` fetches it and the build uses it instead of the API's copy. The API gives no paper links, so the newest years have projects but few papers.

### 3. Serve the Sample as a Mirror

In its own terminal:

```bash
uv run sources/reporter/scripts/serve.py --root data/reporter/raw-10
```

This serves the sample at `http://127.0.0.1:8002/`, with the same paths as RePORTER, until you press Ctrl+C. Anything that reads ExPORTER from a URL can then read the sample instead, for example `fetch.py --base-url` on another machine. This step is optional: the build can read `data/reporter/raw-10` directly, as the [Summary](#summary) does.

### 4. Build the Parquet Files

```bash
uv run sources/reporter/scripts/build.py --in http://127.0.0.1:8002/ --out data/reporter/build-10
```

The build reads every file again on each run; it takes under a minute. After fetching again, run it again.

### 5. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-10 --out data/reporter/build-10/reporter.duckdb --overwrite
```

### 6. Check the Result

Run the check from the quick build with `build-quick` changed to `build-10`. It shows fiscal years from 1985 through the current one, and about $0.6 billion of cancer research a year in recent years.

## Sampling Again from a Sample

Sampling keeps a project when a hash of its core project number, with the salt, falls below the rate, and the rate is always a share of all of NIH's projects. All the years of a project are kept or dropped together, and link tables are always kept whole. Samples with the same salt nest: taking `--rate 0.1` again from `raw-10` with the same salt keeps all of it. For 1% of the projects from the 10% sample, use the same salt with the smaller rate (exactly the 1% inside the 10%), or a different salt with the same rate (an independent 10% of the 10%), through the mirror:

```bash
uv run sources/reporter/scripts/build.py --in http://127.0.0.1:8002/ --out data/reporter/build-1 --rate 0.01
uv run sources/reporter/scripts/build.py --in http://127.0.0.1:8002/ --out data/reporter/build-1b --rate 0.1 --salt b
```

`build.py` records the `--rate` and `--salt` it was given, not what share of NIH's projects a build holds. Name build folders with that in mind.

## Troubleshooting

- **`HTTP request failed`, timeouts, or `did not send a ZIP file`.** RePORTER is busy or down for maintenance. Run the same command again later; it resumes.
- **A sample mismatch error.** The directory was made with another `--rate` or `--salt`. Use the same ones, or a new directory.
- **`The API listed N projects but returned M` from `fetch_recent.py`.** NIH changed records while the year was being pulled. Run it again.
- **`serve.py` says the address is in use.** Another mirror is already running on port 8002; stop it, or add `--port 8003` and use that port in the build's `--in`.
- **The newest fiscal year has few papers.** The link tables cover papers through the end of the calendar year before each release, and the API's years have none. This is expected.

See [Troubleshooting](../../sources/reporter/README.md#troubleshooting) in the source's README for the rest.

## Summary

Every step above, in order, from the repository root. Each command can be run again: `fetch.py` and `fetch_recent.py` pick up new and changed data, `build.py` rebuilds from scratch, and `load.py` has `--overwrite`.

The quick build:

```bash
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ --out data/reporter/build-quick --rate 0.1 --first-year 2024 --last-year 2024
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick --out data/reporter/build-quick/reporter.duckdb --overwrite
```

The 10% sample, building from the download directly instead of through the mirror:

```bash
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw-10 --rate 0.1
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw-10 --rate 0.1
uv run sources/reporter/scripts/build.py --in data/reporter/raw-10 --out data/reporter/build-10
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-10 --out data/reporter/build-10/reporter.duckdb --overwrite
```

The check (for the 10% sample, change `build-quick` to `build-10`):

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build-quick/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, core_projects, min_fiscal_year, max_fiscal_year, publications, sample FROM database_info'))
print(db.sql(\"SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, 'Cancer') GROUP BY ALL ORDER BY ALL\"))
"
```
