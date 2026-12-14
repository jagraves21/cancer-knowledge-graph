from ckg_dtd.grouping.disjoint_set import DisjointSetUnion


class TestDisjointSetUnion:
	def test_empty(self) -> None:
		groups = DisjointSetUnion()

		assert len(groups) == 0
		assert list(groups) == []
		assert list(groups.values()) == []

	def test_initialize_with_items(self) -> None:
		groups = DisjointSetUnion({"a", "b", "c"})

		assert len(groups) == 3
		assert set(groups) == {"a", "b", "c"}
		assert set(groups.values()) == {
			("a",),
			("b",),
			("c",),
		}

	def test_add(self) -> None:
		groups = DisjointSetUnion()

		groups.add("a")

		assert len(groups) == 1
		assert "a" in groups
		assert groups.find("a") == "a"
		assert groups["a"] == ("a",)

	def test_add_duplicate_raises(self) -> None:
		groups = DisjointSetUnion(["a"])

		try:
			groups.add("a")
		except ValueError as exc:
			assert "already present" in str(exc)
		else:
			raise AssertionError("Expected ValueError")

	def test_find(self) -> None:
		groups = DisjointSetUnion(["a", "b"])

		assert groups.find("a") == "a"
		assert groups.find("b") == "b"

	def test_find_missing_item_raises(self) -> None:
		groups = DisjointSetUnion(["a"])

		try:
			groups.find("b")
		except KeyError as exc:
			assert exc.args == ("b",)
		else:
			raise AssertionError("Expected KeyError")

	def test_union(self) -> None:
		groups = DisjointSetUnion(["a", "b"])

		representative = groups.union("a", "b")

		assert representative == "a"
		assert groups.connected("a", "b")
		assert groups["a"] == ("a", "b")
		assert groups["b"] == ("a", "b")
		assert len(groups) == 2

	def test_union_returns_existing_representative_when_already_connected(
		self,
	) -> None:
		groups = DisjointSetUnion(["a", "b"])

		first = groups.union("a", "b")
		second = groups.union("a", "b")

		assert first == "a"
		assert second == "a"
		assert groups["a"] == ("a", "b")

	def test_union_transitive_groups(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")
		groups.union("b", "c")

		assert groups.connected("a", "b")
		assert groups.connected("b", "c")
		assert groups.connected("a", "c")
		assert groups["a"] == ("a", "b", "c")
		assert groups["b"] == ("a", "b", "c")
		assert groups["c"] == ("a", "b", "c")

	def test_connected(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert groups.connected("a", "b")
		assert groups.connected("b", "a")
		assert not groups.connected("a", "c")
		assert not groups.connected("b", "c")

	def test_connected_missing_item_raises(self) -> None:
		groups = DisjointSetUnion(["a"])

		try:
			groups.connected("a", "b")
		except KeyError as exc:
			assert exc.args == ("b",)
		else:
			raise AssertionError("Expected KeyError")

	def test_keys(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert set(groups.keys()) == {"a", "c"}

	def test_values(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert set(groups.values()) == {
			("a", "b"),
			("c",),
		}

	def test_items(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert set(groups.items()) == {
			("a", ("a", "b")),
			("c", ("c",)),
		}

	def test_getitem(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert groups["a"] == ("a", "b")
		assert groups["b"] == ("a", "b")
		assert groups["c"] == ("c",)

	def test_getitem_missing_item_raises(self) -> None:
		groups = DisjointSetUnion(["a"])

		try:
			groups["b"]
		except KeyError as exc:
			assert exc.args == ("b",)
		else:
			raise AssertionError("Expected KeyError")

	def test_contains(self) -> None:
		groups = DisjointSetUnion(["a", "b"])

		assert "a" in groups
		assert "b" in groups
		assert "c" not in groups

	def test_iter(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert set(groups) == {"a", "c"}

	def test_str(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert str(groups) == (
			"a: a, b\n"
			"c: c"
		)

	def test_repr(self) -> None:
		groups = DisjointSetUnion(["a", "b", "c"])

		groups.union("a", "b")

		assert repr(groups) == (
			"DisjointSetUnion(items=3, sets=2)"
		)

	def test_objects_are_supported(self) -> None:
		class Item:
			pass

		first = Item()
		second = Item()

		groups = DisjointSetUnion([first, second])

		groups.union(first, second)

		assert groups.connected(first, second)
		assert groups[first] == (first, second)

