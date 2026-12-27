from pydantic import (
	BaseModel,
	Field,
)

from .breakdown import NamedTermModel, TermYearModel
from .reporter import YearDollarsModel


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


class TopProjectModel(BaseModel):
	core_project_num: str = Field(description="NIH's core project number.", examples=["P01CA129243"])

	title: str | None = Field(description="The project's most recent title.")

	share: float = Field(ge=0, le=1, description="Its part of the gene's dollars.", examples=[0.03])


class GeneDollarsModel(GeneModel):
	papers: int = Field(
		ge=0,
		description="Papers that tie the gene to the term and got NIH dollars, in any fiscal year.",
		examples=[1363],
	)

	total: int | None = Field(description="The gene's dollars over the fiscal years; null with fewer than min_papers papers.", examples=[212500000])

	dollars: list[YearDollarsModel] | None = Field(
		description="One entry per fiscal year, zeros included; null with fewer than min_papers papers."
	)

	top_project: TopProjectModel | None = Field(
		description="The project with the most of the gene's dollars; null with none, or with fewer than min_papers papers."
	)


class GeneDollarsResponse(BaseModel):
	term: NamedTermModel = Field(description="The term.")

	include_narrower: bool = Field(description="Whether narrower terms were included.", examples=[True])

	major_only: bool = Field(description="Whether the term was matched only as a major topic.", examples=[False])

	start_year: int | None = Field(description="First fiscal year with NIH records in the range; null when there is none.", examples=[1985])

	end_year: int | None = Field(description="Last fiscal year with NIH records in the range; null when there is none.", examples=[2025])

	min_papers: int = Field(description="The fewest papers with NIH dollars a gene needs for its dollars to be given.", examples=[10])

	genes: list[GeneDollarsModel] = Field(description="The genes, in the order asked for.")
