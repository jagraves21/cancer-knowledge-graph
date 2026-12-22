from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel


class RecipientModel(BaseModel):
	key: str = Field(
		description=(
			"The recipient: NIH's ID for an organization (or name: and its name when NIH recorded none), "
			"a state's USPS code (such as MA or PR), a country as ExPORTER writes it (such as UNITED KINGDOM), "
			"or an investigator's NIH profile ID."
		),
		examples=["1464901"],
	)

	name: str = Field(
		description="The recipient's name for display: an organization's most recent name, a state's or country's name, or an investigator's.",
		examples=["DANA-FARBER CANCER INST"],
	)

	dollars: int = Field(
		ge=0,
		description="The term's dollars that went to the recipient over the whole range.",
		examples=[147195815],
	)

	projects: int = Field(
		ge=0,
		description="Core projects with dollars for the term that went to the recipient.",
		examples=[58],
	)

	city: str | None = Field(
		default=None,
		description="An organization's city, from its latest award; null for other splits.",
		examples=["BOSTON"],
	)

	state: str | None = Field(
		default=None,
		description="An organization's state (USPS code), from its latest award; null for other splits.",
		examples=["MA"],
	)

	country: str | None = Field(
		default=None,
		description="An organization's country, from its latest award; null for other splits.",
		examples=["United States"],
	)

	organization: str | None = Field(
		default=None,
		description="An investigator's organization on their latest award for the term; null for other splits.",
		examples=["DANA-FARBER CANCER INST"],
	)


class TermRecipientsResponse(BaseModel):
	term: NamedTermModel = Field(
		description="The term.",
	)

	by: str = Field(
		description="Who or where: organization, state, country, or investigator.",
		examples=["organization"],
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
		examples=[3601526554],
	)

	recipients: list[RecipientModel] = Field(
		description="The recipients, most dollars first: up to limit, or every state for state.",
	)

	other_total: int = Field(
		ge=0,
		description="Dollars of the recipients past limit.",
		examples=[3050649262],
	)

	other_recipients: int = Field(
		ge=0,
		description="How many recipients past limit are in other_total.",
		examples=[1912],
	)

	unknown_total: int = Field(
		ge=0,
		description=(
			"Dollars of awards with no organization, country, or investigator recorded, or, for state, US awards "
			"with no state: almost all of them NIH's own labs, which ExPORTER gives no state."
		),
		examples=[181785760],
	)

	abroad_total: int = Field(
		ge=0,
		description="For state, dollars of awards outside the United States; 0 for other splits.",
		examples=[32488072],
	)


class YearInvestigatorsModel(BaseModel):
	fiscal_year: int = Field(
		description="NIH fiscal year, October to September: FY2024 began in October 2023.",
		examples=[2024],
	)

	investigators: int = Field(
		ge=0,
		description="Principal investigators on the term's awards that fiscal year.",
		examples=[805],
	)

	new_investigators: int | None = Field(
		ge=0,
		description="Of them, those leading an NIH award for the first time; null before new_from.",
		examples=[27],
	)


class TermInvestigatorsResponse(BaseModel):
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
		description="Whether the term's awards include those of its narrower terms.",
		examples=[True],
	)

	major_only: bool = Field(
		description="Whether a paper's cancer terms were only its major topics.",
		examples=[False],
	)

	investigators: int = Field(
		ge=0,
		description="Distinct principal investigators on the term's awards over the whole range.",
		examples=[2982],
	)

	new_from: int | None = Field(
		description=(
			"First fiscal year with a count of new investigators: five years after the store's first, since "
			"before that a PI's first year in the store is often not their first award."
		),
		examples=[1990],
	)

	years: list[YearInvestigatorsModel] = Field(
		description="One entry per fiscal year from start_year to end_year, zeros included.",
	)
