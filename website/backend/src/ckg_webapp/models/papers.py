from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel


class PaperGrantModel(BaseModel):
	core_project_num: str = Field(
		description="The NIH project, by core project number.",
		examples=["R01CA000001"],
	)

	title: str | None = Field(
		description="The project's title in its newest fiscal year.",
		examples=["Molecular Drivers of Lung Cancer"],
	)

	activity: str | None = Field(
		description="The project's activity code in its newest fiscal year, such as R01 or P30.",
		examples=["R01"],
	)

	institute: str | None = Field(
		description="The institute that paid the most for the project over its years, by acronym.",
		examples=["NCI"],
	)

	organization: str | None = Field(
		description="The organization that received the project in its newest fiscal year.",
		examples=["UNIVERSITY OF EXAMPLE"],
	)

	first_year: int | None = Field(
		description="The project's first fiscal year with dollars.",
		examples=[2020],
	)

	last_year: int | None = Field(
		description="The project's last fiscal year with dollars.",
		examples=[2024],
	)

	dollars: int = Field(
		ge=0,
		description="The project's dollars over every fiscal year in the store, not counting the parts of center grants on their own.",
		examples=[1850000],
	)


class TermPaperModel(BaseModel):
	pmid: int = Field(
		description="The paper's PubMed ID.",
		examples=[38012345],
	)

	year: int | None = Field(
		description="The paper's publication year.",
		examples=[2023],
	)

	journal: str | None = Field(
		description="The journal, abbreviated as PubMed gives it.",
		examples=["Cancer Res"],
	)

	grants: list[PaperGrantModel] = Field(
		description="The NIH projects that list the paper, most dollars first.",
	)


class TermPapersResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	include_narrower: bool = Field(
		description="Whether papers with a narrower term count.",
		examples=[True],
	)

	major_only: bool = Field(
		description="Whether only papers with the term as a major topic count.",
		examples=[False],
	)

	start_year: int | None = Field(
		description="First publication year, or null for no limit.",
		examples=[2020],
	)

	end_year: int | None = Field(
		description="Last publication year, or null for no limit.",
		examples=[2024],
	)

	total: int = Field(
		ge=0,
		description="The term's papers in the range that some NIH project lists.",
		examples=[1240],
	)

	offset: int = Field(
		ge=0,
		description="How many papers come before this page.",
		examples=[0],
	)

	papers: list[TermPaperModel] = Field(
		description="One page of the papers, newest first.",
	)
