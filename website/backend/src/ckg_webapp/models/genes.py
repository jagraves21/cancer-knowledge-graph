from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel, TermYearModel


class GeneModel(BaseModel):
	gene_id: str = Field(description="NCBI Gene ID.", examples=["25"])

	symbol: str = Field(description="The gene's official symbol.", examples=["ABL1"])

	name: str = Field(description="The gene's full name.", examples=["ABL proto-oncogene 1, non-receptor tyrosine kinase"])


class GeneSeriesModel(GeneModel):
	total: int = Field(
		ge=0,
		description="The term's papers that tie this gene to it, over the whole year range.",
		examples=[4977],
	)

	counts: list[TermYearModel] = Field(description="One entry per year from start_year to end_year, zeros included.")


class TermGenesResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	include_narrower: bool = Field(description="Whether narrower terms were included.", examples=[True])

	major_only: bool = Field(description="Whether the term was matched only as a major topic.", examples=[False])

	start_year: int | None = Field(description="First year counted; null when the term has no papers.", examples=[1990])

	end_year: int | None = Field(description="Last year counted; null when the term has no papers.", examples=[2026])

	total: int = Field(ge=0, description="The term's papers over the whole year range.", examples=[31000])

	with_gene: int = Field(ge=0, description="Of those, the papers that tie at least one gene to the term.", examples=[7900])

	all_genes: int = Field(ge=0, description="Different genes tied to the term in those papers.", examples=[1800])

	counts: list[TermYearModel] = Field(description="The term's papers per year, the base for shares.")

	genes: list[GeneSeriesModel] = Field(description="The genes in the most of those papers, most first, up to limit.")


class GenePaperModel(BaseModel):
	pmid: int = Field(description="PubMed ID.", examples=[11287972])

	year: int = Field(description="Publication year.", examples=[2001])

	journal: str | None = Field(description="Journal title.", examples=["The New England journal of medicine"])

	cancers: list[NamedTermModel] = Field(description="What the paper ties the gene to, at or below the term.")


class GenePapersResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	gene: GeneModel = Field(description="The gene.")

	include_narrower: bool = Field(description="Whether narrower terms were included.", examples=[True])

	major_only: bool = Field(description="Whether the term was matched only as a major topic.", examples=[False])

	start_year: int | None = Field(description="First year asked for, if any.", examples=[2000])

	end_year: int | None = Field(description="Last year asked for, if any.", examples=[2026])

	total: int = Field(ge=0, description="Papers in the range that tie the gene to the term.", examples=[4977])

	offset: int = Field(ge=0, description="Papers skipped before these.", examples=[0])

	papers: list[GenePaperModel] = Field(description="Papers, newest first, up to limit.")
