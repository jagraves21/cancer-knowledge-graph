"""Namespaces and IRIs for PubMed RDF.

The mapping is documented in the "PR C: field-to-term mapping" section
of the ckg_pubmed plan. Established vocabularies are used where they fit;
``urn:ckg:pubmed:`` (``CKG``) covers PubMed-specific gaps only.
"""

import re
from urllib.parse import quote

from ckg_utils.rdf import IRI, Namespace


DCTERMS = Namespace("http://purl.org/dc/terms/")
FABIO = Namespace("http://purl.org/spar/fabio/")
FRAPO = Namespace("http://purl.org/cerif/frapo/")
BIBO = Namespace("http://purl.org/ontology/bibo/")
FOAF = Namespace("http://xmlns.com/foaf/0.1/")
SCHEMA = Namespace("http://schema.org/")
MESHV = Namespace("http://id.nlm.nih.gov/mesh/vocab#")
MESH = Namespace("http://id.nlm.nih.gov/mesh/")
CKG = Namespace("urn:ckg:pubmed:")

ARTICLE_BASE = "https://pubmed.ncbi.nlm.nih.gov/"
JOURNAL_BASE = "https://www.ncbi.nlm.nih.gov/nlmcatalog/"
LANGUAGE_BASE = "http://id.loc.gov/vocabulary/iso639-2/"
AGENCY_BASE = "urn:ckg:pubmed:agency:"
ORCID_BASE = "https://orcid.org/"

_LANGUAGE_CODE = re.compile(r"^[a-z]{3}$")
_ORCID_DIGITS = re.compile(r"(\d{4})-?(\d{4})-?(\d{4})-?(\d{3}[\dX])")


def _segment(value):
	return quote(value, safe="")


def article_iri(pmid):
	return IRI(ARTICLE_BASE + _segment(str(pmid)))


def fragment_iri(article, kind, number):
	"""``{article}#{kind}-{number}``, such as ``…/99000001#mesh-2``."""
	return IRI(f"{article.value}#{kind}-{number}")


def journal_iri(nlm_unique_id):
	return IRI(JOURNAL_BASE + _segment(nlm_unique_id))


def mesh_iri(ui):
	return MESH[_segment(ui)]


def language_iri(code):
	"""The Library of Congress IRI for an ISO 639-2 code, or ``None`` if ``code`` is not one."""
	code = code.strip().lower()

	return IRI(LANGUAGE_BASE + code) if _LANGUAGE_CODE.match(code) else None


def agency_iri(agency):
	return IRI(AGENCY_BASE + _segment(agency))


def orcid_iri(value):
	"""The ``https://orcid.org/`` IRI for any form PubMed uses, or ``None`` if ``value`` holds no ORCID iD.

	PubMed has bare iDs, iDs without dashes, and ``http(s)://orcid.org/``
	URLs, sometimes with stray spaces.
	"""
	match = _ORCID_DIGITS.search(value.replace(" ", "").upper())

	if match is None:
		return None

	return IRI(ORCID_BASE + "-".join(match.groups()))
