from pydantic import (
	BaseModel,
	Field,
)


class TermModel(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI.",
		examples=["D008175"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Lung Neoplasms"],
	)

	tree_numbers: list[str] = Field(
		description="Every place the descriptor sits in the MeSH tree.",
		examples=[["C04.588.894.797.520", "C08.381.540", "C08.785.520"]],
	)

	papers: int = Field(
		ge=0,
		description="Papers indexed with this term or a narrower one.",
		examples=[23817],
	)


class SearchTermsResponse(BaseModel):
	query: str = Field(
		description="The search text, as given.",
		examples=["lung"],
	)

	terms: list[TermModel] = Field(
		description=(
			"Matching cancer terms: names starting with the query first, "
			"then the most-studied."
		),
	)


class YearCountModel(BaseModel):
	year: int = Field(
		description="Publication year.",
		examples=[2020],
	)

	papers: int = Field(
		ge=0,
		description="Papers published that year.",
		examples=[1534],
	)


class TermSeriesModel(BaseModel):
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
		description="Papers over the whole year range.",
		examples=[23817],
	)

	counts: list[YearCountModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class PublicationsPerYearResponse(BaseModel):
	start_year: int | None = Field(
		description="First year counted; null when no term has any papers.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when no term has any papers.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether papers indexed with narrower terms were counted.",
		examples=[True],
	)

	sample_rate: float | None = Field(
		description=(
			"Fraction of PubMed the data is a sample of, such as 0.1; "
			"null for all of PubMed or when unknown. Counts are sample counts."
		),
		examples=[0.1],
	)

	series: list[TermSeriesModel] = Field(
		description="One series per requested term, in request order.",
	)
