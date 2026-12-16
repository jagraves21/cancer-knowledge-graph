# ckg_graph

The graph database of the Cancer Knowledge Graph. It loads the RDF that
the sources' builds write (such as PubMed's `rdf/*.nt.gz`) into an
[Apache Jena](https://jena.apache.org/) TDB2 database, one **named
graph** per source, and serves it read-only over SPARQL with Fuseki.

Jena and Fuseki are Java programs, run as external tools; this package
has no Python dependencies. The scripts work the same on macOS, Linux
and Windows.

**Contents**

1. [Quick Start](#quick-start)
2. [Layout](#layout)
3. [Concepts](#concepts)
4. [Installing Java and Jena](#installing-java-and-jena)
5. [The Config File](#the-config-file)
6. [Scripts](#scripts)
7. [Querying the Graph](#querying-the-graph)
8. [Using the Package from Python](#using-the-package-from-python)
9. [Keeping the Graph Up to Date](#keeping-the-graph-up-to-date)
10. [Troubleshooting](#troubleshooting)
11. [Development](#development)

## Quick Start

From the repository root, with Java and Jena installed in `tools/` (see
[Installing Java and Jena](#installing-java-and-jena)) and a PubMed
build in `data/pubmed/build1` (see `sources/pubmed/README.md`):

```bash
# 1. Say where the database, Jena and each source's RDF are.
cp graph/graph.example.toml graph/graph.toml

# 2. Create the database: every source, each in its own named graph.
uv run graph/scripts/make_db.py --config graph/graph.toml

# 3. Check what is in it.
uv run graph/scripts/graphs.py --config graph/graph.toml

# 4. Serve it at http://localhost:3030/knowledge/sparql (Ctrl-C to stop).
uv run graph/scripts/serve.py --config graph/graph.toml
```

## Layout

```text
graph/
├── README.md
├── pyproject.toml
├── graph.example.toml       # copy to graph.toml (git-ignored)
├── scripts/
│   ├── make_db.py           # create the database from every source
│   ├── load.py              # add or replace sources in a database
│   ├── graphs.py            # list the named graphs and their sizes
│   └── serve.py             # serve the database with Fuseki
├── src/ckg_graph/
│   ├── config.py            # graph.toml
│   ├── jena.py              # find and run Jena's tools
│   ├── tdb.py               # create, load, drop, compact, inspect
│   └── fuseki.py            # Fuseki's configuration and command line
└── tests/ckg_graph/
```

| Module | What It Provides |
|---|---|
| `ckg_graph.config` | `load_config` and `parse_config` read `graph.toml` into a `GraphConfig` (database, Jena folders, `Source`s); `Source.files()` lists a source's RDF files. |
| `ckg_graph.jena` | `Jena`: finds a tool in the Jena folders or on PATH (`.bat` files on Windows) and runs it without a shell. |
| `ckg_graph.tdb` | `make_database`, `load_sources`, `load_graph`, `drop_graph`, `compact`, `has_graph`, `graph_sizes`. |
| `ckg_graph.fuseki` | `fuseki_config` and `write_fuseki_config` (a read-only dataset with a union default graph), `server_command`, `server_environment`, `endpoint_url`. |

## Concepts

- **TDB2** is Jena's on-disk RDF store. A database is a directory.
  Only one process at a time can open it: stop Fuseki before loading,
  and load before serving.
- **Named graphs.** Each source is loaded into its own named graph,
  such as `urn:ckg:graph:pubmed`. Sources can share one database or
  each have their own; reloading one source never touches the others.
- **Union default graph.** `serve.py` turns it on, so a query without
  `GRAPH` sees every source's graph together, which is what most
  queries across sources want. `GRAPH <urn:ckg:graph:pubmed> { ... }`
  still picks one source.
- **Read-only.** The server answers queries and serves whole graphs,
  but rejects SPARQL Update and graph uploads. All writes go through
  the scripts.
- **Compaction.** TDB2 keeps deleted data on disk until the database
  is compacted. `load.py --replace` compacts after dropping graphs.

## Installing Java and Jena

Jena needs Java. Each Jena release line needs a minimum Java version;
the scripts work with all three:

| Jena and Fuseki | Needs Java | Use It On |
|---|---|---|
| 4.10.0 | 11 or later | macOS 10.15 (Catalina) with the Java it already has |
| 5.6.0 | 17 or later | macOS 10.15 with Java 17 |
| 6.3.0 | 21 or later | macOS 11 or later, Windows, Linux |

Java 21 builds do not support macOS 10.15
([Adoptium issue](https://github.com/adoptium/adoptium-support/issues/980),
[Homebrew cask](https://formulae.brew.sh/cask/temurin@21)), so Jena 6
is out of reach there. Jena 4.10.0 is the last release that runs on
Java 11 to 16. Run `java -version` to see which Java you have.

**1. Java.** If `java -version` shows a version too old for the Jena
you want, install Eclipse Temurin from
<https://adoptium.net/temurin/releases/> (the `.pkg` on macOS, the
`.msi` on Windows), then check it again:

```bash
java -version
```

**2. Jena and Fuseki.** They are two downloads. Put both in `tools/` at
the repository root (git-ignored). On macOS, for Jena 4.10.0 (use
`5.6.0` in place of `4.10.0` for Jena 5):

```bash
mkdir -p tools
cd tools
curl -O https://archive.apache.org/dist/jena/binaries/apache-jena-4.10.0.zip
curl -O https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-4.10.0.zip
unzip -q apache-jena-4.10.0.zip
unzip -q apache-jena-fuseki-4.10.0.zip
cd ..
```

On Windows, in PowerShell, for Jena 6.3.0:

```powershell
New-Item -ItemType Directory -Force tools
Set-Location tools
Invoke-WebRequest https://archive.apache.org/dist/jena/binaries/apache-jena-6.3.0.zip -OutFile apache-jena-6.3.0.zip
Invoke-WebRequest https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-6.3.0.zip -OutFile apache-jena-fuseki-6.3.0.zip
Expand-Archive apache-jena-6.3.0.zip .
Expand-Archive apache-jena-fuseki-6.3.0.zip .
Set-Location ..
```

Then set `[jena] home` and `fuseki_home` in `graph/graph.toml` to the
two folders. If `tdb2.tdbloader` and `fuseki-server` are already on
your PATH (`tdb2.tdbloader --version` answers), leave the `[jena]`
table out instead. Checksums and signatures for each file are next to it at
<https://archive.apache.org/dist/jena/binaries/>.

## The Config File

`graph/graph.toml` (git-ignored; start from `graph.example.toml`):

```toml
[database]
path = "data/graph/knowledge"

[jena]
home = "tools/apache-jena-4.10.0"
fuseki_home = "tools/apache-jena-fuseki-4.10.0"

[sources.pubmed]
graph = "urn:ckg:graph:pubmed"
path = "data/pubmed/build1/rdf"
```

| Setting | Meaning |
|---|---|
| `[database] path` | The TDB2 database directory. `make_db.py` creates it. |
| `[jena] home` | The Jena download folder (with `bin/` and `bat/`). Leave `[jena]` out to find the tools on PATH. |
| `[jena] fuseki_home` | The Fuseki download folder (with `fuseki-server`). |
| `[sources.<name>]` | One source. The name is lowercase letters, digits and `_`, and is how scripts refer to it. |
| `graph` | The named graph to load the source into: an absolute IRI, different for each source. |
| `path` | One RDF file, or a directory whose `.nt`, `.ttl`, `.nt.gz` and `.ttl.gz` files are all loaded. |

- **Relative paths** are relative to the directory you run the scripts
  from (the repository root in these examples).
- **Windows paths** go in single quotes, so backslashes are kept:
  `path = 'C:\ckg\data\pubmed\build1\rdf'`.
- **Separate databases.** To keep sources apart, write one config file
  per database, each listing its own sources.

| Source | Graph | Path |
|---|---|---|
| PubMed | `urn:ckg:graph:pubmed` | the `rdf/` folder of a build from `sources/pubmed/scripts/build.py` |

## Scripts

Run every script from the repository root with `uv run`. Every script
takes `--help`. Jena's own progress messages are shown as it works.

### `make_db.py`: Create the Database

Creates a database holding every source in the config, each in its
named graph. It is built as `<path>.part` and moved into place once
every source has loaded, so a failed build never leaves a half-loaded
database, and with `--replace` the old database stays in place until
the new one is ready.

| Option | Default | Meaning |
|---|---|---|
| `--config` | required | The config file. |
| `--replace` | off | Replace the database if it exists. Stop Fuseki first. |

```bash
uv run graph/scripts/make_db.py --config graph/graph.toml
uv run graph/scripts/make_db.py --config graph/graph.toml --replace
```

### `load.py`: Add or Replace Sources

Loads sources into an existing database (or creates it), leaving other
sources' graphs alone. A graph that already holds data is skipped,
unless `--replace` is given: then it is dropped and loaded again, and
the database is compacted.

| Option | Default | Meaning |
|---|---|---|
| `sources` | every source | Names of the sources to load. |
| `--config` | required | The config file. |
| `--replace` | off | Drop and load again graphs that already hold data. |

```bash
# Every source not loaded yet:
uv run graph/scripts/load.py --config graph/graph.toml

# PubMed again, after a new build:
uv run graph/scripts/load.py --config graph/graph.toml --replace pubmed
```

### `graphs.py`: List the Named Graphs

Prints each named graph in the database with its number of triples and
the config source it belongs to, and the config's sources that are not
loaded yet.

| Option | Default | Meaning |
|---|---|---|
| `--config` | required | The config file. |

```bash
uv run graph/scripts/graphs.py --config graph/graph.toml
```

```text
urn:ckg:graph:pubmed       2,057,777  pubmed
1 graph, 2,057,777 triples in data/graph/knowledge.
```

### `serve.py`: Serve the Database

Starts Fuseki on the database, read-only, until Ctrl-C. It writes a
Fuseki configuration file for the dataset, because the union default
graph cannot be set on Fuseki's command line. That file and Fuseki's
work area (`FUSEKI_BASE`, which would otherwise be a `run/` folder in
the current directory) go in a temporary folder, removed on exit, and
Fuseki runs from that folder: Fuseki 4 would otherwise mistake this
repository's `webapp/` folder for its own web pages and serve no
datasets.

| Option | Default | Meaning |
|---|---|---|
| `--config` | required | The config file. |
| `--port` | `3030` | Port to listen on. |
| `--dataset` | `knowledge` | Dataset name in the URL: `/<dataset>/sparql`. |
| `--public` | off | Listen on every network interface, not only this machine. |
| `--no-union` | off | Queries without `GRAPH` see an empty default graph. |
| `--write-config` | none | Write the Fuseki configuration to this file and exit, to run Fuseki some other way (such as a service). |

```bash
uv run graph/scripts/serve.py --config graph/graph.toml
uv run graph/scripts/serve.py --config graph/graph.toml --port 3031 --dataset ckg
```

| URL | What It Answers |
|---|---|
| `/<dataset>/sparql` | SPARQL queries (also at `/<dataset>/query` and `/<dataset>`). |
| `/<dataset>/get?graph=<iri>` | A whole named graph, as RDF. |
| `/` | Fuseki's web page, with a query form. |

## Querying the Graph

With the server running, any SPARQL client works. From a terminal:

```bash
curl http://localhost:3030/knowledge/sparql \
	-H 'Accept: text/csv' \
	--data-urlencode 'query=SELECT ?g (COUNT(*) AS ?triples) { GRAPH ?g { ?s ?p ?o } } GROUP BY ?g'
```

From Python, with the standard library only:

```python
import json
import urllib.parse
import urllib.request

query = """
PREFIX dcterms: <http://purl.org/dc/terms/>
SELECT ?article ?title WHERE {
	GRAPH <urn:ckg:graph:pubmed> { ?article dcterms:title ?title }
}
LIMIT 5
"""

request = urllib.request.Request(
	"http://localhost:3030/knowledge/sparql",
	data=urllib.parse.urlencode({"query": query}).encode(),
	headers={"Accept": "application/sparql-results+json"},
)

with urllib.request.urlopen(request) as response:
	for row in json.load(response)["results"]["bindings"]:
		print(row["article"]["value"], row["title"]["value"])
```

Without the server, `tdb2.tdbquery --loc data/graph/knowledge 'SELECT ...'`
queries the database directly (Fuseki must not be running).

## Using the Package from Python

The scripts are thin wrappers; the same steps are functions.

```python
from ckg_graph import Jena, graph_sizes, load_config, load_sources, make_database

config = load_config("graph/graph.toml")
jena = Jena(config.jena_home, config.fuseki_home)

make_database(jena, config.database, config.select(), replace=True)
load_sources(jena, config.database, config.select(["pubmed"]), replace=True)

for graph, triples in graph_sizes(jena, config.database).items():
	print(graph, triples)
```

`Jena(home, fuseki_home)` with `None` for either finds those tools on
PATH. The `log` argument of `make_database` and `load_sources` takes
the function that prints progress lines (`print` by default).

## Keeping the Graph Up to Date

After a source has a new build (for PubMed, after `build.py` picks up
new update files):

```bash
# Stop serve.py (Ctrl-C), then:
uv run graph/scripts/load.py --config graph/graph.toml --replace pubmed
uv run graph/scripts/serve.py --config graph/graph.toml
```

To rebuild everything from scratch instead, use
`make_db.py --replace`; it is usually faster when every source has
changed, and it leaves no space to compact.

## Troubleshooting

| Message | Cause and Fix |
|---|---|
| `tdb2.tdbloader not found ...` | Jena is not where `[jena] home` says, or not on PATH. Check the folder holds `bin/` (`bat/` on Windows). |
| `fuseki-server not found ...` | Same, for `[jena] fuseki_home`. |
| `Failed to get a lock: ... tdb.lock` | Another process has the database open, usually `serve.py`. Stop it and run the command again. |
| `UnsupportedClassVersionError` | Java is too old for this Jena: Jena 6 needs Java 21, Jena 5 needs Java 17, Jena 4 needs Java 11. See [Installing Java and Jena](#installing-java-and-jena). |
| `... already exists; use --replace` | `make_db.py` will not overwrite a database unless asked. |
| `already has data; skipped` | `load.py` does not reload a source unless `--replace` is given. |
| `No database at ...` | `graphs.py` and `serve.py` need a database; run `make_db.py` first. |
| A query returns nothing | With `--no-union`, queries need `GRAPH <iri> { ... }`. Check the graph name with `graphs.py`. |

## Development

```bash
uv run pytest graph
```

The unit tests run Jena's tools through a fake, so they need neither
Java nor Jena. Two tests run the real tools (create, load, replace, and
a query against a running Fuseki) and are skipped unless Jena is found;
point them at a download with:

```bash
CKG_JENA_HOME=tools/apache-jena-4.10.0 CKG_FUSEKI_HOME=tools/apache-jena-fuseki-4.10.0 uv run pytest graph
```
