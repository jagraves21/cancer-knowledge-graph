# Installing the Dependencies

How to install the software in the [Dependencies](README.md#dependencies) table, on macOS, Linux, and Windows. Python packages are not listed here: `uv sync --all-packages` installs them (see [Setup](../../README.md#setup)).

| Software | Needed For |
|---|---|
| [Python and uv](#python-and-uv) | Every Guide |
| [Java](#java) | Jena and Fuseki |
| [Apache Jena](#apache-jena) | Loading the RDF into a Jena database, in [Setting Up PubMed](pubmed.md) |
| [Apache Jena Fuseki](#apache-jena-fuseki) | Serving the Jena database, in [Setting Up PubMed](pubmed.md) |

Java, Jena, and Fuseki are only for the cancer papers as a graph. If you don't need that, install Python and uv and skip the rest.

## Python and uv

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), which also manages Python.

On macOS and Linux:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On Windows, in PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Open a new terminal so `uv` is on your `PATH`. You do not have to install Python yourself: if no Python 3.12 or later is found, `uv sync` downloads one for the repository. To use a Python you already have, check its version with `python3 --version` (`python --version` on Windows).

## Java

Jena and Fuseki 4.10.0 run on Java 11 or later. Any JDK works; [Eclipse Temurin](https://adoptium.net/temurin/releases/) from Adoptium has installers for macOS, Linux, and Windows. Pick version 17 or later if you might move to Jena 5, which needs Java 17.

Check it with `java -version`.

## Apache Jena

Jena's command-line tools include `tdb2.tdbloader`, which loads RDF into a TDB2 database.

1. Download `apache-jena-4.10.0.tar.gz` (macOS and Linux) or `apache-jena-4.10.0.zip` (Windows) from the [Jena archive](https://archive.apache.org/dist/jena/binaries/).
2. Unpack it somewhere outside the repository, such as your home directory. This makes an `apache-jena-4.10.0/` directory.
3. Add its `bin/` directory to your `PATH` on macOS and Linux, or its `bat/` directory on Windows (see [Adding Them to Your PATH](#adding-them-to-your-path)).

On Windows the loader is `tdb2_tdbloader`, with an underscore, so type that wherever the guides say `tdb2.tdbloader`. It also needs `JENA_HOME` set, which [Running the Commands on Windows](pubmed.md#running-the-commands-on-windows) in the PubMed guide shows.

## Apache Jena Fuseki

Fuseki serves a Jena database as a SPARQL endpoint.

1. Download `apache-jena-fuseki-4.10.0.tar.gz` (macOS and Linux) or `apache-jena-fuseki-4.10.0.zip` (Windows) from the same [Jena archive](https://archive.apache.org/dist/jena/binaries/).
2. Unpack it next to Jena. This makes an `apache-jena-fuseki-4.10.0/` directory.
3. Add that directory itself to your `PATH`: `fuseki-server` is at its top, not in a `bin/` directory. On Windows, `fuseki-server.bat` only works from Fuseki's own directory, so the PubMed guide starts Fuseki with `java` instead, and you don't need Fuseki on your `PATH`.

Keep Fuseki outside the repository. Fuseki looks for a `webapp` directory in the directory it is started from, so an unpacked Fuseki, or any other `webapp` directory, in the repository root breaks it.

## Adding Them to Your PATH

On macOS and Linux, add these lines to your shell's startup file (`~/.zshrc` for zsh, the macOS default; `~/.bashrc` or `~/.bash_profile` for bash), with the paths where you unpacked them:

```bash
export PATH="$HOME/apache-jena-4.10.0/bin:$PATH"
export PATH="$HOME/apache-jena-fuseki-4.10.0:$PATH"
```

Then open a new terminal.

On Windows, open **Edit the system environment variables**, click **Environment Variables**, select **Path** under your user variables, and add the `apache-jena-4.10.0\bat` directory. Then open a new terminal.

## Checking Everything

In a new terminal:

```bash
uv --version
java -version
tdb2.tdbloader --help
fuseki-server --version
```

Each prints a version or a help message. On Windows, leave out `fuseki-server --version`, and for the loader set `JENA_HOME` first and use `tdb2_tdbloader --help`. If a command is not found, check that its directory is on your `PATH` with `echo $PATH` (`echo $env:PATH` in PowerShell) and that you opened a new terminal after changing it.
