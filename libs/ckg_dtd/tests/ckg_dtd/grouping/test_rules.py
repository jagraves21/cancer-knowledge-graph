from pathlib import Path

import pytest

from ckg_dtd import (
	DTD,
	ElementReference,
	MixedContent,
	Pcdata,
	Sequence,
)

from ckg_dtd.grouping import DisjointSetUnion
from ckg_dtd.grouping import rules
from ckg_dtd.parser import LxmlParser


FIXTURE = Path(__file__).parents[1] / "fixtures" / "pubmed_250101.dtd"


@pytest.fixture
def model() -> DTD:
	parser = LxmlParser()
	return parser.parse_file(FIXTURE)


@pytest.fixture
def empty_exclusions():
	return frozenset()


class RuleTestCase:
	rule_class = None

	def apply(
		self,
		model,
		excluded_elements=frozenset(),
	):
		groups = DisjointSetUnion(model.elements)

		rule = self.rule_class()

		rule.apply(
			model,
			groups,
			excluded_elements,
		)

		return groups


class TestGroupLeafPcdataChildRule(RuleTestCase):
	rule_class = rules.GroupLeafPcdataChildRule

	def test_groups_leaf_pcdata_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_child_with_children(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			ElementReference("Grandchild"),
		)
		model.add_element(
			"Grandchild",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)

	def test_does_not_group_child_without_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			ElementReference("Grandchild"),
		)
		model.add_element(
			"Grandchild",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)

	def test_does_not_group_child_with_multiple_parents(self):
		model = DTD()

		parent_one = model.add_element(
			"ParentOne",
			ElementReference("Child"),
		)
		parent_two = model.add_element(
			"ParentTwo",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent_one, child)
		assert not groups.connected(parent_two, child)


class TestGroupSinglePcdataChildRule(RuleTestCase):
	rule_class = rules.GroupSinglePcdataChildRule

	def test_groups_single_pcdata_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_multiple_children(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			Sequence((
				ElementReference("First"),
				ElementReference("Second"),
			)),
		)
		first = model.add_element(
			"First",
			Pcdata(),
		)
		second = model.add_element(
			"Second",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, first)
		assert not groups.connected(parent, second)

	def test_does_not_group_non_pcdata_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			ElementReference("Grandchild"),
		)
		model.add_element(
			"Grandchild",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)


class TestGroupParentWithPcdataChildrenRule(RuleTestCase):
	rule_class = rules.GroupParentWithPcdataChildrenRule

	def test_groups_parent_when_all_children_have_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			Sequence((
				ElementReference("First"),
				ElementReference("Second"),
			)),
		)
		first = model.add_element(
			"First",
			Pcdata(),
		)
		second = model.add_element(
			"Second",
			Pcdata(),
		)

		grandparent = model.add_element(
			"Grandparent",
			ElementReference("Parent"),
		)

		groups = self.apply(model)

		assert groups.connected(parent, grandparent)

		assert not groups.connected(parent, first)
		assert not groups.connected(parent, second)

	def test_does_not_group_when_a_child_lacks_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			Sequence((
				ElementReference("First"),
				ElementReference("Second"),
			)),
		)
		model.add_element(
			"First",
			Pcdata(),
		)
		model.add_element(
			"Second",
			ElementReference("Grandchild"),
		)
		model.add_element(
			"Grandchild",
			Pcdata(),
		)

		grandparent = model.add_element(
			"Grandparent",
			ElementReference("Parent"),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, grandparent)

	def test_does_not_group_when_there_are_no_children(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			Pcdata(),
		)
		grandparent = model.add_element(
			"Grandparent",
			ElementReference("Parent"),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, grandparent)


class TestGroupPcdataRule(RuleTestCase):
	rule_class = rules.GroupPcdataRule

	def test_groups_pcdata_element_with_single_parent(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_without_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			ElementReference("Grandchild"),
		)
		model.add_element(
			"Grandchild",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)

	def test_does_not_group_multiple_parents(self):
		model = DTD()

		parent_one = model.add_element(
			"ParentOne",
			ElementReference("Child"),
		)
		parent_two = model.add_element(
			"ParentTwo",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent_one, child)
		assert not groups.connected(parent_two, child)

	def test_mixed_content_counts_as_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			MixedContent.from_names(()),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)


class TestGroupPcdataParentRule(RuleTestCase):
	rule_class = rules.GroupPcdataParentRule

	def test_groups_child_when_parent_has_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			MixedContent.from_names(("Child",)),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_when_parent_has_no_pcdata(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)

	def test_does_not_group_multiple_parents(self):
		model = DTD()

		parent_one = model.add_element(
			"ParentOne",
			MixedContent.from_names(("Child",)),
		)
		parent_two = model.add_element(
			"ParentTwo",
			MixedContent.from_names(("Child",)),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent_one, child)
		assert not groups.connected(parent_two, child)


class TestGroupSingleChildRule(RuleTestCase):
	rule_class = rules.GroupSingleChildRule

	def test_groups_single_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_multiple_children(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			Sequence((
				ElementReference("First"),
				ElementReference("Second"),
			)),
		)
		first = model.add_element(
			"First",
			Pcdata(),
		)
		second = model.add_element(
			"Second",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, first)
		assert not groups.connected(parent, second)


class TestGroupSingleParentRule(RuleTestCase):
	rule_class = rules.GroupSingleParentRule

	def test_groups_single_parent(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_multiple_parents(self):
		model = DTD()

		parent_one = model.add_element(
			"ParentOne",
			ElementReference("Child"),
		)
		parent_two = model.add_element(
			"ParentTwo",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent_one, child)
		assert not groups.connected(parent_two, child)


class TestGroupChildPrefixRule(RuleTestCase):
	rule_class = rules.GroupChildPrefixRule

	def test_groups_when_child_name_is_prefix_of_parent(self):
		model = DTD()

		parent = model.add_element(
			"ArticleIdList",
			ElementReference("ArticleId"),
		)
		child = model.add_element(
			"ArticleId",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_when_name_is_not_prefix(self):
		model = DTD()

		parent = model.add_element(
			"ArticleList",
			ElementReference("Author"),
		)
		child = model.add_element(
			"Author",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)

	def test_does_not_group_multiple_parents(self):
		model = DTD()

		parent_one = model.add_element(
			"AuthorList",
			ElementReference("Author"),
		)
		parent_two = model.add_element(
			"AuthorCollection",
			ElementReference("Author"),
		)
		child = model.add_element(
			"Author",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent_one, child)
		assert not groups.connected(parent_two, child)


class TestGroupLeafChildRule(RuleTestCase):
	rule_class = rules.GroupLeafChildRule

	def test_groups_leaf_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert groups.connected(parent, child)

	def test_does_not_group_non_leaf_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			ElementReference("Grandchild"),
		)
		model.add_element(
			"Grandchild",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent, child)

	def test_does_not_group_multiple_parents(self):
		model = DTD()

		parent_one = model.add_element(
			"ParentOne",
			ElementReference("Child"),
		)
		parent_two = model.add_element(
			"ParentTwo",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		groups = self.apply(model)

		assert not groups.connected(parent_one, child)
		assert not groups.connected(parent_two, child)


class TestExcludedElements:
	def test_element_is_excluded(
		self,
		model,
	):
		excluded = frozenset({
			model["b"],
			model["i"],
			model["sup"],
			model["sub"],
			model["u"],
			model["DispFormula"],
			model["Season"],
			model["Year"],
			model["Month"],
			model["Day"],
			model["Hour"],
			model["Minute"],
			model["Second"],
		})

		for element in excluded:
			assert rules.GroupingRule._is_excluded(
				element,
				excluded,
			)

	def test_element_is_not_excluded(self, model):
		excluded = frozenset({
			model["Year"],
		})

		assert not rules.GroupingRule._is_excluded(
			model["Article"],
			excluded,
		)


class TestRuleHelpers:
	def test_parents_returns_parent(self, model):
		excluded = frozenset()

		parents = tuple(
			rules.GroupingRule._parents(
				model["ArticleId"],
				excluded,
			)
		)

		assert parents == (
			model["ArticleIdList"],
		)

	def test_children_returns_children(self, model):
		excluded = frozenset()

		children = tuple(
			rules.GroupingRule._children(
				model["ArticleIdList"],
				excluded,
			)
		)

		assert children == (
			model["ArticleId"],
		)

	def test_children_excludes_excluded_elements(self, model):
		excluded = frozenset({
			model["Year"],
			model["Month"],
			model["Day"],
		})

		children = tuple(
			rules.GroupingRule._children(
				model["ArticleDate"],
				excluded,
			)
		)

		assert children == ()

	def test_parents_excludes_excluded_elements(self, model):
		excluded = frozenset({
			model["ArticleIdList"],
		})

		parents = tuple(
			rules.GroupingRule._parents(
				model["ArticleId"],
				excluded,
			)
		)

		assert parents == ()

	def test_contains_pcdata_for_pcdata(self, model):
		assert rules.GroupingRule._contains_pcdata(
			model["ArticleId"],
		)

	def test_contains_pcdata_for_mixed_content(self, model):
		assert rules.GroupingRule._contains_pcdata(
			model["ArticleTitle"],
		)

	def test_contains_pcdata_for_element_content(self, model):
		assert not rules.GroupingRule._contains_pcdata(
			model["Article"],
		)


class TestPubMedIntegration:
	def test_model_contains_expected_elements(self, model):
		assert len(tuple(model.elements)) == 139

		assert model["Article"]
		assert model["Author"]
		assert model["ArticleId"]
		assert model["ArticleIdList"]

	def test_article_id_is_child_of_article_id_list(self, model):
		assert model["ArticleIdList"] in model["ArticleId"].parents
		assert model["ArticleId"] in model["ArticleIdList"].children

	def test_article_id_is_pcdata(self, model):
		assert rules.GroupingRule._contains_pcdata(
			model["ArticleId"],
		)

	def test_article_has_multiple_children(self, model):
		assert len(model["Article"].children) > 1

	def test_excluded_elements_exist(self, model):
		for name in (
			"b",
			"i",
			"sup",
			"sub",
			"u",
			"math",
			"DispFormula",
			"Season",
			"Year",
			"Month",
			"Day",
			"Hour",
			"Minute",
			"Second",
		):
			assert model[name]


class TestRuleExclusions:
	def test_excluded_element_is_not_grouped_as_child(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		excluded = frozenset({
			child,
		})

		groups = self.apply_rule(
			rules.GroupPcdataRule(),
			model,
			excluded,
		)

		assert not groups.connected(parent, child)

	def test_excluded_element_is_not_grouped_as_parent(self):
		model = DTD()

		parent = model.add_element(
			"Parent",
			ElementReference("Child"),
		)
		child = model.add_element(
			"Child",
			Pcdata(),
		)

		excluded = frozenset({
			parent,
		})

		groups = self.apply_rule(
			rules.GroupSingleChildRule(),
			model,
			excluded,
		)

		assert not groups.connected(parent, child)

	@staticmethod
	def apply_rule(
		rule,
		model,
		excluded_elements,
	):
		groups = DisjointSetUnion(model.elements)

		rule.apply(
			model,
			groups,
			excluded_elements,
		)

		return groups

