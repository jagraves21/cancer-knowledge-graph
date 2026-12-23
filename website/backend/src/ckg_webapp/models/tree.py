from pydantic import (
	BaseModel,
	Field,
)


class PlaceModel(BaseModel):
	tree_number: str = Field(
		description="A place in the MeSH tree.",
		examples=["C04.588.894"],
	)

	ui: str = Field(
		description="MeSH descriptor UI of the descriptor at that place.",
		examples=["D013899"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Thoracic Neoplasms"],
	)


class TreeNodeModel(PlaceModel):
	child_count: int = Field(
		ge=0,
		description="How many places sit directly under this one.",
		examples=[3],
	)

	papers: int = Field(
		ge=0,
		description=(
			"Papers indexed with the descriptor or anything below any of its tree numbers, "
			"over all years: the same in every place the descriptor sits."
		),
		examples=[48210],
	)

	tree_numbers: list[str] = Field(
		description="Every place the descriptor sits, this one included.",
		examples=[["C04.588.894.797.520", "C08.381.540", "C08.785.520"]],
	)


class TreeChildrenResponse(BaseModel):
	parent: PlaceModel = Field(
		description="The place whose children are listed.",
	)

	ancestors: list[PlaceModel] = Field(
		description="The places above parent, from the top of its branch down.",
	)

	children: list[TreeNodeModel] = Field(
		description="The places directly under parent, by tree number.",
	)


class TreeBranchResponse(BaseModel):
	root: TreeNodeModel = Field(
		description="The place the branch hangs from.",
	)

	ancestors: list[PlaceModel] = Field(
		description="The places above root, from the top of its branch down.",
	)

	levels: int = Field(
		ge=0,
		description="How many levels under root are listed.",
		examples=[2],
	)

	total_levels: int = Field(
		ge=0,
		description="How many levels there are under root.",
		examples=[8],
	)

	total: int = Field(
		ge=0,
		description="How many places there are under root, at every level.",
		examples=[1075],
	)

	places: list[TreeNodeModel] = Field(
		description="The places on those levels, by tree number, so each comes after its parent.",
	)


class LocationModel(BaseModel):
	tree_number: str = Field(
		description="One place the term sits.",
		examples=["C04.588.894.797.520"],
	)

	ancestors: list[PlaceModel] = Field(
		description="The places above it, from the top of its branch down.",
	)


class TreeLocationsResponse(BaseModel):
	ui: str = Field(
		description="MeSH descriptor UI.",
		examples=["D008175"],
	)

	name: str = Field(
		description="MeSH preferred name.",
		examples=["Lung Neoplasms"],
	)

	locations: list[LocationModel] = Field(
		description="Every place the term sits in the tree, by tree number.",
	)
