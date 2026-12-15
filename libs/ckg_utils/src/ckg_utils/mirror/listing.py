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

_SIZE_UNITS = ("", "K", "M", "G", "T", "P", "E")

# Apache's default minimum width of the name column.
NAME_WIDTH = 23

DEFAULT_FOOTER = " </body>\n</html>\n"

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
	"""Format a byte count exactly as Apache's directory pages do.

	This follows ``apr_strfsize``: always four characters, such as
	``" 60 "``, ``"4.5K"``, ``" 19M"``, or ``"  - "`` for ``None``.
	"""
	if size is None or size < 0:
		return "  - "

	if size < 973:
		return f"{size:3d} "

	for unit in _SIZE_UNITS[1:]:
		remain = size & 1023
		size >>= 10

		if size >= 973:
			continue

		if size < 9 or (size == 9 and remain < 973):
			tenths = (remain * 5 + 256) // 512

			if tenths >= 10:
				size += 1
				tenths = 0

			return f"{size}.{tenths}{unit}"

		if remain >= 512:
			size += 1

		return f"{size:3d}{unit}"

	return f"{size:3d}{_SIZE_UNITS[-1]}"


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


def sort_entries(entries):
	"""Return ``entries`` in Apache's order: directories first, then by name (byte order)."""
	return sorted(entries, key=lambda entry: (not entry.is_dir, entry.name))


def render_index(title, entries, parent_href="../", footer=DEFAULT_FOOTER):
	"""Render an Apache-style index page for the given entries.

	The layout matches Apache's ``mod_autoindex`` fancy listing as served
	by ftp.ncbi.nlm.nih.gov, byte for byte: the name column widens to
	fit the longest name (at least 23 characters), sizes use
	``format_size``, and entries appear in the order given (see
	``sort_entries``).

	Args:
		title: Page title and heading, e.g. ``"Index of /pubmed/baseline"``.
		entries: ``ListingEntry`` objects to list.
		parent_href: Link for the "Parent Directory" row, or ``None`` to
			leave the row out (as for a site's root).
		footer: HTML written after the listing. The default closes the
			page; a site that adds its own footer passes that instead.

	Returns:
		The page as a string.
	"""
	entries = list(entries)
	names = [f"{entry.name}/" if entry.is_dir else entry.name for entry in entries]
	width = max([NAME_WIDTH, *(len(name) for name in names)]) + 1

	rows = []

	if parent_href is not None:
		rows.append(
			f'<a href="{html.escape(parent_href)}">Parent Directory</a>'
			f"{' ' * (width - len('Parent Directory') + 21)}-   "
		)

	for entry, name in zip(entries, names, strict=True):
		modified = entry.modified.strftime(DATE_FORMAT) if entry.modified else " " * 16
		size = format_size(None if entry.is_dir else entry.size)

		rows.append(
			f'<a href="{quote(name)}">{html.escape(name)}</a>'
			f"{' ' * (width - len(name))}{modified}  {size}  "
		)

	title = html.escape(title)

	return (
		'<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 3.2 Final//EN">\n'
		"<html>\n"
		" <head>\n"
		f"  <title>{title}</title>\n"
		" </head>\n"
		" <body>\n"
		f"<h1>{title}</h1>\n"
		f"<pre>{'Name':<{width}}Last modified      Size  <hr>"
		+ "\n".join(rows)
		+ "\n<hr></pre>\n"
		+ footer
	)


def directory_entries(directory):
	"""Return a ``ListingEntry`` for each child of ``directory``, with sizes and times from the file system."""
	entries = []

	for child in Path(directory).iterdir():
		stat = child.stat()

		entries.append(
			ListingEntry(
				name=child.name,
				modified=datetime.fromtimestamp(stat.st_mtime).replace(second=0, microsecond=0),
				size=None if child.is_dir() else stat.st_size,
				is_dir=child.is_dir(),
			)
		)

	return sort_entries(entries)


def render_listing(directory, url_path="/", footer=DEFAULT_FOOTER):
	"""Render an Apache-style index page for a local directory, from its files' sizes and times.

	Args:
		directory: Directory whose contents are listed.
		url_path: The directory's URL path, e.g. ``/pubmed/baseline/``.
			Apache shows it without the trailing slash in the title and
			links the parent directory by its absolute path.
		footer: See ``render_index``.

	Returns:
		The page as a string.
	"""
	path = "/" + url_path.strip("/")
	parent_href = None if path == "/" else path.rsplit("/", 1)[0] + "/"

	return render_index(
		f"Index of {path}",
		directory_entries(directory),
		parent_href=parent_href,
		footer=footer,
	)
