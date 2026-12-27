# Setting Up Drug Approvals

Two public sources together say which drugs treat a cancer, and when each was approved:

- [Drugs@FDA](https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files) is the U.S. Food and Drug Administration's record of the drugs it has approved, with the date of each approval. It does not say what a drug is for.
- [ChEMBL](https://www.ebi.ac.uk/chembl/) is a database of drugs from the European Bioinformatics Institute. It lists the diseases each approved drug treats, as MeSH terms, and the genes it acts on, but gives only the year of a drug's first approval.

This guide makes **a DuckDB file** from each. They join to each other on a drug's name, and ChEMBL's joins to MeSH on `mesh_ui`.

The website uses these databases for its Profile page: the Approved Drugs tab, and the approvals marked on the Timeline and Genes tabs. You can skip this guide if you don't need it: the rest of the website works without it.

See [`sources/drugsfda/README.md`](../../sources/drugsfda/README.md) and [`sources/chembl/README.md`](../../sources/chembl/README.md) for every option and every column.

## Before You Start

- **Other guides.** The builds need nothing from the others, so you can do this one at any point.
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). Nothing else.
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).

## The Builds

Both sources are small, so each has one build, of everything.

| Build | What It Holds | Time | Downloads |
|---|---|---|---|
| [Drugs@FDA](#drugsfda) | About 29,500 applications to sell a drug, since 1939. | Under a Minute | 6 MB |
| [ChEMBL](#chembl) | About 4,200 approved drugs, 8,700 pairs of a drug and a disease, and the 1,000 human genes that drugs act on. | Up to About 10 Minutes, Because the Site Can Be Slow | 33 MB |

## What You End Up With

| Path | What It Holds | Used By |
|---|---|---|
| `data/drugsfda/raw/` and `data/chembl/raw/` | The Downloads | The Builds |
| `data/drugsfda/build/drugsfda.duckdb` | The `applications`, `products`, `submissions`, and `database_info` Tables | The Website's API, and Your Own Queries |
| `data/chembl/build/chembl.duckdb` | The `drugs`, `drug_names`, `drug_indications`, `indication_refs`, `drug_targets`, and `database_info` Tables | The Website's API, and Your Own Queries |

Each build directory also has the Parquet files the database was made from, and `build.json`, a record of the build. Folder names are up to you.

## Drugs@FDA

### 1. Download the FDA's Tables

```bash
uv run sources/drugsfda/scripts/fetch.py --out data/drugsfda/raw
```

### 2. Build the Parquet Files

```bash
uv run sources/drugsfda/scripts/build.py --in data/drugsfda/raw --out data/drugsfda/build
```

### 3. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/drugsfda/build \
	--out data/drugsfda/build/drugsfda.duckdb --overwrite
```

### 4. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/drugsfda/build/drugsfda.duckdb', read_only=True)
print(db.sql('SELECT applications, products, submissions FROM database_info'))
print(db.sql('''
	SELECT DISTINCT appl_no, drug_name, first_approved
	FROM applications JOIN products USING (appl_no)
	WHERE drug_name = ? ORDER BY first_approved
''', params=['GLEEVEC']))
"
```

The first table shows about 29,500 applications, 52,200 products, and 194,900 submissions. The numbers grow as drugs are approved. The second shows Gleevec's two applications, approved on 2001-05-10 and 2003-04-18.

## ChEMBL

### 1. Download the Drugs, Their Diseases, and Their Targets

```bash
uv run sources/chembl/scripts/fetch.py --out data/chembl/raw
```

If it stops, run it again: it goes on where it stopped.

If you set up ChEMBL before it had drug targets, run steps 1 to 3 again. Step 1 downloads only what is missing.

### 2. Build the Parquet Files

```bash
uv run sources/chembl/scripts/build.py --in data/chembl/raw --out data/chembl/build
```

### 3. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/chembl/build \
	--out data/chembl/build/chembl.duckdb --overwrite
```

### 4. Check the Result

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/chembl/build/chembl.duckdb', read_only=True)
print(db.sql('SELECT release, drugs, drug_indications, diseases, genes FROM database_info'))
print(db.sql('SELECT count(DISTINCT parent_chembl_id) AS leukemia_drugs FROM drug_indications WHERE mesh_ui = ?', params=['D015464']))
print(db.sql('SELECT count(DISTINCT parent_chembl_id) AS egfr_drugs FROM drug_targets WHERE gene_symbol = ? AND organism = ?', params=['EGFR', 'Homo sapiens']))
"
```

With release 37, the first table shows 4,225 drugs, 8,683 indications, 1,070 diseases, and 1,013 genes. The second shows 9 drugs for chronic myeloid leukemia, and the third 16 drugs that act on EGFR. A newer release has more.

## Summary

Every step above, in order. Each command can be run again: `fetch.py` downloads only when there is something newer, and `build.py` rebuilds from scratch.

```bash
uv run sources/drugsfda/scripts/fetch.py --out data/drugsfda/raw
uv run sources/drugsfda/scripts/build.py --in data/drugsfda/raw --out data/drugsfda/build
uv run libs/ckg_duckdb/scripts/load.py data/drugsfda/build \
	--out data/drugsfda/build/drugsfda.duckdb --overwrite

uv run sources/chembl/scripts/fetch.py --out data/chembl/raw
uv run sources/chembl/scripts/build.py --in data/chembl/raw --out data/chembl/build
uv run libs/ckg_duckdb/scripts/load.py data/chembl/build \
	--out data/chembl/build/chembl.duckdb --overwrite
```

## Other Options

### List a Cancer's Drugs by FDA Approval Date

With both databases built, you can list the drugs for one disease with the date the FDA first approved each. This one is for chronic myeloid leukemia (`D015464`):

```bash
uv run python -c "
import duckdb
db = duckdb.connect()
db.execute('ATTACH ? AS chembl (READ_ONLY)', ['data/chembl/build/chembl.duckdb'])
db.execute('ATTACH ? AS fda (READ_ONLY)', ['data/drugsfda/build/drugsfda.duckdb'])
print(db.sql('''
	WITH treats AS (
		SELECT DISTINCT parent_chembl_id
		FROM chembl.drug_indications JOIN chembl.indication_refs USING (drugind_id)
		WHERE mesh_ui = ? AND type IN (?, ?)
	), approvals AS (
		SELECT upper(unnest(list_append(active_ingredients, drug_name))) AS name, first_approved
		FROM fda.products JOIN fda.applications USING (appl_no)
		WHERE appl_type != ?
	)
	SELECT min(first_approved) AS approved, min_by(drugs.name, length(drugs.name)) AS drug
	FROM treats
	JOIN chembl.drug_names USING (parent_chembl_id)
	JOIN chembl.drugs USING (parent_chembl_id)
	JOIN approvals ON approvals.name = upper(drug_names.name)
	GROUP BY parent_chembl_id ORDER BY approved
''', params=['D015464', 'FDA', 'DailyMed', 'ANDA']))
"
```

The date is the drug's first approval for anything, which can be years before its approval for this disease. Cell and gene therapies are not in Drugs@FDA, so they are missing here; ChEMBL has a year for most of them.

## Running the Commands on Windows

In PowerShell, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| `HTTP request failed`, timeouts, or `did not send a whole reply`. | The site is busy, or the connection dropped. Run the same command again. |
| `did not send every record` or `changed its release` from ChEMBL. | ChEMBL changed its data during the download. Run it again. |
| `has no manifest.json` from `build.py`. | The download has not finished. Run `fetch.py` again. |
| `has no target records` from `build.py`. | The download was made before it had drug targets. Run `fetch.py` again. |
| `load.py` says the output exists. | Add `--overwrite` to replace it. |

See the troubleshooting sections for [Drugs@FDA](../../sources/drugsfda/README.md#troubleshooting) and [ChEMBL](../../sources/chembl/README.md#troubleshooting) for the rest.
