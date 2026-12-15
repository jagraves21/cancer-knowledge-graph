"""Write a sample of a PubMed XML file."""

from dataclasses import dataclass

from ..files import ArticleSetWriter, check_dtd, peek_doctype
from ..models import DeleteCitation, PubmedArticle
from ..parse import iter_records
from .pmids import keep_pmid


@dataclass(frozen=True)
class SampleResult:
	"""What a sampling run kept, out of how many."""

	articles: int
	kept_articles: int
	deleted: int
	kept_deleted: int


def sample_stream(stream, output, rate, salt="", source=None):
	"""Write the sampled records of an uncompressed XML ``stream`` to ``output`` (``.xml.gz``).

	Articles and ``DeleteCitation`` PMIDs are kept by ``keep_pmid``, so
	a deletion is kept exactly when the article it deletes would be.
	The input's DOCTYPE is copied. Book records are dropped.

	Returns:
		A ``SampleResult``.
	"""
	doctype, stream = peek_doctype(stream)
	check_dtd(doctype, source)

	articles = kept_articles = deleted = kept_deleted = 0

	with ArticleSetWriter(output, doctype=doctype) as writer:
		for record in iter_records(stream):
			if isinstance(record, PubmedArticle):
				articles += 1

				if keep_pmid(record.medline_citation.pmid.value, rate, salt):
					writer.write(record.element)
					kept_articles += 1

			elif isinstance(record, DeleteCitation):
				pmids = [pmid.value for pmid in record]
				kept = [pmid for pmid in pmids if keep_pmid(pmid, rate, salt)]

				deleted += len(pmids)
				kept_deleted += len(kept)
				writer.add_deleted(kept)

	return SampleResult(articles, kept_articles, deleted, kept_deleted)
