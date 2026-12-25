# ckg_drugsfda

The Drugs@FDA source. Drugs@FDA is the U.S. Food and Drug Administration's (FDA's) public record of the drugs it has approved: every application to sell a drug since 1939, the products each one covers, and the date of each approval. This package helps you get that record and gives it to you as:

- the FDA's own ZIP of tab-delimited tables;
- three **Parquet tables**, of applications, products, and submissions, typed and cleaned;
- plain **Python values**, read one row at a time.

Native IDs are kept: the FDA's application number (such as `021335`, for Gleevec). Drugs@FDA has no IDs from other databases, so it joins to them by a drug's name or active ingredient.

Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`.

**Contents**

1. [Quick Start](#quick-start)
2. [About the Data](#about-the-data)
3. [Scripts](#scripts)
4. [Using the Package from Python](#using-the-package-from-python)
5. [Output Files](#output-files)
6. [Troubleshooting](#troubleshooting)
7. [Development](#development)

## Quick Start

From the repository root, after `uv sync --all-packages`. The download is 6 MB, and both steps take a few seconds.

```bash
# 1. The FDA's tables:
uv run sources/drugsfda/scripts/fetch.py --out data/drugsfda/raw

# 2. Build the Parquet tables:
uv run sources/drugsfda/scripts/build.py --in data/drugsfda/raw --out data/drugsfda/build
```

The tables are now in `data/drugsfda/build/`. See [Output Files](#output-files) for what they hold.

## About the Data

- **One small ZIP.** The FDA offers all of [Drugs@FDA's data](https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files) as 12 tab-delimited tables in one ZIP. In December 2026 it held 29,538 applications, 52,184 products, and 194,923 submissions. It is small enough that this package has no sampling and no local mirror to serve.
- **Updated on weekday mornings.** The site says when it wrote the ZIP. `fetch.py` downloads again only when there is a newer one, and the new copy replaces the old one whole. The FDA's servers disagree by a few seconds about the time, so a difference under 10 minutes does not count.
- **No checksum.** The FDA publishes none, so `fetch.py` keeps a copy only when every file in the ZIP reads back whole and the tables this package uses are there.
- **Applications** are of three types: `NDA` (a new drug), `BLA` (a biologic, such as an antibody), and `ANDA` (a generic copy). Leave out `ANDA` when counting new drugs.
- **Submissions** are the original application (`ORIG`) and each later change to it (`SUPPL`). `AP` is an approval, and `TA` a tentative one, for a drug that cannot be sold yet, usually because of a patent.
- **One drug can have several applications.** Gleevec has one for its capsules (2001) and one for its tablets (2003). A drug's first approval is the earliest among its applications.
- **What a drug is for is not in the data.** A supplement with class `EFFICACY` often adds a new use, but nothing says which disease it is for.
- **Cell and gene therapies, vaccines, and blood products are missing.** Another part of the FDA approves those, and Drugs@FDA leaves them out. CAR-T treatments, such as Kymriah and Yescarta, are not here.
- **Unknown dates.** The FDA writes 1900-01-01 for a date it does not have. The build makes it `NULL`.
- **Records do not always meet.** About 1,450 applications have submissions, and 8 have products, but are not in the FDA's own table of applications. The build keeps them as they are, so use a `LEFT JOIN` to see them.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-the-fdas-tables) | Copies the FDA's ZIP. |
| [`build.py`](#buildpy-the-parquet-tables) | Writes the Parquet tables. |

### `fetch.py`: Copy the FDA's Tables

Downloads the ZIP into a local directory. Running it again does nothing until the FDA has a newer one. The older copy stays in place until the new one is complete.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local Directory for the ZIP |
| `--base-url` | The FDA's Site | Site to Copy From |
| `--overwrite` | Off | Download even if the ZIP has not changed. |
| `--no-progress` | Off | Do not draw progress bars. |

### `build.py`: The Parquet Tables

Reads the ZIP in a directory filled by `fetch.py`, and writes `applications.parquet`, `products.parquet`, `submissions.parquet`, and `build.json` (see [Output Files](#output-files)). `--in` can also be the FDA's site: the ZIP is then fetched into a temporary directory inside `--out` that is deleted afterwards.

A line that cannot be read is left out, with a warning, and listed under `invalid` in `build.json`. There were none in December 2026. A table without a column this package needs stops the build.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | A Directory from `fetch.py`, or the FDA's URL |
| `--out` | Required | Output Directory |
| `--no-progress` | Off | Do not draw progress bars. |

```bash
# Straight from the FDA, keeping no copy:
uv run sources/drugsfda/scripts/build.py --in https://www.fda.gov/ --out data/drugsfda/build
```

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_drugsfda.download` | `DrugsClient` (the FDA's site) and `fetch` (copy the ZIP locally, with a `manifest.json`). |
| `ckg_drugsfda.parse` | `iter_rows` yields each row of a table as a `dict`; `parse_date`, `split_ingredients`, and `split_form` turn its text into plain values. |
| `ckg_drugsfda.builder` | `build`: a local directory into the Parquet tables; `TABLES` lists each table's columns and types. |

```python
import zipfile

from ckg_drugsfda.parse import iter_rows, split_ingredients

with zipfile.ZipFile("data/drugsfda/raw/drugsatfda.zip") as archive:
	for row in iter_rows(archive, "Products"):
		print(row["ApplNo"], row["DrugName"], split_ingredients(row["ActiveIngredient"]))
```

`iter_rows` reads any of the ZIP's tables, including those the build does not use, such as `ApplicationDocs`, which has links to labels and approval letters. It yields a `BadRow` for a line with the wrong number of values.

## Output Files

### The Downloaded Copy (`fetch.py`)

| Path | What It Holds |
|---|---|
| `drugsatfda.zip` | The FDA's ZIP, byte for byte. |
| `manifest.json` | Where the ZIP came from, when the FDA wrote it, and its size and MD5. |

### The Build Directory (`build.py`)

| Path | What It Holds |
|---|---|
| `applications.parquet` | One row per application, sorted by `appl_no`. |
| `products.parquet` | One row per product, which is one strength and form of an application's drug. |
| `submissions.parquet` | One row per submission: the original application and each supplement. |
| `build.json` | A `summary` (below), and the lines left out as `invalid`. |

A value the FDA does not give is `NULL` or an empty list. Names and codes are as the FDA writes them, mostly in capitals.

`applications.parquet` columns:

| Column | Type | What It Holds |
|---|---|---|
| `appl_no` | `VARCHAR` | The FDA's application number, six digits with leading zeros. |
| `appl_type` | `VARCHAR` | `NDA`, `BLA`, or `ANDA`. |
| `sponsor` | `VARCHAR` | The company that holds the application now, often shortened. |
| `first_approved` | `DATE` | The earliest approval of an original submission; `NULL` if there is none, or its date is unknown. |
| `notes` | `VARCHAR` | The FDA's public notes. |

`products.parquet` columns:

| Column | Type | What It Holds |
|---|---|---|
| `appl_no`, `product_no` | `VARCHAR` | The application, and the product's number within it. |
| `drug_name` | `VARCHAR` | The brand name, or the generic name if it has none. |
| `active_ingredients` | `VARCHAR[]` | Such as `[IMATINIB MESYLATE]`; a combination has several. |
| `form`, `route` | `VARCHAR` | Such as `CAPSULE` and `ORAL`. |
| `strength` | `VARCHAR` | Such as `EQ 100MG BASE`, sometimes with a note. |
| `marketing_status` | `VARCHAR` | `Prescription`, `Over-the-counter`, `Discontinued`, or `None (Tentative Approval)`. |

`submissions.parquet` columns:

| Column | Type | What It Holds |
|---|---|---|
| `appl_no` | `VARCHAR` | The application. |
| `submission_type`, `submission_no` | `VARCHAR`, `INTEGER` | `ORIG` or `SUPPL`, and its number within the application. |
| `status`, `status_date` | `VARCHAR`, `DATE` | `AP` (approved) or `TA` (tentatively approved), and when. |
| `class_code`, `class_description` | `VARCHAR` | What kind it is, such as `TYPE 1` (`Type 1 - New Molecular Entity`), `EFFICACY`, or `LABELING`. |
| `review_priority` | `VARCHAR` | Such as `PRIORITY` or `STANDARD`. |
| `orphan` | `BOOLEAN` | Whether the FDA marks it as for a rare disease. |
| `notes` | `VARCHAR` | The FDA's public notes. |

For an application's labels, letters, and reviews, link to `https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo={appl_no}`.

The `summary` in `build.json` describes the finished files: `built_utc`, `last_modified` (when the FDA wrote the ZIP), `applications`, `products`, `submissions`, `approved_applications` (those with a `first_approved`), `min_first_approved`, and `max_first_approved`.

### Read the Parquet Files

Any tool that reads Parquet can open the tables. This example uses DuckDB's Python package, which is already installed:

```python
import duckdb

# New drugs (new molecular entities) by the year they were approved:
duckdb.sql("""
	SELECT year(first_approved) AS year, count(DISTINCT appl_no) AS new_drugs
	FROM 'data/drugsfda/build/applications.parquet'
	JOIN 'data/drugsfda/build/submissions.parquet' USING (appl_no)
	WHERE submission_type = 'ORIG' AND status = 'AP' AND class_code LIKE 'TYPE 1%' AND class_code != 'TYPE 10'
	GROUP BY year
	ORDER BY year DESC
""").show()
```

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP stream failed` or `The download of ... failed` | The site is busy or the connection dropped. Run the same command again. |
| `did not send a whole ZIP` | The download was cut short, or the site sent a web page instead. Run the command again later. |
| `sent a ZIP without ...` or `has no column ...` | The FDA changed its tables. Compare them with `TABLE_COLUMNS` in `ckg_drugsfda.parse`. |
| `has no manifest.json` | The directory was not filled by `fetch.py`. |

## Development

```text
sources/drugsfda/
├── README.md
├── pyproject.toml
├── scripts/                  # command-line entry points (see Scripts)
│   ├── fetch.py              # copy the FDA's ZIP
│   └── build.py              # Parquet tables
├── src/ckg_drugsfda/
│   ├── download/             # the FDA's site, manifest, fetch
│   ├── parse/                # rows and values from the tables in the ZIP
│   └── builder/              # the build: tables into Parquet, through DuckDB
└── tests/ckg_drugsfda/       # mirrors src/
```

### Tests

```bash
uv run pytest sources/drugsfda
uv run pytest sources/drugsfda -m network   # asks the real site
```

The other tests use a few rows of the FDA's tables and a stand-in for the site, so they run offline.
