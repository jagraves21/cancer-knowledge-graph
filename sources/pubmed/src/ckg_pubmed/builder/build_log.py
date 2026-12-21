"""Write the log file of one build run.

Every run of ``scripts/build.py`` writes ``logs/build_YYYY-MM-DD_HH-MM-SS.log``
in the output directory, named by the local time it started, even when
nothing was left out. The log starts with a short header about the run
and ends with a tab-separated table of the articles left out because
they do not match the PubMed DTD. ``ckg_duckdb`` reads only the top-level
Parquet files and ``build.json``, so the logs never reach DuckDB.
"""

from pathlib import Path

from ckg_utils.io import write_text_atomic


LOGS = "logs"
COLUMNS = ("file", "pmid", "position", "error")


def log_path(out, started):
	"""The log file for a run of ``out`` that started at ``started`` (an aware local time)."""
	return Path(out) / LOGS / f"build_{started:%Y-%m-%d_%H-%M-%S}.log"


def write_build_log(path, *, started, finished, header, invalid):
	"""Write a run's log to ``path`` and return ``path``.

	Args:
		started, finished: Aware local times.
		header: ``(label, value)`` pairs written after the times, in order.
		invalid: The articles left out, as ``{"file", "pmid", "position", "error"}``
			dicts, or ``None`` when the build failed before it knew them;
			the log then has no table.
	"""
	rows = [("Started", _time(started)), ("Finished", _time(finished)), *header]

	if invalid is not None:
		rows.append(("Papers left out", f"{len(invalid):,}"))

	width = max(len(label) for label, _ in rows) + 1
	lines = ["PubMed build", ""]
	lines += [f"{label + ':':<{width}} {value}" for label, value in rows]

	if invalid is not None:
		lines += ["", "\t".join(COLUMNS)]
		lines += ["\t".join(_cell(record.get(column)) for column in COLUMNS) for record in invalid]

	path = Path(path)
	path.parent.mkdir(parents=True, exist_ok=True)
	write_text_atomic(path, "\n".join(lines) + "\n", newline="")

	return path


def _time(moment):
	return moment.strftime("%Y-%m-%d %H:%M:%S %Z")


def _cell(value):
	return "" if value is None else " ".join(str(value).split())
