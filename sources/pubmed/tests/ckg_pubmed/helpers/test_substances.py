from ckg_pubmed.helpers import (
	Chemical,
	SupplementaryConcept,
	get_chemicals,
	get_supplementary_concepts,
)


def test_chemicals(baseline):
	chemicals = get_chemicals(baseline["116"])

	assert len(chemicals) == 4
	assert chemicals[-1] == Chemical(ui="D004837", name="Epinephrine", registry_number="YKH834O4BH")


def test_supplementary_concepts(modern):
	assert get_supplementary_concepts(modern) == [
		SupplementaryConcept(ui="C000000001", name="Synthetic Syndrome", type="Disease"),
		SupplementaryConcept(ui="C000000002", name="Synthetic Protocol", type="Protocol"),
	]


def test_none(revised):
	assert get_chemicals(revised) == []
	assert get_supplementary_concepts(revised) == []
