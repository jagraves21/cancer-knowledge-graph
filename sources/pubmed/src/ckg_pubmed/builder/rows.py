"""Turn a ``PubmedArticle`` into a row of the all-papers Parquet table."""

import pyarrow as pa

from .. import helpers


MESH_TYPE = pa.struct([("ui", pa.string()), ("major", pa.bool_())])
GRANT_TYPE = pa.struct([
	("id", pa.string()),
	("acronym", pa.string()),
	("agency", pa.string()),
	("country", pa.string()),
])

# Columns of articles.parquet, the build's all-papers table.
ARTICLE_FIELDS = [
	pa.field("pmid", pa.int64(), nullable=False),
	pa.field("pmid_version", pa.int16()),
	pa.field("year", pa.int16()),
	pa.field("journal_nlm_id", pa.string()),
	pa.field("journal", pa.string()),
	pa.field("citation_status", pa.string()),
	pa.field("languages", pa.list_(pa.string())),
	pa.field("publication_types", pa.list_(pa.string())),
	pa.field("mesh", pa.list_(MESH_TYPE)),
	pa.field("chemicals", pa.list_(pa.string())),
	pa.field("supplementary_concepts", pa.list_(pa.string())),
	pa.field("grants", pa.list_(GRANT_TYPE)),
	pa.field("source_file", pa.string(), nullable=False),
	pa.field("source_modified", pa.timestamp("us", tz="UTC")),
]

ARTICLE_SCHEMA = pa.schema(ARTICLE_FIELDS)

# A per-file part adds each record's position in its file, so a PMID
# that appears twice in one file resolves to the later copy.
PART_SCHEMA = pa.schema([*ARTICLE_FIELDS, pa.field("position", pa.int32(), nullable=False)])

DELETED_SCHEMA = pa.schema([
	pa.field("pmid", pa.int64(), nullable=False),
	pa.field("source_file", pa.string(), nullable=False),
	pa.field("position", pa.int32(), nullable=False),
])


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
