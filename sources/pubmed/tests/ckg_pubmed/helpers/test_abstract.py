from ckg_pubmed.helpers import AbstractSection, get_abstract_sections, get_abstract_text


def test_sections(modern):
	assert get_abstract_sections(modern) == [
		AbstractSection(label="BACKGROUND", category="BACKGROUND", text="Checkpoint inhibitors work."),
		AbstractSection(label="RESULTS", category="RESULTS", text="They worked here too."),
	]


def test_text(modern):
	assert get_abstract_text(modern) == "Checkpoint inhibitors work.\nThey worked here too."


def test_no_abstract(baseline):
	assert get_abstract_sections(baseline["602"]) == []
	assert get_abstract_text(baseline["602"]) is None
