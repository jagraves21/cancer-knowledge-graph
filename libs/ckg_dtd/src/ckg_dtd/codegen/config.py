from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class GeneratorConfig:
	"""Settings for generating view classes from a DTD.

	Attributes:
		runtime_module: Module providing ``XmlView``, ``TextView``,
			``CollectionView``, ``child`` and ``attribute``.
		ignored_elements: Elements that get no class and no child
			attribute. Use this for inline markup such as ``i`` or
			``sup``, whose text is still part of the parent's ``value``.
		base_classes: Base class name to use for specific elements,
			instead of the automatically chosen one. The class must be
			made available by ``imports``.
		imports: Extra import lines added to the generated module, for
			example ``"from ckg_pubmed.models.dates import PubMedDate"``.
		source_name: Name of the DTD, written in the module header.
	"""

	runtime_module: str = "ckg_utils.xml.view"
	ignored_elements: frozenset[str] = frozenset()
	base_classes: Mapping[str, str] = field(default_factory=dict)
	imports: tuple[str, ...] = ()
	source_name: str | None = None
