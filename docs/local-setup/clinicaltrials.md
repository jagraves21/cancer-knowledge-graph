# Setting Up ClinicalTrials.gov

[ClinicalTrials.gov](https://clinicaltrials.gov/) is the National Library of Medicine's public registry of clinical trials: more than 600,000 studies, with their phases, status, dates, enrollment, sponsors, conditions, and treatments. Each trial has an **NCT ID**, such as [NCT01206062](https://clinicaltrials.gov/study/NCT01206062) for a trial of blood pressure treatment. The site offers all of its trials as one download, which it rebuilds every day.

This guide makes **a DuckDB file** of the trials, and the MeSH terms, treatments, papers, and grants that go with them. It joins to the other databases on IDs they share: to MeSH on `ui`, to PubMed on `pmid`, and to RePORTER on `core_project_num`.

The website uses this database for the trials on its Trends and Profile pages. You can skip this guide if you don't need them: the rest of the website works without it.

See [`sources/clinicaltrials/README.md`](../../sources/clinicaltrials/README.md) for every option and every column.

## Before You Start

- **Other guides.** This one needs nothing from the others, so you can do it at any point.
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). Nothing else.
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).

## Choose a Build

| Build | What It Holds | Time | Downloads | Good For |
|---|---|---|---|---|
| [A Quick Build](#a-quick-build) | The trials first posted in 2024, about 44,000. | A Few Minutes | About 190 MB, not kept | Trying everything out. |
| [A Full Build](#a-full-build) | Every trial, about 617,000 in December 2026. | About 5 Minutes, plus the Download | 2.8 GB | Trends over the years, and joins to papers and grants. |

You can do the quick build first and the full build later. They go in different directories.

## What You End Up With

The quick build puts everything in `data/clinicaltrials/build-quick/`, and the full build in `data/clinicaltrials/build/`. Each build directory gets:

| Path in the Build Directory | What It Holds | Used By |
|---|---|---|
| `*.parquet` and `build.json` | Parquet Files and a Record of the Build | The DuckDB step |
| `clinicaltrials.duckdb` | The `trials`, `trial_mesh`, `trial_interventions`, `trial_publications`, `trial_grants`, and `database_info` Tables | The website's API, and your own queries |

The full build also keeps its copy of the site's download in `data/clinicaltrials/raw/`, which its build reads. The quick build keeps no copy. The build directory takes about 20 MB for the quick build and 270 MB for the full build. Folder names are up to you.

`build.py` writes these files:

| File | One Row Per | What It Holds |
|---|---|---|
| `trials.parquet` | Trial | NCT ID, titles, study type, phases, status, dates, enrollment, sponsors, design, conditions, and countries |
| `trial_mesh.parquet` | Trial and MeSH Term | `nct_id`, `ui`, the term's name, and whether it is a condition or a treatment |
| `trial_interventions.parquet` | Trial and Treatment | Type and name, in the sponsor's words |
| `trial_publications.parquet` | Trial and Paper | `nct_id`, `pmid`, and how the paper relates to the trial |
| `trial_grants.parquet` | Trial and Grant | The grant number as written, the agency, and RePORTER's core project number |
| `build.json` | Build | A `summary` that becomes `database_info`, and any trials left out |

## A Quick Build

### 1. Build the Parquet Files

```bash
uv run sources/clinicaltrials/scripts/build.py --in https://clinicaltrials.gov/ \
	--out data/clinicaltrials/build-quick --first-year 2024 --last-year 2024
```

This asks the site for the trials first posted in 2024 (about 190 MB) and saves them in a temporary directory inside `--out`, builds, and deletes the downloads.

### 2. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/clinicaltrials/build-quick \
	--out data/clinicaltrials/build-quick/clinicaltrials.duckdb --overwrite
```

### 3. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/clinicaltrials/build-quick/clinicaltrials.duckdb', read_only=True)
print(db.sql('SELECT trials, interventional_trials, min_first_posted, max_first_posted FROM database_info'))
print(db.sql('SELECT count(DISTINCT nct_id) AS lung_cancer_trials FROM trial_mesh WHERE ui = ?', params=['D008175']))
"
```

The first table shows about 43,700 trials, of which about 31,800 are interventional, first posted from 2024-01-02 to 2024-12-31. The second shows about 370 trials of lung cancer. The numbers can change a little, because the site is updated every day.

### Summary

Every step above, in order. Each command can be run again.

```bash
uv run sources/clinicaltrials/scripts/build.py --in https://clinicaltrials.gov/ \
	--out data/clinicaltrials/build-quick --first-year 2024 --last-year 2024
uv run libs/ckg_duckdb/scripts/load.py data/clinicaltrials/build-quick \
	--out data/clinicaltrials/build-quick/clinicaltrials.duckdb --overwrite
```

The check:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/clinicaltrials/build-quick/clinicaltrials.duckdb', read_only=True)
print(db.sql('SELECT trials, interventional_trials, min_first_posted, max_first_posted FROM database_info'))
print(db.sql('SELECT count(DISTINCT nct_id) AS lung_cancer_trials FROM trial_mesh WHERE ui = ?', params=['D008175']))
"
```

## A Full Build

### 1. Download the Trials

```bash
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/raw
```

This downloads every trial as one 2.8 GB ZIP and checks it. If it is stopped, it starts from the beginning. Once it has finished, running it again downloads only when the site has newer data, which it has once a day. The older copy stays in place until the new one is complete, so an update needs about 6 GB free.

### 2. Build the Parquet Files

```bash
uv run sources/clinicaltrials/scripts/build.py --in data/clinicaltrials/raw --out data/clinicaltrials/build
```

The build reads every trial again on each run, in up to four processes; it takes a few minutes. After fetching again, run it again.

### 3. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/clinicaltrials/build \
	--out data/clinicaltrials/build/clinicaltrials.duckdb --overwrite
```

### 4. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/clinicaltrials/build/clinicaltrials.duckdb', read_only=True)
print(db.sql('SELECT trials, interventional_trials, min_first_posted, max_first_posted FROM database_info'))
print(db.sql('SELECT count(DISTINCT nct_id) AS lung_cancer_trials FROM trial_mesh WHERE ui = ?', params=['D008175']))
"
```

The first table shows more than 617,000 trials, of which more than 471,000 are interventional, first posted from 1999-09-20 to within a few days of your download. The second shows about 5,300 trials of lung cancer. The numbers grow as trials are added.

### Summary

Every step above, in order. Each command can be run again: `fetch.py` picks up newer data, and `build.py` rebuilds from scratch.

```bash
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/raw
uv run sources/clinicaltrials/scripts/build.py --in data/clinicaltrials/raw --out data/clinicaltrials/build
uv run libs/ckg_duckdb/scripts/load.py data/clinicaltrials/build \
	--out data/clinicaltrials/build/clinicaltrials.duckdb --overwrite
```

The check:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/clinicaltrials/build/clinicaltrials.duckdb', read_only=True)
print(db.sql('SELECT trials, interventional_trials, min_first_posted, max_first_posted FROM database_info'))
print(db.sql('SELECT count(DISTINCT nct_id) AS lung_cancer_trials FROM trial_mesh WHERE ui = ?', params=['D008175']))
"
```

## Other Options

### Count Cancer Trials by Phase

With the MeSH database from [Setting Up MeSH](mesh.md), you can count the trials of every kind of cancer: those with a condition anywhere under C04 (Neoplasms) in the MeSH tree.

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/clinicaltrials/build/clinicaltrials.duckdb', read_only=True)
db.execute('ATTACH ? AS mesh (READ_ONLY)', ['data/mesh/build2026/mesh.duckdb'])
print(db.sql('''
	SELECT phases, count(DISTINCT nct_id) AS trials
	FROM trials JOIN trial_mesh USING (nct_id) JOIN mesh.tree_numbers USING (ui)
	WHERE kind = ? AND study_type = ? AND starts_with(tree_number, ?)
	GROUP BY ALL ORDER BY trials DESC
''', params=['condition', 'INTERVENTIONAL', 'C04']))
"
```

With the full build, Phase 2 comes first, with about 27,000 trials. `[NA]` is a trial without phases, such as one of a device or a procedure.

### Build Other Years

`--first-year` and `--last-year` take any range, such as `--first-year 2020` for 2020 onward. Use a new directory for each range. For more than a few years, the full build is faster.

### Serve the Copy as a Mirror

With the full build's copy downloaded, in its own terminal:

```bash
uv run sources/clinicaltrials/scripts/serve.py --root data/clinicaltrials/raw
```

This serves the copy at `http://127.0.0.1:8004/`, with the same paths as ClinicalTrials.gov, until you press Ctrl+C. `fetch.py --base-url` can then draw a sample from it with `--rate`, but the mirror cannot search, so it does not work with `--first-year` and `--last-year`.

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

## Running the Commands on Windows

In PowerShell, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| `HTTP request failed`, timeouts, or `did not send a whole ZIP of studies`. | The site is busy or down for maintenance, or the connection dropped. Run the same command again later. |
| `said it had N trials but sent M, or rebuilt its data`. | The site's daily update happened during the download. Run it again. |
| `use another directory`. | The directory holds another range of years or another sample. Use a new directory. |
| `serve.py` says the address is in use. | Another mirror is already running on port 8004; stop it, or add `--port 8005`. |
| `load.py` says the output exists. | Add `--overwrite` to replace it. |

See [Troubleshooting](../../sources/clinicaltrials/README.md#troubleshooting) in the source's README for the rest.
