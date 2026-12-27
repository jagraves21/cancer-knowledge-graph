from ckg_chembl.builder.rows import drug_rows, indication_rows, target_rows

from ..conftest import component, imatinib, imatinib_mesylate, indication, mechanism, molecule, target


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


def test_a_target_has_a_row_for_each_gene():
	rows = target_rows(mechanism(1), {"CHEMBL2096618": target()})["drug_targets"]

	assert [(row["accession"], row["gene_symbol"]) for row in rows] == [("P00519", "ABL1"), ("P11274", "BCR")]
	assert rows[0] == {
		"mec_id": 1,
		"chembl_id": "CHEMBL1642",
		"parent_chembl_id": "CHEMBL941",
		"mechanism": "Bcr/Abl fusion protein inhibitor",
		"action": "INHIBITOR",
		"target_chembl_id": "CHEMBL2096618",
		"target_name": "Bcr/Abl fusion protein",
		"target_type": "CHIMERIC PROTEIN",
		"organism": "Homo sapiens",
		"accession": "P00519",
		"gene_symbol": "ABL1",
	}


def test_a_part_of_a_target_can_have_several_genes_or_none():
	parts = target(target_components=[component("P69905", "HBA1", "HBA2"), component("ENSG00000084674")])
	rows = target_rows(mechanism(1), {"CHEMBL2096618": parts})["drug_targets"]

	assert [(row["accession"], row["gene_symbol"]) for row in rows] == [
		("ENSG00000084674", None),
		("P69905", "HBA1"),
		("P69905", "HBA2"),
	]


def test_a_mechanism_without_a_target():
	[row] = target_rows(mechanism(2, target_chembl_id=None, mechanism_of_action="DNA inhibitor"), {})["drug_targets"]

	assert (row["mechanism"], row["target_chembl_id"], row["gene_symbol"]) == ("DNA inhibitor", None, None)
