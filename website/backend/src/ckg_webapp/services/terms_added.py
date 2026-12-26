"""When each cancer term joined MeSH.

A paper is indexed with the terms MeSH had at the time, so before a term
was added most of its papers went under a broader one, and its counts
start low whatever was being studied. The website warns about that.
"""

from dataclasses import dataclass

from ..exceptions import StoreUnavailableError
from .pubmed import CANCER_TREE


@dataclass(frozen=True)
class TermAdded:
	ui: str
	name: str
	year: int
	oldest_narrower: int | None  # the year the first of its narrower terms was added


def terms_added(cursor):
	"""Every cancer term (under C04) with a known year, by UI.

	Narrower terms are those below any of the term's tree numbers, in any
	branch: the ones its papers include, as in ``narrower_terms_sql``.

	Raises:
		StoreUnavailableError: The mesh store was built before it kept the year.
	"""
	known = cursor.execute(
		"""
		SELECT count(*) FROM duckdb_columns()
		WHERE database_name = 'mesh' AND table_name = 'descriptors' AND column_name = 'year_introduced'
		"""
	).fetchone()[0]

	if not known:
		raise StoreUnavailableError(
			"Store 'mesh' does not have the year each term was added. Build MeSH again (docs/local-setup/mesh.md)."
		)

	rows = cursor.execute(
		"""
		WITH cancer AS (
			SELECT DISTINCT ui FROM mesh.tree_numbers
			WHERE tree_number = $root OR starts_with(tree_number, $root || '.')
		),
		narrower AS (
			SELECT t.ui, min(d.year_introduced) AS oldest
			FROM mesh.tree_numbers AS t
			JOIN cancer USING (ui)
			JOIN mesh.tree_numbers AS n ON starts_with(n.tree_number, t.tree_number || '.')
			JOIN mesh.descriptors AS d ON d.ui = n.ui
			WHERE n.ui <> t.ui
			GROUP BY t.ui
		)
		SELECT d.ui, d.name, d.year_introduced, narrower.oldest
		FROM mesh.descriptors AS d
		JOIN cancer USING (ui)
		LEFT JOIN narrower USING (ui)
		WHERE d.year_introduced IS NOT NULL
		ORDER BY d.ui
		""",
		{"root": CANCER_TREE},
	).fetchall()

	return [TermAdded(*row) for row in rows]
