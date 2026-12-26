# Setting Up PubTator3

[PubTator3](https://www.ncbi.nlm.nih.gov/research/pubtator3/) is a machine reading of PubMed's abstracts from the National Center for Biotechnology Information (NCBI). It says which genes, drugs, and mutations each abstract ties to a disease, and how, such as a drug that treats a cancer.

This guide makes **a DuckDB file** of those ties for cancers. It joins to PubMed, RePORTER, and ClinicalTrials.gov on the PMID, and to MeSH on the disease.

The website does not use this database yet, so you can skip this guide if you only want the website.

See [`sources/pubtator3/README.md`](../../sources/pubtator3/README.md) for every option and every column, and for [what the data can and cannot tell you](../../sources/pubtator3/README.md#about-the-data).

## Before You Start

- **Other guides.** Do [Setting Up MeSH](mesh.md) first. The build reads `data/mesh/build2026/neoplasms.txt`, its list of cancers, and the check reads its database.
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). Nothing else.
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).

## The Builds

There is one build, of every paper with a relation to a cancer. There is no quick build or sample, because the download is the same size for any of them.

| Build | What It Holds | Time | Downloads |
|---|---|---|---|
| [Cancers](#build-the-database) | About 6 million relations from 2.2 million papers, and the names of 194,000 human genes. | A Few Minutes, Plus the Download | 1.1 GB |

To keep every disease instead, see [Other Options](#other-options).

## What You End Up With

| Path | What It Holds | Used By |
|---|---|---|
| `data/pubtator3/raw/` | The Downloads | The Build |
| `data/pubtator3/build/pubtator3.duckdb` | The `relations`, `genes`, and `database_info` Tables | Your Own Queries |

The build directory also has the Parquet files the database was made from, and `build.json`, a record of the build. Folder names are up to you.

## Build the Database

### 1. Download NCBI's Files

```bash
uv run sources/pubtator3/scripts/fetch.py --out data/pubtator3/raw
```

If it stops, run it again: it keeps the files it finished.

### 2. Build the Parquet Files

```bash
uv run sources/pubtator3/scripts/build.py --in data/pubtator3/raw --out data/pubtator3/build \
	--mesh-filter data/mesh/build2026/neoplasms.txt
```

### 3. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/pubtator3/build \
	--out data/pubtator3/build/pubtator3.duckdb --overwrite
```

### 4. Check the Result

This lists the genes tied to the most papers on pancreatic cancer (`D010190`) and the narrower terms under it:

```bash
uv run python -c "
import duckdb
db = duckdb.connect()
db.execute('ATTACH ? AS pubtator3 (READ_ONLY)', ['data/pubtator3/build/pubtator3.duckdb'])
db.execute('ATTACH ? AS mesh (READ_ONLY)', ['data/mesh/build2026/mesh.duckdb'])
print(db.sql('SELECT relations, papers, genes FROM pubtator3.database_info'))
print(db.sql('''
	WITH cancer AS (
		SELECT DISTINCT narrower.ui
		FROM mesh.tree_numbers AS top
		JOIN mesh.tree_numbers AS narrower
			ON starts_with(narrower.tree_number || ?, top.tree_number || ?)
		WHERE top.ui = ?
	)
	SELECT symbol, count(DISTINCT pmid) AS papers
	FROM pubtator3.relations
	JOIN cancer ON a_type = ? AND a_id = cancer.ui
	JOIN pubtator3.genes ON b_type = ? AND b_id = gene_id
	GROUP BY symbol ORDER BY papers DESC LIMIT 5
''', params=['.', '.', 'D010190', 'Disease', 'Gene']))
"
```

With NCBI's files from December 2026, the first table shows 6,033,443 relations from 2,173,210 papers, and 194,230 genes. In the second, KRAS comes first with 3,008 papers, and TP53 next with 1,202. The numbers grow each month.

These are papers whose abstract ties the gene to the cancer, which is fewer than the papers that mention it. Compare the counts with each other, not with all papers on the cancer.

## Summary

Every step above, in order. Each command can be run again: `fetch.py` downloads only the files NCBI has updated, about once a month, and `build.py` rebuilds from scratch.

```bash
uv run sources/pubtator3/scripts/fetch.py --out data/pubtator3/raw
uv run sources/pubtator3/scripts/build.py --in data/pubtator3/raw --out data/pubtator3/build \
	--mesh-filter data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/pubtator3/build \
	--out data/pubtator3/build/pubtator3.duckdb --overwrite
```

## Other Options

### Keep Every Disease

Leave out `--mesh-filter`, and choose another directory. This keeps about 40 million relations, and needs no MeSH build:

```bash
uv run sources/pubtator3/scripts/build.py --in data/pubtator3/raw --out data/pubtator3/build-all
uv run libs/ckg_duckdb/scripts/load.py data/pubtator3/build-all \
	--out data/pubtator3/build-all/pubtator3.duckdb --overwrite
```

## Running the Commands on Windows

In PowerShell, put each `uv run` command on one line: where a line ends with `\`, remove the `\` and join it to the next line.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| `HTTP stream failed`, `The download of ... failed`, or `did not send a whole gzip file`. | The site is busy, or the connection dropped. Run the same command again. |
| `has no manifest.json` from `build.py`. | The download has not finished. Run `fetch.py` again. |
| `neoplasms.txt` is not found. | Do [Setting Up MeSH](mesh.md) first. |
| `load.py` says the output exists. | Add `--overwrite` to replace it. |

See [the source's troubleshooting section](../../sources/pubtator3/README.md#troubleshooting) for the rest.
