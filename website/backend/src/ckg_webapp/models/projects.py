from datetime import date

from pydantic import (
	BaseModel,
	Field,
)


class ProjectYearModel(BaseModel):
	fiscal_year: int = Field(
		description="NIH fiscal year, October to September.",
		examples=[2025],
	)

	dollars: int = Field(
		ge=0,
		description="The project's dollars that fiscal year, not counting the parts of center grants on their own.",
		examples=[612000],
	)

	award: str | None = Field(
		description="The full project number that year, or null for a year with no award.",
		examples=["5R01CA288849-02"],
	)


class ProjectPaperModel(BaseModel):
	pmid: int = Field(
		description="The paper's PubMed ID.",
		examples=[40629079],
	)

	year: int | None = Field(
		description="The paper's publication year, or null when the PubMed store does not have it.",
		examples=[2025],
	)

	journal: str | None = Field(
		description="The journal, abbreviated as PubMed gives it.",
		examples=["Oncogene"],
	)

	in_pubmed: bool = Field(
		description="Whether the PubMed store has the paper.",
		examples=[True],
	)


class ProjectResponse(BaseModel):
	core_project_num: str = Field(
		description="The project's core number.",
		examples=["R01CA288849"],
	)

	application_id: int | None = Field(
		description="The newest award's application ID, for RePORTER's project page.",
		examples=[11284032],
	)

	title: str | None = Field(
		description="The project's title in its newest fiscal year.",
		examples=["Targeting β-TrCP regulators to improve CRC response to chemotherapy"],
	)

	activity: str | None = Field(
		description="The project's activity code, such as R01 or P30.",
		examples=["R01"],
	)

	institute: str | None = Field(
		description="The institute that administers the project, by full name.",
		examples=["NATIONAL CANCER INSTITUTE"],
	)

	organization: str | None = Field(
		description="The organization that received the project in its newest fiscal year.",
		examples=["PENNSYLVANIA STATE UNIV HERSHEY MED CTR"],
	)

	city: str | None = Field(description="The organization's city.", examples=["HERSHEY"])

	state: str | None = Field(description="The organization's state.", examples=["PA"])

	country: str | None = Field(description="The organization's country.", examples=["UNITED STATES"])

	investigators: list[str] = Field(
		description="The project's principal investigators in its newest fiscal year.",
		examples=[["FUCHS, SERGE Y", "SPIEGELMAN, VLADIMIR S."]],
	)

	project_start: date | None = Field(description="When the project began.", examples=["2024-03-05"])

	project_end: date | None = Field(description="When the project is due to end.", examples=["2029-02-28"])

	total: int = Field(
		ge=0,
		description="The project's dollars over every fiscal year in the store.",
		examples=[2040000],
	)

	years: list[ProjectYearModel] = Field(
		description="The project's dollars per fiscal year, oldest first, from its first to its last year, gaps included.",
	)

	papers_total: int = Field(
		ge=0,
		description="Papers RePORTER lists for the project.",
		examples=[12],
	)

	papers_in_pubmed: int = Field(
		ge=0,
		description="Of those, the papers the PubMed store has.",
		examples=[12],
	)

	offset: int = Field(
		ge=0,
		description="How many papers come before this page.",
		examples=[0],
	)

	papers: list[ProjectPaperModel] = Field(
		description="One page of the project's papers, newest first, papers the PubMed store lacks last.",
	)
