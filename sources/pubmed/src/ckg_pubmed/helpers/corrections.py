"""Links from an article to its retractions, errata, comments and updates."""

from dataclasses import dataclass

from ._common import text


@dataclass(frozen=True)
class CommentCorrection:
	"""One ``CommentsCorrections`` entry.

	``ref_type`` is PubMed's relation, such as ``"RetractionIn"`` (this
	article is retracted by ``pmid``) or ``"RetractionOf"`` (this article
	retracts ``pmid``). ``pmid`` is ``None`` when the other item is not in
	PubMed; ``ref_source`` is its citation text.
	"""

	ref_type: str
	pmid: str | None
	ref_source: str


def get_comments_corrections(article):
	"""Return the article's comment and correction links, in order."""
	links = article.medline_citation.comments_corrections_list

	if links is None:
		return []

	return [
		CommentCorrection(
			ref_type=link.ref_type,
			pmid=text(link.pmid),
			ref_source=link.ref_source.value,
		)
		for link in links
	]
