# ckg_reporter

The NIH RePORTER source of the Cancer Knowledge Graph. It copies or samples the bulk files NIH publishes through [ExPORTER](https://reporter.nih.gov/exporter): every NIH-funded project by fiscal year, with its costs, institutes, and organization, and the link tables that say which papers (PMIDs) each project lists. A local copy can be served at RePORTER's own URL paths, so it stands in for NIH's site.

Native IDs are kept: the core project number (such as `R01CA123456`), the application ID, and the PMID. A PubMed article's grant IDs and the link tables' PMIDs join this source to PubMed without either knowing about the other.

Runtime dependencies: `ckg_utils`, `tqdm`.

**Contents**

1. [Quick Start](#quick-start)
2. [Layout](#layout)
3. [How ExPORTER's Data Is Organised](#how-exporters-data-is-organised)
4. [Scripts](#scripts)
5. [Outputs](#outputs)
6. [Using the Package from Python](#using-the-package-from-python)
7. [Troubleshooting](#troubleshooting)
8. [Development](#development)

## Quick Start

From the repository root, after `uv sync --all-packages`. This downloads about 70 MB and keeps about 10 MB.

```bash
# 10% of the projects in FY2024, and the whole FY2024 link table:
uv run sources/reporter/scripts/fetch.py --out data/reporter/quick --rate 0.1 --first-year 2024 --last-year 2024
```

## Layout

```text
sources/reporter/
├── README.md
├── pyproject.toml
├── scripts/                     # command-line entry points (see Scripts)
│   ├── fetch.py                 # copy or sample ExPORTER's files
│   └── serve.py                 # serve a local copy at RePORTER's URL paths
├── src/ckg_reporter/
│   ├── download/                # ExPORTER client, manifest, fetch, mirror server
│   └── sample/                  # sampling by core project number
└── tests/ckg_reporter/          # mirrors src/
```

| Subpackage | What It Provides |
|---|---|
| `ckg_reporter.download` | `ExporterClient` (RePORTER's site or a mirror) and `ExporterFile`, `fetch_mirror` (copy or sample the files locally, with a `manifest.json`), and `ExporterMirrorServer` (serve that copy at RePORTER's paths). |
| `ckg_reporter.sample` | `keep_project` and `core_project_num`: deterministic project-hash sampling with a salt, through `ckg_utils.sample`; `sample_zip` writes a sampled copy of a zipped CSV file. |

## How ExPORTER's Data Is Organised

- **Files by fiscal year.** Each file group has one ZIP of CSV per fiscal year (FY), named such as `RePORTER_PRJ_C_FY2024.zip`. This package uses two groups: **projects** (FY1985 onward, about 1.2 GB zipped in all) and **link tables** (1980 onward, about 85 MB). ExPORTER also has abstracts, publications, patents, clinical studies, and pre-1985 CRISP files, which are not used: the papers' details are in PubMed already.
- **Project rows.** A project file has one row per award in that FY: `APPLICATION_ID`, `CORE_PROJECT_NUM`, the activity code (such as `R01`), the administering and funding institutes, costs (`TOTAL_COST`, `DIRECT_COST_AMT`, and `INDIRECT_COST_AMT`), the organization and its location, PIs, NIH's spending categories (`NIH_SPENDING_CATS`, such as `Cancer;Lung;Immunotherapy`), and the title. A project that runs for five years has five rows, in five files, under one core project number.
- **Corrected funding for FY1985 to FY1999.** One more project-group file, `RePORTER_PRJFUNDING_C_FY1985_FY1999.zip`, holds corrected costs for those years, one CSV per year. It has `FULL_PROJECT_NUM` (such as `5R01CA123456-07`) but no core project number.
- **Link tables.** One row per paper and project: `PMID` and `PROJECT_NUMBER`, a core project number.
- **Not a directory listing.** ExPORTER's page asks a JSON service for each group's files (`POST services/exporter/allFilesInfo`), and each file is served through `services/exporter/DownloadFromDocService?DocType=…&KeyId=…`, which redirects to `public.era.nih.gov`. Both hosts must be reachable.
- **Rebuilt files and no checksums.** NIH rebuilds older years' files now and then (FY2023's projects were rebuilt in June 2025), which shows as a newer `created_date` in the listing; `fetch.py` fetches such files again. NIH publishes no checksums, so each download is read whole (every member's CRC) before it is kept.
- **The current fiscal year** is not in ExPORTER until NIH publishes its file; it is only in the RePORTER API.
- **Sampling.** A project is kept when a hash of its core project number and a *salt* falls below the *rate* (0 to 1), with the same hash as PubMed's sampling (`ckg_utils.sample`). Every year of a project, and its corrected funding, is kept or dropped together. A 1% sample is a subset of a 10% sample with the same salt. Link tables are always kept whole: they are small, and they are what joins a PubMed sample to its grants, since a PubMed sample hashes PMIDs, not project numbers.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

### `fetch.py`: Copy or Sample ExPORTER's Files

Copies the project files and link tables into a local directory, whole or sampled. With `--rate`, each project file is downloaded, checked, and rewritten with only the sampled projects' rows; the full file is deleted once the sample is written. Re-running resumes where the last run stopped, adds new files, and fetches again any file NIH has rebuilt since.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local directory standing for RePORTER's site. |
| `--base-url` | NIH | Site to copy from, such as a mirror started by `serve.py`. |
| `--group` | Both | `PROJECT` or `LINK`; repeat for both. |
| `--first-year` | None | Skip files whose years all come before this one. |
| `--last-year` | None | Skip files whose years all come after this one. |
| `--rate` | Whole Files | Keep this fraction of projects, from 0 to 1. Link tables stay whole. |
| `--salt` | `""` | Salt for the project hash; another salt gives another sample. |
| `--overwrite` | Off | Fetch files again even if they are present. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# Every project file and link table, whole (about 1.3 GB):
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw

# A 10% sample of projects:
uv run sources/reporter/scripts/fetch.py --out data/reporter/sample10 --rate 0.1

# Only FY2015 onward:
uv run sources/reporter/scripts/fetch.py --out data/reporter/recent --first-year 2015
```

A directory remembers its rate and salt; topping it up with different ones is an error, so samples never mix.

### `serve.py`: Serve a Local Copy at RePORTER's URL Paths

Serves a directory filled by `fetch.py` at `http://127.0.0.1:8002/`, answering the same two requests as RePORTER's site. Anything that takes a base URL can then use it, such as `fetch.py --base-url` to draw a smaller sample without downloading from NIH again.

| Option | Default | What It Does |
|---|---|---|
| `--root` | Required | Local ExPORTER directory to serve. |
| `--host` | `127.0.0.1` | Interface to bind. |
| `--port` | `8002` | Port to bind. |

```bash
# Serve the whole copy...
uv run sources/reporter/scripts/serve.py --root data/reporter/raw

# ...and, in another terminal, draw a 1% sample from it.
uv run sources/reporter/scripts/fetch.py --out data/reporter/sample1 --rate 0.01 --base-url http://127.0.0.1:8002/
```

The port is 8002 so it can run beside the PubMed mirror (8000) and the MeSH mirror (8001).

## Outputs

```text
data/reporter/sample10/
├── manifest.json
└── files/
    ├── EXPPRJ/                  # projects, one file per FY
    │   └── RePORTER_PRJ_C_FY2024.zip
    ├── EXPFND/                  # corrected funding, FY1985 to FY1999
    │   └── RePORTER_PRJFUNDING_C_FY1985_FY1999.zip
    └── EXPPL/                   # link tables, one file per year
        └── RePORTER_PUBLNK_C_2024.zip
```

Files keep NIH's names. A sampled file keeps the same CSV members, header, and records, each record byte for byte as NIH wrote it; with a rate of 1 the members are identical to NIH's.

`manifest.json` records the sample's rate and salt (or `null` for a whole copy) and, for each file, ExPORTER's listing entry (so a mirror lists it the same way, with the size on disk for sampled files), the `created` date NIH gave it, its MD5 and size, and for sampled files the row counts before and after sampling and the MD5 of NIH's file.

## Using the Package from Python

### List and Fetch Files

```python
from ckg_reporter.download import ExporterClient, fetch_mirror

client = ExporterClient()                          # or ExporterClient("http://127.0.0.1:8002/")

for file in client.list_files("PROJECT")[-3:]:
	print(file.doc_type, file.first_year, file.file_name, file.created)

result = fetch_mirror(client, "data/reporter/sample10", rate=0.1, first_year=2020)
print(len(result.written), "written,", len(result.updated), "rebuilt by NIH,", len(result.skipped), "skipped")
```

### Sample Projects

```python
from ckg_reporter.sample import core_project_num, keep_project

core_project_num("5R01CA123456-07A1")      # "R01CA123456"
keep_project("R01CA123456", 0.1)           # same answer every time
keep_project("R01CA123456", 0.1, salt="b") # an independent sample
```

### Query a File with DuckDB

DuckDB does not read inside a ZIP, so extract the CSV first:

```python
import zipfile

import duckdb

with zipfile.ZipFile("data/reporter/sample10/files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip") as archive:
	archive.extractall("/tmp/reporter")

duckdb.sql("""
	SELECT ADMINISTERING_IC, sum(TOTAL_COST) / 1e9 AS billions
	FROM read_csv('/tmp/reporter/RePORTER_PRJ_C_FY2024.csv')
	GROUP BY 1
	ORDER BY 2 DESC
	LIMIT 5
""").show()
```

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP request failed` or timeouts | RePORTER is busy or the connection dropped. Run the same command again; it resumes. |
| `did not send a ZIP file` | NIH's document service sent a web page instead of the file, often during maintenance. Run the command again later. |
| A sample mismatch error | The directory was made with another `--rate` or `--salt`. Use the same ones, or a new directory. |
| `has no manifest.json` from `serve.py` | The directory was not filled by `fetch.py`. |

## Development

```bash
uv run pytest sources/reporter
```

The tests use small made-up files served by `ExporterMirrorServer` in place of NIH's site, so they run offline.
