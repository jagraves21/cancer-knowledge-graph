# ckg_dtd

Parse Document Type Definitions (DTDs) into a Python model, and generate
lazy XML view classes from them. Generic: nothing here knows about a
specific data source. The PubMed source uses it to generate its model
classes from the PubMed DTD; PubTator's BioC format is also DTD-based.

| Subpackage | What it provides |
|---|---|
| `ckg_dtd.model` | `DTD`, `Element`, `Attribute`, content models (`Sequence`, `Choice`, `MixedContent`, `Pcdata`, `EmptyContent`, `AnyContent`, `ElementReference`) and `Occurrence`. `DTD` tracks parent/child relationships and undeclared references. |
| `ckg_dtd.parser` | The abstract `Parser` interface (`parse_string`, `parse_file`) and `LxmlParser`, built on `lxml.etree.DTD`. New parsers go under `parser/implementations/`. |
| `ckg_dtd.util` | `element_cardinalities()`: the effective cardinality (`1`, `?`, `*`, `+`) of each child in a content model, and `combine_cardinalities()`. |
| `ckg_dtd.codegen` | `generate_module(dtd, config)`: the source of one Python module with a view class per element, built on `ckg_utils.xml.view`. |
| `ckg_dtd.exceptions` | `ModelError` and `DTDParserError` hierarchies. |

Parsers do not download anything. To parse a remote DTD, download it
first with `ckg_utils.download.download_file`, then call `parse_file`.

## Generating view classes

```python
from pathlib import Path

from ckg_dtd import LxmlParser
from ckg_dtd.codegen import GeneratorConfig, generate_module

dtd = LxmlParser().parse_file("pubmed_250101.dtd")

config = GeneratorConfig(
	# Inline markup: no classes, but its text stays in the parent's .value
	ignored_elements=frozenset({"b", "i", "sup", "sub", "u", "math", "DispFormula"}),
	# Optional: custom base classes for specific elements
	base_classes={"PubDate": "PubMedDate"},
	imports=("from ckg_pubmed.models.dates import PubMedDate",),
	source_name="pubmed_250101.dtd",
)

Path("pubmed_250101.py").write_text(generate_module(dtd, config))
```

Each declared element becomes one class, sorted by name, in a single
module. Regenerating from the same DTD gives an identical file, so the
diff between two DTD versions shows exactly what changed. For each
element the generator picks a base class:

- `TextView` if it contains text (`#PCDATA` or mixed content), with `.value`
- `CollectionView` if its content is one repeated child, such as
  `AuthorList (Author+)`; it supports `len`, iteration and indexing
- `XmlView` otherwise, or the class named in `config.base_classes`

Children become `child(tag, cardinality)` descriptors and attributes
become `attribute(name, required=..., default=...)` descriptors, named in
`snake_case`. A generated class looks like this:

```python
class AuthorList(CollectionView):
	"""
	<!ELEMENT AuthorList (Author+)>
	<!ATTLIST AuthorList CompleteYN (Y | N) "Y">
	<!ATTLIST AuthorList Type (authors | editors) #IMPLIED>
	"""

	tag = "AuthorList"
	items = "author"

	author = child("Author", "+")

	complete_yn = attribute("CompleteYN", default="Y")
	type = attribute("Type")
```

## Tests

```
uv run pytest libs/ckg_dtd
```

Tests live in `tests/ckg_dtd/`, mirroring `src/ckg_dtd/`, with an
`__init__.py` in every test directory. `codegen/test_generate.py` runs
the whole pipeline: it generates views from the PubMed DTD and reads
every field of real articles in `fixtures/pubmed_articles.xml`.
