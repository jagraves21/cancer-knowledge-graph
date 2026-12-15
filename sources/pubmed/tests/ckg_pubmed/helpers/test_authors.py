from ckg_pubmed.helpers import (
	Author,
	AuthorIdentifier,
	get_author_list_complete,
	get_authors,
)


def test_authors(modern):
	doe, roe, group = get_authors(modern)

	assert doe == Author(
		last_name="Doe",
		fore_name="Jane Q",
		initials="JQ",
		suffix="Jr",
		collective_name=None,
		valid=True,
		equal_contrib=True,
		identifiers=(AuthorIdentifier(source="ORCID", value="0000-0000-0000-0001"),),
		affiliations=("Department of Oncology, Example University.", "Example Cancer Center."),
	)
	assert doe.name == "Jane Q Doe Jr"

	assert roe.valid is False
	assert roe.equal_contrib is None
	assert roe.name == "Roe"

	assert group.collective_name == "Synthetic Trials Group"
	assert group.last_name is None
	assert group.name == "Synthetic Trials Group"


def test_author_list_complete(modern, baseline):
	assert get_author_list_complete(modern) is False
	assert get_author_list_complete(baseline["73"]) is True


def test_no_author_list(baseline):
	assert get_authors(baseline["602"]) == []
	assert get_author_list_complete(baseline["602"]) is None


def test_real_authors(baseline):
	names = [author.name for author in get_authors(baseline["116"])]

	assert names[:2] == ["H C Grundy", "H F Grundy"]
