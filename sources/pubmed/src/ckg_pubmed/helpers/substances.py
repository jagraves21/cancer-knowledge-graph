"""Chemicals and supplementary MeSH concepts indexed for an article."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Chemical:
	"""A substance with its MeSH UI and registry number (``"0"`` when there is none)."""

	ui: str
	name: str
	registry_number: str


@dataclass(frozen=True)
class SupplementaryConcept:
	"""A supplementary MeSH concept. ``type`` is ``Disease``, ``Protocol``, ``Organism``, ..."""

	ui: str
	name: str
	type: str


def get_chemicals(article):
	"""Return the article's chemicals, in order."""
	chemical_list = article.medline_citation.chemical_list

	if chemical_list is None:
		return []

	return [
		Chemical(
			ui=chemical.name_of_substance.ui,
			name=chemical.name_of_substance.value,
			registry_number=chemical.registry_number.value,
		)
		for chemical in chemical_list
	]


def get_supplementary_concepts(article):
	"""Return the article's supplementary concepts, in order."""
	concept_list = article.medline_citation.suppl_mesh_list

	if concept_list is None:
		return []

	return [
		SupplementaryConcept(ui=concept.ui, name=concept.value, type=concept.type)
		for concept in concept_list
	]
