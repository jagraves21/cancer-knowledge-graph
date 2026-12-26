from pydantic import (
	BaseModel,
	Field,
)


class TermAddedModel(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI of the term.",
		examples=["D064726"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Triple Negative Breast Neoplasms"],
	)

	year: int = Field(
		description="The year the term was added to MeSH.",
		examples=[2014],
	)

	oldest_narrower: int | None = Field(
		description="The year the first of its narrower terms was added, or null when it has none.",
		examples=[None],
	)


class TermsAddedResponse(BaseModel):
	terms: list[TermAddedModel] = Field(
		description="Every cancer term (under C04), by UI.",
	)
