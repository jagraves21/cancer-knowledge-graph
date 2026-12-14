# ckg_dtd

Parse Document Type Definitions (DTDs) into a Python model, and group
their elements for code generation. Generic: nothing here knows about a
specific data source. The PubMed source uses it to generate its model
classes from the PubMed DTD.

| Subpackage | What it provides |
|---|---|
| `ckg_dtd.model` | `DTD`, `Element`, `Attribute`, content models (`Sequence`, `Choice`, `MixedContent`, `Pcdata`, `EmptyContent`, `AnyContent`, `ElementReference`) and `Occurrence`. `DTD` tracks parent/child relationships and undeclared references. |
| `ckg_dtd.parser` | The abstract `Parser` interface (`parse_string`, `parse_file`) and `LxmlParser`, built on `lxml.etree.DTD`. New parsers go under `parser/implementations/`. |
| `ckg_dtd.grouping` | `ElementGrouper`, which applies an ordered list of `GroupingRule`s to a `DTD` and returns a `DisjointSetUnion` of element groups. Built-in rules live in `ckg_dtd.grouping.rules`. |
| `ckg_dtd.util` | `element_cardinalities()`: how many times each child may occur. |
| `ckg_dtd.exceptions` | `ModelError` and `DTDParserError` hierarchies. |

Parsers do not download anything. To parse a remote DTD, download it
first with `ckg_utils.download.download_file`, then call `parse_file`.

## Example

```python
from ckg_dtd import LxmlParser
from ckg_dtd.grouping import ElementGrouper, rules

dtd = LxmlParser().parse_file("pubmed_250101.dtd")

print(dtd["PubmedArticle"].children)

groups = ElementGrouper(
	rules.GroupSingleChildRule(),
).apply(dtd)
```

## Tests

```
uv run pytest libs/ckg_dtd
```

Tests live in `tests/ckg_dtd/`, mirroring `src/ckg_dtd/`, with an
`__init__.py` in every test directory. Test DTDs are in
`tests/ckg_dtd/fixtures/`.
