from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel, TermYearModel


class FundingYearModel(BaseModel):
	year: int = Field(
		description="Publication year.",
		examples=[2020],
	)

	papers: int = Field(
		ge=0,
		description="The term's papers that year.",
		examples=[4210],
	)

	with_grant: int = Field(
		ge=0,
		description="Of those, the papers that list at least one grant.",
		examples=[1310],
	)


class FunderSeriesModel(BaseModel):
	name: str = Field(
		description="The funder: an agency as PubMed records it, or its country.",
		examples=["NCI NIH HHS"],
	)

	total: int = Field(
		ge=0,
		description="The term's papers listing this funder, over the whole year range.",
		examples=[8120],
	)

	counts: list[TermYearModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class FundingResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term counted.",
	)

	by: str = Field(
		description="How funders are grouped: agency or country.",
		examples=["agency"],
	)

	start_year: int | None = Field(
		description="First year counted; null when the term has no papers.",
		examples=[1990],
	)

	end_year: int | None = Field(
		description="Last year counted; null when the term has no papers.",
		examples=[2026],
	)

	include_narrower: bool = Field(
		description="Whether papers indexed with narrower terms were counted.",
		examples=[True],
	)

	major_only: bool = Field(
		description="Whether the term was matched only as a major topic.",
		examples=[False],
	)

	total: int = Field(
		ge=0,
		description="The term's papers over the whole year range.",
		examples=[52100],
	)

	with_grant: int = Field(
		ge=0,
		description="Of those, the papers that list at least one grant.",
		examples=[16020],
	)

	counts: list[FundingYearModel] = Field(
		description="The term's papers per year, and those listing a grant.",
	)

	funders: list[FunderSeriesModel] = Field(
		description=(
			"The funders on the most of the term's papers, most first, up to limit. "
			"A paper listing several funders counts for each."
		),
	)

	other_funders: int = Field(
		ge=0,
		description="How many other funders the term's papers list.",
		examples=[214],
	)
