from ckg_pubmed.helpers import (
	MeshHeading,
	MeshQualifier,
	get_mesh_descriptor_uis,
	get_mesh_headings,
)


def test_mesh_headings(modern):
	humans, neoplasms, pd1 = get_mesh_headings(modern)

	assert humans == MeshHeading("D006801", "Humans", False, ())
	assert neoplasms == MeshHeading(
		descriptor_ui="D009369",
		descriptor_name="Neoplasms",
		major_topic=False,
		qualifiers=(
			MeshQualifier("Q000188", "drug therapy", True),
			MeshQualifier("Q000235", "genetics", False),
		),
	)
	assert pd1.major_topic is True


def test_is_major(modern):
	assert [heading.is_major for heading in get_mesh_headings(modern)] == [False, True, True]


def test_descriptor_uis(modern):
	assert get_mesh_descriptor_uis(modern) == ["D006801", "D009369", "D061026"]


def test_no_mesh(revised):
	assert get_mesh_headings(revised) == []
	assert get_mesh_descriptor_uis(revised) == []
