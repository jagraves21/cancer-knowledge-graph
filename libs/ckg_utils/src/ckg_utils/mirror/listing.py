"""Parse and render Apache-style directory index pages.

Bulk-download sites such as ftp.ncbi.nlm.nih.gov serve their files
through plain HTML index pages. ``parse_listing`` reads those pages and
``render_listing`` produces pages in the same format, so a local mirror
looks the same to client code as the real site.
"""

import html
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote


DATE_FORMAT = "%Y-%m-%d %H:%M"

_SIZE_UNITS = ("", "K", "M", "G", "T", "P")

# The link text may not contain markup or a line break. Otherwise a
# link with no date after it (such as "Parent Directory") would match
# across lines and swallow the next row.
_ENTRY_PATTERN = re.compile(
	r'<a\s+href=["\']([^"\']+)["\']\s*>[^<\n]*</a>[ \t]+'
	r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2})[ \t]+"
	r"(\S+)",
	flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class ListingEntry:
	"""One file or directory in a directory listing."""

	name: str
	modified: datetime | None
	size: int | None
	is_dir: bool = False


def parse_size(value):
	"""Convert a listing size such as ``"45M"`` or ``"1.5K"`` to bytes.

	Sizes in listings are rounded, so the result is approximate.

	Returns:
		The size in bytes, or None for ``"-"`` or an unrecognised value.
	"""
	match = re.fullmatch(
		r"(\d+(?:\.\d+)?)([KMGTP]?)",
		value.strip(),
		flags=re.IGNORECASE,
	)

	if not match:
		return None

	number = float(match.group(1))
	exponent = _SIZE_UNITS.index(match.group(2).upper())

	return int(number * 1024 ** exponent)


def format_size(size):
	"""Format a byte count the way Apache listings do (``"45M"``)."""
	value = float(size)

	for unit in _SIZE_UNITS:
		if value < 1024 or unit == _SIZE_UNITS[-1]:
			if not unit:
				return str(int(value))

			return f"{value:.1f}{unit}"

		value /= 1024


def parse_listing(text):
	"""Parse the entries of an Apache-style directory index page.

	The parent directory link and links without a date column (such
	as sort links and footers) are skipped.

	Returns:
		A list of ``ListingEntry`` in page order.
	"""
	entries = []

	for match in _ENTRY_PATTERN.finditer(text):
		href, modified, size = match.groups()
		name = unquote(href)

		if name in {"/", "../", ".."} or name.startswith(("/", "?")):
			continue

		is_dir = name.endswith("/")

		entries.append(
			ListingEntry(
				name=name.rstrip("/"),
				modified=datetime.strptime(modified, DATE_FORMAT),
				size=None if is_dir else parse_size(size),
				is_dir=is_dir,
			)
		)

	return entries


def render_listing(directory, url_path="/"):
	"""Render an Apache-style index page for a local directory.

	Args:
		directory: Directory whose contents are listed.
		url_path: Path shown in the page title, e.g. ``/pubmed/baseline/``.

	Returns:
		The page as a string.
	"""
	directory = Path(directory)

	children = sorted(
		directory.iterdir(),
		key=lambda child: (not child.is_dir(), child.name.lower()),
	)

	title = f"Index of {url_path}"

	rows = [
		f'<a href="../">{html.escape("Parent Directory")}</a>'
		f"{' ' * 29}-   "
	]

	for child in children:
		stat = child.stat()
		name = f"{child.name}/" if child.is_dir() else child.name
		modified = datetime.fromtimestamp(stat.st_mtime).strftime(DATE_FORMAT)
		size = "-" if child.is_dir() else format_size(stat.st_size)
		padding = " " * max(1, 25 - len(name))

		rows.append(
			f'<a href="{quote(name)}">{html.escape(name)}</a>'
			f"{padding}{modified}  {size:>5}"
		)

	return (
		'<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 3.2 Final//EN">\n'
		"<html>\n"
		" <head>\n"
		f"  <title>{html.escape(title)}</title>\n"
		" </head>\n"
		" <body>\n"
		f"<h1>{html.escape(title)}</h1>\n"
		"<pre>Name                    Last modified      Size  <hr>"
		+ "\n".join(rows)
		+ "\n<hr></pre>\n"
		" </body>\n"
		"</html>\n"
	)
