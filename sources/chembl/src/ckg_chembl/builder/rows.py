"""Turn ChEMBL's records into rows for each Parquet table."""

DRUGS = "drugs"
DRUG_NAMES = "drug_names"
DRUG_INDICATIONS = "drug_indications"
INDICATION_REFS = "indication_refs"
DRUG_TARGETS = "drug_targets"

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
	DRUG_TARGETS: {
		"mec_id": "BIGINT",
		"chembl_id": "VARCHAR",
		"parent_chembl_id": "VARCHAR",
		"mechanism": "VARCHAR",
		"action": "VARCHAR",
		"target_chembl_id": "VARCHAR",
		"target_name": "VARCHAR",
		"target_type": "VARCHAR",
		"organism": "VARCHAR",
		"accession": "VARCHAR",
		"gene_symbol": "VARCHAR",
	},
}

# The type given to a drug's main name in drug_names.
PREFERRED = "PREFERRED"

# The kind of synonym that is a gene's official symbol. GENE_SYMBOL_OTHER is for its older names.
_GENE_SYMBOL = "GENE_SYMBOL"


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


def target_rows(mechanism, targets):
	"""``{table: rows}`` for one mechanism: a row in ``drug_targets`` for each gene of its target.

	``targets`` is ``{target_chembl_id: target}``. A part of the target
	with no gene symbol gets a row without one, and so does a mechanism
	with no target, such as damaging DNA.
	"""
	target = targets.get(mechanism["target_chembl_id"]) or {}
	genes = {
		(component["accession"], symbol)
		for component in target.get("target_components") or []
		for symbol in _gene_symbols(component) or [None]
	}

	return {
		DRUG_TARGETS: [
			{
				"mec_id": mechanism["mec_id"],
				"chembl_id": mechanism["molecule_chembl_id"],
				"parent_chembl_id": mechanism["parent_molecule_chembl_id"] or mechanism["molecule_chembl_id"],
				"mechanism": mechanism["mechanism_of_action"],
				"action": mechanism["action_type"],
				"target_chembl_id": mechanism["target_chembl_id"],
				"target_name": target.get("pref_name"),
				"target_type": target.get("target_type"),
				"organism": target.get("organism"),
				"accession": accession,
				"gene_symbol": symbol,
			}
			for accession, symbol in sorted(genes or {(None, None)}, key=lambda gene: (gene[1] or "", gene[0] or ""))
		],
	}


def _gene_symbols(component):
	return [
		synonym["component_synonym"]
		for synonym in component["target_component_synonyms"] or []
		if synonym["syn_type"] == _GENE_SYMBOL and synonym["component_synonym"]
	]
