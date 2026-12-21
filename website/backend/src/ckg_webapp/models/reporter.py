from pydantic import (
	BaseModel,
	Field,
)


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
