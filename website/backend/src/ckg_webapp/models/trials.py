from pydantic import (
	BaseModel,
	Field,
)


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
