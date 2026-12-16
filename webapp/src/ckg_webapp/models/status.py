from typing import Any

from pydantic import (
	BaseModel,
	Field,
)


class StoreStatusModel(BaseModel):
	name: str = Field(
		description="The store's name in the config file, such as pubmed or mesh.",
		examples=["pubmed"],
	)

	kind: str = Field(
		description="The kind of store. Only duckdb for now.",
		examples=["duckdb"],
	)

	location: str = Field(
		description="Where the store lives: a file path for duckdb.",
		examples=["data/pubmed/pubmed10.duckdb"],
	)

	available: bool = Field(
		description="Whether the store could be opened.",
		examples=[True],
	)

	error: str | None = Field(
		default=None,
		description="Why the store is unavailable; null when it is available.",
		examples=[None],
	)

	info: dict[str, Any] | None = Field(
		default=None,
		description=(
			"The store's database_info row, as written by the source's make_db.py: "
			"schema version, when it was made, counts, and source-specific details "
			"such as the PubMed sample rate or the MeSH year."
		),
		examples=[{"schema_version": 1, "articles": 3712345, "sample_rate": 0.1}],
	)


class GetStatusResponse(BaseModel):
	version: str = Field(
		description="The API version.",
		examples=["0.1.0"],
	)

	ready: bool = Field(
		description="Whether every configured store is available.",
		examples=[True],
	)

	stores: list[StoreStatusModel] = Field(
		description="Every configured store, in config file order.",
	)
