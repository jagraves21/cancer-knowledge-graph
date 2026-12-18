from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel, TermYearModel


class TopicSeriesModel(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI of the co-topic.",
		examples=["D002945"],
	)

	name: str = Field(
		description="MeSH preferred name of the co-topic.",
		examples=["Cisplatin"],
	)

	total: int = Field(
		ge=0,
		description="The term's papers indexed with this co-topic, over the whole year range.",
		examples=[1820],
	)

	counts: list[TermYearModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class CoTopicsResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term counted.",
	)

	branch: str = Field(
		description="D for chemicals and drugs, E for techniques and equipment.",
		examples=["D"],
	)

	branch_name: str = Field(
		description="The MeSH name of the branch.",
		examples=["Chemicals and Drugs"],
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

	with_topic: int = Field(
		ge=0,
		description="Of those, the papers indexed with at least one descriptor from the branch.",
		examples=[30400],
	)

	counts: list[TermYearModel] = Field(
		description="The term's papers per year, the base for shares.",
	)

	topics: list[TopicSeriesModel] = Field(
		description="The co-topics on the most of the term's papers, most first, up to limit.",
	)
