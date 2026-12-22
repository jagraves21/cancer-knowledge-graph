from pydantic import (
	BaseModel,
	Field,
)


class CancerCategoryModel(BaseModel):
	name: str = Field(
		description="The category, by the newest name NIH uses for it.",
		examples=["Lung Cancer"],
	)

	names: list[str] = Field(
		description="Every name NIH has used for the category, the newest first.",
		examples=[["Lung Cancer"]],
	)

	ui: str | None = Field(
		description="The MeSH descriptor the category matches, or null when none does.",
		examples=["D008175"],
	)

	first_year: int | None = Field(
		description="The first fiscal year any award has the category.",
		examples=[2008],
	)

	dollars: int = Field(
		ge=0,
		description="Dollars over the span for awards with the category, each award in full.",
		examples=[2096000000],
	)

	awards: int = Field(
		ge=0,
		description="Projects with the category and dollars in the span.",
		examples=[1850],
	)


class CancerCategoriesResponse(BaseModel):
	start_year: int | None = Field(
		description="First fiscal year; null when the store has no categories.",
		examples=[2021],
	)

	end_year: int | None = Field(
		description="Last fiscal year; null when the store has no categories.",
		examples=[2025],
	)

	categories: list[CancerCategoryModel] = Field(
		description="NIH's cancer categories with dollars in the span, most dollars first.",
	)
