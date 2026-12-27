"""Ask ChEMBL's web services for approved drugs.

The services (https://www.ebi.ac.uk/chembl/api/data/docs) need no key.
This package uses five of their requests:

- ``status.json`` gives the release, such as ``ChEMBL_37``.
- ``molecule.json`` lists molecules; ``max_phase=4`` keeps approved drugs.
- ``drug_indication.json`` lists the diseases each drug is used or
  tested for; ``max_phase_for_ind=4`` keeps those it is approved for.
- ``mechanism.json`` says how each drug works and what it acts on, its
  target; ``max_phase=4`` keeps approved drugs.
- ``target.json`` describes targets, with the genes behind each. Most are
  no approved drug's, so only those the mechanisms name are asked for.

ChEMBL's whole database can also be downloaded, but it is many times
larger than the part used here.
"""

import json
from dataclasses import dataclass

from ckg_utils.http import HTTPTransport


BASE_URL = "https://www.ebi.ac.uk/chembl/api/data/"
STATUS_PATH = "status.json"


@dataclass(frozen=True)
class Resource:
	"""One of the lists this package downloads.

	``name`` is its path on the site, ``records`` the key its records
	are under, ``key`` the field that identifies one, ``filters`` which
	of them to ask for, and ``fields`` what to ask for of each. With
	``named_by``, only the records that a field of another resource names
	are wanted: ``(resource, field)``.
	"""

	name: str
	records: str
	key: str
	filters: dict
	fields: tuple
	named_by: tuple | None = None


MOLECULES = Resource(
	name="molecule",
	records="molecules",
	key="molecule_chembl_id",
	filters={"max_phase": 4},
	fields=(
		"molecule_chembl_id",
		"pref_name",
		"molecule_type",
		"first_approval",
		"withdrawn_flag",
		"molecule_hierarchy",
		"molecule_synonyms",
	),
)

INDICATIONS = Resource(
	name="drug_indication",
	records="drug_indications",
	key="drugind_id",
	filters={"max_phase_for_ind": 4},
	fields=(
		"drugind_id",
		"molecule_chembl_id",
		"parent_molecule_chembl_id",
		"mesh_id",
		"mesh_heading",
		"efo_id",
		"efo_term",
		"indication_refs",
	),
)

MECHANISMS = Resource(
	name="mechanism",
	records="mechanisms",
	key="mec_id",
	filters={"max_phase": 4},
	fields=(
		"mec_id",
		"molecule_chembl_id",
		"parent_molecule_chembl_id",
		"mechanism_of_action",
		"action_type",
		"target_chembl_id",
	),
)

TARGETS = Resource(
	name="target",
	records="targets",
	key="target_chembl_id",
	filters={},
	fields=(
		"target_chembl_id",
		"pref_name",
		"target_type",
		"organism",
		"target_components",
	),
	named_by=(MECHANISMS, "target_chembl_id"),
)

# A resource comes after the one that names its records.
RESOURCES = (MOLECULES, INDICATIONS, MECHANISMS, TARGETS)


class ChemblClient:
	"""Client for ChEMBL's web services.

	Args:
		base_url: The root of the services, ending in ``/``.
		transport: A ``ckg_utils.http.HTTPTransport``; a default one is
			created if omitted.
	"""

	def __init__(self, base_url=BASE_URL, transport=None):
		self.base_url = base_url.rstrip("/") + "/"
		self.transport = transport or HTTPTransport(timeout=60, accept_gzip=True)

	def release(self):
		"""The release the site serves, such as ``("ChEMBL_37", "2026-05-01")``: its name and date."""
		reply = self._get(STATUS_PATH)

		if not reply.get("chembl_db_version"):
			raise ValueError(f"{self.base_url}{STATUS_PATH} gave no release")

		return reply["chembl_db_version"], reply.get("chembl_release_date")

	def count(self, resource):
		"""How many records of ``resource`` the site has."""
		_, total = self.page(resource, 0, 1)

		return total

	def page(self, resource, offset, limit, *, keys=None, received=None):
		"""``limit`` records of ``resource`` from ``offset`` on, and how many there are in all.

		With ``keys``, only the records with those keys count.
		``received``, if given, is called with the size of the reply in bytes.
		"""
		reply = self._get(f"{resource.name}.json", {
			**resource.filters,
			**({} if keys is None else {f"{resource.key}__in": ",".join(keys)}),
			"only": ",".join(resource.fields),
			"order_by": resource.key,
			"limit": limit,
			"offset": offset,
		}, received)

		try:
			return reply[resource.records], reply["page_meta"]["total_count"]
		except (KeyError, TypeError) as error:
			raise ValueError(f"{self.base_url}{resource.name}.json sent no {resource.records}") from error

	def _get(self, path, params=None, received=None):
		url = self.base_url + path
		body = self.transport.get(url, params=params, received=received)

		try:
			reply = json.loads(body)
		except ValueError as error:
			raise ValueError(f"{url} did not send JSON; it starts with {body[:120]!r}") from error

		if not isinstance(reply, dict):
			raise ValueError(f"{url} did not send a JSON object")

		return reply
