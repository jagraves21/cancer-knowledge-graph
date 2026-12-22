from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel


class YearDollarsModel(BaseModel):
	fiscal_year: int = Field(
		description="NIH fiscal year, October to September: FY2024 began in October 2023.",
		examples=[2024],
	)

	dollars: int = Field(
		ge=0,
		description="Dollars awarded that fiscal year.",
		examples=[47081000000],
	)


class YearAwardsModel(YearDollarsModel):
	awards: int = Field(
		ge=0,
		description="Awards that fiscal year, not counting the parts of center grants.",
		examples=[73120],
	)


class InstituteSeriesModel(BaseModel):
	name: str = Field(
		description="The institute or center, by acronym.",
		examples=["NCI"],
	)

	total: int = Field(
		ge=0,
		description="Its dollars over the whole range.",
		examples=[7224000000],
	)

	dollars: list[YearDollarsModel] = Field(
		description="One entry per fiscal year from start_year to end_year, zeros included.",
	)


class DollarsPerYearResponse(BaseModel):
	start_year: int | None = Field(
		description="First fiscal year; null when the store has no awards.",
		examples=[1985],
	)

	end_year: int | None = Field(
		description="Last fiscal year; null when the store has no awards.",
		examples=[2026],
	)

	total: int = Field(
		ge=0,
		description="Dollars over the whole range.",
		examples=[1100000000000],
	)

	dollars: list[YearAwardsModel] = Field(
		description="Dollars and awards per fiscal year, zeros included.",
	)

	institutes: list[InstituteSeriesModel] = Field(
		description="The institutes that paid the most, most first, up to limit. An award several institutes pay for counts its share for each.",
	)

	other_institutes: int = Field(
		ge=0,
		description="How many other institutes paid for awards in the range.",
		examples=[52],
	)


class TermYearDollarsModel(YearDollarsModel):
	projects: int = Field(
		ge=0,
		description="Projects whose dollars that year go in part to the term.",
		examples=[2140],
	)


class TermDollarsResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	start_year: int | None = Field(
		description="First fiscal year; null when the term has no dollars.",
		examples=[1985],
	)

	end_year: int | None = Field(
		description="Last fiscal year; null when the term has no dollars.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether the term's dollars include those of its narrower terms.",
		examples=[True],
	)

	major_only: bool = Field(
		description="Whether a paper's cancer terms were only its major topics.",
		examples=[False],
	)

	total: int = Field(
		ge=0,
		description="The term's dollars over the whole range.",
		examples=[9120000000],
	)

	papers: int = Field(
		ge=0,
		description="The term's papers that at least one project lists, of any year.",
		examples=[48200],
	)

	projects: int = Field(
		ge=0,
		description="Projects with dollars for the term in the range.",
		examples=[9310],
	)

	dollars: list[TermYearDollarsModel] = Field(
		description="The term's dollars per fiscal year, zeros included.",
	)


class DollarGroupModel(BaseModel):
	key: str = Field(
		description=(
			"The group: an institute's acronym (institute), a kind of grant (kind: research, centers, "
			"cooperative, small_business, training, intramural, contracts, or other), an activity code "
			"(activity), or an award type (award: new, renewal, continuing, or other)."
		),
		examples=["NCI"],
	)

	name: str = Field(
		description="The group's name for display.",
		examples=["NCI"],
	)

	total: int = Field(
		ge=0,
		description="The group's dollars for the term over the whole range.",
		examples=[6810000000],
	)

	dollars: list[YearDollarsModel] = Field(
		description="One entry per fiscal year from start_year to end_year, zeros included.",
	)


class TermDollarsByResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	by: str = Field(
		description="How the dollars are split: institute, kind, activity, or award.",
		examples=["institute"],
	)

	start_year: int | None = Field(
		description="First fiscal year; null when the term has no dollars.",
		examples=[1985],
	)

	end_year: int | None = Field(
		description="Last fiscal year; null when the term has no dollars.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether the term's dollars include those of its narrower terms.",
		examples=[True],
	)

	major_only: bool = Field(
		description="Whether a paper's cancer terms were only its major topics.",
		examples=[False],
	)

	total: int = Field(
		ge=0,
		description="The term's dollars over the whole range, the same as term-dollars gives.",
		examples=[9120000000],
	)

	groups: list[DollarGroupModel] = Field(
		description=(
			"The groups with dollars for the term. Kinds and award types come in a fixed order; "
			"institutes and activity codes come most dollars first, up to limit."
		),
	)

	other_total: int = Field(
		ge=0,
		description="The term's dollars in no listed group over the whole range.",
		examples=[310000000],
	)

	other_dollars: list[YearDollarsModel] = Field(
		description=(
			"The term's dollars in no listed group, per fiscal year: groups past limit and, for "
			"institutes, any part of an award no institute is recorded as paying. With the groups, "
			"they add up to the term's dollars each year."
		),
	)

	other_groups: int = Field(
		ge=0,
		description="How many groups past limit are in the other dollars.",
		examples=[19],
	)
