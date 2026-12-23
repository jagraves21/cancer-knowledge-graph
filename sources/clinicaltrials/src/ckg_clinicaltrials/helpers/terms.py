"""What a trial studies: its conditions, and the MeSH terms of its conditions and treatments.

The site matches the MeSH terms to the sponsor's own words. A UI that
starts with ``C`` is a supplementary concept, such as a new drug or a
rare disease, which has no place of its own in the MeSH tree.
"""

from dataclasses import dataclass

from ._common import derived, protocol


@dataclass(frozen=True)
class MeshTerm:
	ui: str
	name: str | None


def get_conditions(trial):
	"""Return the conditions in the sponsor's words."""
	return list(protocol(trial, "conditionsModule").get("conditions", []))


def _mesh(trial, module):
	return [MeshTerm(record["id"], record.get("term")) for record in derived(trial, module).get("meshes", [])]


def get_condition_mesh(trial):
	"""Return the MeSH terms of the conditions, without their broader terms."""
	return _mesh(trial, "conditionBrowseModule")


def get_intervention_mesh(trial):
	"""Return the MeSH terms of the treatments, without their broader terms."""
	return _mesh(trial, "interventionBrowseModule")
