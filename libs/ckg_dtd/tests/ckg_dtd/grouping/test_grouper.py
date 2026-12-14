from pathlib import Path

import pytest

from ckg_dtd import (
	DTD,
	Element,
	ElementReference,
	Pcdata,
)

from ckg_dtd.grouping import DisjointSetUnion
from ckg_dtd.grouping import ElementGrouper
from ckg_dtd.grouping import rules
from ckg_dtd.parser import LxmlParser


FIXTURE = Path(__file__).parents[1] / "fixtures" / "pubmed_250101.dtd"


@pytest.fixture
def model() -> DTD:
	parser = LxmlParser()
	return parser.parse_file(FIXTURE)


class TestElementGrouper:
	def test_returns_disjoint_set_union(self):
		model = DTD()

		model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper()

		groups = grouper.apply(model)

		assert isinstance(
			groups,
			DisjointSetUnion,
		)

	def test_initializes_group_for_every_element(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper()

		groups = grouper.apply(model)

		assert len(groups) == 2
		assert parent in groups
		assert child in groups

	def test_applies_rule(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		groups = grouper.apply(model)

		assert groups.connected(
			parent,
			child,
		)

	def test_applies_rules_in_order(self):
		model = DTD()

		grandparent = model.add_element(
			"Grandparent",
			ElementReference("Parent"),
		)
		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
			rules.GroupSingleChildRule(),
		)

		groups = grouper.apply(model)

		assert groups.connected(
			grandparent,
			parent,
		)
		assert groups.connected(
			parent,
			child,
		)
		assert groups.connected(
			grandparent,
			child,
		)

	def test_empty_grouper_does_not_group_elements(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper()

		groups = grouper.apply(model)

		assert not groups.connected(
			parent,
			child,
		)

	def test_excludes_element_object(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		groups = grouper.apply(
			model,
			excluded_elements={child},
		)

		assert not groups.connected(
			parent,
			child,
		)

	def test_excludes_element_by_name(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		groups = grouper.apply(
			model,
			excluded_elements={"Child"},
		)

		assert not groups.connected(
			parent,
			child,
		)

	def test_accepts_mixed_exclusion_types(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		other = model.add_element(
			"Other",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		groups = grouper.apply(
			model,
			excluded_elements={
				"Child",
				other,
			},
		)

		assert not groups.connected(
			parent,
			child,
		)

	def test_duplicate_exclusions_are_harmless(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		groups = grouper.apply(
			model,
			excluded_elements={
				"Child",
				child,
			},
		)

		assert not groups.connected(
			parent,
			child,
		)

	def test_unknown_excluded_name_raises(self):
		model = DTD()

		model.add_element(
			"Parent",
			Pcdata(),
		)

		grouper = ElementGrouper()

		with pytest.raises(ValueError, match="DoesNotExist"):
			grouper.apply(
				model,
				excluded_elements={"DoesNotExist"},
			)

	def test_element_from_another_dtd_raises(self):
		model = DTD()
		other_model = DTD()

		model.add_element(
			"Parent",
			Pcdata(),
		)
		other_element = other_model.add_element(
			"Other",
			Pcdata(),
		)

		grouper = ElementGrouper()

		with pytest.raises(ValueError):
			grouper.apply(
				model,
				excluded_elements={other_element},
			)

	def test_unowned_element_raises(self):
		model = DTD()

		model.add_element(
			"Parent",
			Pcdata(),
		)

		unowned = Element(
			name="Parent",
		)

		grouper = ElementGrouper()

		with pytest.raises(ValueError):
			grouper.apply(
				model,
				excluded_elements={unowned},
			)

	def test_unsupported_exclusion_type_raises(self):
		model = DTD()

		model.add_element(
			"Parent",
			Pcdata(),
		)

		grouper = ElementGrouper()

		with pytest.raises(TypeError):
			grouper.apply(
				model,
				excluded_elements={123},
			)

	def test_grouper_can_be_reused(self):
		model_one = DTD()
		parent_one = model_one.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child_one = model_one.add_element(
			"Child",
			Pcdata(),
		)

		model_two = DTD()
		parent_two = model_two.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child_two = model_two.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		groups_one = grouper.apply(
			model_one,
		)
		groups_two = grouper.apply(
			model_two,
			excluded_elements={"Child"},
		)

		assert groups_one.connected(
			parent_one,
			child_one,
		)
		assert not groups_two.connected(
			parent_two,
			child_two,
		)

	def test_exclusions_do_not_persist_between_calls(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		grouper = ElementGrouper(
			rules.GroupSingleChildRule(),
		)

		excluded_groups = grouper.apply(
			model,
			excluded_elements={"Child"},
		)

		included_groups = grouper.apply(
			model,
		)

		assert not excluded_groups.connected(
			parent,
			child,
		)
		assert included_groups.connected(
			parent,
			child,
		)


class TestElementGrouperPubMed:
	def test_applies_grouping_to_pubmed_model(self, model):
		grouper = ElementGrouper(
			rules.GroupLeafPcdataChildRule(),
			rules.GroupParentWithPcdataChildrenRule(),
			rules.GroupPcdataRule(),
			rules.GroupChildPrefixRule(),
			rules.GroupLeafChildRule(),
		)

		groups = grouper.apply(model)

		assert len(groups) == len(tuple(model.elements))

	def test_excluded_pubmed_elements_remain_unconnected(self, model):
		grouper = ElementGrouper(
			rules.GroupLeafPcdataChildRule(),
			rules.GroupParentWithPcdataChildrenRule(),
			rules.GroupPcdataRule(),
			rules.GroupChildPrefixRule(),
			rules.GroupLeafChildRule(),
		)

		excluded = {
			"ArticleId",
			"Author",
		}

		groups = grouper.apply(
			model,
			excluded_elements=excluded,
		)

		assert not groups.connected(
			model["ArticleId"],
			model["ArticleIdList"],
		)
		assert not groups.connected(
			model["Author"],
			model["AuthorList"],
		)

	def test_pubmed_element_can_be_excluded_by_object(self, model):
		grouper = ElementGrouper(
			rules.GroupLeafPcdataChildRule(),
			rules.GroupParentWithPcdataChildrenRule(),
			rules.GroupPcdataRule(),
			rules.GroupChildPrefixRule(),
			rules.GroupLeafChildRule(),
		)

		groups = grouper.apply(
			model,
			excluded_elements={
				model["ArticleId"],
			},
		)

		assert not groups.connected(
			model["ArticleId"],
			model["ArticleIdList"],
		)

