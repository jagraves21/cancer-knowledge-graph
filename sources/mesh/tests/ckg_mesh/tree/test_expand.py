import pytest

from ckg_mesh.tree import UnknownRootError, descriptors_under, is_under, parent, resolve_roots


def uis(found):
	return [descriptor.ui for descriptor in found]


def test_everything_under_neoplasms(descriptors):
	found = descriptors_under(descriptors, resolve_roots(descriptors, ["C04"]))

	# Sorted by UI; Lung Neoplasms is in C08 too but one place under C04 is enough.
	assert uis(found) == ["D001943", "D002277", "D008175", "D009369", "D009370", "D009371"]


def test_a_branch_includes_its_root_and_nothing_beside_it(descriptors):
	found = descriptors_under(descriptors, resolve_roots(descriptors, ["C04.557"]))

	assert uis(found) == ["D002277", "D009370"]


def test_several_roots_are_a_union(descriptors):
	found = descriptors_under(descriptors, resolve_roots(descriptors, ["C04.557", "C19.246"]))

	assert uis(found) == ["D002277", "D003920", "D009370"]


def test_a_descriptor_ui_stands_for_all_its_tree_numbers(descriptors):
	(root,) = resolve_roots(descriptors, ["d008175"])

	assert root.tree_numbers == ("C04.588.894.797.520", "C08.381.540", "C08.785.520")
	assert root.label == "Lung Neoplasms"
	assert uis(descriptors_under(descriptors, [root])) == ["D008175"]


def test_a_category_letter(descriptors):
	found = descriptors_under(descriptors, resolve_roots(descriptors, ["C"]))

	# Everything with a tree number; the check tag has none.
	assert "D005260" not in uis(found)
	assert len(found) == 8


def test_labels(descriptors):
	roots = resolve_roots(descriptors, ["C04", "C"])

	assert [root.label for root in roots] == ["Neoplasms", "category C"]


@pytest.mark.parametrize("query", ["C99", "C04.55", "D999999", "D005260", "Neoplasms", "Z"])
def test_unknown_roots(descriptors, query):
	with pytest.raises(UnknownRootError):
		resolve_roots(descriptors, [query])


def test_is_under_respects_level_boundaries():
	assert is_under("C04.557", "C04")
	assert is_under("C04", "C04")
	assert not is_under("C04.557", "C04.55")
	assert not is_under("C040", "C04")
	assert is_under("C04.557", "C")
	assert not is_under("D04", "C")


def test_parent():
	assert parent("C04.557.470") == "C04.557"
	assert parent("C04") is None
