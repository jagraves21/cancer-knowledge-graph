from ckg_chembl.builder.rows import drug_rows, indication_rows

from ..conftest import imatinib, imatinib_mesylate, indication, molecule


def test_drug():
	assert drug_rows(imatinib())["drugs"] == [{
		"chembl_id": "CHEMBL941",
		"parent_chembl_id": "CHEMBL941",
		"name": "IMATINIB",
		"molecule_type": "Small molecule",
		"first_approval": 2001,
		"withdrawn": False,
	}]


def test_names_are_listed_once_however_they_are_capitalized():
	names = [(row["name"], row["types"]) for row in drug_rows(imatinib())["drug_names"]]

	assert names == [("GLEEVEC", ["PND", "TRADE_NAME"]), ("IMATINIB", ["INN", "PREFERRED"])]


def test_a_salt_has_its_parent():
	rows = drug_rows(imatinib_mesylate())

	assert rows["drugs"][0]["parent_chembl_id"] == "CHEMBL941"
	assert rows["drug_names"][0]["parent_chembl_id"] == "CHEMBL941"


def test_a_drug_without_a_hierarchy_or_name():
	rows = drug_rows(molecule(1, molecule_hierarchy=None, pref_name=None))

	assert rows["drugs"][0]["parent_chembl_id"] == "CHEMBL1"
	assert rows["drug_names"] == []


def test_indication():
	rows = indication_rows(indication(23307))

	assert rows["drug_indications"][0]["mesh_ui"] == "D015464"
	assert [(row["type"], row["ref_id"]) for row in rows["indication_refs"]] == [
		("ClinicalTrials", "NCT00015834"),
		("ClinicalTrials", "NCT00030394"),
		("EMA", "EMEA/H/C/000406"),
	]


def test_an_indication_without_references():
	assert indication_rows(indication(1, indication_refs=None))["indication_refs"] == []
