import http.client
import json
import threading
from urllib.parse import urlsplit

import pytest

from ckg_chembl.download import ChemblClient, copy, fetch


def molecule(number, **changes):
	chembl_id = f"CHEMBL{number}"

	return {
		"molecule_chembl_id": chembl_id,
		"pref_name": f"DRUG {number}",
		"molecule_type": "Small molecule",
		"first_approval": 2000 + number % 20,
		"withdrawn_flag": False,
		"molecule_hierarchy": {"parent_chembl_id": chembl_id},
		"molecule_synonyms": [],
		**changes,
	}


def imatinib():
	return molecule(
		941,
		pref_name="IMATINIB",
		first_approval=2001,
		molecule_synonyms=[
			{"molecule_synonym": "GLEEVEC", "syn_type": "PND", "synonyms": "Gleevec"},
			{"molecule_synonym": "Gleevec", "syn_type": "TRADE_NAME", "synonyms": "GLEEVEC"},
			{"molecule_synonym": "Imatinib", "syn_type": "INN", "synonyms": "IMATINIB"},
			{"molecule_synonym": "Imatinib", "syn_type": "INN", "synonyms": "IMATINIB"},
			{"molecule_synonym": None, "syn_type": "OTHER", "synonyms": None},
		],
	)


def imatinib_mesylate():
	"""The salt that is sold, whose parent is imatinib."""
	return molecule(
		1642,
		pref_name="IMATINIB MESYLATE",
		first_approval=2001,
		molecule_hierarchy={"parent_chembl_id": "CHEMBL941"},
		molecule_synonyms=None,
	)


def indication(number, **changes):
	return {
		"drugind_id": number,
		"molecule_chembl_id": "CHEMBL1642",
		"parent_molecule_chembl_id": "CHEMBL941",
		"mesh_id": "D015464",
		"mesh_heading": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive",
		"efo_id": "EFO:0000339",
		"efo_term": "chronic myelogenous leukemia",
		"indication_refs": [
			{"ref_id": "NCT00015834,NCT00030394", "ref_type": "ClinicalTrials", "ref_url": "https://clinicaltrials.gov"},
			{"ref_id": "EMEA/H/C/000406", "ref_type": "EMA", "ref_url": "https://www.ema.europa.eu"},
		],
		**changes,
	}


def mechanism(number, **changes):
	return {
		"mec_id": number,
		"molecule_chembl_id": "CHEMBL1642",
		"parent_molecule_chembl_id": "CHEMBL941",
		"mechanism_of_action": "Bcr/Abl fusion protein inhibitor",
		"action_type": "INHIBITOR",
		"target_chembl_id": "CHEMBL2096618",
		**changes,
	}


def component(accession, *symbols):
	return {
		"accession": accession,
		"component_type": "PROTEIN",
		"target_component_synonyms": [
			{"component_synonym": "2.7.10.2", "syn_type": "EC_NUMBER"},
			{"component_synonym": "OLD1", "syn_type": "GENE_SYMBOL_OTHER"},
			*({"component_synonym": symbol, "syn_type": "GENE_SYMBOL"} for symbol in symbols),
		],
	}


def target(chembl_id="CHEMBL2096618", **changes):
	return {
		"target_chembl_id": chembl_id,
		"pref_name": "Bcr/Abl fusion protein",
		"target_type": "CHIMERIC PROTEIN",
		"organism": "Homo sapiens",
		"target_components": [component("P11274", "BCR"), component("P00519", "ABL1")],
		**changes,
	}


class FakeSite:
	"""Stands in for ChEMBL's web services; each client gets a transport from ``transport``.

	Set ``fail`` to a function of ``(path, params)`` that may raise.
	"""

	def __init__(self):
		self.release = "ChEMBL_37"
		self.records = {
			"molecule": ("molecules", [imatinib(), imatinib_mesylate(), *(molecule(n) for n in range(248))]),
			"drug_indication": ("drug_indications", [indication(n) for n in range(120)]),
			"mechanism": ("mechanisms", [
				mechanism(1),
				mechanism(2, mechanism_of_action="DNA inhibitor", action_type=None, target_chembl_id=None),
				*(mechanism(n, target_chembl_id=f"CHEMBL{n}") for n in range(100, 160)),
			]),
			# The last one is no approved drug's.
			"target": ("targets", [target(), *(target(f"CHEMBL{n}") for n in range(100, 161))]),
		}
		self.fail = lambda path, params: None
		self.pages = []
		self.page_bytes = 0
		self.lock = threading.Lock()

	def get(self, url, params=None, received=None):
		body = self._reply(url, params)

		if received is not None:
			received(len(body))
			self.page_bytes += len(body)

		return body

	def _reply(self, url, params):
		path = urlsplit(url).path.rsplit("/", 1)[-1]
		self.fail(path, params)

		if path == "status.json":
			return json.dumps({"chembl_db_version": self.release, "chembl_release_date": "2026-05-01"}).encode()

		name = path.removesuffix(".json")
		key, records = self.records[name]

		if name == "target":
			keys = params["target_chembl_id__in"].split(",")
			records = [record for record in records if record["target_chembl_id"] in keys]
		else:
			assert params["max_phase_for_ind" if name == "drug_indication" else "max_phase"] == 4

		offset, limit = params["offset"], params["limit"]

		if limit > 1:
			with self.lock:
				self.pages.append((name, offset))

		ordered = sorted(records, key=lambda record: record[params["order_by"]])
		page = [{field: record[field] for field in params["only"].split(",")} for record in ordered[offset:offset + limit]]

		return json.dumps({key: page, "page_meta": {"total_count": len(records)}}).encode()

	def client(self):
		return ChemblClient("http://site.test/", self)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
	monkeypatch.setattr(copy, "RETRY_DELAY", 0)


@pytest.fixture
def site():
	return FakeSite()


@pytest.fixture
def source(site, tmp_path):
	"""A fetched directory."""
	fetch(site.client, tmp_path / "raw")

	return tmp_path / "raw"


def cut_short(*_):
	raise http.client.IncompleteRead(b"{")
