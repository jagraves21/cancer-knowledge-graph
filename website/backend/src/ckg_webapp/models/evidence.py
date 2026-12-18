from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel, TermYearModel


class EvidenceGroupModel(BaseModel):
	id: str = Field(
		description=(
			"Stable group id: meta-analyses, phase-4, phase-3, phase-2, phase-1, "
			"randomized, other-trials, reviews, case-reports, or other."
		),
		examples=["phase-3"],
	)

	name: str = Field(
		description="Display name of the group.",
		examples=["Phase III trials"],
	)

	types: list[str] = Field(
		description="The MeSH publication types in the group; empty for other papers.",
		examples=[["Clinical Trial, Phase III"]],
	)

	total: int = Field(
		ge=0,
		description="Papers in the group over the whole year range.",
		examples=[812],
	)

	counts: list[TermYearModel] = Field(
		description="One entry per year from start_year to end_year, zeros included.",
	)


class PublicationTypesPerYearResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term counted.",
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
		description="Whether papers were counted only through major topics.",
		examples=[False],
	)

	total: int = Field(
		ge=0,
		description="The term's papers over the whole year range.",
		examples=[52100],
	)

	counts: list[TermYearModel] = Field(
		description="The term's papers per year; the groups add up to these.",
	)

	groups: list[EvidenceGroupModel] = Field(
		description=(
			"The groups in priority order, strongest evidence first, with other "
			"papers last. Each paper counts once, in the first group it belongs to."
		),
	)
