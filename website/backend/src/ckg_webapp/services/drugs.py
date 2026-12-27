"""The drugs approved for a cancer term, from the ChEMBL and Drugs@FDA stores.

ChEMBL says which diseases a drug is approved for, as MeSH terms, but
gives only the year of the drug's first approval. Drugs@FDA has the day of
every U.S. approval, but not what a drug is for. The two share no ID, so
they are joined on the drug's names.

Not every indication in ``chembl.drug_indications`` is an approval for that
disease. Its references say where it comes from, and one counts here when it is:

- on a U.S. label (``FDA`` or ``DailyMed``) or in the ``EMA``'s records; or
- from the WHO's drug classes (``ATC``) for cancer drugs, which ChEMBL ties
  only to Neoplasms. It does the same for the classes of drugs that act on
  the immune system, such as those for multiple sclerosis, so those are out.

``ClinicalTrials`` references alone do not count: a phase 4 trial is not an approval.

ChEMBL also says what each drug acts on, and which genes are behind it.
That is the same for every disease, so a gene can be there that has no part
in why the drug works for one of them.
"""

import re
from dataclasses import dataclass
from datetime import date

from ..exceptions import StoreUnavailableError
from .pubmed import narrower_terms_sql
from .trials import check_years, term_name


STORES = ("chembl", "mesh")

DEFAULT_DRUGS = 25
MAX_DRUGS = 100

# Antineoplastic agents, and endocrine therapy. L03 and L04 are the immune system's.
CANCER_CLASSES = ("L01", "L02")

# The FDA adds four letters to a biologic's name: trastuzumab-dkst.
_BIOLOGIC_SUFFIX = re.compile(r"-[A-Z]{4}$")


@dataclass(frozen=True)
class FdaApproval:
	"""A drug's first approval in Drugs@FDA."""

	day: date
	appl_no: str
	brand: str | None  # the name that application's product is sold under


@dataclass(frozen=True)
class ApprovedDrug:
	chembl_id: str  # of the drug without its salt
	name: str
	kind: str | None
	year: int | None  # the FDA's, or else ChEMBL's
	fda: FdaApproval | None  # None when Drugs@FDA does not have the drug
	cancers: list[tuple[str, str]]  # (ui, name) of each cancer it is approved for, at or below the term


@dataclass(frozen=True)
class TermDrugs:
	ui: str
	name: str
	include_narrower: bool
	start_year: int | None
	end_year: int | None
	total: int
	undated: int  # drugs with no known year; not in the list when years are asked for
	offset: int
	drugs: list[ApprovedDrug]  # latest first, then those with no known year


@dataclass(frozen=True)
class DrugApprovals:
	ui: str
	name: str
	include_narrower: bool
	start_year: int | None
	end_year: int | None
	total: int
	undated: int  # drugs with no known year; not in the total when years are asked for
	years: list[tuple[int, list[str]]]  # (year, names of the drugs first approved in it), only years with some


@dataclass(frozen=True)
class DrugTarget:
	mechanism: str | None  # how the drug works, such as "Tyrosine-protein kinase ABL1 inhibitor"
	genes: list[str]  # the symbols of the human genes it acts on that way


@dataclass(frozen=True)
class TargetedDrug:
	drug: ApprovedDrug
	targets: list[DrugTarget]


@dataclass(frozen=True)
class TermTargets:
	ui: str
	name: str
	include_narrower: bool
	total: int  # the term's drugs, with or without a gene
	drugs: list[TargetedDrug]  # those that act on a human gene, latest first, then those with no known year


def fda_approvals(cursor):
	"""Each drug's first approval in Drugs@FDA, by its ChEMBL ID without the salt.

	Generic copies (``ANDA``) are left out. A name that is one drug's main
	name never matches another drug, even if ChEMBL lists it there too.
	The result depends only on the stores, so callers keep it (``Database.memo``).
	"""
	owners = {}

	for chembl_id, name, preferred in cursor.execute(
		"SELECT parent_chembl_id, upper(name), list_contains(types, 'PREFERRED') FROM chembl.drug_names"
	).fetchall():
		mains, others = owners.setdefault(name, (set(), set()))
		(mains if preferred else others).add(chembl_id)

	approvals = {}
	# Oldest first, so the first match is the drug's first approval.
	rows = cursor.execute(
		"""
		SELECT a.first_approved, a.appl_no, a.appl_type, p.drug_name, p.active_ingredients
		FROM drugsfda.products AS p
		JOIN drugsfda.applications AS a USING (appl_no)
		WHERE a.appl_type <> 'ANDA' AND a.first_approved IS NOT NULL
		ORDER BY a.first_approved, a.appl_no, p.product_no
		"""
	).fetchall()

	for day, appl_no, appl_type, drug_name, ingredients in rows:
		for name in [drug_name, *(ingredients or [])]:
			if name is None:
				continue

			name = name.upper()

			if appl_type == "BLA":
				name = _BIOLOGIC_SUFFIX.sub("", name)

			mains, others = owners.get(name, ((), ()))

			for chembl_id in mains or others:
				approvals.setdefault(chembl_id, FdaApproval(day=day, appl_no=appl_no, brand=drug_name))

	return approvals


def term_drugs(
	cursor,
	ui,
	approvals,
	*,
	include_narrower=True,
	start_year=None,
	end_year=None,
	limit=DEFAULT_DRUGS,
	offset=0,
):
	"""The drugs approved for the term, latest first, ``limit`` from ``offset``.

	``approvals`` is from ``fda_approvals``, or empty without the Drugs@FDA
	store. A drug's year is that of its first approval for any disease,
	since neither source dates its later uses.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	name, drugs, undated = _approved_drugs(
		cursor, ui, approvals, include_narrower=include_narrower, start_year=start_year, end_year=end_year
	)

	_sort(drugs)

	return TermDrugs(
		ui=ui,
		name=name,
		include_narrower=include_narrower,
		start_year=start_year,
		end_year=end_year,
		total=len(drugs),
		undated=undated,
		offset=offset,
		drugs=drugs[offset : offset + limit],
	)


def drug_approvals_per_year(cursor, ui, approvals, *, include_narrower=True, start_year=None, end_year=None):
	"""The names of the drugs ``term_drugs`` lists, by the year each was first approved.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	name, drugs, undated = _approved_drugs(
		cursor, ui, approvals, include_narrower=include_narrower, start_year=start_year, end_year=end_year
	)
	years = {}

	for drug in drugs:
		if drug.year is not None:
			years.setdefault(drug.year, []).append(drug.name)

	return DrugApprovals(
		ui=ui,
		name=name,
		include_narrower=include_narrower,
		start_year=start_year,
		end_year=end_year,
		total=len(drugs),
		undated=undated,
		years=[(year, sorted(years[year])) for year in sorted(years)],
	)


def term_targets(cursor, ui, approvals, *, include_narrower=True):
	"""The drugs approved for the term that act on a human gene, and which genes.

	They are among the drugs ``term_drugs`` lists, with the same dates.

	Raises:
		NotFoundError: ``ui`` is not a MeSH descriptor.
		StoreUnavailableError: The ChEMBL store is from before it had targets.
	"""
	if not cursor.execute(
		"SELECT count(*) FROM duckdb_tables() WHERE database_name = 'chembl' AND table_name = 'drug_targets'"
	).fetchone()[0]:
		raise StoreUnavailableError(
			"Store 'chembl' has no drug_targets table: fetch, build, and load ChEMBL again, as in docs/local-setup/drugs.md"
		)

	name, drugs, _ = _approved_drugs(cursor, ui, approvals, include_narrower=include_narrower, start_year=None, end_year=None)
	targets = {}

	for chembl_id, mechanism, genes in cursor.execute(
		"""
		SELECT parent_chembl_id, mechanism, list(DISTINCT gene_symbol ORDER BY gene_symbol)
		FROM chembl.drug_targets
		WHERE organism = 'Homo sapiens' AND gene_symbol IS NOT NULL
			AND parent_chembl_id IN (SELECT unnest($drugs))
		GROUP BY ALL
		ORDER BY parent_chembl_id, mechanism
		""",
		{"drugs": [drug.chembl_id for drug in drugs]},
	).fetchall():
		targets.setdefault(chembl_id, []).append(DrugTarget(mechanism=mechanism, genes=genes))

	_sort(drugs)

	return TermTargets(
		ui=ui,
		name=name,
		include_narrower=include_narrower,
		total=len(drugs),
		drugs=[TargetedDrug(drug=drug, targets=targets[drug.chembl_id]) for drug in drugs if drug.chembl_id in targets],
	)


def _approved_drugs(cursor, ui, approvals, *, include_narrower, start_year, end_year):
	"""The term's name, its drugs first approved in the years, and how many have no known year."""
	check_years(start_year, end_year)
	name = term_name(cursor, ui)

	rows = cursor.execute(
		f"""
		WITH expanded AS ({narrower_terms_sql(include_narrower)}),
		approved AS (
			SELECT i.parent_chembl_id, i.mesh_ui, any_value(d.name) AS cancer
			FROM chembl.drug_indications AS i
			JOIN chembl.indication_refs AS r USING (drugind_id)
			JOIN mesh.descriptors AS d ON d.ui = i.mesh_ui
			WHERE i.mesh_ui IN (SELECT narrower FROM expanded)
				AND (r.type IN ('FDA', 'DailyMed', 'EMA') OR (r.type = 'ATC' AND left(r.ref_id, 3) IN (SELECT unnest($classes))))
			GROUP BY ALL
		),
		cancers AS (
			SELECT parent_chembl_id, list({{'ui': mesh_ui, 'name': cancer}} ORDER BY cancer) AS cancers
			FROM approved
			GROUP BY ALL
		),
		drugs AS (
			SELECT parent_chembl_id,
				arg_min(name, chembl_id <> parent_chembl_id) AS name,
				arg_min(molecule_type, chembl_id <> parent_chembl_id) AS kind,
				min(first_approval) AS year
			FROM chembl.drugs
			GROUP BY ALL
		)
		SELECT parent_chembl_id, name, kind, year, cancers
		FROM cancers
		JOIN drugs USING (parent_chembl_id)
		""",
		{"uis": [ui], "classes": list(CANCER_CLASSES)},
	).fetchall()

	drugs = []

	for chembl_id, drug_name, kind, year, cancers in rows:
		fda = approvals.get(chembl_id)

		drugs.append(
			ApprovedDrug(
				chembl_id=chembl_id,
				name=drug_name,
				kind=None if kind == "Unknown" else kind,
				year=fda.day.year if fda else year,
				fda=fda,
				cancers=[(item["ui"], item["name"]) for item in cancers],
			)
		)

	undated = sum(drug.year is None for drug in drugs)

	if start_year is not None or end_year is not None:
		drugs = [
			drug for drug in drugs if drug.year is not None and (start_year or drug.year) <= drug.year <= (end_year or drug.year)
		]

	return name, drugs, undated


def _sort(drugs):
	"""Latest first, then by name, with drugs with no known year last."""
	drugs.sort(key=lambda drug: drug.name)
	drugs.sort(key=_newest, reverse=True)


def _newest(drug):
	"""Sorts by day, with a drug known only by its year after that year's others."""
	if drug.fda:
		return drug.fda.day

	return date(drug.year, 1, 1) if drug.year else date.min
