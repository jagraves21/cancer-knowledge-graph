"""Core facts about an article: PMID, title, languages, types, status."""

from dataclasses import dataclass

from ..models import yn
from ._common import text


@dataclass(frozen=True)
class PublicationType:
	"""A MeSH publication type, such as ``D016428`` "Journal Article"."""

	ui: str
	name: str


@dataclass(frozen=True)
class Keyword:
	"""An author or indexer keyword. ``owner`` is the KeywordList owner, such as ``NOTNLM``."""

	text: str
	major_topic: bool
	owner: str


def get_pmid(article):
	"""Return the PMID as a string, exactly as written."""
	return article.medline_citation.pmid.value


def get_pmid_version(article):
	"""Return the PMID version (``1`` for almost every record) as an int."""
	return int(article.medline_citation.pmid.version)


def get_title(article):
	"""Return the article title, with inline markup flattened to text."""
	return article.medline_citation.article.article_title.value


def get_vernacular_title(article):
	"""Return the title in the article's original language, or ``None``."""
	return text(article.medline_citation.article.vernacular_title)


def get_languages(article):
	"""Return the article's language codes, such as ``["eng"]``, in order."""
	return [language.value for language in article.medline_citation.article.language]


def get_publication_types(article):
	"""Return the article's publication types, in order."""
	return [
		PublicationType(ui=publication_type.ui, name=publication_type.value)
		for publication_type in article.medline_citation.article.publication_type_list
	]


def get_keywords(article):
	"""Return keywords from every keyword list, in order."""
	return [
		Keyword(
			text=keyword.value,
			major_topic=yn(keyword.major_topic_yn),
			owner=keyword_list.owner,
		)
		for keyword_list in article.medline_citation.keyword_list
		for keyword in keyword_list
	]


def get_citation_status(article):
	"""Return the MedlineCitation status, such as ``"MEDLINE"`` or ``"In-Process"``."""
	return article.medline_citation.status


def get_indexing_method(article):
	"""Return how MeSH terms were assigned, such as ``"Manual"`` or ``"Automated"``, or ``None``.

	This is free text in the DTD; new values (``"NotIndexed"`` from the
	2027 baseline) are passed through unchanged.
	"""
	return article.medline_citation.indexing_method


def get_publication_status(article):
	"""Return the publication status, such as ``"ppublish"`` or ``"aheadofprint"``, or ``None``."""
	pubmed_data = article.pubmed_data

	if pubmed_data is None:
		return None

	return pubmed_data.publication_status.value
