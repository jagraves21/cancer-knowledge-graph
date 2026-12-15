"""Turn a ``PubmedArticle`` into RDF triples."""

from ckg_utils.rdf import RDF, RDFS, literal

from .. import helpers
from .vocab import (
	BIBO,
	CKG,
	DCTERMS,
	FABIO,
	FOAF,
	FRAPO,
	MESHV,
	SCHEMA,
	agency_iri,
	article_iri,
	fragment_iri,
	journal_iri,
	language_iri,
	mesh_iri,
	orcid_iri,
)


# History dates written, by PubMed status.
HISTORY_PREDICATES = {
	"received": FABIO.hasDateReceived,
	"accepted": DCTERMS.dateAccepted,
	"entrez": CKG.entrezDate,
}


# CommentsCorrections types written to the graph, by predicate.
CORRECTION_PREDICATES = {
	"RetractionIn": CKG.retractedBy,
	"RetractionOf": CKG.retractionOf,
}


def article_triples(article):
	"""Yield ``(subject, predicate, object)`` for one article, its journal, and its sub-records.

	Abstracts are not written. Fields that PubMed leaves out, or that
	cannot be read (such as an impossible date), give no triple.
	"""
	pmid = helpers.get_pmid(article)
	subject = article_iri(pmid)

	yield subject, RDF.type, FABIO.JournalArticle
	yield subject, FABIO.hasPubMedId, literal(pmid)

	version = helpers.get_pmid_version(article)

	if version is not None:
		yield subject, CKG.pmidVersion, literal(version)

	title = helpers.get_title(article)

	if title:
		yield subject, DCTERMS.title, literal(title)

	yield from _journal(article, subject)
	yield from _dates(article, subject)

	for code in helpers.get_languages(article):
		iri = language_iri(code)

		if iri is not None:
			yield subject, DCTERMS.language, iri

	for publication_type in helpers.get_publication_types(article):
		if publication_type.ui:
			yield subject, DCTERMS.type, mesh_iri(publication_type.ui)

	doi = helpers.get_doi(article)

	if doi:
		yield subject, BIBO.doi, literal(doi)

	pmcid = helpers.get_pmcid(article)

	if pmcid:
		yield subject, FABIO.hasPubMedCentralId, literal(pmcid)

	for predicate, value in (
		(CKG.citationStatus, helpers.get_citation_status(article)),
		(CKG.publicationStatus, helpers.get_publication_status(article)),
		(CKG.indexingMethod, helpers.get_indexing_method(article)),
	):
		if value:
			yield subject, predicate, literal(value)

	yield from _mesh(article, subject)

	for chemical in helpers.get_chemicals(article):
		if chemical.ui:
			yield subject, CKG.chemical, mesh_iri(chemical.ui)

	for concept in helpers.get_supplementary_concepts(article):
		if concept.ui:
			yield subject, CKG.supplementaryConcept, mesh_iri(concept.ui)

	yield from _authors(article, subject)
	yield from _grants(article, subject)

	for link in helpers.get_comments_corrections(article):
		predicate = CORRECTION_PREDICATES.get(link.ref_type)

		if predicate is not None and link.pmid:
			yield subject, predicate, article_iri(link.pmid)


def _journal(article, subject):
	journal = helpers.get_journal(article)

	if journal.volume:
		yield subject, BIBO.volume, literal(journal.volume)

	if journal.issue:
		yield subject, BIBO.issue, literal(journal.issue)

	if not journal.nlm_unique_id:
		return

	iri = journal_iri(journal.nlm_unique_id)

	yield subject, DCTERMS.isPartOf, iri
	yield iri, RDF.type, FABIO.Journal
	yield iri, FABIO.hasNationalLibraryOfMedicineJournalId, literal(journal.nlm_unique_id)

	if journal.title:
		yield iri, DCTERMS.title, literal(journal.title)

	if journal.iso_abbreviation:
		yield iri, BIBO.shortTitle, literal(journal.iso_abbreviation)

	if journal.medline_ta:
		yield iri, CKG.medlineTA, literal(journal.medline_ta)

	if journal.issn:
		predicate = BIBO.eissn if journal.issn_type == "Electronic" else BIBO.issn
		yield iri, predicate, literal(journal.issn)

	if journal.issn_linking:
		yield iri, CKG.issnLinking, literal(journal.issn_linking)

	if journal.country:
		yield iri, CKG.country, literal(journal.country)


def _dates(article, subject):
	try:
		parts = helpers.get_pub_date(article)
	except ValueError:
		parts = None

	if parts is not None and parts.year is not None:
		issued = _partial_date(parts)

		if issued is not None:
			yield subject, DCTERMS.issued, issued

		yield subject, FABIO.hasPublicationYear, literal(f"{parts.year:04d}", "gYear")

	for predicate, getter in (
		(CKG.dateCompleted, helpers.get_date_completed),
		(DCTERMS.modified, helpers.get_date_revised),
	):
		try:
			value = getter(article)
		except ValueError:
			continue

		if value is not None:
			yield subject, predicate, literal(value)

	try:
		history = helpers.get_history(article)
	except ValueError:
		history = []

	seen = set()

	for event in history:
		predicate = HISTORY_PREDICATES.get(event.status)

		# Keep the first date of each kind; a few records repeat one.
		if predicate is None or predicate in seen or event.when is None:
			continue

		seen.add(predicate)
		yield subject, predicate, literal(event.when)


def _partial_date(parts):
	"""``xsd:date``, ``xsd:gYearMonth`` or ``xsd:gYear``, as precise as ``parts`` allow."""
	if parts.month is not None and parts.day is not None:
		try:
			return literal(parts.to_date())
		except ValueError:
			pass

	if parts.month is not None:
		return literal(f"{parts.year:04d}-{parts.month:02d}", "gYearMonth")

	return literal(f"{parts.year:04d}", "gYear")


def _mesh(article, subject):
	for number, heading in enumerate(helpers.get_mesh_headings(article), start=1):
		node = fragment_iri(subject, "mesh", number)
		descriptor = mesh_iri(heading.descriptor_ui)

		yield subject, CKG.meshHeading, node
		yield subject, DCTERMS.subject, descriptor
		yield node, MESHV.hasDescriptor, descriptor
		yield node, CKG.majorTopic, literal(heading.major_topic)

		for qualifier in heading.qualifiers:
			yield node, MESHV.hasQualifier, mesh_iri(qualifier.ui)

			if qualifier.major_topic:
				yield node, CKG.majorQualifier, mesh_iri(qualifier.ui)


def _authors(article, subject):
	position = 0

	for author in helpers.get_authors(article):
		# ValidYN="N" names were replaced by a later correction.
		if not author.valid:
			continue

		position += 1
		node = fragment_iri(subject, "author", position)

		yield subject, DCTERMS.creator, node
		yield node, CKG.position, literal(position)

		if author.collective_name:
			yield node, RDF.type, FOAF.Organization
			yield node, FOAF.name, literal(author.collective_name)
		else:
			yield node, RDF.type, FOAF.Person

		for predicate, value in (
			(FOAF.familyName, author.last_name),
			(FOAF.givenName, author.fore_name),
			(CKG.initials, author.initials),
			(CKG.suffix, author.suffix),
		):
			if value:
				yield node, predicate, literal(value)

		for identifier in author.identifiers:
			if identifier.source == "ORCID":
				iri = orcid_iri(identifier.value)

				if iri is not None:
					yield node, SCHEMA.sameAs, iri

		for affiliation in author.affiliations:
			if affiliation:
				yield node, CKG.affiliation, literal(affiliation)

		if author.equal_contrib:
			yield node, CKG.equalContribution, literal(True)


def _grants(article, subject):
	for number, grant in enumerate(helpers.get_grants(article), start=1):
		node = fragment_iri(subject, "grant", number)

		yield subject, FRAPO.isFundedBy, node
		yield node, RDF.type, FRAPO.Grant

		if grant.grant_id:
			yield node, FRAPO.hasGrantNumber, literal(grant.grant_id)

		if grant.acronym:
			yield node, CKG.grantAcronym, literal(grant.acronym)

		if grant.agency:
			agency = agency_iri(grant.agency)

			yield node, FRAPO.isAwardedBy, agency
			yield agency, RDF.type, FRAPO.FundingAgency
			yield agency, RDFS.label, literal(grant.agency)

			if grant.country:
				yield agency, CKG.country, literal(grant.country)
