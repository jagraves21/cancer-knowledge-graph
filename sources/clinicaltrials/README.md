# ckg_clinicaltrials

The ClinicalTrials.gov source. ClinicalTrials.gov is the National Library of Medicine's (NLM's) public registry of clinical trials: more than 600,000 studies with their phases, status, dates, enrollment, sponsors, conditions, treatments, and related papers. This package helps you get those records and gives them to you as:

- the site's own ZIP of JSON records, one file per trial, whole or sampled;
- the trials first posted in the years you choose, in the same layout;
- five **Parquet tables**, of trials, their MeSH terms, treatments, papers, and grants;
- plain **Python values**, read one trial at a time.

Native IDs are kept: the NCT ID (such as `NCT00000102`), MeSH UIs for conditions and treatments, PMIDs, and grant numbers. The trials therefore join to any other data that uses those IDs.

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

From the repository root, after `uv sync --all-packages`. This downloads the trials first posted in 2024, about 44,000 of them, in a minute or two.

```bash
# 1. The trials first posted in 2024:
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/2024 --first-year 2024 --last-year 2024

# 2. Build the Parquet tables:
uv run sources/clinicaltrials/scripts/build.py --in data/clinicaltrials/2024 --out data/clinicaltrials/build-2024
```

The tables are now in `data/clinicaltrials/build-2024/`. See [Output Files](#output-files) for what they hold.

## Ways to Access the Data

| What You Want | How to Get It |
|---|---|
| Everything | [`fetch.py`](#fetchpy-copy-or-sample-the-trials) downloads every trial (2.8 GB). |
| Certain Years | `fetch.py --first-year 2015 --last-year 2020`, by the date each trial was first posted. |
| A Sample | `fetch.py --rate 0.1` keeps 10% of all trials, from every year. |
| The Newest Records | Run `fetch.py` again. The site rebuilds its data once a day, and there is nothing newer to add. |
| An Offline Copy | `fetch.py` keeps one, and [`serve.py`](#servepy-serve-a-local-copy-at-the-sites-url-paths) serves it at the site's URL paths, so other tools can use it in place of the site. |
| Ready-Made Parquet Files | [`build.py`](#buildpy-the-parquet-tables) writes them, from a local copy or straight from the site. |
| Records Straight into Python | [`iter_trials`](#read-trials-from-a-file) reads a local copy, and [`TrialsClient`](#search-by-year) asks the site for the trials posted in certain years. |

## About the Data

- **One file for everything.** The site offers all of its trials as one ZIP, with a JSON file per trial at `{last two digits}/{NCT ID}.json`. In December 2026 it held 617,293 trials: 2.8 GB zipped, 10.7 GB unzipped.
- **Rebuilt daily.** The site's API gives the time of its data (`dataTimestamp`). `fetch.py` downloads again only when that has changed, and the new copy replaces the old one whole, so trials that were changed or withdrawn from the site are changed or gone in the copy too.
- **Only the present.** Each record is the trial's latest version. Its earlier versions are not in the download.
- **No checksum.** The site publishes none, so `fetch.py` keeps a copy only when every file in it reads back whole and there are as many as the site says it has.
- **Certain years** come from the site's search, 1,000 trials at a time, because the ZIP cannot be downloaded in part. The records are the same, byte for byte.
- **Registration grew in steps.** Few trials were registered before 2005, when medical journals began to require it (1,787 in 2004, and 12,892 in 2005). Earlier counts show registration habits, not how much research was done.
- **MeSH terms** are matched by the site to the sponsor's own words. About one trial in five has no MeSH term for its conditions, and more than half have none for their treatments, so counts by MeSH term miss some trials. In December 2026, about 14,000 trials without a condition term named a cancer or a tumor in their own words.
- **Papers** come in three kinds. `RESULT` papers are those the sponsor lists as reporting the trial, `DERIVED` papers are those the site found itself because they name the trial, and `BACKGROUND` papers are earlier work the sponsor cites. Leave out `BACKGROUND` when counting papers about a trial.
- **Treatment names** are the sponsor's wording, often with a dose, and a placebo is listed like any other treatment. The same drug can appear under many names.
- **Sampling.** A trial is kept when a hash of its NCT ID and a *salt* falls below the *rate* (0 to 1), with the same hash as PubMed's sampling (`ckg_utils.sample`). A 1% sample is a subset of a 10% sample with the same salt, and a different salt draws an independent sample. A sample still downloads the whole ZIP.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-or-sample-the-trials) | Copies or samples the trials. |
| [`serve.py`](#servepy-serve-a-local-copy-at-the-sites-url-paths) | Serves a local copy at the site's URL paths. |
| [`build.py`](#buildpy-the-parquet-tables) | Writes the Parquet tables. |

### `fetch.py`: Copy or Sample the Trials

Downloads the trials into a local directory: all of them, a sample, or those first posted in certain years. Running it again does nothing until the site has newer data. The older copy stays in place until the new one is complete, so a whole copy needs about 6 GB free while it updates.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local directory standing for ClinicalTrials.gov. |
| `--base-url` | ClinicalTrials.gov | Site to copy from, such as a mirror started by `serve.py`. |
| `--first-year` | None | Only trials first posted in this year or later. |
| `--last-year` | None | Only trials first posted in this year or earlier. |
| `--rate` | All Trials | Keep this fraction of trials, from 0 to 1. |
| `--salt` | `""` | Salt for the NCT ID hash; another salt gives another sample. |
| `--overwrite` | Off | Download even if the data has not changed. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# Every trial (2.8 GB):
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/raw

# A 10% sample (downloads everything, keeps about 10%):
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/sample10 --rate 0.1
```

A directory remembers its rate, salt, and years; fetching into it with different ones is an error, so a directory never changes what it holds unnoticed.

### `serve.py`: Serve a Local Copy at the Site's URL Paths

Serves a directory filled by `fetch.py` at `http://127.0.0.1:8004/`, answering the same requests as ClinicalTrials.gov for the time of the data, the number of trials, and the ZIP. Use it to draw samples without downloading again. It cannot search, so `--first-year` and `--last-year` do not work with it.

| Option | Default | What It Does |
|---|---|---|
| `--root` | Required | Local ClinicalTrials.gov directory to serve. |
| `--host` | `127.0.0.1` | Interface to bind; `0.0.0.0` lets other machines connect. |
| `--port` | `8004` | Port to bind. |

```bash
# Serve the whole copy...
uv run sources/clinicaltrials/scripts/serve.py --root data/clinicaltrials/raw

# ...and, in another terminal, draw a 1% sample from it.
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/sample1 --rate 0.01 \
	--base-url http://127.0.0.1:8004/
```

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

The port is 8004 so it can run beside the MeSH mirror (8001), the PubMed mirror (8002), and the RePORTER mirror (8003).

### `build.py`: The Parquet Tables

Reads every trial in a directory filled by `fetch.py`, and writes `trials.parquet`, `trial_mesh.parquet`, `trial_interventions.parquet`, `trial_publications.parquet`, `trial_grants.parquet`, and `build.json` (see [Output Files](#output-files)). It reads everything again on each run; the whole registry takes a minute or two on four processes. `--in` can also be a site, ClinicalTrials.gov or a mirror: the trials are then fetched into a temporary directory inside `--out` that is deleted afterwards.

A file that cannot be read as a trial is left out of every table, with a warning, and listed under `invalid` in `build.json`. There were none in December 2026.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | A directory from `fetch.py`, or a site URL (ClinicalTrials.gov or a mirror). |
| `--out` | Required | Output directory. |
| `--first-year`, `--last-year` | None | With ClinicalTrials.gov's URL: only trials first posted in these years, as for `fetch.py`. |
| `--rate`, `--salt` | All Trials, `""` | With a URL: keep this fraction of trials, as for `fetch.py`. |
| `--workers` | Up to 4 | Processes for reading trials. They stop with the build, even when it is killed. |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# From a local copy:
uv run sources/clinicaltrials/scripts/build.py --in data/clinicaltrials/raw --out data/clinicaltrials/build

# Straight from the site, the trials first posted in 2024, keeping no copy:
uv run sources/clinicaltrials/scripts/build.py --in https://clinicaltrials.gov/ \
	--out data/clinicaltrials/build-quick --first-year 2024 --last-year 2024
```

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_clinicaltrials.download` | `TrialsClient` (ClinicalTrials.gov or a mirror), `fetch_mirror` (copy or sample the trials locally, with a `manifest.json`), and `TrialsMirrorServer` (serve that copy at the site's paths). |
| `ckg_clinicaltrials.sample` | `keep_trial`: deterministic sampling by NCT ID with a salt, through `ckg_utils.sample`; `sample_zip` writes a sampled copy of the ZIP. |
| `ckg_clinicaltrials.parse` | `iter_trials` yields each trial of a ZIP as a `dict` of the site's JSON. |
| `ckg_clinicaltrials.helpers` | `get_*` functions that turn a trial into plain values and small dataclasses: IDs, titles, status, dates, design, sponsors, MeSH terms, treatments, papers, and grants. |
| `ckg_clinicaltrials.builder` | `build`: a local directory into the Parquet tables; `TABLES` lists each table's columns and types; `trial_rows` gives one trial's rows. |

### Read Trials from a File

```python
from ckg_clinicaltrials.helpers import get_condition_mesh, get_nct_id, get_phases, get_start_date
from ckg_clinicaltrials.parse import iter_trials

for trial in iter_trials("data/clinicaltrials/2024/ctg-studies.json.zip"):
	nct_id = get_nct_id(trial)                                # "NCT06200000"
	phases = get_phases(trial)                                # ["PHASE1", "PHASE2"]
	start = get_start_date(trial)                             # TrialDate(value, month_only, kind), or None
	terms = [term.ui for term in get_condition_mesh(trial)]   # ["D008175"]
```

`trial` is the site's JSON as a `dict`, so anything without a helper, such as eligibility criteria and posted results, can be read from it directly.

### Search by Year

```python
from ckg_clinicaltrials.download import TrialsClient

client = TrialsClient()                        # waits 1.2 seconds between requests
print(client.data_timestamp())                 # when the site last rebuilt its data
print(client.count_posted(2024, 2024))         # trials first posted in 2024

for page in client.iter_posted(2024, 2024):    # lists of up to 1,000 trials
	for trial in page:
		print(trial["protocolSection"]["identificationModule"]["nctId"])
```

### Sample Trials

```python
from ckg_clinicaltrials.sample import keep_trial

keep_trial("NCT00000102", 0.1)             # same answer every time
keep_trial("NCT00000102", 0.1, salt="b")   # an independent sample
```

### Run a Build from Code

```python
from ckg_clinicaltrials.builder import build


def main():
	result = build("data/clinicaltrials/raw", "data/clinicaltrials/build", workers=4)
	print(result.trials, "trials,", result.trial_publications, "paper links")


if __name__ == "__main__":
	main()
```

With more than one worker, the `if __name__ == "__main__":` guard is required: on every platform the build starts its processes by re-importing your script.

## Output Files

### The Downloaded Copy (`fetch.py`)

| Path | What It Holds |
|---|---|
| `ctg-studies.json.zip` | One JSON file per trial, such as `35/NCT03832335.json`, each byte for byte as the site wrote it. |
| `manifest.json` | Where the trials came from, the sample's rate and salt and the range of years (or `null`), the time of the data, the number of trials kept and read, and the ZIP's size and MD5. |

The fields of a trial are described in the site's [data structure](https://clinicaltrials.gov/data-api/about-api/study-data-structure).

### The Build Directory (`build.py`)

| Path | What It Holds |
|---|---|
| `trials.parquet` | One row per trial (columns below). |
| `trial_mesh.parquet` | One row per trial and MeSH term: `nct_id`, `ui`, `name` (as the site writes it), and `kind` (`condition` or `intervention`). Broader terms are not included; join to the tree numbers the [MeSH source](../mesh/README.md) builds. A `ui` that starts with `C` is a supplementary concept, such as a new drug, which is not in the tree or in the MeSH source's `descriptors`, so `name` is the only name it has. |
| `trial_interventions.parquet` | One row per trial and treatment: `nct_id`, `position`, `type` (such as `DRUG` or `PROCEDURE`), `name`, and `other_names`, in the sponsor's words. |
| `trial_publications.parquet` | One row per trial and paper: `nct_id`, `pmid`, and `type` (`RESULT`, `DERIVED`, or `BACKGROUND`). Join it to PubMed on `pmid`. |
| `trial_grants.parquet` | One row per trial and grant or contract: `nct_id`, `grant_id` as the site writes it, `type` (the agency, such as `NIH`, or `OTHER_GRANT`), and `core_project_num`. Join it to RePORTER's `projects` on `core_project_num`, which is `NULL` for other funders and for IDs in no known form. |
| `build.json` | A `summary` (below), and the files left out as `invalid`. |

`trials.parquet` columns. Codes are as the site writes them, and a value the trial does not give is `NULL` or an empty list:

| Column | Type | What It Holds |
|---|---|---|
| `nct_id` | `VARCHAR` | ClinicalTrials.gov's ID, such as `NCT00000102`. |
| `nct_id_aliases` | `VARCHAR[]` | Older or duplicate NCT IDs that now lead to this trial. |
| `org_study_id` | `VARCHAR` | The sponsor's own ID for the trial. |
| `brief_title`, `official_title`, `acronym` | `VARCHAR` | The trial's names. |
| `study_type` | `VARCHAR` | `INTERVENTIONAL`, `OBSERVATIONAL`, or `EXPANDED_ACCESS`. |
| `phases` | `VARCHAR[]` | Such as `[PHASE1, PHASE2]` for a Phase 1/2 trial. `[NA]` is an interventional study without phases, such as one of a device. |
| `status` | `VARCHAR` | Such as `RECRUITING`, `COMPLETED`, or `TERMINATED`. `UNKNOWN` is a trial past its completion date whose status has not been confirmed for two years, and `WITHHELD` one the site lists with almost no details. |
| `why_stopped` | `VARCHAR` | Why the trial stopped early, in the sponsor's words. |
| `start_date`, `primary_completion_date`, `completion_date` | `DATE` | The trial's dates. One given only to the month is stored as the first of that month. Dates are kept as given, and a few are not believable, such as 1900 or 2099. |
| `start_date_month_only`, and the same for the other two | `BOOLEAN` | Whether the date was given only to the month. |
| `start_date_type`, and the same for the other two | `VARCHAR` | `ACTUAL` or `ESTIMATED`; `NULL` on older trials that do not say. |
| `first_submitted`, `first_posted`, `results_first_posted`, `last_updated` | `DATE` | When the trial was sent to the site, appeared there, had results appear, and last changed. |
| `enrollment`, `enrollment_type` | `BIGINT`, `VARCHAR` | How many participants, and whether that is `ACTUAL` or `ESTIMATED`. |
| `lead_sponsor`, `lead_sponsor_class` | `VARCHAR` | Who runs the trial, and the site's class for it, such as `INDUSTRY` or `NIH`. Universities, hospitals, and foundations are all `OTHER`. |
| `collaborators` | `STRUCT(name, class)[]` | The other organizations that support it. |
| `primary_purpose`, `allocation`, `intervention_model`, `masking` | `VARCHAR` | The design of an interventional study, such as `TREATMENT`, `RANDOMIZED`, `PARALLEL`, and `DOUBLE`. |
| `observational_model`, `time_perspective` | `VARCHAR` | The design of an observational study, such as `COHORT` and `PROSPECTIVE`. |
| `sex`, `minimum_age`, `maximum_age` | `VARCHAR` | Who can take part. Ages are text, such as `18 Years`. |
| `conditions` | `VARCHAR[]` | What the trial studies, in the sponsor's words. |
| `countries`, `sites` | `VARCHAR[]`, `INTEGER` | The countries with a site, and how many sites there are. |
| `has_results` | `BOOLEAN` | Whether results are posted on the site. |

Descriptions, eligibility criteria, site addresses, and the posted results themselves are left out: link to `https://clinicaltrials.gov/study/{nct_id}` for them.

The `summary` in `build.json` describes the finished files: `built_utc`, `data_timestamp` (the site's time for its data), `trials`, `interventional_trials`, `min_first_posted`, `max_first_posted`, `trial_mesh`, `trial_interventions`, `trial_publications`, `publications` (distinct PMIDs), `trial_grants`, `core_projects` (distinct core project numbers), `sample` (`{"rate": ..., "salt": ...}`, or `null`), and `years` (`{"first": ..., "last": ...}`, or `null` for all).

### Read the Parquet Files

Any tool that reads Parquet can open the tables. These examples use DuckDB's Python package, which is already installed:

```python
import duckdb

# Interventional trials started each year, by phase:
duckdb.sql("""
	SELECT year(start_date) AS year, array_to_string(phases, '/') AS phase, count(*) AS trials
	FROM 'data/clinicaltrials/build/trials.parquet'
	WHERE study_type = 'INTERVENTIONAL'
	GROUP BY ALL
	ORDER BY ALL
""").show()

# The trials with the most papers about them:
duckdb.sql("""
	SELECT nct_id, brief_title, count(DISTINCT pmid) AS papers
	FROM 'data/clinicaltrials/build/trial_publications.parquet'
	JOIN 'data/clinicaltrials/build/trials.parquet' USING (nct_id)
	WHERE type IN ('RESULT', 'DERIVED')
	GROUP BY ALL
	ORDER BY papers DESC
	LIMIT 10
""").show()
```

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP request failed` or timeouts | The site is busy or the connection dropped. Run the same command again. A download starts from the beginning. |
| `said it had N trials but sent M, or rebuilt its data` | The site's daily rebuild happened during the download. Run the command again. |
| `did not send a whole ZIP of studies` | The download was cut short, or the site sent a web page instead, often during maintenance. Run the command again later. |
| `use another directory` | The directory was filled with another `--rate`, `--salt`, or range of years. Use the same ones, or a new directory. |
| `HTTP status 404` with `--first-year` or `--last-year` | `--base-url` is a local mirror, which cannot search. Leave it out to ask ClinicalTrials.gov. |
| `has no manifest.json` from `serve.py` or `build.py` | The directory was not filled by `fetch.py`. |
| `holds N trials, but the manifest records M` | The ZIP was changed after `fetch.py` wrote it. Fetch it again with `--overwrite`. |
| `BrokenProcessPool` when calling `build` from Python | Add the `if __name__ == "__main__":` guard (see [Run a Build from Code](#run-a-build-from-code)). |
| `Address already in use` from `serve.py` | Another program is using the port. Stop it, or choose another with `--port`. |

## Development

```text
sources/clinicaltrials/
├── README.md
├── pyproject.toml
├── scripts/                     # command-line entry points (see Scripts)
│   ├── fetch.py                 # copy or sample the trials
│   ├── serve.py                 # serve a local copy at the site's URL paths
│   └── build.py                 # Parquet tables
├── src/ckg_clinicaltrials/
│   ├── download/                # the site's API, manifest, fetch, mirror server
│   ├── sample/                  # sampling by NCT ID
│   ├── parse/                   # stream trials from the ZIP
│   ├── helpers/                 # plain Python values from a trial
│   └── builder/                 # the build: trials into Parquet, through DuckDB
└── tests/ckg_clinicaltrials/    # mirrors src/
```

### Tests

```bash
uv run pytest sources/clinicaltrials
uv run pytest sources/clinicaltrials -m network   # asks the real site
```

The other tests use small made-up trials and a stand-in for the site, so they run offline.
