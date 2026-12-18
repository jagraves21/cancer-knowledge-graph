from pydantic import (
	BaseModel,
	Field,
)


class PeriodModel(BaseModel):
	start_year: int = Field(
		description="First year of the period.",
		examples=[2019],
	)

	end_year: int = Field(
		description="Last year of the period.",
		examples=[2023],
	)

	papers: int = Field(
		ge=0,
		description="Papers in the period.",
		examples=[5120],
	)

	per_year: float = Field(
		ge=0,
		description="Average papers a year in the period.",
		examples=[1024.0],
	)


class TermGrowthModel(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI.",
		examples=["D008175"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Lung Neoplasms"],
	)

	tree_numbers: list[str] = Field(
		description=(
			"The term's tree numbers under C04 Neoplasms: where it sits in the cancer tree. "
			"A term can sit in more than one place."
		),
		examples=[["C04.588.894.797.520"]],
	)

	earlier: PeriodModel = Field(
		description="The term's papers in the earlier period, narrower terms included.",
	)

	recent: PeriodModel = Field(
		description="The term's papers in the recent period, narrower terms included.",
	)

	growth: float = Field(
		description="Change in average papers a year, recent against earlier: 0.25 is 25% more.",
		examples=[0.25],
	)

	share_growth: float = Field(
		description=(
			"Change in the term's share of cancer papers, recent against earlier: "
			"0 when the term keeps pace with cancer research as a whole."
		),
		examples=[0.08],
	)


class TermGrowthResponse(BaseModel):
	earlier: PeriodModel = Field(
		description="The earlier period, with all cancer papers in it.",
	)

	recent: PeriodModel = Field(
		description="The recent period, with all cancer papers in it.",
	)

	growth: float = Field(
		description="Change in all cancer papers' average a year, recent against earlier.",
		examples=[0.16],
	)

	major_only: bool = Field(
		description="Whether papers were counted only through major topics.",
		examples=[False],
	)

	min_papers: int = Field(
		ge=1,
		description="Fewest papers, both periods together, for a term to be listed.",
		examples=[100],
	)

	provisional_from: int | None = Field(
		description="First of the newest years, whose counts are provisional; null when there are no papers.",
		examples=[2025],
	)

	excluded: int = Field(
		ge=0,
		description="Cancer terms with papers left out: too few, or none in one of the periods.",
		examples=[412],
	)

	terms: list[TermGrowthModel] = Field(
		description="Every cancer term listed, the fastest gain in share first.",
	)
