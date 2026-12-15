from ckg_pubmed.builder import article_row


def test_modern_row(modern):
	assert article_row(modern) == {
		"pmid": 99000001,
		"pmid_version": 2,
		"year": 2024,
		"journal_nlm_id": "999999999",
		"journal": "J Synth Oncol",
		"citation_status": "MEDLINE",
		"languages": ["eng", "fre"],
		"publication_types": ["D016428", "D017065"],
		"mesh": [
			{"ui": "D006801", "major": False},
			{"ui": "D009369", "major": True},
			{"ui": "D061026", "major": True},
		],
		"chemicals": ["D061026"],
		"supplementary_concepts": ["C000000001", "C000000002"],
		"grants": [
			{"id": "R01 CA000001", "acronym": "CA", "agency": "NCI NIH HHS", "country": "United States"},
			{"id": None, "acronym": None, "agency": "Example Foundation", "country": None},
		],
	}


def test_minimal_row(revised):
	row = article_row(revised)

	assert row["pmid"] == 99000002
	assert row["year"] is None
	assert row["journal"] == "Revised J"
	assert row["mesh"] == []
