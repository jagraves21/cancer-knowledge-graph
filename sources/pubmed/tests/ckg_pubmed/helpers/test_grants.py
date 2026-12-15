from ckg_pubmed.helpers import Grant, get_grant_list_complete, get_grants


def test_grants(modern):
	assert get_grants(modern) == [
		Grant(grant_id="R01 CA000001", acronym="CA", agency="NCI NIH HHS", country="United States"),
		Grant(grant_id=None, acronym=None, agency="Example Foundation", country=None),
	]
	assert get_grant_list_complete(modern) is False


def test_real_grant(baseline):
	assert get_grants(baseline["73"]) == [
		Grant(
			grant_id="SF19107",
			acronym="BB_",
			agency="Biotechnology and Biological Sciences Research Council",
			country="United Kingdom",
		)
	]
	assert get_grant_list_complete(baseline["73"]) is True


def test_no_grants(revised):
	assert get_grants(revised) == []
	assert get_grant_list_complete(revised) is None
