# Setting Up PubMed

[PubMed](https://pubmed.ncbi.nlm.nih.gov/) is the National Library of Medicine's database of biomedical papers: more than 40 million citations, each with a **PMID** (PubMed ID), such as [40779149](https://pubmed.ncbi.nlm.nih.gov/40779149/), a 2026 paper indexed with *Lung Neoplasms*. NLM publishes all of it for download as XML in two parts: once a year a [baseline](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/) of every record (the 2026 baseline is files `pubmed26n0001` to `pubmed26n1334`), and every day [update files](https://ftp.ncbi.nlm.nih.gov/pubmed/updatefiles/) with new, revised, and deleted records (`pubmed26n1335` onward). The PubMed build reads both and keeps the newest version of each paper.

This guide makes two things from PubMed:

- **A DuckDB file** of every paper's year, journal, and MeSH descriptors.
- **A graph database** of the cancer papers as RDF, loaded into [Apache Jena](https://jena.apache.org/) and served by [Fuseki](https://jena.apache.org/documentation/fuseki2/) as a SPARQL endpoint. These steps can be skipped if you don't need the graph.

See [`sources/pubmed/README.md`](../../sources/pubmed/README.md) for every option and every column.

## Before You Start

- **Other guides.** Do [Setting Up MeSH](mesh.md) first. The build uses its `data/mesh/build2026/neoplasms.txt` to choose which papers go into the RDF.
- **Software.** Python and uv, with the repository installed as in [Setup](../../README.md#setup). The graph steps also need Java, Jena, and Fuseki (see [Dependencies](README.md#dependencies)).
- **Where to run the commands.** Every command runs from the repository root. The commands are written for macOS and Linux; for Windows, see [Running the Commands on Windows](#running-the-commands-on-windows).

## Choose a Build

| Build | What It Holds | Time | Downloads | Good For |
|---|---|---|---|---|
| [A Quick Build](#a-quick-build) | 10% of the papers in one baseline file and one update file, about 4,400 papers. | A Few Minutes | About 120 MB | Trying everything out. Charts are sparse. |
| [A 10% Sample](#a-10-sample) | 10% of all papers, about 4 million. | Hours | About 75 GB, keeping about a tenth | Charts close to what the full data would show. |

You can do the quick build first and the sample later. They go in different directories.

## What You End Up With

The quick build puts everything in `data/pubmed/build2026-quick/`, and the 10% sample in `data/pubmed/build2026-10/`. Each build directory gets:

| Path in the Build Directory | What It Holds | Used By |
|---|---|---|
| `*.parquet`, `rdf/`, and `build.json` | Parquet Files, RDF Files, and a Record of the Build | The DuckDB and Jena steps |
| `pubmed.duckdb` | The `articles`, `article_mesh`, `latest`, and `database_info` Tables | The website's config files |
| `tdb2/` | The RDF in a Jena TDB2 Database | Fuseki |
| `run/` | Fuseki's Settings and Logs | Fuseki |

The 10% sample also keeps its copy of PubMed's files in `data/pubmed/raw2026-10/`, which its build reads. The quick build keeps no copy. Folder names are up to you; these say the baseline year and the share of PubMed, and are the paths the other guides use.

`build.py` writes these files:

| File | One Row Per | What It Holds |
|---|---|---|
| `articles.parquet` | Paper | PMID, year, journal, languages, publication types, MeSH descriptors, chemicals, and grants |
| `article_mesh.parquet` | Paper and MeSH Descriptor | `pmid`, `ui`, and `major`: the MeSH descriptors of `articles.parquet`, one per row |
| `latest.parquet` | Paper | Which input file and record each paper's newest version came from |
| `rdf/*.nt.gz` | Input File | The cancer papers as gzipped N-Triples |
| `parts/` | Input File | Every record as read, so a rerun skips unchanged files |
| `logs/` | Run | `build_YYYY-MM-DD_HH-MM-SS.log`: the run's settings and result, and the papers left out because they break the PubMed DTD |
| `build.json` | Build | What each part was made from, and a `summary` that becomes `database_info` |

## A Quick Build

### 1. Build the Parquet and RDF Files

```bash
uv run sources/pubmed/scripts/build.py --in https://ftp.ncbi.nlm.nih.gov/pubmed/ \
	--out data/pubmed/build2026-quick --limit 1 --rate 0.1 \
	--mesh-filter data/mesh/build2026/neoplasms.txt
```

This streams the first baseline file and the first update file from NCBI (about 60 MB, read twice: once for the table and once for the RDF) and keeps 10% of their papers. Nothing from NCBI is saved, only the build. The first baseline file holds the oldest PMIDs, so most of these papers are from the 1970s; the update file adds papers from early 2026.

### 2. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/pubmed/build2026-quick \
	--out data/pubmed/build2026-quick/pubmed.duckdb --overwrite
```

### 3. Load the RDF into Jena

This step and the next can be skipped if you don't need the graph.

```bash
rm -rf data/pubmed/build2026-quick/tdb2
tdb2.tdbloader --loc data/pubmed/build2026-quick/tdb2 \
	data/pubmed/build2026-quick/rdf/*.nt.gz
```

`tdb2.tdbloader` adds to whatever the database already holds, so a paper dropped from the build would stay in it; delete the database first when loading again. It takes a few seconds.

### 4. Start Fuseki

```bash
FUSEKI_BASE=data/pubmed/build2026-quick/run \
	fuseki-server --tdb2 --loc data/pubmed/build2026-quick/tdb2 /pubmed
```

Fuseki runs in the foreground until you press Ctrl+C. `FUSEKI_BASE` is where it keeps its settings and logs (`run/`), here next to the database; without it, Fuseki makes `run/` in the directory it starts from. It serves the database, read-only, as the dataset `/pubmed`: the SPARQL endpoint is <http://localhost:3030/pubmed/sparql>, and <http://localhost:3030/> has a page for trying queries.

### 5. Check the Result

In another terminal:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/pubmed/build2026-quick/pubmed.duckdb', read_only=True)
print(db.sql('SELECT articles, min_year, max_year, sample FROM database_info'))
print(db.sql('SELECT count(*) AS article_mesh FROM article_mesh'))
"
curl -s http://localhost:3030/pubmed/sparql -H 'Accept: text/csv' \
	--data-urlencode 'query=SELECT (COUNT(*) AS ?articles) WHERE { ?a a <http://purl.org/spar/fabio/JournalArticle> }'
```

The first table shows about 4,400 articles and the sample settings; the `curl`, which needs Fuseki running, prints how many of them are cancer papers in the graph. If you skipped the graph, leave out the `curl`.

### Summary

Every step above, in order. Each command can be run again. Fuseki runs in the foreground, so it comes last:

```bash
uv run sources/pubmed/scripts/build.py --in https://ftp.ncbi.nlm.nih.gov/pubmed/ \
	--out data/pubmed/build2026-quick --limit 1 --rate 0.1 \
	--mesh-filter data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/pubmed/build2026-quick \
	--out data/pubmed/build2026-quick/pubmed.duckdb --overwrite
rm -rf data/pubmed/build2026-quick/tdb2
tdb2.tdbloader --loc data/pubmed/build2026-quick/tdb2 \
	data/pubmed/build2026-quick/rdf/*.nt.gz
FUSEKI_BASE=data/pubmed/build2026-quick/run \
	fuseki-server --tdb2 --loc data/pubmed/build2026-quick/tdb2 /pubmed
```

The check, in another terminal:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/pubmed/build2026-quick/pubmed.duckdb', read_only=True)
print(db.sql('SELECT articles, min_year, max_year, sample FROM database_info'))
print(db.sql('SELECT count(*) AS article_mesh FROM article_mesh'))
"
curl -s http://localhost:3030/pubmed/sparql -H 'Accept: text/csv' \
	--data-urlencode 'query=SELECT (COUNT(*) AS ?articles) WHERE { ?a a <http://purl.org/spar/fabio/JournalArticle> }'
```

## A 10% Sample

### 1. Download a 10% Sample

```bash
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/raw2026-10 --rate 0.1
```

This streams every baseline and update file from NCBI and writes only the sampled papers, so it downloads all of PubMed (about 75 GB) but keeps about a tenth of it on disk. It takes hours. It can be stopped and run again: it picks up where it stopped, and later runs add the newest update files. A directory remembers its rate and salt, so a different `--rate` there is an error.

### 2. Build the Parquet and RDF Files

```bash
uv run sources/pubmed/scripts/build.py --in data/pubmed/raw2026-10 \
	--out data/pubmed/build2026-10 \
	--mesh-filter data/mesh/build2026/neoplasms.txt
```

Every paper goes into `articles.parquet`; only the cancer papers, those with a descriptor in `neoplasms.txt`, go into the RDF. After fetching new update files, run it again: only the files that changed are read. It also works while `fetch.py` is still on the baseline: it reads the files fetched so far, and the update files once they arrive. A few papers in NLM's files break the PubMed DTD, for example with an empty `PublicationTypeList`. The build leaves them out, prints a warning for each, and lists them in the run's log in `logs/`.

### 3. Build the DuckDB File

```bash
uv run libs/ckg_duckdb/scripts/load.py data/pubmed/build2026-10 \
	--out data/pubmed/build2026-10/pubmed.duckdb --overwrite
```

### 4. Load the RDF into Jena

This step and the next can be skipped if you don't need the graph.

```bash
rm -rf data/pubmed/build2026-10/tdb2
tdb2.tdbloader --loc data/pubmed/build2026-10/tdb2 \
	data/pubmed/build2026-10/rdf/*.nt.gz
```

### 5. Start Fuseki

```bash
FUSEKI_BASE=data/pubmed/build2026-10/run \
	fuseki-server --tdb2 --loc data/pubmed/build2026-10/tdb2 /pubmed
```

### 6. Check the Result

In another terminal:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/pubmed/build2026-10/pubmed.duckdb', read_only=True)
print(db.sql('SELECT articles, min_year, max_year, sample FROM database_info'))
print(db.sql('SELECT count(*) AS article_mesh FROM article_mesh'))
"
curl -s http://localhost:3030/pubmed/sparql -H 'Accept: text/csv' \
	--data-urlencode 'query=SELECT (COUNT(*) AS ?articles) WHERE { ?a a <http://purl.org/spar/fabio/JournalArticle> }'
```

The first table shows about 4 million articles and the sample settings; the `curl`, which needs Fuseki running, prints how many of them are cancer papers in the graph. If you skipped the graph, leave out the `curl`.

### Summary

Every step above, in order. Each command can be run again: `fetch.py` adds the newest files, and `build.py` redoes only what changed. Fuseki runs in the foreground, so it comes last:

```bash
uv run sources/pubmed/scripts/fetch.py --out data/pubmed/raw2026-10 --rate 0.1
uv run sources/pubmed/scripts/build.py --in data/pubmed/raw2026-10 \
	--out data/pubmed/build2026-10 \
	--mesh-filter data/mesh/build2026/neoplasms.txt
uv run libs/ckg_duckdb/scripts/load.py data/pubmed/build2026-10 \
	--out data/pubmed/build2026-10/pubmed.duckdb --overwrite
rm -rf data/pubmed/build2026-10/tdb2
tdb2.tdbloader --loc data/pubmed/build2026-10/tdb2 \
	data/pubmed/build2026-10/rdf/*.nt.gz
FUSEKI_BASE=data/pubmed/build2026-10/run \
	fuseki-server --tdb2 --loc data/pubmed/build2026-10/tdb2 /pubmed
```

The check, in another terminal:

```bash
uv run python -c "
import duckdb
db = duckdb.connect('data/pubmed/build2026-10/pubmed.duckdb', read_only=True)
print(db.sql('SELECT articles, min_year, max_year, sample FROM database_info'))
print(db.sql('SELECT count(*) AS article_mesh FROM article_mesh'))
"
curl -s http://localhost:3030/pubmed/sparql -H 'Accept: text/csv' \
	--data-urlencode 'query=SELECT (COUNT(*) AS ?articles) WHERE { ?a a <http://purl.org/spar/fabio/JournalArticle> }'
```

## Other Options

### Take a Smaller Sample from the 10% Sample

Sampling keeps a PMID when a hash of it, with the salt, falls below the rate, and the rate is always a share of all of PubMed. Samples with the same salt therefore nest: taking `--rate 0.1` again from `raw2026-10` with the same salt keeps all of it, not 10% of it. For 1% of PubMed from the 10% sample, either use the same salt with the smaller rate (exactly the 1% inside the 10%), or a different salt with the same rate (an independent 10% of the 10%):

```bash
uv run sources/pubmed/scripts/build.py --in data/pubmed/raw2026-10 \
	--out data/pubmed/build2026-1 --rate 0.01 \
	--mesh-filter data/mesh/build2026/neoplasms.txt
uv run sources/pubmed/scripts/build.py --in data/pubmed/raw2026-10 \
	--out data/pubmed/build2026-1b --rate 0.1 --salt b \
	--mesh-filter data/mesh/build2026/neoplasms.txt
```

`build.py` does not work out what share of PubMed a build holds; it records the `--rate` and `--salt` it was given. Name build folders with that in mind.

### Serve the Sample as a Mirror

With the 10% sample downloaded, in its own terminal:

```bash
uv run sources/pubmed/scripts/serve.py --root data/pubmed/raw2026-10
```

This serves the sample at `http://127.0.0.1:8002/pubmed/`, with the same paths as NCBI, until you press Ctrl+C. Anything that reads PubMed from a URL can then read the sample instead, for example `fetch.py --base-url`.

By default only this machine can reach the mirror. To let other machines connect, add `--host 0.0.0.0` and use this machine's name or IP address in place of `127.0.0.1`. The mirror has no password, so do this only on a network you trust.

## Running the Commands on Windows

The `uv run` commands work in PowerShell once each is on one line: where a command ends a line with `\`, remove the `\` and join it to the next line. The Jena and Fuseki commands, and the `curl` check, change to the ones below, shown for the quick build. First say where you unpacked Jena and Fuseki, here in your home directory:

```powershell
$env:JENA_HOME = "$HOME/apache-jena-4.10.0"
$env:FUSEKI_HOME = "$HOME/apache-jena-fuseki-4.10.0"
```

Jena's Windows loader stops without `JENA_HOME`, and `fuseki-server.bat` only works from Fuseki's own directory, so Fuseki is started with `java` instead. Load the RDF and start Fuseki:

```powershell
Remove-Item -Recurse -Force data/pubmed/build2026-quick/tdb2
tdb2_tdbloader --loc data/pubmed/build2026-quick/tdb2 (Get-ChildItem data/pubmed/build2026-quick/rdf/*.nt.gz).FullName
$env:FUSEKI_BASE = "data/pubmed/build2026-quick/run"
java -jar "$env:FUSEKI_HOME/fuseki-server.jar" --tdb2 --loc data/pubmed/build2026-quick/tdb2 /pubmed
```

Then, in another terminal, the check:

```powershell
curl.exe -s http://localhost:3030/pubmed/sparql -H "Accept: text/csv" --data-urlencode "query=SELECT (COUNT(*) AS ?articles) WHERE { ?a a <http://purl.org/spar/fabio/JournalArticle> }"
```

`Remove-Item` reports an error when there is no database to delete yet, which is fine.

## Troubleshooting

| Problem | Cause and Fix |
|---|---|
| `build.py` says the inputs mix baseline years. | A directory holds one baseline year. When NLM publishes the next year's baseline (`pubmed27n…`), download it into a new directory, such as `raw2027-10`, and build MeSH for the same year. |
| `tdb2.tdbloader` or `fuseki-server` is not found. | Install the [dependencies](README.md#dependencies), put Jena's `bin/` directory and the Fuseki directory on your `PATH`, and check `java -version`. |
| Every request to Fuseki gets `Error 404: Not Found`, and its log has no `Config` lines. | Fuseki looks for its web pages in a `webapp/` directory under the one it starts from before its own; a `webapp/` directory there, such as this repository's before it was renamed to `website/`, replaces them. Start Fuseki from a directory without one. |
| `serve.py` says the address is in use. | Another mirror is already running on port 8002; stop it, or add `--port 8005`. |
| Fuseki says the address is in use. | Another Fuseki is already running on port 3030; stop it, or add `--port 3031`. |
| Fuseki has papers the build no longer has. | `tdb2/` was loaded on top of an older load; delete it and load it again. |
| `load.py` says the output exists. | Add `--overwrite` to replace it. |

See [Troubleshooting](../../sources/pubmed/README.md#troubleshooting) in the source's README for the rest.
