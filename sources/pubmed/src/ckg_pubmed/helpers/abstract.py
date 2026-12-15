"""Abstract text. Not saved by the builds, but handy when exploring."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AbstractSection:
	"""One ``AbstractText`` block. Structured abstracts label their sections."""

	label: str | None
	category: str | None
	text: str


def get_abstract_sections(article):
	"""Return the abstract's sections, in order, or an empty list."""
	abstract = article.medline_citation.article.abstract

	if abstract is None:
		return []

	return [
		AbstractSection(label=part.label, category=part.nlm_category, text=part.value)
		for part in abstract.abstract_text
	]


def get_abstract_text(article):
	"""Return the abstract as plain text, sections joined by newlines, or ``None``."""
	sections = get_abstract_sections(article)

	if not sections:
		return None

	return "\n".join(section.text for section in sections if section.text)
