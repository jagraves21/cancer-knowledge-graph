# ckg_pubtator3

The PubTator3 source. [PubTator3](https://www.ncbi.nlm.nih.gov/research/pubtator3/) is the National Center for Biotechnology Information's (NCBI's) machine reading of PubMed: it finds the genes, diseases, drugs, and mutations named in each paper, and the relations between them, such as a gene associated with a cancer or a drug that treats it. This package takes the relations and gives you:

- NCBI's own files, in a local copy;
- two **Parquet tables**, of relations and of human gene names, with the most common misread genes corrected.

Native IDs are kept: PMIDs for papers, MeSH UIs for diseases and chemicals, and NCBI Gene IDs for genes. The relations therefore join to PubMed, RePORTER, and ClinicalTrials.gov data on the PMID, and to MeSH on the disease.

Runtime dependencies: `ckg_utils`, `duckdb`, `tqdm`.

**Contents**

1. [Quick Start](#quick-start)
2. [About the Data](#about-the-data)
3. [Misread Genes](#misread-genes)
4. [Scripts](#scripts)
5. [Using the Package from Python](#using-the-package-from-python)
6. [Output Files](#output-files)
7. [Troubleshooting](#troubleshooting)
8. [Development](#development)

## Quick Start

From the repository root, after `uv sync --all-packages`. The download is about 1.1 GB, and the build takes a minute or two. The filter file is the list of cancers from [Setting Up MeSH](../../docs/local-setup/mesh.md). [Setting Up PubTator3](../../docs/local-setup/pubtator3.md) goes through every step, and makes a DuckDB file.

```bash
# 1. NCBI's files:
uv run sources/pubtator3/scripts/fetch.py --out data/pubtator3/raw

# 2. Build the Parquet tables, for cancers only:
uv run sources/pubtator3/scripts/build.py --in data/pubtator3/raw --out data/pubtator3/build \
	--mesh-filter data/mesh/build2026/neoplasms.txt
```

The tables are now in `data/pubtator3/build/`. See [Output Files](#output-files) for what they hold.

## About the Data

- **Three files.** [PubTator3's download site](https://ftp.ncbi.nlm.nih.gov/pub/lu/PubTator3/) has a file for each kind of thing it finds. This package uses two of them, the relations (304 MB) and the genes (760 MB), and NCBI Gene's list of human genes (5 MB). The genes are used only to find misread names.
- **Size.** In December 2026 there were 40.9 million relations from 10.3 million papers. With the 703 MeSH terms for cancers as a filter, the build keeps 6.0 million relations from 2.2 million papers, in a file of 27 MB.
- **Updated about once a month.** The site says when it wrote each file, and `fetch.py` downloads only those that are newer. NCBI Gene's list changes most days.
- **No checksum.** NCBI publishes none for these files, so `fetch.py` keeps a copy only when it unzips to its end.
- **Found by a machine.** No one has checked the relations. PubTator3's authors report a score (F1) of [79.6% for relations](https://pmc.ncbi.nlm.nih.gov/articles/PMC11223843) on their test set. A gene in a relation can still be the wrong one (see [Misread Genes](#misread-genes)).
- **Only titles and abstracts.** Relations come from no other part of a paper, so a paper whose abstract ties no gene to its cancer has none. In December 2026 that was about three in four papers on breast, lung, melanoma, and pancreatic cancer. Compare counts with each other, not with all papers.
- **Don't count genes over time from the gene file.** Unlike the relations, it includes the full text of many papers, but of few that entered PubMed after about January 2024, so its counts drop there.
- **`treat` is loose.** It covers drugs that were only tested, in patients or in the laboratory, and does not say that a drug worked.
- **Diseases are as precise as the abstract.** A paper on non-small cell lung cancer may have a relation with that term only, so add the terms below a cancer in the MeSH tree when counting.
- **Other species have their own genes.** The mouse gene *Trp53* has a different ID from the human *TP53*. `genes` holds human genes only, so joining to it leaves the others out: about 1 in 9 of the relations with a gene, when filtered to cancers.
- **No sampling and no local mirror**, unlike PubMed, because the build is small. With a sample of PubMed, join to its `articles` table so that both count the same papers.

## Misread Genes

PubTator3 reads some common words as the wrong gene. In papers on chronic myeloid leukemia, for example, it reads "Ph" (the Philadelphia chromosome) as the gene PAH. A few such words cause many of the mistakes, so the build corrects them from a list, [`misread_names.csv`](src/ckg_pubtator3/builder/misread_names.csv):

| What the Words Mean | What the Build Does | Example |
|---|---|---|
| Another Gene | Gives the relation to that gene. | "ER", read as EREG, becomes ESR1. |
| No Single Gene | Leaves the relation out. | "TNM", the stage of a tumor, read as TENM1. |

A gene is corrected in a paper only when every name PubTator3 read as that gene there is on the list, and no curated source ties the paper to the gene. In December 2026, with the cancer filter, this changed 49,224 genes and left out 37,292, counting a gene once per paper. `build.json` lists them by gene.

The list was made by hand from the names most often tied to a cancer, so rarer mistakes remain, and so do names that mean different things in different papers. In a check of 100 random relations between a gene and one of five cancers, 98 had the right gene after the correction. In a check of 30 corrected genes, 29 were right.

To add a name, add a line to the file. A name in lower case matches any case; one with a capital letter matches exactly.

## Scripts

Run every script from the repository root with `uv run`. All paths are arguments: nothing assumes the `data/` layout used in the examples. Every script takes `--help`.

| Script | What It Does |
|---|---|
| [`fetch.py`](#fetchpy-copy-ncbis-files) | Copies NCBI's files. |
| [`build.py`](#buildpy-the-parquet-tables) | Writes the Parquet tables. |

### `fetch.py`: Copy NCBI's Files

Downloads the three files into a local directory. Running it again downloads only those NCBI has newer versions of. An older copy stays in place until the new one is complete, and a run that stops keeps the files it finished.

| Option | Default | What It Does |
|---|---|---|
| `--out` | Required | Local Directory for the Files |
| `--base-url` | NCBI's Download Site | Site to Copy From |
| `--overwrite` | Off | Download even files that have not changed. |
| `--no-progress` | Off | Do not draw progress bars. |

### `build.py`: The Parquet Tables

Reads the files in a directory filled by `fetch.py`, and writes `relations.parquet`, `genes.parquet`, and `build.json` (see [Output Files](#output-files)). Temporary files go in the output directory and are deleted at the end.

| Option | Default | What It Does |
|---|---|---|
| `--in` | Required | A Directory from `fetch.py` |
| `--out` | Required | Output Directory |
| `--mesh-filter` | Every Relation | File of MeSH UIs, one per line, such as the one [`expand.py`](../mesh/README.md) writes. Only relations with one of these diseases are kept. |
| `--no-progress` | Off | Do not draw progress bars. |

## Using the Package from Python

Everything the scripts do is available as functions. Install the workspace with `uv sync --all-packages` and run your code with `uv run python your_script.py` from the repository root.

| Subpackage | What It Provides |
|---|---|
| `ckg_pubtator3.download` | `PubTatorClient` (NCBI's download site) and `fetch` (copy the files locally, with a `manifest.json`). |
| `ckg_pubtator3.builder` | `build`: a local directory into the Parquet tables; `TABLES` lists each table's columns and types; `load_misread_names` reads the list of misread names. |

```python
from ckg_pubtator3.builder import load_misread_names

for name in load_misread_names():
	print(name.text, "is read as", name.symbol, "but means", name.meaning)
```

## Output Files

### The Downloaded Copy (`fetch.py`)

| Path | What It Holds |
|---|---|
| `relation2pubtator3.gz` | PubTator3's relations, byte for byte. |
| `gene2pubtator3.gz` | The genes PubTator3 found in each paper, and the words it read them from. |
| `Homo_sapiens.gene_info.gz` | NCBI Gene's list of human genes. |
| `manifest.json` | Where each file came from, when NCBI wrote it, and its size and MD5. |

### The Build Directory (`build.py`)

`relations.parquet`, one row per paper, type of relation, and pair, sorted by `pmid`:

| Column | Type | What It Holds |
|---|---|---|
| `pmid` | `BIGINT` | The paper. |
| `type` | `VARCHAR` | `associate`, `treat`, `cause`, `prevent`, `stimulate`, `inhibit`, `positive_correlate`, `negative_correlate`, `interact`, `drug_interact`, `cotreat`, or `compare`. |
| `a_type`, `b_type` | `VARCHAR` | What each side is: `Gene`, `Disease`, `Chemical`, `SNP`, `ProteinMutation`, `DNAMutation`, or `Mutation`. |
| `a_id`, `b_id` | `VARCHAR` | Its ID (below). |

The order of the two sides has no meaning. Between a disease and a gene, the disease is always `a`; between a chemical and a disease, the disease is always `b`. A mutation can be on either side.

| Type | ID |
|---|---|
| `Gene` | An NCBI Gene ID, such as `25` for ABL1. |
| `Disease` | A MeSH UI, such as `D015464`, or an OMIM ID, such as `OMIM:259900`. |
| `Chemical` | A MeSH UI, such as `D000068877` for imatinib. Many drugs have one that starts with `C`, from MeSH's supplementary records, which are not in this repository's MeSH data. |
| Mutations | PubTator3's own text, with the gene when it is known, such as `RS#:121913459;HGVS:p.T315I;CorrespondingGene:25`. |

`genes.parquet`, one row per human gene:

| Column | Type | What It Holds |
|---|---|---|
| `gene_id` | `VARCHAR` | The NCBI Gene ID. |
| `symbol` | `VARCHAR` | Such as `ABL1`. |
| `name` | `VARCHAR` | The full name. |
| `gene_type` | `VARCHAR` | Such as `protein-coding`. |

`build.json` has a `summary` and `misread`, the genes corrected, each with the gene meant (`null` if the relation was left out) and the number of papers. The `summary` describes the finished files: `built_utc`, `last_modified` (when NCBI wrote the relations), `mesh_filter_terms`, `relations`, `papers`, `genes`, `genes_corrected`, and `genes_left_out`.

### Read the Parquet Files

Any tool that reads Parquet can open the tables. This example uses DuckDB's Python package, which is already installed:

```python
import duckdb

# The genes most often tied to chronic myeloid leukemia:
duckdb.sql("""
	SELECT symbol, count(DISTINCT pmid) AS papers
	FROM 'data/pubtator3/build/relations.parquet'
	JOIN 'data/pubtator3/build/genes.parquet' ON b_type = 'Gene' AND b_id = gene_id
	WHERE a_id = 'D015464'
	GROUP BY symbol
	ORDER BY papers DESC
	LIMIT 10
""").show()
```

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `HTTP stream failed` or `The download of ... failed` | The site is busy or the connection dropped. Run the same command again; it keeps the files it finished. |
| `did not send a whole gzip file` | The download was cut short, or the site sent a web page instead. Run the command again. |
| `has no manifest.json` or `has no ...; fetch it again` | The directory was not filled by `fetch.py`, or its download has not finished. |
| `not a MeSH UI` | The file given to `--mesh-filter` has a line that is not a UI. |

## Development

```text
sources/pubtator3/
├── README.md
├── pyproject.toml
├── scripts/                  # command-line entry points (see Scripts)
│   ├── fetch.py              # copy NCBI's files
│   └── build.py              # Parquet tables
├── src/ckg_pubtator3/
│   ├── download/             # NCBI's site, manifest, fetch
│   └── builder/              # the build, through DuckDB, and the list of misread names
└── tests/ckg_pubtator3/      # mirrors src/
```

### Tests

```bash
uv run pytest sources/pubtator3
uv run pytest sources/pubtator3 -m network   # asks the real site
```

The other tests use a few made-up rows and a stand-in for the site, so they run offline.
