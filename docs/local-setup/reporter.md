# Setting Up RePORTER

[NIH RePORTER](https://reporter.nih.gov/) is NIH's database of the research it funds: every award since FY1985, with its cost, the institutes that paid for it, the organization that received it, its principal investigators, and NIH's spending categories, such as `Cancer` and `Lung`. Each award has a **core project number**, which stays the same across the years of a project, such as [R01CA137008](https://reporter.nih.gov/project-details/11329245) for a study of drug resistance in lung cancer that began in FY2009. NIH publishes all of it for download through [ExPORTER](https://reporter.nih.gov/exporter) as zipped CSV files, one per fiscal year, along with link tables that say which papers (PMIDs) each project lists, and one file each of the clinical studies and the patents that projects led to. ExPORTER lags a year or more behind, so the newest fiscal years come from the [RePORTER API](https://api.reporter.nih.gov/) instead.

This guide makes **a DuckDB file** of NIH's awards, and the papers, clinical studies, and patents that go with them. Its `project_publications` table joins to PubMed on `pmid`, which is how a paper's funding is found.

See [`sources/reporter/README.md`](../../sources/reporter/README.md) for every option and every column.

## Before You Start

- **Other guides.** This one needs nothing from the others, so you can do it at any point before [Running the Website](website.md).
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). Nothing else.
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).

## Choose a Build

| Build | What It Holds | Time | Downloads | Good For |
|---|---|---|---|---|
| [A Quick Build](#a-quick-build) | Every FY2024 award (about 83,000), the 2024 paper links, and the clinical studies and patents of all years. | Under a Minute | About 85 MB, not kept | Trying everything out. Only one year has dollars. |
| [A Full Build](#a-full-build) | Every award since FY1985, about 3 million, with the newest years from the API. | About 10 Minutes | About 1.2 GB, plus about 620 MB for the build | Dollars for every year. |

You can do the quick build first and the full build later. They go in different directories.

## What You End Up With

The quick build puts everything in `data/reporter/build-quick/`, and the full build in `data/reporter/build/`. Each build directory gets:

| Path in the Build Directory | What It Holds | Used By |
|---|---|---|
| `*.parquet` and `build.json` | Parquet Files and a Record of the Build | The DuckDB step |
| `reporter.duckdb` | The `projects`, `project_publications`, `clinical_studies`, `patents`, and `database_info` Tables | The website's config files |

The full build also keeps its copy of ExPORTER's files and the API's newest years in `data/reporter/raw/`, which its build reads. The quick build keeps no copy. Folder names are up to you; these are the paths the other guides use.

`build.py` writes these files:

| File | One Row Per | What It Holds |
|---|---|---|
| `projects.parquet` | Award and Fiscal Year | Core project number, fiscal year, costs, institutes, organization, PIs, spending categories, and title |
| `project_publications.parquet` | Paper and Project | `pmid` and `core_project_num`, from the link tables |
| `clinical_studies.parquet` | Clinical Study and Project | Core project number, ClinicalTrials.gov ID, study title, and status |
| `patents.parquet` | Patent and Project | Patent number, core project number, title, and the organization that holds it |
| `build.json` | Build | The input files, and a `summary` that becomes `database_info` |

## A Quick Build

### 1. Build the Parquet Files

```bash
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ \
	--out data/reporter/build-quick --first-year 2024 --last-year 2024
```

This downloads the FY2024 project file, the 2024 link table, the clinical studies, and the patents from NIH (about 85 MB) into a temporary directory inside `--out`, builds, and deletes the downloads.

### 2. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick \
	--out data/reporter/build-quick/reporter.duckdb --overwrite
```

### 3. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build-quick/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, min_fiscal_year, max_fiscal_year, publications FROM database_info'))
print(db.sql('SELECT nct_ids AS clinical_studies, patent_ids AS patents FROM database_info'))
print(db.sql('SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, ?) GROUP BY ALL ORDER BY ALL', params=['Cancer']))
"
```

The first table shows 83,314 projects from FY2024. The second shows about 35,000 clinical studies and 51,000 patents. The third shows about $7.0 billion of cancer research, NIH's yearly cancer spending. The numbers can change a little when NIH updates its files.

### Summary

Every step above, in order. Each command can be run again.

```bash
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ \
	--out data/reporter/build-quick --first-year 2024 --last-year 2024
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build-quick \
	--out data/reporter/build-quick/reporter.duckdb --overwrite
```

The check:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build-quick/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, min_fiscal_year, max_fiscal_year, publications FROM database_info'))
print(db.sql('SELECT nct_ids AS clinical_studies, patent_ids AS patents FROM database_info'))
print(db.sql('SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, ?) GROUP BY ALL ORDER BY ALL', params=['Cancer']))
"
```

## A Full Build

### 1. Download ExPORTER's Files

```bash
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw
```

This downloads every project file (FY1985 onward), the corrected funding for FY1985 to FY1999, every link table, the clinical studies, and the patents, about 1.2 GB in all. It takes 2 to 4 minutes. It can be stopped and run again: it picks up where it stopped, and later runs fetch only the files NIH has added or rebuilt.

### 2. Add the Newest Fiscal Years

```bash
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw
```

This pulls every fiscal year after the newest ExPORTER project file, through the current one, from the RePORTER API, and writes each into the directory as one more project file. NIH asks for at most one request a second, so a full year takes about 5 minutes. Run it again to refresh those years; once ExPORTER publishes a year, `fetch.py` fetches it and the build uses it instead of the API's copy. The API gives no paper links, so the newest years have projects but few papers.

### 3. Build the Parquet Files

```bash
uv run sources/reporter/scripts/build.py --in data/reporter/raw --out data/reporter/build
```

The build reads every file again on each run; it takes about a minute and a half. After fetching again, run it again.

### 4. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build \
	--out data/reporter/build/reporter.duckdb --overwrite
```

### 5. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, min_fiscal_year, max_fiscal_year, publications FROM database_info'))
print(db.sql('SELECT nct_ids AS clinical_studies, patent_ids AS patents FROM database_info'))
print(db.sql('SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, ?) GROUP BY ALL ORDER BY ALL', params=['Cancer']))
"
```

The first table shows about 3 million projects from FY1985 through the current fiscal year. The second shows about 35,000 clinical studies and 51,000 patents. The third shows $6 billion to $7 billion of cancer research a year since FY2020. The numbers can change a little when NIH updates its files.

### Summary

Every step above, in order. Each command can be run again: `fetch.py` and `fetch_recent.py` pick up new and changed data, and `build.py` rebuilds from scratch.

```bash
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw
uv run sources/reporter/scripts/build.py --in data/reporter/raw --out data/reporter/build
uv run libs/ckg_duckdb/scripts/load.py data/reporter/build \
	--out data/reporter/build/reporter.duckdb --overwrite
```

The check:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/reporter/build/reporter.duckdb', read_only=True)
print(db.sql('SELECT projects, min_fiscal_year, max_fiscal_year, publications FROM database_info'))
print(db.sql('SELECT nct_ids AS clinical_studies, patent_ids AS patents FROM database_info'))
print(db.sql('SELECT fiscal_year, round(sum(total_cost) / 1e9, 2) AS cancer_billions FROM projects WHERE list_contains(spending_categories, ?) GROUP BY ALL ORDER BY ALL', params=['Cancer']))
"
```

## Other Options

### Take a Sample of the Projects

Both `fetch.py` and `fetch_recent.py` take `--rate`, such as `--rate 0.1` for 10% of the projects. Use a new directory for each rate. The full data is small enough that most people won't need this.

### Serve the Copy as a Mirror

With the full build's copy downloaded, in its own terminal:

```bash
uv run sources/reporter/scripts/serve.py --root data/reporter/raw
```

This serves the copy at `http://127.0.0.1:8003/`, with the same paths as RePORTER, until you press Ctrl+C. Anything that reads ExPORTER from a URL can then read the copy instead, for example `fetch.py --base-url`.

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

## Running the Commands on Windows

In PowerShell, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| `HTTP request failed`, timeouts, or `did not send a ZIP file`. | RePORTER is busy or down for maintenance. Run the same command again later; it resumes. |
| `The API listed N projects but returned M` from `fetch_recent.py`. | NIH changed records while the year was being pulled. Run it again. |
| `serve.py` says the address is in use. | Another mirror is already running on port 8003; stop it, or add `--port 8005`. |
| The newest fiscal year has few papers. | The link tables cover papers through the end of the calendar year before each release, and the API's years have none. This is expected. |
| `load.py` says the output exists. | Add `--overwrite` to replace it. |

See [Troubleshooting](../../sources/reporter/README.md#troubleshooting) in the source's README for the rest.
