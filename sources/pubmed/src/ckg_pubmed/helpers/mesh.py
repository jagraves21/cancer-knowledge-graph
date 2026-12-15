"""MeSH headings, with descriptor and qualifier UIs and major-topic flags."""

from dataclasses import dataclass

from ..models import yn


@dataclass(frozen=True)
class MeshQualifier:
	"""A MeSH qualifier (subheading), such as ``Q000188`` "drug therapy"."""

	ui: str
	name: str
	major_topic: bool


@dataclass(frozen=True)
class MeshHeading:
	"""A MeSH descriptor with its qualifiers."""

	descriptor_ui: str
	descriptor_name: str
	major_topic: bool
	qualifiers: tuple[MeshQualifier, ...]

	@property
	def is_major(self):
		"""Whether the descriptor, or any of its qualifiers, is a major topic."""
		return self.major_topic or any(qualifier.major_topic for qualifier in self.qualifiers)


def get_mesh_headings(article):
	"""Return the article's MeSH headings, in order."""
	heading_list = article.medline_citation.mesh_heading_list

	if heading_list is None:
		return []

	return [_heading(heading) for heading in heading_list]


def get_mesh_descriptor_uis(article):
	"""Return the MeSH descriptor UIs, such as ``["D000328", "D006801"]``, in order."""
	return [heading.descriptor_ui for heading in get_mesh_headings(article)]


def _heading(heading):
	descriptor = heading.descriptor_name

	return MeshHeading(
		descriptor_ui=descriptor.ui,
		descriptor_name=descriptor.value,
		major_topic=yn(descriptor.major_topic_yn),
		qualifiers=tuple(
			MeshQualifier(
				ui=qualifier.ui,
				name=qualifier.value,
				major_topic=yn(qualifier.major_topic_yn),
			)
			for qualifier in heading.qualifier_name
		),
	)
