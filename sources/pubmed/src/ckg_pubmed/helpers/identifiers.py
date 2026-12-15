"""Identifiers other than the PMID: DOI, PII, PMC ID."""

from ..models import yn


def get_article_ids(article):
	"""Return the PubmedData article IDs as ``{id_type: value}``.

	Keys are PubMed's ``IdType`` values (``pubmed``, ``doi``, ``pii``,
	``pmc``, ...). If a type appears more than once, the first wins.
	"""
	pubmed_data = article.pubmed_data

	if pubmed_data is None:
		return {}

	ids = {}

	for article_id in pubmed_data.article_id_list:
		ids.setdefault(article_id.id_type, article_id.value)

	return ids


def get_doi(article):
	"""Return the DOI, or ``None``.

	Valid ``ELocationID`` entries come first, then the PubmedData
	article IDs.
	"""
	return _location_id(article, "doi") or get_article_ids(article).get("doi")


def get_pii(article):
	"""Return the publisher item identifier, or ``None``."""
	return _location_id(article, "pii") or get_article_ids(article).get("pii")


def get_pmcid(article):
	"""Return the PubMed Central ID, such as ``"PMC1234567"``, or ``None``."""
	return get_article_ids(article).get("pmc")


def _location_id(article, id_type):
	for location in article.medline_citation.article.e_location_id:
		if location.e_id_type == id_type and yn(location.valid_yn) and location.value:
			return location.value

	return None
