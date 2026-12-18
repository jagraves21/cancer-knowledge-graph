"""The MeSH tree itself: what sits under a tree number, and where a term sits.

A tree number such as ``C04.588.894.797.520`` is one place in the tree;
its parent is the number without the last part (``C04.588.894.797``).
A descriptor can have several tree numbers, so it sits in several places
(Lung Neoplasms is under C04 Neoplasms and C08 Respiratory Tract
Diseases), and its papers are the same in each.

Paper counts are every paper indexed with the descriptor or anything
below any of its tree numbers, the same explosion the term search and
Trends use, over all years.
"""

import re
from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError


TREE_NUMBER = re.compile(r"^[A-Z]\d{2}(\.\d{3})*$")


@dataclass(frozen=True)
class Place:
	tree_number: str
	ui: str
	name: str


@dataclass(frozen=True)
class Node:
	tree_number: str
	ui: str
	name: str
	child_count: int
	papers: int
	tree_numbers: list[str]  # every place the descriptor sits


@dataclass(frozen=True)
class Children:
	parent: Place
	ancestors: list[Place]  # from the top of the tree down, not including parent
	children: list[Node]


@dataclass(frozen=True)
class Location:
	tree_number: str
	ancestors: list[Place]  # from the top of the tree down, not including the place itself


@dataclass(frozen=True)
class Locations:
	ui: str
	name: str
	locations: list[Location]


def parent_of(tree_number):
	"""The tree number one level up, or None at the top of a branch."""
	head, dot, _ = tree_number.rpartition(".")
	return head if dot else None


def _prefixes(tree_number):
	"""Every tree number above this one, from the top down."""
	parts = tree_number.split(".")
	return [".".join(parts[:i]) for i in range(1, len(parts))]


def _places(cursor, tree_numbers):
	"""The descriptor at each tree number, in the order given; unknown numbers are left out."""
	if not tree_numbers:
		return []

	rows = cursor.execute(
		"""
		SELECT t.tree_number, t.ui, d.name
		FROM mesh.tree_numbers AS t
		JOIN mesh.descriptors AS d ON d.ui = t.ui
		WHERE t.tree_number IN (SELECT unnest($numbers))
		""",
		{"numbers": tree_numbers},
	).fetchall()
	found = {number: Place(number, ui, name) for number, ui, name in rows}

	return [found[number] for number in tree_numbers if number in found]


def tree_children(cursor, parent):
	"""The places directly under ``parent``, by tree number, each with its paper count.

	Raises:
		InvalidRequestError: ``parent`` is not shaped like a tree number.
		NotFoundError: no descriptor has that tree number.
	"""
	if not TREE_NUMBER.match(parent):
		raise InvalidRequestError(f"Not a tree number: {parent!r}")

	place = _places(cursor, [parent])

	if not place:
		raise NotFoundError(f"No descriptor has tree number {parent}")

	rows = cursor.execute(
		"""
		WITH children AS (
			SELECT t.tree_number, t.ui, d.name
			FROM mesh.tree_numbers AS t
			JOIN mesh.descriptors AS d ON d.ui = t.ui
			WHERE t.parent = $parent
		),
		grandchildren AS (
			SELECT parent AS tree_number, count(*) AS child_count
			FROM mesh.tree_numbers
			WHERE parent IN (SELECT tree_number FROM children)
			GROUP BY parent
		),
		expanded AS (
			SELECT DISTINCT c.ui AS term, n.ui AS narrower
			FROM (SELECT DISTINCT ui FROM children) AS c
			JOIN mesh.tree_numbers AS t ON t.ui = c.ui
			JOIN mesh.tree_numbers AS n
				ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
		),
		counts AS (
			SELECT e.term AS ui, count(DISTINCT a.pmid) AS papers
			FROM expanded AS e
			JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
			GROUP BY e.term
		)
		SELECT
			c.tree_number,
			c.ui,
			c.name,
			coalesce(g.child_count, 0),
			coalesce(n.papers, 0),
			(SELECT list(tree_number ORDER BY tree_number) FROM mesh.tree_numbers AS t WHERE t.ui = c.ui)
		FROM children AS c
		LEFT JOIN grandchildren AS g USING (tree_number)
		LEFT JOIN counts AS n USING (ui)
		ORDER BY c.tree_number
		""",
		{"parent": parent},
	).fetchall()

	return Children(
		parent=place[0],
		ancestors=_places(cursor, _prefixes(parent)),
		children=[
			Node(
				tree_number=number,
				ui=ui,
				name=name,
				child_count=child_count,
				papers=papers,
				tree_numbers=list(numbers or []),
			)
			for number, ui, name, child_count, papers, numbers in rows
		],
	)


def tree_locations(cursor, ui):
	"""Every place ``ui`` sits in the tree, with the path down to each.

	Raises:
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	numbers = [
		number
		for (number,) in cursor.execute(
			"SELECT tree_number FROM mesh.tree_numbers WHERE ui = $ui ORDER BY tree_number", {"ui": ui}
		).fetchall()
	]

	return Locations(
		ui=ui,
		name=row[0],
		locations=[Location(tree_number=number, ancestors=_places(cursor, _prefixes(number))) for number in numbers],
	)
