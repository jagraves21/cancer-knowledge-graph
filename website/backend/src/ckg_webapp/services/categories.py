"""NIH's own cancer categories, from the RePORTER store.

Every NIH award since FY2008 carries the spending categories NIH's RCDC
system gave it, such as ``Cancer`` and ``Lung Cancer``, in
``reporter.projects.spending_categories``. RCDC picks them from each
award's text, not from papers, and an award counts in full in every
category it has, so the categories overlap: nearly every Lung Cancer
award is a Cancer award too.

``CANCER_CATEGORIES`` lists the categories about cancer, each with the
names NIH has used for it (Colo-Rectal Cancer became Colorectal Cancer
in FY2024; FY2008's Cancer was Cancer**) and the MeSH term it matches,
when one does.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError


@dataclass(frozen=True)
class CancerCategory:
	name: str  # the newest name NIH uses
	names: tuple[str, ...]  # every name NIH has used, the newest first
	ui: str | None  # the MeSH term it matches


CANCER_CATEGORIES = (
	CancerCategory("Cancer", ("Cancer", "Cancer**"), "D009369"),
	CancerCategory("Cancer Genomics", ("Cancer Genomics",), None),
	CancerCategory("Pediatric Cancer", ("Pediatric Cancer",), None),
	CancerCategory("Breast Cancer", ("Breast Cancer",), "D001943"),
	CancerCategory("Lung Cancer", ("Lung Cancer",), "D008175"),
	CancerCategory("Brain Cancer", ("Brain Cancer",), "D001932"),
	CancerCategory("Colorectal Cancer", ("Colorectal Cancer", "Colo-Rectal Cancer"), "D015179"),
	CancerCategory("Prostate Cancer", ("Prostate Cancer",), "D011471"),
	CancerCategory("Pancreatic Cancer", ("Pancreatic Cancer",), "D010190"),
	CancerCategory("Lymphoma", ("Lymphoma",), "D008223"),
	CancerCategory("Hodgkin's Disease", ("Hodgkin's Disease",), "D006689"),
	CancerCategory("Childhood Leukemia", ("Childhood Leukemia",), None),
	CancerCategory("Liver Cancer", ("Liver Cancer",), "D008113"),
	CancerCategory("Ovarian Cancer", ("Ovarian Cancer",), "D010051"),
	CancerCategory("Cervical Cancer", ("Cervical Cancer",), "D002583"),
	CancerCategory("Skin Cancer", ("Skin Cancer",), "D012878"),
	CancerCategory("Uterine Cancer", ("Uterine Cancer",), "D014594"),
	CancerCategory("Esophageal Cancer", ("Esophageal Cancer",), "D004938"),
	CancerCategory("Stomach Cancer", ("Stomach Cancer",), "D013274"),
	CancerCategory("Neuroblastoma", ("Neuroblastoma",), "D009447"),
	CancerCategory("Fibroid Tumors (Uterine)", ("Fibroid Tumors (Uterine)",), "D007889"),
	CancerCategory("Vaginal Cancer", ("Vaginal Cancer",), "D014625"),
	CancerCategory("Testicular Cancer", ("Testicular Cancer",), "D013736"),
)

# How many fiscal years the default span holds, ending with the newest.
DEFAULT_YEARS = 5


@dataclass(frozen=True)
class CategoryDollars:
	category: CancerCategory
	first_year: int | None  # the first fiscal year any award has the category
	dollars: int
	awards: int  # projects with dollars in the span


@dataclass(frozen=True)
class CancerCategoryDollars:
	start_year: int | None
	end_year: int | None
	categories: list[CategoryDollars]  # most dollars first; those with none are left out


def cancer_category_dollars(cursor, *, start_year=None, end_year=None):
	"""NIH's dollars in each cancer category over fiscal years ``start_year`` to ``end_year``.

	Without years, the span is the ``DEFAULT_YEARS`` newest fiscal years
	with dollars. An award counts once per category however many of the
	category's names it has, and parts of center grants are not counted
	on their own.

	Raises:
		InvalidRequestError: only one of the years is given, or
			``start_year`` is after ``end_year``.
	"""
	if (start_year is None) != (end_year is None):
		raise InvalidRequestError("Give both start_year and end_year, or neither")

	if start_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	if start_year is None:
		newest = cursor.execute(
			"""
			SELECT max(fiscal_year) FROM reporter.projects
			WHERE subproject_id IS NULL AND total_cost IS NOT NULL AND len(spending_categories) > 0
			"""
		).fetchone()[0]

		if newest is not None:
			start_year, end_year = newest - DEFAULT_YEARS + 1, newest

	names = [{"name": name, "category": category.name} for category in CANCER_CATEGORIES for name in category.names]

	rows = cursor.execute(
		"""
		WITH names AS (
			SELECT n.name, n.category FROM (SELECT unnest($names) AS n)
		),
		tagged AS (
			SELECT DISTINCT n.category, p.application_id, p.fiscal_year, p.core_project_num, p.total_cost
			FROM (
				SELECT application_id, fiscal_year, core_project_num, total_cost, unnest(spending_categories) AS name
				FROM reporter.projects
				WHERE subproject_id IS NULL AND fiscal_year IS NOT NULL
			) AS p
			JOIN names AS n USING (name)
		)
		SELECT
			category,
			min(fiscal_year),
			coalesce(sum(total_cost) FILTER (WHERE fiscal_year BETWEEN $start AND $end), 0),
			count(DISTINCT core_project_num) FILTER (WHERE fiscal_year BETWEEN $start AND $end AND total_cost IS NOT NULL)
		FROM tagged
		GROUP BY category
		""",
		{"names": names, "start": start_year, "end": end_year},
	).fetchall()

	found = {category: (first, int(dollars), awards) for category, first, dollars, awards in rows}

	categories = [
		CategoryDollars(category=category, first_year=found[category.name][0], dollars=found[category.name][1], awards=found[category.name][2])
		for category in CANCER_CATEGORIES
		if category.name in found and found[category.name][1] > 0
	]
	categories.sort(key=lambda item: -item.dollars)

	return CancerCategoryDollars(start_year=start_year, end_year=end_year, categories=categories)
