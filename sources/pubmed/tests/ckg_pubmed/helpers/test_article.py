from ckg_pubmed.helpers import (
	Keyword,
	PublicationType,
	get_citation_status,
	get_indexing_method,
	get_keywords,
	get_languages,
	get_pmid,
	get_pmid_version,
	get_publication_status,
	get_publication_types,
	get_title,
	get_vernacular_title,
)


def test_pmid(modern, baseline):
	assert get_pmid(modern) == "99000001"
	assert get_pmid_version(modern) == 2
	assert get_pmid(baseline["73"]) == "73"
	assert get_pmid_version(baseline["73"]) == 1


def test_title_flattens_markup(modern):
	assert get_title(modern) == "PD-1 blockade in KRAS-mutant tumours with n = 40 patients1."


def test_vernacular_title(modern, baseline):
	assert get_vernacular_title(modern) == "Blocage de PD-1."
	assert get_vernacular_title(baseline["73"]) is None


def test_languages(modern, baseline):
	assert get_languages(modern) == ["eng", "fre"]
	assert get_languages(baseline["111"]) == ["fre"]


def test_publication_types(modern):
	assert get_publication_types(modern) == [
		PublicationType(ui="D016428", name="Journal Article"),
		PublicationType(ui="D017065", name="Practice Guideline"),
	]


def test_keywords(modern, baseline):
	assert get_keywords(modern) == [
		Keyword(text="immunotherapy", major_topic=False, owner="NOTNLM"),
		Keyword(text="KRAS", major_topic=True, owner="NOTNLM"),
	]
	assert get_keywords(baseline["73"]) == []


def test_statuses(modern, revised):
	assert get_citation_status(modern) == "MEDLINE"
	assert get_indexing_method(modern) == "Automated"
	assert get_publication_status(modern) == "ppublish"

	assert get_citation_status(revised) == "PubMed-not-MEDLINE"
	assert get_indexing_method(revised) is None
	assert get_publication_status(revised) is None
