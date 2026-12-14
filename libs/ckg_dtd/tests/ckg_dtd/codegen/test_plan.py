import pytest

from ckg_dtd.codegen import (
	AttributeSpec,
	ChildSpec,
	GeneratorConfig,
	child_cardinalities,
	plan_views,
)


def plan(parse, source, **config):
	return {spec.tag: spec for spec in plan_views(parse(source), GeneratorConfig(**config))}


class TestBases:
	def test_text_collection_and_plain(self, parse):
		specs = plan(
			parse,
			"<!ELEMENT List (Item+)>"
			"<!ELEMENT Item (Name, Note?)>"
			"<!ELEMENT Name (#PCDATA)>"
			"<!ELEMENT Note (#PCDATA | b)*>"
			"<!ELEMENT b (#PCDATA)>",
		)

		assert specs["List"].base == "CollectionView"
		assert specs["List"].items == "item"
		assert specs["Item"].base == "XmlView"
		assert specs["Item"].items is None
		assert specs["Name"].base == "TextView"
		assert specs["Note"].base == "TextView"

	def test_repeated_child_with_siblings_is_not_a_collection(self, parse):
		specs = plan(parse, "<!ELEMENT R (A+, B)><!ELEMENT A EMPTY><!ELEMENT B EMPTY>")

		assert specs["R"].base == "XmlView"

	def test_configured_base_wins(self, parse):
		specs = plan(
			parse,
			"<!ELEMENT PubDate (Year)><!ELEMENT Year (#PCDATA)>",
			base_classes={"PubDate": "PubMedDate"},
		)

		assert specs["PubDate"].base == "PubMedDate"


class TestChildren:
	def test_children_in_content_order_with_cardinality(self, parse):
		specs = plan(
			parse,
			"<!ELEMENT R (B, A?, C*, D+)>"
			+ "".join(f"<!ELEMENT {name} EMPTY>" for name in "ABCD"),
		)

		assert specs["R"].children == (
			ChildSpec("b", "B", "1", "B"),
			ChildSpec("a", "A", "?", "A"),
			ChildSpec("c", "C", "*", "C"),
			ChildSpec("d", "D", "+", "D"),
		)

	def test_ignored_elements_get_no_class_or_child(self, parse):
		specs = plan(
			parse,
			"<!ELEMENT Title (#PCDATA | i)*><!ELEMENT i (#PCDATA)>",
			ignored_elements=frozenset({"i"}),
		)

		assert set(specs) == {"Title"}
		assert specs["Title"].children == ()

	def test_undeclared_elements_are_skipped(self, parse):
		specs = plan(parse, "<!ELEMENT R (A, Missing)><!ELEMENT A EMPTY>")

		assert set(specs) == {"R", "A"}
		assert [child.tag for child in specs["R"].children] == ["A"]

	def test_view_name_differs_from_tag_when_needed(self, parse):
		specs = plan(parse, "<!ELEMENT R (pub-date)><!ELEMENT pub-date EMPTY>")

		assert specs["R"].children == (ChildSpec("pub_date", "pub-date", "1", "PubDate"),)
		assert specs["pub-date"].class_name == "PubDate"


@pytest.mark.parametrize(
	"content, expected",
	[
		("((Pagination, ELocationID*) | ELocationID+)", {"Pagination": "?", "ELocationID": "*"}),
		("(ELocationID, ELocationID)", {"ELocationID": "+"}),
		("(ELocationID?, ELocationID)", {"ELocationID": "*"}),
	],
)
def test_repeated_children_are_merged(parse, content, expected):
	dtd = parse(
		f"<!ELEMENT R {content}>"
		"<!ELEMENT Pagination EMPTY><!ELEMENT ELocationID EMPTY>"
	)

	assert child_cardinalities(dtd, dtd["R"]) == expected


class TestAttributes:
	def test_attributes_sorted_with_required_and_defaults(self, parse):
		specs = plan(
			parse,
			"<!ELEMENT R EMPTY>"
			'<!ATTLIST R Version CDATA #REQUIRED MajorTopicYN (Y | N) "N" Owner CDATA #FIXED "NLM" lang CDATA #IMPLIED>',
		)

		assert specs["R"].attributes == (
			AttributeSpec("major_topic_yn", "MajorTopicYN", False, "N"),
			AttributeSpec("owner", "Owner", False, "NLM"),
			AttributeSpec("version", "Version", True, None),
			AttributeSpec("lang", "lang", False, None),
		)

	def test_attribute_named_like_a_child_gets_a_suffix(self, parse):
		specs = plan(
			parse,
			"<!ELEMENT R (Type)><!ELEMENT Type EMPTY>"
			"<!ATTLIST R Type CDATA #IMPLIED>",
		)

		assert [child.name for child in specs["R"].children] == ["type"]
		assert [attribute.name for attribute in specs["R"].attributes] == ["type_attribute"]


class TestErrors:
	def test_clashing_class_names(self, parse):
		with pytest.raises(ValueError, match="both map to class name"):
			plan(parse, "<!ELEMENT pubDate EMPTY><!ELEMENT PubDate EMPTY>")

	def test_clashing_member_names(self, parse):
		with pytest.raises(ValueError, match="two members"):
			plan(parse, "<!ELEMENT R (pub-date, pub_Date)><!ELEMENT pub-date EMPTY><!ELEMENT pub_Date EMPTY>")


def test_specs_are_sorted_by_class_name(parse):
	specs = plan_views(parse("<!ELEMENT Zeta (Alpha)><!ELEMENT Alpha EMPTY>"), GeneratorConfig())

	assert [spec.class_name for spec in specs] == ["Alpha", "Zeta"]


def test_declaration_is_recorded(parse):
	specs = plan(parse, "<!ELEMENT R (A?)><!ELEMENT A EMPTY><!ATTLIST R id ID #IMPLIED>")

	assert specs["R"].declaration == "<!ELEMENT R (A?)>\n<!ATTLIST R id ID #IMPLIED>"
