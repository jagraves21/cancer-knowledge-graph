"""The journal and issue an article appeared in."""

from dataclasses import dataclass

from ._common import text


@dataclass(frozen=True)
class Journal:
	"""Journal and issue details. ``nlm_unique_id`` is NLM's catalog ID for the journal."""

	title: str | None
	iso_abbreviation: str | None
	medline_ta: str
	nlm_unique_id: str | None
	issn: str | None
	issn_type: str | None
	issn_linking: str | None
	country: str | None
	volume: str | None
	issue: str | None


def get_journal(article):
	"""Return the article's journal and issue."""
	journal = article.medline_citation.article.journal
	info = article.medline_citation.medline_journal_info
	issue = journal.journal_issue

	return Journal(
		title=text(journal.title),
		iso_abbreviation=text(journal.iso_abbreviation),
		medline_ta=info.medline_ta.value,
		nlm_unique_id=text(info.nlm_unique_id),
		issn=text(journal.issn),
		issn_type=journal.issn.issn_type if journal.issn is not None else None,
		issn_linking=text(info.issn_linking),
		country=text(info.country),
		volume=text(issue.volume),
		issue=text(issue.issue),
	)
