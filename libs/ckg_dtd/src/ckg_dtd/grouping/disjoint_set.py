from __future__ import annotations

from collections.abc import Hashable, Iterable, Iterator


class DisjointSetUnion[T: Hashable]:
	"""Maintain a collection of disjoint sets."""

	def __init__(
		self,
		items: Iterable[T] = (),
	) -> None:
		self._parent: dict[T, T] = {}
		self._size: dict[T, int] = {}

		for item in items:
			self.add(item)

	def add(
		self,
		item: T,
	) -> None:
		"""Add an item as a new singleton set.

		Raises:
			ValueError: If the item is already present.
		"""
		if item in self._parent:
			raise ValueError(
				f"Item {item!r} is already present"
			)

		self._parent[item] = item
		self._size[item] = 1

	def find(
		self,
		item: T,
	) -> T:
		"""Return the representative of the item's set.

		Path compression is applied while finding the representative.

		Raises:
			KeyError: If the item is not present.
		"""
		if item not in self._parent:
			raise KeyError(item)

		parent = self._parent[item]

		if parent != item:
			parent = self.find(parent)
			self._parent[item] = parent

		return parent

	def union(
		self,
		first: T,
		second: T,
	) -> T:
		"""Join the sets containing two items.

		The representative of the resulting set is ``first``.

		Returns:
			The representative of the resulting set.
		"""
		first_root = self.find(first)
		second_root = self.find(second)

		if first_root == second_root:
			return first_root

		self._parent[second_root] = first_root
		self._size[first_root] += self._size[second_root]

		del self._size[second_root]

		return first_root

	def connected(
		self,
		first: T,
		second: T,
	) -> bool:
		"""Return whether two items belong to the same set."""
		return self.find(first) == self.find(second)

	def keys(
		self,
	) -> Iterator[T]:
		"""Return an iterator over group representatives."""
		for representative, _ in self.items():
			yield representative

	def values(
		self,
	) -> Iterator[tuple[T, ...]]:
		"""Return an iterator over groups."""
		for _, group in self.items():
			yield group

	def items(
		self,
	) -> Iterator[tuple[T, tuple[T, ...]]]:
		"""Return an iterator over representatives and their groups."""
		groups: dict[T, list[T]] = {}

		for item in self._parent:
			representative = self.find(item)

			groups.setdefault(
				representative,
				[],
			).append(item)

		for representative, members in groups.items():
			yield representative, tuple(members)

	def __getitem__(
		self,
		item: T,
	) -> tuple[T, ...]:
		"""Return the group containing an item."""
		representative = self.find(item)

		for group_representative, group in self.items():
			if group_representative == representative:
				return group

		raise KeyError(item)

	def __contains__(
		self,
		item: object,
	) -> bool:
		return item in self._parent

	def __iter__(
		self,
	) -> Iterator[T]:
		"""Iterate over group representatives."""
		return self.keys()

	def __len__(
		self,
	) -> int:
		"""Return the number of items."""
		return len(self._parent)

	def __str__(
		self,
	) -> str:
		"""Return a readable representation of the groups."""
		lines = []

		for representative, group in self.items():
			lines.append(
				f"{representative}: "
				f"{', '.join(str(item) for item in group)}"
			)

		return "\n".join(lines)

	def __repr__(
		self,
	) -> str:
		return (
			f"DisjointSetUnion("
			f"items={len(self)}, "
			f"sets={sum(1 for _ in self.keys())})"
		)

