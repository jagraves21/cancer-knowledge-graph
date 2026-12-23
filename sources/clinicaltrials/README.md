# ckg_clinicaltrials

The ClinicalTrials.gov source. ClinicalTrials.gov is the National Library of Medicine's (NLM's) public registry of clinical trials: more than 600,000 studies with their phases, status, dates, enrollment, sponsors, conditions, treatments, and related papers. This package helps you get those records and gives them to you as:

- the site's own ZIP of JSON records, one file per trial, whole or sampled;
- the trials first posted in the years you choose, in the same layout.

Native IDs are kept: the NCT ID (such as `NCT00000102`), MeSH UIs for conditions and treatments, PMIDs, and grant numbers. The trials therefore join to any other data that uses those IDs.

Runtime dependencies: `ckg_utils`, `tqdm`.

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
uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/2024 --first-year 2024 --last-year 2024
```

The trials are now in `data/clinicaltrials/2024/ctg-studies.json.zip`. See [Output Files](#output-files) for what it holds.

## Ways to Access the Data

| What You Want | How to Get It |
|---|---|
| Everything | [`fetch.py`](#fetchpy-copy-or-sample-the-trials) downloads every trial (2.8 GB). |
| Certain Years | `fetch.py --first-year 2015 --last-year 2020`, by the date each trial was first posted. |
| A Sample | `fetch.py --rate 0.1` keeps 10% of all trials, from every year. |
| The Newest Records | Run `fetch.py` again. The site rebuilds its data once a day, and there is nothing newer to add. |
| An Offline Copy | `fetch.py` keeps one, and [`serve.py`](#servepy-serve-a-local-copy-at-the-sites-url-paths) serves it at the site's URL paths, so other tools can use it in place of the site. |
| Records Straight into Python | [`TrialsClient`](#search-by-year) asks the site for the trials posted in certain years. |

## About the Data

- **One file for everything.** The site offers all of its trials as one ZIP, with a JSON file per trial at `{last two digits}/{NCT ID}.json`. In December 2026 it held 617,293 trials: 2.8 GB zipped, 10.7 GB unzipped.
- **Rebuilt daily.** The site's API gives the time of its data (`dataTimestamp`). `fetch.py` downloads again only when that has changed, and the new copy replaces the old one whole, so trials that were changed or withdrawn from the site are changed or gone in the copy too.
- **Only the present.** Each record is the trial's latest version. Its earlier versions are not in the download.
- **No checksum.** The site publishes none, so `fetch.py` keeps a copy only when every file in it reads back whole and there are as many as the site says it has.
- **Certain years** come from the site's search, 1,000 trials at a time, because the ZIP cannot be downloaded in part. The records are the same, byte for byte.
- **Registration grew in steps.** Few trials were registered before 2005, when medical journals began to require it (1,787 in 2004, and 12,892 in 2005). Earlier counts show registration habits, not how much research was done.
- **Sampling.** A trial is kept when a hash of its NCT ID and a *salt* falls below the *rate* (0 to 1), with the same hash as PubMed's sampling (`ckg_utils.sample`). A 1% sample is a subset of a 10% sample with the same salt, and a different salt draws an independent sample. A sample still downloads the whole ZIP.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-or-sample-the-trials) | Copies or samples the trials. |
| [`serve.py`](#servepy-serve-a-local-copy-at-the-sites-url-paths) | Serves a local copy at the site's URL paths. |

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

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_clinicaltrials.download` | `TrialsClient` (ClinicalTrials.gov or a mirror), `fetch_mirror` (copy or sample the trials locally, with a `manifest.json`), and `TrialsMirrorServer` (serve that copy at the site's paths). |
| `ckg_clinicaltrials.sample` | `keep_trial`: deterministic sampling by NCT ID with a salt, through `ckg_utils.sample`; `sample_zip` writes a sampled copy of the ZIP. |

### Read Trials from a File

The copy is a ZIP of JSON, so Python's own modules read it:

```python
import json
import zipfile

with zipfile.ZipFile("data/clinicaltrials/2024/ctg-studies.json.zip") as archive:
	for name in archive.namelist():
		protocol = json.loads(archive.read(name))["protocolSection"]
		print(protocol["identificationModule"]["nctId"], protocol["identificationModule"].get("briefTitle"))
```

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

## Output Files

`fetch.py` fills its directory with two files:

| Path | What It Holds |
|---|---|
| `ctg-studies.json.zip` | One JSON file per trial, such as `35/NCT03832335.json`, each byte for byte as the site wrote it. |
| `manifest.json` | Where the trials came from, the sample's rate and salt and the range of years (or `null`), the time of the data, the number of trials kept and read, and the ZIP's size and MD5. |

The fields of a trial are described in the site's [data structure](https://clinicaltrials.gov/data-api/about-api/study-data-structure).

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP request failed` or timeouts | The site is busy or the connection dropped. Run the same command again. A download starts from the beginning. |
| `said it had N trials but sent M, or rebuilt its data` | The site's daily rebuild happened during the download. Run the command again. |
| `did not send a whole ZIP of studies` | The download was cut short, or the site sent a web page instead, often during maintenance. Run the command again later. |
| `use another directory` | The directory was filled with another `--rate`, `--salt`, or range of years. Use the same ones, or a new directory. |
| `HTTP status 404` with `--first-year` or `--last-year` | `--base-url` is a local mirror, which cannot search. Leave it out to ask ClinicalTrials.gov. |
| `has no manifest.json` from `serve.py` | The directory was not filled by `fetch.py`. |
| `Address already in use` from `serve.py` | Another program is using the port. Stop it, or choose another with `--port`. |

## Development

```text
sources/clinicaltrials/
├── README.md
├── pyproject.toml
├── scripts/                     # command-line entry points (see Scripts)
│   ├── fetch.py                 # copy or sample the trials
│   └── serve.py                 # serve a local copy at the site's URL paths
├── src/ckg_clinicaltrials/
│   ├── download/                # the site's API, manifest, fetch, mirror server
│   └── sample/                  # sampling by NCT ID
└── tests/ckg_clinicaltrials/    # mirrors src/
```

### Tests

```bash
uv run pytest sources/clinicaltrials
uv run pytest sources/clinicaltrials -m network   # asks the real site
```

The other tests use small made-up trials and a stand-in for the site, so they run offline.
