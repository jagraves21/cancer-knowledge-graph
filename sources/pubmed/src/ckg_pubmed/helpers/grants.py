"""Grants that funded an article."""

from dataclasses import dataclass

from ..models import yn
from ._common import text


@dataclass(frozen=True)
class Grant:
	"""A grant. ``grant_id`` is the funder's number, such as ``"R01 CA123456"``."""

	grant_id: str | None
	acronym: str | None
	agency: str
	country: str | None


def get_grants(article):
	"""Return the article's grants, in order."""
	grant_list = article.medline_citation.article.grant_list

	if grant_list is None:
		return []

	return [
		Grant(
			grant_id=text(grant.grant_id),
			acronym=text(grant.acronym),
			agency=grant.agency.value,
			country=text(grant.country),
		)
		for grant in grant_list
	]


def get_grant_list_complete(article):
	"""Return whether the grant list is complete, or ``None`` if there is none."""
	grant_list = article.medline_citation.article.grant_list

	if grant_list is None:
		return None

	return yn(grant_list.complete_yn)
