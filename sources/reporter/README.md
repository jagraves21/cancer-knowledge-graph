# ckg_reporter

The NIH RePORTER source. RePORTER is the National Institutes of Health's (NIH's) public record of the research it funds. This package helps you get that record: every NIH-funded project by fiscal year, with its costs, institutes, and organization; which papers each project lists; and the clinical studies and patents NIH ties to each project. It gives them to you as:

- NIH's own bulk files from [ExPORTER](https://reporter.nih.gov/exporter), whole or sampled, with the newest fiscal years added from the RePORTER API;
- four **Parquet tables**, of projects, paper links, clinical studies, and patents, typed and cleaned;
- plain **Python values**, from a search of the RePORTER API or from a downloaded file.

Native IDs are kept: the core project number (such as `R01CA123456`), the application ID, the PMID, the ClinicalTrials.gov ID (such as `NCT00000102`), and the patent number. The outputs therefore join to any other data that uses those IDs, such as PubMed's papers on the PMID.

Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`.

**Contents**

1. [Quick Start](#quick-start)
2. [Ways to Access the Data](#ways-to-access-the-data)
3. [About the Data](#about-the-data)
4. [Scripts](#scripts)
5. [Using the Package from Python](#using-the-package-from-python)
6. [Output Files](#output-files)
7. [Troubleshooting](#troubleshooting)
8. [Development](#development)

## Quick Start

From the repository root, after `uv sync --all-packages`. This downloads about 85 MB, takes under a minute, and uses about 30 MB of disk.

```bash
# 1. 10% of the projects in FY2024, with the FY2024 paper links, the clinical studies, and the patents:
uv run sources/reporter/scripts/fetch.py --out data/reporter/quick --rate 0.1 --first-year 2024 --last-year 2024

# 2. Build the Parquet tables:
uv run sources/reporter/scripts/build.py --in data/reporter/quick --out data/reporter/quick-build
```

The tables are now in `data/reporter/quick-build/`. See [Output Files](#output-files) for what they hold.

## Ways to Access the Data

| What You Want | How to Get It |
|---|---|
| Everything | [`fetch.py`](#fetchpy-copy-or-sample-exporters-files) without `--rate` copies every file (about 1.3 GB). |
| A Sample | `fetch.py --rate 0.1` keeps 10% of all projects, each with all of its years. |
| Certain Years | `fetch.py --first-year 2015 --last-year 2020`. |
| The Newest Records | Run `fetch.py` again for files NIH has added or rebuilt, then [`fetch_recent.py`](#fetch_recentpy-the-newest-fiscal-years-through-the-reporter-api) for the fiscal years ExPORTER does not have yet. |
| An Offline Copy | `fetch.py` keeps one, and [`serve.py`](#servepy-serve-a-local-copy-at-reporters-url-paths) serves it at RePORTER's URL paths, so other tools can use it in place of NIH's site. |
| Only Paper Links, Studies, or Patents | `fetch.py --group LINK`, `CLINICALSTUDY`, or `PATENT`. |
| Ready-Made Parquet Files | [`build.py`](#buildpy-the-parquet-tables) writes them, from a local copy or straight from NIH. |
| Records Straight into Python | [`ApiClient`](#search-projects-in-the-reporter-api) searches the RePORTER API, with no download or build. |

## About the Data

- **Files by fiscal year.** Each file group has one ZIP of CSV per fiscal year (FY), named such as `RePORTER_PRJ_C_FY2024.zip`. This package uses two such groups: **projects** (FY1985 onward, about 1.2 GB zipped in all) and **link tables** (1980 onward, about 85 MB). ExPORTER also has abstracts, publications, and pre-1985 CRISP files, which this package does not download. The papers' details are in PubMed.
- **Clinical studies and patents.** Two more groups are one plain CSV each, for all years: `ClinicalStudies.csv` (about 5 MB: core project number, ClinicalTrials.gov ID, study title, and status) and `Patents.csv` (about 12 MB: patent number and title, core project number, and the patent's organization). ExPORTER's page lists them through `POST services/exporter/GetGroupDetails` (groups `CLINICALSTUDY` and `PATENT`), and NIH writes them afresh every day, so `fetch.py` fetches them again on each run.
- **Project rows.** A project file has one row per award in that FY: `APPLICATION_ID`, `CORE_PROJECT_NUM`, the activity code (such as `R01`), the administering and funding institutes, costs (`TOTAL_COST`, `DIRECT_COST_AMT`, and `INDIRECT_COST_AMT`), the organization and its location, PIs, NIH's spending categories (`NIH_SPENDING_CATS`, such as `Cancer;Lung;Immunotherapy`), and the title. A project that runs for five years has five rows, in five files, under one core project number.
- **Corrected funding for FY1985 to FY1999.** One more project-group file, `RePORTER_PRJFUNDING_C_FY1985_FY1999.zip`, holds corrected costs for those years, one CSV per year. It has `FULL_PROJECT_NUM` (such as `5R01CA123456-07`) but no core project number.
- **Link tables.** One row per paper and project: `PMID` and `PROJECT_NUMBER`, a core project number.
- **Not a directory listing.** ExPORTER's page asks a JSON service for each group's files (`POST services/exporter/allFilesInfo`), and each file is served through `services/exporter/DownloadFromDocService?DocType=…&KeyId=…`, which redirects to `public.era.nih.gov`. Both hosts must be reachable.
- **Rebuilt files and no checksums.** NIH rebuilds older years' files now and then (FY2023's projects were rebuilt in June 2025), which shows as a newer `created_date` in the listing; `fetch.py` fetches such files again. NIH publishes no checksums, so each download is read whole (every member's CRC) before it is kept.
- **The newest fiscal years** are not in ExPORTER until NIH publishes their file, months after the year ends (October to September): FY2025's file came in July 2026, so in December 2026 FY2026 and FY2027 are only in the [RePORTER API](https://api.reporter.nih.gov/). The API returns at most 15,000 projects per search, so `fetch_recent.py` splits each year by the day NIH added each record. NIH assigns spending categories only after a year ends, so the API's years have none yet.
- **Sampling.** A project is kept when a hash of its core project number and a *salt* falls below the *rate* (0 to 1), with the same hash as PubMed's sampling (`ckg_utils.sample`). Every year of a project, and its corrected funding, is kept or dropped together. A 1% sample is a subset of a 10% sample with the same salt. Link tables, clinical studies, and patents are always kept whole: they are small, and they name projects and papers that a sample may not hold.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-or-sample-exporters-files) | Copies or samples ExPORTER's files. |
| [`fetch_recent.py`](#fetch_recentpy-the-newest-fiscal-years-through-the-reporter-api) | Adds the newest fiscal years, through the RePORTER API. |
| [`serve.py`](#servepy-serve-a-local-copy-at-reporters-url-paths) | Serves a local copy at RePORTER's URL paths. |
| [`build.py`](#buildpy-the-parquet-tables) | Writes the Parquet tables. |

### `fetch.py`: Copy or Sample ExPORTER's Files

Copies the project files, link tables, clinical studies, and patents into a local directory, whole or sampled. With `--rate`, each project file is downloaded, checked, and rewritten with only the sampled projects' rows; the full file is deleted once the sample is written. Re-running resumes where the last run stopped, adds new files, and fetches again any file NIH has rebuilt since.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local directory standing for RePORTER's site. |
| `--base-url` | NIH | Site to copy from, such as a mirror started by `serve.py`. |
| `--group` | All | `PROJECT`, `LINK`, `CLINICALSTUDY`, or `PATENT`; repeat for more than one. |
| `--first-year` | None | Skip files whose years all come before this one. |
| `--last-year` | None | Skip files whose years all come after this one. |
| `--rate` | Whole Files | Keep this fraction of projects, from 0 to 1. Link tables, clinical studies, and patents stay whole. |
| `--salt` | `""` | Salt for the project hash; another salt gives another sample. |
| `--overwrite` | Off | Fetch files again even if they are present. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# Every project file, link table, clinical study, and patent, whole (about 1.3 GB):
uv run sources/reporter/scripts/fetch.py --out data/reporter/raw

# A 10% sample of projects:
uv run sources/reporter/scripts/fetch.py --out data/reporter/sample10 --rate 0.1

# Only FY2015 onward:
uv run sources/reporter/scripts/fetch.py --out data/reporter/recent --first-year 2015
```

A directory remembers its rate and salt; topping it up with different ones is an error, so samples never mix.

### `fetch_recent.py`: The Newest Fiscal Years, Through the RePORTER API

Pulls each fiscal year that ExPORTER does not have yet from the RePORTER API and writes it into the directory as one more project file, `files/APIPRJ/RePORTER_PRJ_C_FY{year}_API.zip`, in ExPORTER's CSV layout. `build.py` reads it like the others, and uses ExPORTER's own file for a year instead once `fetch.py` has fetched it. By default it pulls every year after the newest ExPORTER project file in the directory, through the current one. Run it again to refresh the pulls. Use the directory's `--rate` and `--salt`.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local directory, as given to `fetch.py`. |
| `--fiscal-year` | After the Newest ExPORTER File | Pull this fiscal year; repeat for several. |
| `--rate`, `--salt` | Whole, `""` | As for the directory. |
| `--base-url` | NIH | RePORTER API root. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/sample10 --rate 0.1
```

NIH asks for at most one request a second, so a year of about 73,000 projects takes about 5 minutes. The API's fields are mapped to ExPORTER's columns and written as ExPORTER writes them. Checked against ExPORTER's FY2025 file, NCI's 11,962 awards from the API come within 0.3% of its dollars. The differences left are changes NIH made to awards after the file (costs on 70 awards, extended end dates, a few PIs and titles) and fields the API fills where ExPORTER leaves them empty (country and CFDA code for some awards). Paper links are not pulled from the API: its publication search returns at most 10,000 links, and one cancer center grant lists over 30,000 papers. ExPORTER's link tables cover papers through the end of the calendar year before each release.

### `serve.py`: Serve a Local Copy at RePORTER's URL Paths

Serves a directory filled by `fetch.py` at `http://127.0.0.1:8003/`, answering the same two requests as RePORTER's site. Anything that takes a base URL can then use it, such as `fetch.py --base-url` to draw a smaller sample without downloading from NIH again.

| Option | Default | What It Does |
|---|---|---|
| `--root` | Required | Local ExPORTER directory to serve. |
| `--host` | `127.0.0.1` | Interface to bind; `0.0.0.0` lets other machines connect. |
| `--port` | `8003` | Port to bind. |

```bash
# Serve the whole copy...
uv run sources/reporter/scripts/serve.py --root data/reporter/raw

# ...and, in another terminal, draw a 1% sample from it.
uv run sources/reporter/scripts/fetch.py --out data/reporter/sample1 --rate 0.01 --base-url http://127.0.0.1:8003/
```

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

The port is 8003 so it can run beside the PubMed mirror (8002) and the MeSH mirror (8001).

### `build.py`: The Parquet Tables

Reads every project file (including the API's newest years from `fetch_recent.py`), the corrected funding, every link table, the clinical studies, and the patents in a directory filled by `fetch.py`, and writes `projects.parquet`, `project_publications.parquet`, `clinical_studies.parquet`, `patents.parquet`, and `build.json` (see [Output Files](#output-files)). It reads everything again on each run; all of ExPORTER's projects take a few minutes. `--in` can also be a site, NIH's or a mirror's: the files are then fetched, or sampled with `--rate`, into a temporary directory inside `--out` that is deleted afterwards.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | A directory from `fetch.py`, or a site URL (NIH or a mirror). |
| `--out` | Required | Output directory. |
| `--first-year`, `--last-year` | None | With a URL: skip files outside these years, as for `fetch.py`. |
| `--rate`, `--salt` | Whole Files, `""` | With a URL: keep this fraction of projects, as for `fetch.py`. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# From a local copy:
uv run sources/reporter/scripts/build.py --in data/reporter/sample10 --out data/reporter/build10

# Straight from NIH, 10% of projects from FY2015 on, keeping no copy:
uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ --out data/reporter/build-quick \
	--rate 0.1 --first-year 2015
```

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_reporter.download` | `ExporterClient` (RePORTER's site or a mirror) and `ExporterFile`, `fetch_mirror` (copy or sample the files locally, with a `manifest.json`), `ExporterMirrorServer` (serve that copy at RePORTER's paths), and `ApiClient` and `fetch_recent` (the newest fiscal years from the RePORTER API). |
| `ckg_reporter.sample` | `keep_project` and `core_project_num`: deterministic project-hash sampling with a salt, through `ckg_utils.sample`; `sample_zip` writes a sampled copy of a zipped CSV file. |
| `ckg_reporter.builder` | `build`: a local directory into `projects.parquet`, `project_publications.parquet`, `clinical_studies.parquet`, `patents.parquet`, and `build.json`; `PROJECT_COLUMNS` lists the table's columns and types; `INSTITUTE_NAMES` maps ExPORTER's codes and former names of institutes to today's acronyms. |

### Search Projects in the RePORTER API

```python
from ckg_reporter.download import ApiClient

client = ApiClient()        # sends at most one request a second, as NIH asks

# Every award of one project:
total, awards = client.search_projects({"project_nums": ["R01CA137008"]})

for award in awards:
	print(award["fiscal_year"], award["project_num"], award["award_amount"], award["project_title"])
```

`search_projects` returns one page, of up to 500 awards, and how many there are in all. To go through every page of a larger search, such as `{"fiscal_years": [2026]}`, use `client.iter_projects`, which also gets past the API's limit of 15,000 projects per search. The search criteria are those of the [RePORTER API](https://api.reporter.nih.gov/).

### Read Projects from a File

A project file is a ZIP of CSV, so Python's own modules read it:

```python
import csv
import io
import zipfile

with zipfile.ZipFile("data/reporter/quick/files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip") as archive:
	for name in archive.namelist():
		with archive.open(name) as raw:
			for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")):
				print(row["CORE_PROJECT_NUM"], row["PROJECT_TITLE"])
```

These are NIH's columns as published, and they change over the years. The build evens them out into one table (see [Output Files](#output-files)).

### List and Fetch Files

```python
from ckg_reporter.download import ExporterClient, fetch_mirror

client = ExporterClient()                          # or ExporterClient("http://127.0.0.1:8003/")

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

### Run a Build from Code

```python
from ckg_reporter.builder import build

result = build("data/reporter/sample10", "data/reporter/build10")
print(result.projects, "project rows,", result.project_publications, "paper links")
```

## Output Files

### The Downloaded Copy (`fetch.py`, `fetch_recent.py`)

```text
data/reporter/sample10/
├── manifest.json
└── files/
    ├── EXPPRJ/                  # projects, one file per FY
    │   └── RePORTER_PRJ_C_FY2024.zip
    ├── EXPFND/                  # corrected funding, FY1985 to FY1999
    │   └── RePORTER_PRJFUNDING_C_FY1985_FY1999.zip
    ├── APIPRJ/                  # newest years, from fetch_recent.py
    │   └── RePORTER_PRJ_C_FY2026_API.zip
    ├── EXPPL/                   # link tables, one file per year
    │   └── RePORTER_PUBLNK_C_2024.zip
    ├── EXPCS/                   # clinical studies, all years
    │   └── ClinicalStudies.csv
    └── EXPPAT/                  # patents, all years
        └── Patents.csv
```

Files keep NIH's names. A sampled file keeps the same CSV members, header, and records, each record byte for byte as NIH wrote it; with a rate of 1 the members are identical to NIH's.

`manifest.json` records the sample's rate and salt (or `null` for a whole copy) and, for each file, ExPORTER's listing entry (so a mirror lists it the same way, with the size on disk for sampled files), the `created` date NIH gave it, its MD5 and size, and for sampled files the row counts before and after sampling and the MD5 of NIH's file.

### The Build Directory (`build.py`)

| Path | What It Holds |
|---|---|
| `projects.parquet` | One row per award (application) per fiscal year, sorted by `fiscal_year` and `application_id`. Columns below. |
| `project_publications.parquet` | One row per paper and project: `pmid` and `core_project_num`, without duplicates, sorted by `pmid`. Join it to PubMed on `pmid` and to `projects` on `core_project_num`. |
| `clinical_studies.parquet` | One row per study and project: `core_project_num`, `nct_id`, `study_title`, and `study_status` (such as `RECRUITING`), as NIH wrote them, sorted by `nct_id`. A study can name more than one project. Join it to `projects` on `core_project_num`; `nct_id` is ClinicalTrials.gov's ID. |
| `patents.parquet` | One row per patent and project: `patent_id`, `core_project_num`, `patent_title`, and `patent_org_name`, sorted by `patent_id`. IDs are as NIH wrote them, less the spaces and tabs some start with; a few are `00000000`. |
| `build.json` | A `summary` (below) and the input `files`, each with its `created` date and MD5. |

`projects.parquet` columns, typed and cleaned from ExPORTER's text:

| Column | Type | What It Holds |
|---|---|---|
| `application_id` | `BIGINT` | NIH's ID for this award in this year. Unique within a year; NIH lists a rare award in two years (one in all of ExPORTER in December 2026). |
| `fiscal_year` | `SMALLINT` | The fiscal year (October to September). |
| `core_project_num`, `full_project_num` | `VARCHAR` | Such as `R01CA123456` and `5R01CA123456-07`. The core number is the project across its years. A few hundred non-NIH HHS awards from FY2013 to FY2018 have none, and a sample never keeps them. |
| `subproject_id` | `VARCHAR` | Set on a part of a center grant; its parent award has the same core number and no `subproject_id`. |
| `activity`, `application_type`, `funding_mechanism` | `VARCHAR` | Such as `R01`, `5` (a continuing year), and `Research Projects`. |
| `administering_ic`, `ic_name` | `VARCHAR` | The institute that runs the award, such as `CA` and `National Cancer Institute`. |
| `funding_ics` | `STRUCT(ic, amount)[]` | Each institute's share of the money, by the acronym NIH uses today, such as `NCI`. ExPORTER writes codes (`CA`) in FY2013 to FY2018, mixed with acronyms, and older files name former divisions (`DCT`) and former names (`NCCAM`); the build maps them all, as the RePORTER API pairs codes with acronyms (`ckg_reporter.builder.INSTITUTE_NAMES`), and adds up an institute listed twice in one award. Names it does not know are kept as written. On a subproject it is the subproject's own share, which its parent's already includes. |
| `total_cost` | `BIGINT` | Dollars awarded this year. `NULL` on subprojects: their parent's total already includes them, so summing `total_cost` counts each dollar once. |
| `direct_cost`, `indirect_cost` | `BIGINT` | The split of `total_cost`, from FY2006 on. |
| `total_cost_sub_project` | `BIGINT` | A subproject's own share. |
| `arra_funded` | `BOOLEAN` | Funded by the 2009 Recovery Act. |
| `award_notice_date`, `budget_start`, `budget_end`, `project_start`, `project_end` | `DATE` | ExPORTER writes these three ways over the years; all become dates. |
| `title` | `VARCHAR` | The project title. |
| `spending_categories` | `VARCHAR[]` | NIH's RCDC categories, such as `Cancer`, `Lung`, and `Immunotherapy`, from FY2008 on. |
| `pi_ids`, `pi_names` | `VARCHAR[]` | The principal investigators, in NIH's order, without the `(contact)` mark. |
| `contact_pi_id` | `VARCHAR` | The PI marked `(contact)`, or the only PI. |
| `program_officer` | `VARCHAR` | NIH's program officer. |
| `org_name`, `org_dept`, `org_city`, `org_state`, `org_country` | `VARCHAR` | The organization that received the award. |
| `org_duns`, `org_ipf_code` | `VARCHAR` | The organization's DUNS number and NIH's own ID for it (from FY2006). |
| `ed_inst_type`, `study_section`, `opportunity_number`, `cfda_code` | `VARCHAR` | Institution type, the review panel, the funding opportunity, and the federal program code. |
| `source_file` | `VARCHAR` | The input file the row came from. |

For FY1985 to FY1999, `total_cost`, `total_cost_sub_project`, `funding_ics`, and `org_duns` come from NIH's corrected funding file wherever it has the application. Abstracts, project terms, and public health statements are left out: link to [RePORTER](https://reporter.nih.gov/) for them.

The `summary` in `build.json` describes the finished files: `built_utc`, `projects`, `core_projects`, `min_fiscal_year`, `max_fiscal_year`, `total_cost` (the sum of `total_cost`), `project_publications`, `publications` (distinct PMIDs), `clinical_studies`, `nct_ids` (distinct studies), `patents`, `patent_ids` (distinct patents), `newest_source_created` (the newest date NIH gave a project, funding, or link file; the studies and patents are dated the day they were fetched), and `sample` (`{"rate": ..., "salt": ...}`, or `null`).

### Read the Parquet Files

Any tool that reads Parquet can open the tables. These examples use DuckDB's Python package, which is already installed:

```python
import duckdb

# NIH dollars per year in projects NIH counts as cancer research:
duckdb.sql("""
	SELECT fiscal_year, sum(total_cost) / 1e9 AS billions
	FROM 'data/reporter/build10/projects.parquet'
	WHERE list_contains(spending_categories, 'Cancer')
	GROUP BY 1
	ORDER BY 1
""").show()

# Papers per core project, for NCI-run projects:
duckdb.sql("""
	SELECT p.core_project_num, count(DISTINCT l.pmid) AS papers
	FROM 'data/reporter/build10/project_publications.parquet' AS l
	JOIN (SELECT DISTINCT core_project_num FROM 'data/reporter/build10/projects.parquet' WHERE administering_ic = 'CA') AS p
		USING (core_project_num)
	GROUP BY 1
	ORDER BY 2 DESC
	LIMIT 10
""").show()
```

With a sample, project dollars and counts are a fraction of NIH's, and a few very large awards make dollar totals noisy. The link table is whole, so it links every paper to its projects whether or not they are in the sample.

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP request failed` or timeouts | RePORTER is busy or the connection dropped. Run the same command again; it resumes. |
| `did not send a ZIP file` or `expected CSV` | NIH's document service sent a web page instead of the file, often during maintenance. Run the command again later. |
| A sample mismatch error | The directory was made with another `--rate` or `--salt`. Use the same ones, or a new directory. |
| `has no manifest.json` from `serve.py` or `build.py` | The directory was not filled by `fetch.py`. |
| `The API listed N projects but returned M` from `fetch_recent.py` | Records changed while the year was being pulled. Run it again. |
| `projects were added on` a day, from `fetch_recent.py` | More than 15,000 records were added to the year in one day. Report it; the search needs another split. |
| `read N rows, but the manifest records M` | DuckDB and the sampler disagree on a file's records. Report it with the file name; fetching that file again with `--overwrite` rules out a damaged copy. |
| `Address already in use` from `serve.py` | Another program is using the port. Stop it, or choose another with `--port`. |

## Development

```text
sources/reporter/
├── README.md
├── pyproject.toml
├── scripts/                     # command-line entry points (see Scripts)
│   ├── fetch.py                 # copy or sample ExPORTER's files
│   ├── serve.py                 # serve a local copy at RePORTER's URL paths
│   ├── fetch_recent.py          # the newest fiscal years, through the RePORTER API
│   └── build.py                 # Parquet tables of projects, papers, studies, and patents
├── src/ckg_reporter/
│   ├── download/                # ExPORTER and API clients, manifest, fetch, mirror server
│   ├── sample/                  # sampling by core project number
│   └── builder/                 # the build: CSV files into Parquet, through DuckDB
└── tests/ckg_reporter/          # mirrors src/
```

### Tests

```bash
uv run pytest sources/reporter
```

The tests use small made-up files served by `ExporterMirrorServer` in place of NIH's site, so they run offline.
