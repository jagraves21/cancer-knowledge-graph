from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel


class TrialDateModel(BaseModel):
	date: str = Field(
		description="The day, or only the month when that is all the site gives.",
		examples=["2020-06-15", "2020-06"],
	)

	estimated: bool = Field(
		description="Whether the date is the sponsor's estimate.",
		examples=[False],
	)


class TrialSummaryModel(BaseModel):
	nct_id: str = Field(description="ClinicalTrials.gov's ID.", examples=["NCT02220894"])

	title: str | None = Field(
		description="The trial's brief title.",
		examples=["Study of Pembrolizumab Versus Chemotherapy in Lung Cancer"],
	)

	phase: str = Field(description="Phase, or No Phase.", examples=["Phase 3"])

	status: str | None = Field(description="Status on the day of the data.", examples=["Completed"])

	start: TrialDateModel = Field(description="When the trial started.")

	sponsor: str | None = Field(description="Lead sponsor.", examples=["Merck Sharp & Dohme LLC"])

	enrollment: int | None = Field(description="People enrolled, or expected to be.", examples=[1274])

	enrollment_estimated: bool = Field(description="Whether enrollment is the sponsor's estimate.", examples=[False])

	has_results: bool = Field(description="Whether the trial has results on ClinicalTrials.gov.", examples=[True])


class TermTrialsListResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	include_narrower: bool = Field(description="Whether trials of narrower terms were included.", examples=[True])

	start_year: int | None = Field(description="First start year asked for, if any.", examples=[2020])

	end_year: int | None = Field(description="Last start year asked for, if any.", examples=[2026])

	phase: str | None = Field(description="Phase asked for, if any.", examples=["phase-3"])

	status: str | None = Field(description="Status asked for, if any.", examples=["recruiting"])

	total: int = Field(ge=0, description="The term's trials in the range, phase, and status.", examples=[9290])

	offset: int = Field(ge=0, description="Trials skipped before these.", examples=[0])

	trials: list[TrialSummaryModel] = Field(description="Trials, latest start first, up to limit.")


class ProjectTrialModel(BaseModel):
	nct_id: str = Field(description="ClinicalTrials.gov's ID.", examples=["NCT02220894"])

	title: str | None = Field(description="The trial's brief title.", examples=["Immunotherapy Before Surgery in Lung Cancer"])

	phase: str | None = Field(
		description="Phase, or No Phase; null when the ClinicalTrials.gov store does not have the trial.",
		examples=["Phase 2"],
	)

	status: str | None = Field(description="Status on the day of the data.", examples=["Completed"])

	start: TrialDateModel | None = Field(description="When the trial started, or is due to.")

	in_clinicaltrials: bool = Field(
		description="Whether the ClinicalTrials.gov store has the trial, for a link to its record.",
		examples=[True],
	)

	listed_by_sponsor: bool = Field(
		description="Whether the trial's sponsor lists the project's number on ClinicalTrials.gov.",
		examples=[True],
	)

	listed_by_reporter: bool = Field(description="Whether RePORTER ties the trial to the project.", examples=[True])


class ProjectTrialsResponse(BaseModel):
	core_project_num: str = Field(description="The project's core number.", examples=["R01CA288849"])

	total: int = Field(ge=0, description="The project's trials.", examples=[3])

	other_studies: int = Field(
		ge=0,
		description="Observational studies and expanded access programs tied to the project, which are not in the list.",
		examples=[1],
	)

	offset: int = Field(ge=0, description="Trials skipped before these.", examples=[0])

	trials: list[ProjectTrialModel] = Field(description="Trials, latest start first, those with no known start last, up to limit.")


class TrialTreatmentModel(BaseModel):
	type: str | None = Field(description="Kind of treatment.", examples=["Drug"])

	name: str = Field(description="Name, in the sponsor's words.", examples=["Pembrolizumab 200 mg"])


class TrialPaperModel(BaseModel):
	pmid: int = Field(description="PubMed ID.", examples=[30955977])

	reports_results: bool = Field(
		description=(
			"True when the sponsor lists the paper as reporting the trial's results; "
			"false when it was linked because its PubMed record names the trial."
		),
		examples=[True],
	)

	year: int | None = Field(description="Publication year, when the PubMed store has the paper.", examples=[2019])

	journal: str | None = Field(description="Journal, when the PubMed store has the paper.", examples=["Lancet"])


class TrialGrantModel(BaseModel):
	grant_id: str = Field(description="Grant or contract number, as ClinicalTrials.gov writes it.", examples=["U10CA180821"])

	agency: str | None = Field(description="US agency, such as NIH; null for other funders.", examples=["NIH"])

	core_project_num: str | None = Field(description="RePORTER core project number, when the ID is one.", examples=["U10CA180821"])

	in_reporter: bool = Field(description="Whether the RePORTER store has the project.", examples=[True])

	title: str | None = Field(
		description="The project's title, when the RePORTER store has it.",
		examples=["Alliance NCORP Research Base"],
	)


class TrialResponse(BaseModel):
	nct_id: str = Field(description="ClinicalTrials.gov's ID.", examples=["NCT02220894"])

	title: str | None = Field(description="Brief title.", examples=["Study of Pembrolizumab Versus Chemotherapy in Lung Cancer"])

	official_title: str | None = Field(description="Official title.", examples=["A Randomized, Open Label, Phase III Study"])

	acronym: str | None = Field(description="Acronym.", examples=["KEYNOTE-042"])

	study_type: str | None = Field(description="Kind of study.", examples=["Interventional"])

	phase: str | None = Field(description="Phase, or No Phase; null for studies that are not interventional.", examples=["Phase 3"])

	purpose: str | None = Field(description="Primary purpose.", examples=["Treatment"])

	status: str | None = Field(description="Status on the day of the data.", examples=["Completed"])

	why_stopped: str | None = Field(description="Why the trial stopped early, in the sponsor's words.", examples=["Slow accrual"])

	start: TrialDateModel | None = Field(description="When the trial started.")

	primary_completion: TrialDateModel | None = Field(description="When the main outcome was last measured.")

	completion: TrialDateModel | None = Field(description="When the trial ended.")

	sponsor: str | None = Field(description="Lead sponsor.", examples=["Merck Sharp & Dohme LLC"])

	collaborators: list[str] = Field(description="Other organizations that support the trial.", examples=[["National Cancer Institute (NCI)"]])

	enrollment: int | None = Field(description="People enrolled, or expected to be.", examples=[1274])

	enrollment_estimated: bool = Field(description="Whether enrollment is the sponsor's estimate.", examples=[False])

	conditions: list[str] = Field(description="Conditions, in the sponsor's words.", examples=[["Non-small Cell Lung Cancer"]])

	countries: list[str] = Field(description="Countries with a site.", examples=[["Japan", "United States"]])

	sites: int | None = Field(description="Number of sites.", examples=[213])

	has_results: bool = Field(description="Whether the trial has results on ClinicalTrials.gov.", examples=[True])

	treatments: list[TrialTreatmentModel] = Field(description="What the trial tests, in the sponsor's words.")

	grants: list[TrialGrantModel] = Field(description="Grants and contracts the sponsor lists.")

	papers_total: int = Field(
		ge=0,
		description="Papers tied to the trial, not counting those cited only as background.",
		examples=[12],
	)

	offset: int = Field(ge=0, description="Papers skipped before these.", examples=[0])

	papers: list[TrialPaperModel] = Field(description="Papers, newest first by PubMed ID, up to limit.")
