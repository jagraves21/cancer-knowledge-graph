"""Turn ChEMBL's records into rows for each Parquet table."""

DRUGS = "drugs"
DRUG_NAMES = "drug_names"
DRUG_INDICATIONS = "drug_indications"
INDICATION_REFS = "indication_refs"

# Every table's columns, with their DuckDB types.
TABLES = {
	DRUGS: {
		"chembl_id": "VARCHAR",
		"parent_chembl_id": "VARCHAR",
		"name": "VARCHAR",
		"molecule_type": "VARCHAR",
		"first_approval": "INTEGER",
		"withdrawn": "BOOLEAN",
	},
	DRUG_NAMES: {
		"chembl_id": "VARCHAR",
		"parent_chembl_id": "VARCHAR",
		"name": "VARCHAR",
		"types": "VARCHAR[]",
	},
	DRUG_INDICATIONS: {
		"drugind_id": "BIGINT",
		"chembl_id": "VARCHAR",
		"parent_chembl_id": "VARCHAR",
		"mesh_ui": "VARCHAR",
		"mesh_name": "VARCHAR",
		"efo_id": "VARCHAR",
		"efo_name": "VARCHAR",
	},
	INDICATION_REFS: {
		"drugind_id": "BIGINT",
		"type": "VARCHAR",
		"ref_id": "VARCHAR",
	},
}

# The type given to a drug's main name in drug_names.
PREFERRED = "PREFERRED"


def drug_rows(molecule):
	"""``{table: rows}`` for one molecule: its row in ``drugs`` and its rows in ``drug_names``."""
	chembl_id = molecule["molecule_chembl_id"]
	parent = (molecule.get("molecule_hierarchy") or {}).get("parent_chembl_id") or chembl_id
	names = {}

	# One row per name however it is capitalized, since ChEMBL often lists it both ways.
	for name, kind in _names(molecule):
		_, kinds = names.setdefault(name.upper(), (name, []))

		if kind and kind not in kinds:
			kinds.append(kind)

	return {
		DRUGS: [{
			"chembl_id": chembl_id,
			"parent_chembl_id": parent,
			"name": molecule["pref_name"],
			"molecule_type": molecule["molecule_type"],
			"first_approval": molecule["first_approval"],
			"withdrawn": bool(molecule["withdrawn_flag"]),
		}],
		DRUG_NAMES: [
			{"chembl_id": chembl_id, "parent_chembl_id": parent, "name": name, "types": sorted(kinds)}
			for _, (name, kinds) in sorted(names.items())
		],
	}


def _names(molecule):
	"""Yield each ``(name, type)`` of a molecule."""
	if molecule["pref_name"]:
		yield molecule["pref_name"].strip(), PREFERRED

	for synonym in molecule["molecule_synonyms"] or []:
		name = (synonym["molecule_synonym"] or "").strip()

		if name:
			yield name, synonym["syn_type"]


def indication_rows(indication):
	"""``{table: rows}`` for one indication: its row in ``drug_indications`` and in ``indication_refs``."""
	drugind_id = indication["drugind_id"]
	refs = {
		(ref["ref_type"], ref_id.strip())
		for ref in indication["indication_refs"] or []
		# Trials come as one reference with every NCT ID in it.
		for ref_id in (ref["ref_id"] or "").split(",")
		if ref_id.strip()
	}

	return {
		DRUG_INDICATIONS: [{
			"drugind_id": drugind_id,
			"chembl_id": indication["molecule_chembl_id"],
			"parent_chembl_id": indication["parent_molecule_chembl_id"] or indication["molecule_chembl_id"],
			"mesh_ui": indication["mesh_id"],
			"mesh_name": indication["mesh_heading"],
			"efo_id": indication["efo_id"],
			"efo_name": indication["efo_term"],
		}],
		INDICATION_REFS: [
			{"drugind_id": drugind_id, "type": kind, "ref_id": ref_id} for kind, ref_id in sorted(refs)
		],
	}
