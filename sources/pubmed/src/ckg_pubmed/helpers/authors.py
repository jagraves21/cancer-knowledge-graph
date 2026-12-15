"""Authors, in order, with identifiers such as ORCID and affiliations."""

from dataclasses import dataclass

from ..models import yn
from ._common import text


@dataclass(frozen=True)
class AuthorIdentifier:
	"""An identifier for an author, such as ``source="ORCID"``."""

	source: str
	value: str


@dataclass(frozen=True)
class Author:
	"""One author. Either ``last_name`` or ``collective_name`` is set."""

	last_name: str | None
	fore_name: str | None
	initials: str | None
	suffix: str | None
	collective_name: str | None
	valid: bool
	equal_contrib: bool | None
	identifiers: tuple[AuthorIdentifier, ...]
	affiliations: tuple[str, ...]

	@property
	def name(self):
		"""The name as it would be printed: "Fore Last Suffix", or the collective name."""
		if self.collective_name is not None:
			return self.collective_name

		return " ".join(
			part
			for part in (self.fore_name, self.last_name, self.suffix)
			if part
		)


def get_authors(article):
	"""Return the article's authors, in order. An article with no author list has none."""
	author_list = article.medline_citation.article.author_list

	if author_list is None:
		return []

	return [_author(author) for author in author_list]


def get_author_list_complete(article):
	"""Return whether the author list is complete, or ``None`` if there is none."""
	author_list = article.medline_citation.article.author_list

	if author_list is None:
		return None

	return yn(author_list.complete_yn)


def _author(author):
	return Author(
		last_name=text(author.last_name),
		fore_name=text(author.fore_name),
		initials=text(author.initials),
		suffix=text(author.suffix),
		collective_name=text(author.collective_name),
		valid=yn(author.valid_yn),
		equal_contrib=yn(author.equal_contrib),
		identifiers=tuple(
			AuthorIdentifier(source=identifier.source, value=identifier.value)
			for identifier in author.identifier
		),
		affiliations=tuple(info.affiliation.value for info in author.affiliation_info),
	)
