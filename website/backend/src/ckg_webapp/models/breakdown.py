from pydantic import (
	BaseModel,
	Field,
)


class NamedTermModel(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI.",
		examples=["D009371"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Neoplasms by Site"],
	)


class BreakdownYearModel(BaseModel):
	year: int = Field(
		description="Publication year.",
		examples=[2020],
	)

	papers: int = Field(
		ge=0,
		description="Papers that year, counted in full: once in every subterm a paper falls in.",
		examples=[1534],
	)

	fractional: float = Field(
		ge=0,
		description="Papers that year, counted fractionally: a paper in k subterms counts 1/k here.",
		examples=[1288.5],
	)


class SubtermSeriesModel(BaseModel):
	ui: str | None = Field(
		description="MeSH descriptor UI; null for the grouped other subterms and for unspecified papers.",
		examples=["D008175"],
	)

	name: str = Field(
		description="MeSH preferred name, or a label such as Other subterms (12) or Unspecified.",
		examples=["Lung Neoplasms"],
	)

	has_subterms: bool = Field(
		description="Whether this subterm has subterms of its own, so it can be broken down in turn.",
		examples=[True],
	)

	total: int = Field(
		ge=0,
		description="Papers over the whole year range, counted in full.",
		examples=[23817],
	)

	fractional_total: float = Field(
		ge=0,
		description="Papers over the whole year range, counted fractionally.",
		examples=[19420.25],
	)

	counts: list[BreakdownYearModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class OverlapModel(BaseModel):
	in_subterms: int = Field(
		ge=0,
		description="Papers in the range that fall in at least one subterm.",
		examples=[48210],
	)

	in_several: int = Field(
		ge=0,
		description="Of those, the papers that fall in more than one subterm.",
		examples=[8612],
	)


class TermYearModel(BaseModel):
	year: int = Field(
		description="Publication year.",
		examples=[2020],
	)

	papers: int = Field(
		ge=0,
		description="Papers that year in the term's branch.",
		examples=[4210],
	)


class SubtermCountsResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term being broken down.",
	)

	ancestors: list[NamedTermModel] = Field(
		description=(
			"The descriptors above the term, from the top of the tree down, "
			"following its first tree number under C04 Neoplasms."
		),
	)

	start_year: int | None = Field(
		description="First year counted; null when the term has no papers.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when the term has no papers.",
		examples=[2026],
	)

	major_only: bool = Field(
		description="Whether papers were counted only through major topics.",
		examples=[False],
	)

	subterm_count: int = Field(
		ge=0,
		description="How many direct subterms the term has.",
		examples=[12],
	)

	total: int = Field(
		ge=0,
		description="Papers in the term's branch over the whole year range.",
		examples=[52100],
	)

	counts: list[TermYearModel] = Field(
		description="The term's own papers per year, one entry per year in the range.",
	)

	unspecified: SubtermSeriesModel = Field(
		description=(
			"Papers in the branch but in none of its subterms: indexed with the "
			"term itself only. Their fractional count equals their full count."
		),
	)

	subterms: list[SubtermSeriesModel] = Field(
		description="The subterms with the most papers in the range, most first, up to limit.",
	)

	other: SubtermSeriesModel | None = Field(
		description=(
			"The remaining subterms as one series, or null when every subterm is "
			"listed. In full counting a paper in several of them counts once."
		),
	)

	overlap: OverlapModel = Field(
		description="How many papers fall in more than one subterm.",
	)
