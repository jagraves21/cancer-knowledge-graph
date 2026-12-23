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

DEFAULT_BRANCH_PLACES = 150
MAX_BRANCH_PLACES = 500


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
class Branch:
	root: Node
	ancestors: list[Place]  # from the top of the tree down, not including root
	levels: int  # levels under root that places covers
	total_levels: int
	total: int  # places under root at every level
	places: list[Node]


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


def _nodes(cursor, tree_numbers):
	"""The places in ``tree_numbers``, in tree number order, each with its paper count."""
	rows = cursor.execute(
		"""
		WITH places AS (
			SELECT t.tree_number, t.ui, d.name
			FROM mesh.tree_numbers AS t
			JOIN mesh.descriptors AS d ON d.ui = t.ui
			WHERE t.tree_number IN (SELECT unnest($numbers))
		),
		below AS (
			SELECT parent AS tree_number, count(*) AS child_count
			FROM mesh.tree_numbers
			WHERE parent IN (SELECT tree_number FROM places)
			GROUP BY parent
		),
		expanded AS (
			SELECT DISTINCT p.ui AS term, n.ui AS narrower
			FROM (SELECT DISTINCT ui FROM places) AS p
			JOIN mesh.tree_numbers AS t ON t.ui = p.ui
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
			p.tree_number,
			p.ui,
			p.name,
			coalesce(b.child_count, 0),
			coalesce(c.papers, 0),
			(SELECT list(tree_number ORDER BY tree_number) FROM mesh.tree_numbers AS t WHERE t.ui = p.ui)
		FROM places AS p
		LEFT JOIN below AS b USING (tree_number)
		LEFT JOIN counts AS c USING (ui)
		ORDER BY p.tree_number
		""",
		{"numbers": tree_numbers},
	).fetchall()

	return [
		Node(
			tree_number=number,
			ui=ui,
			name=name,
			child_count=child_count,
			papers=papers,
			tree_numbers=list(numbers or []),
		)
		for number, ui, name, child_count, papers, numbers in rows
	]


def _place(cursor, tree_number):
	"""The one place at ``tree_number``.

	Raises:
		InvalidRequestError: ``tree_number`` is not shaped like a tree number.
		NotFoundError: no descriptor has that tree number.
	"""
	if not TREE_NUMBER.match(tree_number):
		raise InvalidRequestError(f"Not a tree number: {tree_number!r}")

	place = _places(cursor, [tree_number])

	if not place:
		raise NotFoundError(f"No descriptor has tree number {tree_number}")

	return place[0]


def tree_children(cursor, parent):
	"""The places directly under ``parent``, by tree number, each with its paper count.

	Raises:
		InvalidRequestError: ``parent`` is not shaped like a tree number.
		NotFoundError: no descriptor has that tree number.
	"""
	place = _place(cursor, parent)
	numbers = cursor.execute("SELECT tree_number FROM mesh.tree_numbers WHERE parent = $parent", {"parent": parent}).fetchall()

	return Children(
		parent=place,
		ancestors=_places(cursor, _prefixes(parent)),
		children=_nodes(cursor, [number for (number,) in numbers]),
	)


def tree_branch(cursor, root, *, limit=DEFAULT_BRANCH_PLACES):
	"""``root`` and the levels under it that together have at most ``limit`` places.

	A level is given whole or not at all, and the first always is, however
	many places it has. Every place comes after its parent.

	Raises:
		InvalidRequestError: ``root`` is not shaped like a tree number.
		NotFoundError: no descriptor has that tree number.
	"""
	_place(cursor, root)
	rows = cursor.execute(
		"""
		WITH RECURSIVE branch AS (
			SELECT tree_number, 1 AS level FROM mesh.tree_numbers WHERE parent = $root
			UNION ALL
			SELECT t.tree_number, b.level + 1
			FROM branch AS b
			JOIN mesh.tree_numbers AS t ON t.parent = b.tree_number
		)
		SELECT level, list(tree_number) FROM branch GROUP BY level ORDER BY level
		""",
		{"root": root},
	).fetchall()
	shown = []
	levels = 0

	for level, numbers in rows:
		if level > 1 and len(shown) + len(numbers) > limit:
			break

		shown += numbers
		levels = level

	nodes = _nodes(cursor, [root, *shown])

	return Branch(
		root=nodes[0],
		ancestors=_places(cursor, _prefixes(root)),
		levels=levels,
		total_levels=len(rows),
		total=sum(len(numbers) for _, numbers in rows),
		places=nodes[1:],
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
