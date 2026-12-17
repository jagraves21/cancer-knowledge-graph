from pydantic import (
	BaseModel,
	Field,
)


class StoreStatusModel(BaseModel):
	name: str = Field(
		description="The store's name in the config file, such as pubmed or mesh.",
		examples=["pubmed"],
	)

	available: bool = Field(
		description="Whether the store could be opened.",
		examples=[True],
	)


class GetStatusResponse(BaseModel):
	stores: list[StoreStatusModel] = Field(
		description="Every configured store, in config file order.",
	)
