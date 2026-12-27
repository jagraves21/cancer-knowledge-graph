# ckg_chembl

The ChEMBL source. [ChEMBL](https://www.ebi.ac.uk/chembl/) is a database of drugs and drug-like molecules, run by the European Bioinformatics Institute (EMBL-EBI). This package takes one part of it: the drugs that have been approved, every name they go by, the diseases they are approved for, and the genes they act on. It gives you:

- ChEMBL's own JSON records, in a local copy;
- five **Parquet tables**, of drugs, their names, their indications, the evidence for each, and their targets.

Native IDs are kept: ChEMBL IDs (such as `CHEMBL941`, for imatinib), MeSH UIs and EFO IDs for diseases, and the IDs of trials, labels, and regulators' pages. The indications therefore join to any other data that uses MeSH UIs or NCT IDs, and the names join to sources that have only a drug's name, such as [Drugs@FDA](../drugsfda/README.md). The targets join on a gene's official symbol, such as `ABL1`.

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

From the repository root, after `uv sync --all-packages`. The download is about 33 MB. How long it takes depends on ChEMBL's site, which can be slow: from a few minutes to about ten.

```bash
# 1. The approved drugs, their indications, and their targets:
uv run sources/chembl/scripts/fetch.py --out data/chembl/raw

# 2. Build the Parquet tables:
uv run sources/chembl/scripts/build.py --in data/chembl/raw --out data/chembl/build
```

The tables are now in `data/chembl/build/`. See [Output Files](#output-files) for what they hold.

## About the Data

- **Only approved drugs.** ChEMBL gives each molecule the highest phase it has reached, and 4 means approved. This package asks for those molecules, and for the indications that have reached phase 4. In release 37 (May 2026) there were 4,225 drugs and 8,683 indications.
- **Approved anywhere.** Not only in the U.S.: some drugs are approved only in Europe or elsewhere. [`indication_refs`](#the-build-directory-buildpy) says where each indication comes from, and `FDA` and `DailyMed` (U.S. drug labels) are the U.S. ones.
- **Some indications rest on trials alone, or on a drug class.** An indication whose only references are `ClinicalTrials` and `ATC` (the World Health Organization's drug classes) may not be on any label. Ask for one of the types `FDA`, `DailyMed`, or `EMA` when that matters.
- **A few indications belong to drugs that are not in `drugs`.** ChEMBL marks these indications as approved but the drug itself as still in trials: 196 rows and 144 drugs in release 37. Joining to `drugs` leaves them out.
- **Diseases have MeSH UIs.** ChEMBL adds them, so nothing is matched by hand. Some are broad, such as Neoplasms, and a drug's list of diseases can be incomplete.
- **A target can be many genes.** Some drugs act on a group of similar proteins, or a complex of several, and ChEMBL lists every gene in it: paclitaxel has 15 tubulin genes. Count the genes per `target_chembl_id` when that matters.
- **Many drugs have no gene.** Some damage DNA, or are cell therapies or scan agents. Others act on a microbe, so keep `organism = 'Homo sapiens'` for human genes.
- **A target is not a reason.** A drug's targets are the same for every disease, so a gene can be listed that does not matter in one of them.
- **`first_approval` is a year, for the drug.** It is when the drug was first approved for anything. ChEMBL does not say when each later indication was added. Its year is sometimes later than the FDA's, and about 1 in 10 drugs have none; use [Drugs@FDA](../drugsfda/README.md) for U.S. dates where it has the drug.
- **Salts and parents.** The form of a drug that is sold is often a salt, such as imatinib mesylate, with a ChEMBL ID of its own. `parent_chembl_id` is the drug without the salt. Join and count on it.
- **New releases come two or three times a year**, so the newest drugs are missing. `fetch.py` downloads again only when there is a new release.
- **License.** ChEMBL is under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Credit ChEMBL where its data is shown, and share data made from it under the same license.
- **No sampling and no local mirror**, unlike the larger sources, because there is little data.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-the-approved-drugs) | Copies the approved drugs, their indications, and their targets. |
| [`build.py`](#buildpy-the-parquet-tables) | Writes the Parquet tables. |

### `fetch.py`: Copy the Approved Drugs

Downloads the records in pages of 100, and saves each page as it arrives. If it stops, run the same command again: it fetches only the pages that are missing. The older release stays in place until the new one is complete, and is then deleted. A copy made before this script downloaded targets gets only those.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local Directory for the Records |
| `--base-url` | ChEMBL's Web Services | Site to Copy From |
| `--workers` | 4 | Pages to Ask for at Once |
| `--overwrite` | Off | Download every page again. |
| `--no-progress` | Off | Do not draw progress bars. |

### `build.py`: The Parquet Tables

Reads the pages in a directory filled by `fetch.py`, and writes `drugs.parquet`, `drug_names.parquet`, `drug_indications.parquet`, `indication_refs.parquet`, `drug_targets.parquet`, and `build.json` (see [Output Files](#output-files)). It takes a few seconds.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | A Directory from `fetch.py` |
| `--out` | Required | Output Directory |
| `--no-progress` | Off | Do not draw progress bars. |

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_chembl.download` | `ChemblClient` (ChEMBL's web services), `fetch` (copy the records locally, with a `manifest.json`), and `Manifest`, whose `read` gives the records back. |
| `ckg_chembl.builder` | `build`: a local directory into the Parquet tables; `TABLES` lists each table's columns and types. |

```python
from ckg_chembl.download import RESOURCES, Manifest

molecules, indications, mechanisms, targets = RESOURCES

for drug in Manifest.load("data/chembl/raw").read(molecules):
	print(drug["molecule_chembl_id"], drug["pref_name"], drug["first_approval"])
```

## Output Files

### The Downloaded Copy (`fetch.py`)

| Path | What It Holds |
|---|---|
| `ChEMBL_37/molecule/*.json` | The approved drugs, 100 to a file, in a directory named after the release. |
| `ChEMBL_37/drug_indication/*.json` | Their indications, in the same way. |
| `ChEMBL_37/mechanism/*.json` | How each drug works, and the ID of its target, in the same way. |
| `ChEMBL_37/target/*.json` | Those targets, with the genes behind each, 50 to a file. |
| `manifest.json` | Where the records came from, the release and its date, and how many records there are. |

### The Build Directory (`build.py`)

`drugs.parquet`, one row per approved drug:

| Column | Type | What It Holds |
|---|---|---|
| `chembl_id` | `VARCHAR` | Such as `CHEMBL1642`, for imatinib mesylate. |
| `parent_chembl_id` | `VARCHAR` | The drug without its salt, such as `CHEMBL941`; the drug itself if it has no salt. |
| `name` | `VARCHAR` | ChEMBL's name for it, such as `IMATINIB MESYLATE`. |
| `molecule_type` | `VARCHAR` | Such as `Small molecule` or `Antibody`. |
| `first_approval` | `INTEGER` | The year it was first approved, or `NULL` if ChEMBL does not know. |
| `withdrawn` | `BOOLEAN` | Whether it has been withdrawn from sale somewhere. |

`drug_names.parquet`, one row per drug and name:

| Column | Type | What It Holds |
|---|---|---|
| `chembl_id`, `parent_chembl_id` | `VARCHAR` | As in `drugs`. |
| `name` | `VARCHAR` | A generic name, brand name, or research code. Names that differ only in capitals are one row, so compare them with `upper(name)`. |
| `types` | `VARCHAR[]` | The kinds of name ChEMBL gives, such as `INN` or `TRADE_NAME`, and `PREFERRED` for the one in `drugs`. |

`drug_indications.parquet`, one row per drug and disease as ChEMBL lists them. A drug and its salt can both list the same disease, so count distinct `parent_chembl_id`:

| Column | Type | What It Holds |
|---|---|---|
| `drugind_id` | `BIGINT` | ChEMBL's ID for the row. |
| `chembl_id`, `parent_chembl_id` | `VARCHAR` | As in `drugs`. |
| `mesh_ui`, `mesh_name` | `VARCHAR` | The disease in MeSH, such as `D015464`. |
| `efo_id`, `efo_name` | `VARCHAR` | The disease in the Experimental Factor Ontology. |

`indication_refs.parquet`, one row per piece of evidence:

| Column | Type | What It Holds |
|---|---|---|
| `drugind_id` | `BIGINT` | The row of `drug_indications` it supports. |
| `type` | `VARCHAR` | `FDA`, `DailyMed`, `EMA`, `ATC`, `USAN`, `INN`, or `ClinicalTrials`. |
| `ref_id` | `VARCHAR` | The ID there, such as an NCT ID for `ClinicalTrials`. |

`drug_targets.parquet`, one row per drug, way it works, and gene of its target. A drug and its salt can both be listed, so count distinct `parent_chembl_id`:

| Column | Type | What It Holds |
|---|---|---|
| `mec_id` | `BIGINT` | ChEMBL's ID for the way the drug works. |
| `chembl_id`, `parent_chembl_id` | `VARCHAR` | As in `drugs`. |
| `mechanism` | `VARCHAR` | Such as `Bcr/Abl fusion protein inhibitor`. |
| `action` | `VARCHAR` | Such as `INHIBITOR`, or `NULL`. |
| `target_chembl_id`, `target_name` | `VARCHAR` | What the drug acts on, or `NULL` if ChEMBL names no target. |
| `target_type` | `VARCHAR` | Such as `SINGLE PROTEIN` or `PROTEIN FAMILY`. |
| `organism` | `VARCHAR` | Such as `Homo sapiens`, or a microbe. |
| `accession` | `VARCHAR` | The protein in UniProt, such as `P00519`, or an Ensembl ID for RNA. |
| `gene_symbol` | `VARCHAR` | The gene's official symbol, such as `ABL1`, or `NULL` if it has none. |

The `summary` in `build.json` describes the finished files: `built_utc`, `release`, `release_date`, the rows of each table, `diseases` (distinct MeSH UIs), and `genes` (distinct human gene symbols).

### Read the Parquet Files

Any tool that reads Parquet can open the tables. This example uses DuckDB's Python package, which is already installed:

```python
import duckdb

# Drugs with a U.S. label for chronic myeloid leukemia, oldest first:
duckdb.sql("""
	SELECT min(first_approval) AS first_approval, min_by(name, len(name)) AS drug
	FROM 'data/chembl/build/drug_indications.parquet'
	JOIN 'data/chembl/build/indication_refs.parquet' USING (drugind_id)
	JOIN 'data/chembl/build/drugs.parquet' USING (parent_chembl_id)
	WHERE mesh_ui = 'D015464' AND type IN ('FDA', 'DailyMed')
	GROUP BY parent_chembl_id
	ORDER BY ALL
""").show()

# Approved drugs that act on EGFR:
duckdb.sql("""
	SELECT DISTINCT mechanism, action, drugs.name
	FROM 'data/chembl/build/drug_targets.parquet'
	JOIN 'data/chembl/build/drugs.parquet' USING (chembl_id)
	WHERE gene_symbol = 'EGFR' AND organism = 'Homo sapiens'
	ORDER BY ALL
""").show()
```

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP request failed` or `did not send a whole reply` | The site is busy or the connection dropped. Run the same command again; it goes on where it stopped. |
| `did not send every record` or `changed its release` | ChEMBL changed its data during the download. Run the command again. |
| `has no manifest.json` from `build.py` | The directory was not filled by `fetch.py`, or its first download has not finished. |
| `has no target records` | The copy was made before `fetch.py` downloaded targets. Run `fetch.py` again. |
| `holds N records of ...` | Pages were deleted after the download. Fetch them again with `--overwrite`. |

## Development

```text
sources/chembl/
├── README.md
├── pyproject.toml
├── scripts/                # command-line entry points (see Scripts)
│   ├── fetch.py            # copy the approved drugs, their indications, and their targets
│   └── build.py            # Parquet tables
├── src/ckg_chembl/
│   ├── download/           # ChEMBL's web services, manifest, fetch
│   └── builder/            # the build: records into Parquet, through DuckDB
└── tests/ckg_chembl/       # mirrors src/
```

### Tests

```bash
uv run pytest sources/chembl
uv run pytest sources/chembl -m network   # asks the real site
```

The other tests use small made-up records and a stand-in for the site, so they run offline.
