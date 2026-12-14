"""Generate lazy XML view classes from a DTD.

``generate_module`` takes a parsed ``DTD`` and returns the source of
one Python module with a view class per element, built on the runtime
in ``ckg_utils.xml.view``. Writing the file is left to the caller.

Example::

	from ckg_dtd import LxmlParser
	from ckg_dtd.codegen import GeneratorConfig, generate_module

	dtd = LxmlParser().parse_file("pubmed_250101.dtd")
	config = GeneratorConfig(
		ignored_elements=frozenset({"i", "b", "sup", "sub", "u"}),
		source_name="pubmed_250101.dtd",
	)
	Path("pubmed_250101.py").write_text(generate_module(dtd, config))
"""

from ..model import DTD

from .config import GeneratorConfig
from .naming import attribute_name, class_name, snake_case
from .plan import (
	AttributeSpec,
	ChildSpec,
	ViewSpec,
	child_cardinalities,
	plan_views,
)
from .render import render_class, render_module


def generate_module(dtd: DTD, config: GeneratorConfig | None = None) -> str:
	"""Return the source of a module of view classes for ``dtd``."""

	config = config or GeneratorConfig()

	return render_module(plan_views(dtd, config), config)


__all__ = [
	"GeneratorConfig",
	"generate_module",

	"AttributeSpec",
	"ChildSpec",
	"ViewSpec",
	"child_cardinalities",
	"plan_views",

	"render_class",
	"render_module",

	"attribute_name",
	"class_name",
	"snake_case",
]
