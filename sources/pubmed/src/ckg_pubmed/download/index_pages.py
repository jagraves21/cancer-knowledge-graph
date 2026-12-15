"""Write NCBI-style ``index.html`` pages for a local PubMed directory.

The pages match ftp.ncbi.nlm.nih.gov's byte for byte in layout, but
list only the files on disk, with their sizes on disk and the times
NCBI listed. ``scripts/serve.py`` serves them as they are.
"""

from ckg_utils.mirror import ListingEntry, render_index, sort_entries

from .bulk import DIRECTORIES


NCBI_FOOTER = (
	'<a href="https://www.hhs.gov/vulnerability-disclosure-policy/index.html">'
	"HHS Vulnerability Disclosure</a>\n"
)

# The URL path of the PubMed root on NCBI's site, and on a local mirror.
URL_PATH = "/pubmed/"


def write_index_pages(manifest, url_path=URL_PATH):
	"""Write ``index.html`` in the root and in each bulk directory of ``manifest.root``.

	Only files recorded in the manifest and present on disk are listed.

	Returns:
		The paths written.
	"""
	root = manifest.root
	written = []
	directories = []

	for directory in DIRECTORIES:
		folder = root / directory

		if not folder.is_dir():
			continue

		entries = [
			ListingEntry(
				name=path.name,
				modified=manifest.listed(f"{directory}/{path.name}"),
				size=path.stat().st_size,
			)
			for path in folder.iterdir()
			if manifest.has(f"{directory}/{path.name}")
		]

		page = render_index(
			f"Index of {url_path}{directory}",
			sort_entries(entries),
			parent_href=url_path,
			footer=NCBI_FOOTER,
		)

		written.append(_write(folder / "index.html", page))
		directories.append(ListingEntry(directory, manifest.directory_listed(directory), None, is_dir=True))

	page = render_index(
		f"Index of {url_path.rstrip('/')}",
		sort_entries(directories),
		parent_href="/",
		footer=NCBI_FOOTER,
	)

	written.insert(0, _write(root / "index.html", page))

	return written


def _write(path, text):
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(text, encoding="utf-8", newline="")

	return path
