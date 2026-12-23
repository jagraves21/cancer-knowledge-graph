from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel


class YearTrialsModel(BaseModel):
	year: int = Field(
		description="The year the trials started.",
		examples=[2020],
	)

	trials: int = Field(
		ge=0,
		description="Interventional trials started that year.",
		examples=[412],
	)


class TermTrialsModel(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI.",
		examples=["D008175"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Lung Neoplasms"],
	)

	total: int = Field(
		ge=0,
		description="Trials over the whole year range.",
		examples=[9290],
	)

	counts: list[YearTrialsModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class TrialsPerYearResponse(BaseModel):
	start_year: int | None = Field(
		description="First year counted; null when no term has any trials.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when no term has any trials.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether trials of narrower terms were counted.",
		examples=[True],
	)

	provisional_from: int | None = Field(
		description=(
			"First of the newest years in the data. Many trials are registered "
			"after they start, so these years' counts will still rise. Null when "
			"the store has no trials."
		),
		examples=[2025],
	)

	series: list[TermTrialsModel] = Field(
		description="One series per requested term, in request order.",
	)

	cancer_trials: list[YearTrialsModel] = Field(
		description=(
			"Trials of any cancer term started each year, over the same years. "
			"A term's share of cancer trials is taken of these."
		),
	)


class TrialGroupModel(BaseModel):
	id: str = Field(
		description="Group ID.",
		examples=["phase-3"],
	)

	name: str = Field(
		description="Group name.",
		examples=["Phase 3"],
	)

	total: int = Field(
		ge=0,
		description="The group's trials over the whole year range.",
		examples=[1210],
	)

	counts: list[YearTrialsModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class TermTrialsByResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	by: str = Field(
		description="How the trials are split: phase, status, or sponsor.",
		examples=["phase"],
	)

	start_year: int | None = Field(
		description="First year counted; null when the term has no trials.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when the term has no trials.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether trials of narrower terms were counted.",
		examples=[True],
	)

	provisional_from: int | None = Field(
		description=(
			"First of the newest years in the data. Many trials are registered "
			"after they start, so these years' counts will still rise. Null when "
			"the store has no trials."
		),
		examples=[2025],
	)

	total: int = Field(
		ge=0,
		description="The term's trials over the whole year range.",
		examples=[9290],
	)

	counts: list[YearTrialsModel] = Field(
		description="The term's trials started each year.",
	)

	groups: list[TrialGroupModel] = Field(
		description="Every group of the split, zeros included. Each trial is in one group, so they add up to counts.",
	)


class TreatmentSeriesModel(BaseModel):
	ui: str = Field(
		description=(
			"MeSH UI of the treatment: a descriptor (D and digits), or for many new "
			"drugs a supplementary concept (C and digits)."
		),
		examples=["C582435"],
	)

	name: str = Field(
		description="MeSH name.",
		examples=["pembrolizumab"],
	)

	total: int = Field(
		ge=0,
		description="The term's trials of the treatment over the whole year range.",
		examples=[569],
	)

	counts: list[YearTrialsModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class TermTreatmentsResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	branch: str = Field(
		description="D for drugs and chemicals, E for techniques and equipment.",
		examples=["D"],
	)

	branch_name: str = Field(
		description="The MeSH name of the branch.",
		examples=["Chemicals and Drugs"],
	)

	start_year: int | None = Field(
		description="First year counted; null when the term has no trials.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when the term has no trials.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether trials of narrower terms were counted.",
		examples=[True],
	)

	provisional_from: int | None = Field(
		description=(
			"First of the newest years in the data. Many trials are registered "
			"after they start, so these years' counts will still rise. Null when "
			"the store has no trials."
		),
		examples=[2025],
	)

	total: int = Field(
		ge=0,
		description="The term's trials over the whole year range.",
		examples=[9290],
	)

	with_treatment: int = Field(
		ge=0,
		description="Of those, the trials with at least one treatment from the branch.",
		examples=[5800],
	)

	counts: list[YearTrialsModel] = Field(
		description="The term's trials started each year, the base for shares.",
	)

	treatments: list[TreatmentSeriesModel] = Field(
		description="The treatments in the most of the term's trials, most first, up to limit.",
	)


class TrialCountryModel(BaseModel):
	name: str = Field(
		description="The country, as ClinicalTrials.gov names it.",
		examples=["China"],
	)

	total: int = Field(
		ge=0,
		description="The term's trials with a site there over the whole year range.",
		examples=[2150],
	)

	counts: list[YearTrialsModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class TermCountriesResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	start_year: int | None = Field(
		description="First year counted; null when the term has no trials.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when the term has no trials.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether trials of narrower terms were counted.",
		examples=[True],
	)

	provisional_from: int | None = Field(
		description=(
			"First of the newest years in the data. Many trials are registered "
			"after they start, so these years' counts will still rise. Null when "
			"the store has no trials."
		),
		examples=[2025],
	)

	total: int = Field(
		ge=0,
		description="The term's trials over the whole year range.",
		examples=[9290],
	)

	with_country: int = Field(
		ge=0,
		description="Of those, the trials that list at least one site.",
		examples=[8900],
	)

	several_countries: int = Field(
		ge=0,
		description="The trials with sites in more than one country.",
		examples=[1500],
	)

	counts: list[YearTrialsModel] = Field(
		description="The term's trials started each year, the base for shares.",
	)

	countries: list[TrialCountryModel] = Field(
		description="The countries with a site in the most of the term's trials, most first, up to limit.",
	)

	other_countries: int = Field(
		ge=0,
		description="Countries with a trial that are past limit.",
		examples=[70],
	)


class TermResultsResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	start_year: int | None = Field(
		description="First year a trial finished; null when the term has no finished trials.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year a trial finished; null when the term has no finished trials.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether trials of narrower terms were counted.",
		examples=[True],
	)

	provisional_from: int | None = Field(
		description=(
			"First of the newest years in the data. Results come a year or more "
			"after a trial finishes, so these years' shares will still rise. Null "
			"when the store has no trials."
		),
		examples=[2025],
	)

	total: int = Field(
		ge=0,
		description="The term's trials that finished over the whole year range.",
		examples=[5100],
	)

	counts: list[YearTrialsModel] = Field(
		description="The term's trials that finished each year, the base for shares.",
	)

	groups: list[TrialGroupModel] = Field(
		description=(
			"posted-and-paper, posted, paper, and none, zeros included. Each trial "
			"is in one group, so they add up to counts."
		),
	)


class CancerTermTrialsModel(BaseModel):
	ui: str = Field(description="MeSH descriptor UI of the term.", examples=["D008175"])

	name: str = Field(description="The term's name.", examples=["Lung Neoplasms"])

	tree_numbers: list[str] = Field(
		description="The term's places in the cancer tree.",
		examples=[["C04.588.894.797.520"]],
	)

	papers: int = Field(ge=0, description="The term's papers over the years, narrower terms included.", examples=[98000])

	trials: int = Field(ge=0, description="The term's trials started in them, narrower terms included.", examples=[2900])


class CancerTermTrialsResponse(BaseModel):
	start_year: int = Field(description="First year of papers and of trial starts.", examples=[2020])

	end_year: int = Field(description="Last year of papers and of trial starts.", examples=[2024])

	min_papers: int = Field(ge=1, description="The fewest papers a listed term has.", examples=[100])

	provisional_from: int | None = Field(
		description=(
			"First of the newest years in the trials data. Many trials are registered "
			"after they start, so these years' counts will still rise. Null when "
			"the store has no trials."
		),
		examples=[2025],
	)

	papers: int = Field(ge=0, description="All cancer papers over the years.", examples=[820000])

	trials: int = Field(ge=0, description="All cancer trials started in them.", examples=[22373])

	terms: list[CancerTermTrialsModel] = Field(
		description="Every cancer term under C04 with at least min_papers papers, most papers first, even with no trials.",
	)

	excluded: int = Field(ge=0, description="Terms with papers or trials, but fewer than min_papers papers.", examples=[210])
