from ckg_pubmed.helpers import get_article_ids, get_doi, get_pii, get_pmcid


def test_article_ids(modern):
	assert get_article_ids(modern) == {
		"pubmed": "99000001",
		"pmc": "PMC9900001",
		"doi": "10.9999/jso.2024.001",
	}


def test_doi_skips_invalid_location_ids(modern):
	assert get_doi(modern) == "10.9999/jso.2024.001"


def test_pii_from_location_id(modern):
	assert get_pii(modern) == "S1234-5678(24)00001-1"


def test_pmcid(modern, baseline):
	assert get_pmcid(modern) == "PMC9900001"
	assert get_pmcid(baseline["116"]) == "PMC1666813"
	assert get_pmcid(baseline["73"]) is None


def test_real_doi(baseline):
	assert get_doi(baseline["34135"]) == "10.1016/0304-3959(79)90137-4"
	assert get_pii(baseline["34135"]) == "00006396-197902000-00003"


def test_without_pubmed_data(revised):
	assert get_article_ids(revised) == {}
	assert get_doi(revised) == "10.9999/revised"
	assert get_pmcid(revised) is None
