"""Turn a ``PubmedArticle`` into a row of the all-papers Parquet table."""

from .. import helpers


# Columns of articles.parquet, the build's all-papers table, as DuckDB types.
ARTICLE_COLUMNS = {
	"pmid": "BIGINT",
	"pmid_version": "SMALLINT",
	"year": "SMALLINT",
	"journal_nlm_id": "VARCHAR",
	"journal": "VARCHAR",
	"citation_status": "VARCHAR",
	"languages": "VARCHAR[]",
	"publication_types": "VARCHAR[]",
	"mesh": "STRUCT(ui VARCHAR, major BOOLEAN)[]",
	"chemicals": "VARCHAR[]",
	"supplementary_concepts": "VARCHAR[]",
	"grants": "STRUCT(id VARCHAR, acronym VARCHAR, agency VARCHAR, country VARCHAR)[]",
	"source_file": "VARCHAR",
	"source_modified": "TIMESTAMPTZ",
}

# A per-file part adds each record's position in its file, so a PMID
# that appears twice in one file resolves to the later copy.
PART_COLUMNS = {**ARTICLE_COLUMNS, "position": "INTEGER"}

DELETED_COLUMNS = {
	"pmid": "BIGINT",
	"source_file": "VARCHAR",
	"position": "INTEGER",
}


def article_row(article):
	"""Return the table columns for one article (without the ``source_*`` columns)."""
	journal = helpers.get_journal(article)

	try:
		year = helpers.get_publication_year(article)
	except ValueError:
		year = None

	return {
		"pmid": int(helpers.get_pmid(article)),
		"pmid_version": helpers.get_pmid_version(article),
		"year": year,
		"journal_nlm_id": journal.nlm_unique_id,
		"journal": journal.iso_abbreviation or journal.medline_ta,
		"citation_status": helpers.get_citation_status(article),
		"languages": list(helpers.get_languages(article)),
		"publication_types": [item.ui for item in helpers.get_publication_types(article) if item.ui],
		"mesh": [
			{"ui": heading.descriptor_ui, "major": heading.is_major}
			for heading in helpers.get_mesh_headings(article)
		],
		"chemicals": [item.ui for item in helpers.get_chemicals(article) if item.ui],
		"supplementary_concepts": [item.ui for item in helpers.get_supplementary_concepts(article) if item.ui],
		"grants": [
			{"id": grant.grant_id, "acronym": grant.acronym, "agency": grant.agency, "country": grant.country}
			for grant in helpers.get_grants(article)
		],
	}
