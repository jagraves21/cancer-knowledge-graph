from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel


class FdaApprovalModel(BaseModel):
	date: str = Field(description="The day of the FDA's first approval of the drug.", examples=["2001-05-10"])

	appl_no: str = Field(description="The FDA's number for that application.", examples=["021335"])

	brand: str | None = Field(description="The name that application's product is sold under.", examples=["GLEEVEC"])


class ApprovedDrugModel(BaseModel):
	chembl_id: str = Field(description="ChEMBL's ID for the drug without its salt.", examples=["CHEMBL941"])

	name: str = Field(description="ChEMBL's name for the drug.", examples=["IMATINIB"])

	kind: str | None = Field(description="Kind of molecule, when ChEMBL knows it.", examples=["Small molecule"])

	year: int | None = Field(
		description="Year of the drug's first approval for any disease: the FDA's, or else ChEMBL's, which can be another country's.",
		examples=[2001],
	)

	fda: FdaApprovalModel | None = Field(
		description="The FDA's first approval of the drug; null when Drugs@FDA does not have it, as for cell and gene therapies.",
	)

	cancers: list[NamedTermModel] = Field(description="The cancers it is approved for, at or below the term.")


class TermDrugsResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	include_narrower: bool = Field(description="Whether drugs for narrower terms were included.", examples=[True])

	start_year: int | None = Field(description="First approval year asked for, if any.", examples=[2000])

	end_year: int | None = Field(description="Last approval year asked for, if any.", examples=[2026])

	fda_available: bool = Field(
		description="Whether the drugsfda store is open; without it every year is ChEMBL's.",
		examples=[True],
	)

	total: int = Field(ge=0, description="The term's drugs in the range.", examples=[42])

	undated: int = Field(
		ge=0,
		description="The term's drugs with no known year. They come last, or are left out when a range is asked for.",
		examples=[1],
	)

	offset: int = Field(ge=0, description="Drugs skipped before these.", examples=[0])

	drugs: list[ApprovedDrugModel] = Field(description="Drugs, latest first approval first, up to limit.")


class DrugTargetModel(BaseModel):
	mechanism: str | None = Field(description="How the drug works.", examples=["Tyrosine-protein kinase ABL1 inhibitor"])

	genes: list[str] = Field(description="Official symbols of the human genes it acts on that way.", examples=[["ABL1"]])


class TargetedDrugModel(ApprovedDrugModel):
	targets: list[DrugTargetModel] = Field(description="What the drug acts on, for any disease; at least one.")


class TermTargetsResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	include_narrower: bool = Field(description="Whether drugs for narrower terms were included.", examples=[True])

	fda_available: bool = Field(
		description="Whether the drugsfda store is open; without it every year is ChEMBL's.",
		examples=[True],
	)

	total: int = Field(ge=0, description="The term's drugs, with or without a gene, as in term-drugs.", examples=[42])

	drugs: list[TargetedDrugModel] = Field(description="Those that act on a human gene, latest first approval first.")


class YearDrugsModel(BaseModel):
	year: int = Field(description="Year of first approval.", examples=[2001])

	drugs: list[str] = Field(description="Names of the drugs first approved that year.", examples=[["IMATINIB"]])


class DrugApprovalsPerYearResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	include_narrower: bool = Field(description="Whether drugs for narrower terms were included.", examples=[True])

	start_year: int | None = Field(description="First approval year asked for, if any.", examples=[2000])

	end_year: int | None = Field(description="Last approval year asked for, if any.", examples=[2026])

	fda_available: bool = Field(
		description="Whether the drugsfda store is open; without it every year is ChEMBL's.",
		examples=[True],
	)

	total: int = Field(ge=0, description="The term's drugs in the range, as in term-drugs.", examples=[9])

	undated: int = Field(
		ge=0,
		description="The term's drugs with no known year, which are in no year here.",
		examples=[0],
	)

	years: list[YearDrugsModel] = Field(description="Years with a first approval, oldest first.")
