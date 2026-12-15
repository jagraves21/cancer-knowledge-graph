# ckg_pubmed

The PubMed source. It reads PubMed's XML (bulk baseline and update files,
and E-utilities responses) and will build an all-papers Parquet table
and an RDF graph from it. Depends only on `ckg_utils` at runtime.

Native IDs are kept everywhere: PMID, MeSH descriptor, qualifier and
supplementary concept UIs, publication type UIs, grant IDs, DOI, PMC ID.

| Subpackage | What it provides |
|---|---|
| `ckg_pubmed.models` | View classes generated from the PubMed DTD (`pubmed_250101.py`), date base classes (`CompleteDateView`, `PartialDateView`, `DateTimeView`, `DateParts`), and `yn` for `Y`/`N` attributes. |
| `ckg_pubmed.parse` | `iter_records`, `iter_articles`, `iter_deleted_pmids` stream records from a path, bytes or stream (gzip or not); `read_article_set` parses a small document whole. |
| `ckg_pubmed.helpers` | `get_*` functions that turn a `PubmedArticle` into plain values and small dataclasses: PMID, title, journal, authors, MeSH headings, chemicals, grants, identifiers, dates. |

## Example

```python
from ckg_pubmed.helpers import get_mesh_headings, get_pmid, get_publication_year
from ckg_pubmed.parse import iter_articles

for article in iter_articles("pubmed26n0001.xml.gz"):
	pmid = get_pmid(article)
	year = get_publication_year(article)
	majors = [h.descriptor_ui for h in get_mesh_headings(article) if h.is_major]
```

`iter_articles` clears each record once you move to the next one, so
read what you need from it inside the loop.

## The DTD and the generated models

`dtd/pubmed_250101.dtd` is an unedited copy of NLM's DTD. The 2026 and
2027 baselines both use it. `src/ckg_pubmed/models/pubmed_250101.py` is
generated from it; do not edit it by hand. After changing the DTD or
`models/codegen.py`, regenerate it:

```bash
uv run sources/pubmed/scripts/generate_models.py \
	--dtd sources/pubmed/dtd/pubmed_250101.dtd \
	--out sources/pubmed/src/ckg_pubmed/models/pubmed_250101.py
```

A test fails if the committed module differs from the generator's
output. `ckg_dtd` is a development dependency only, used for this.

## Tests

```bash
uv run pytest sources/pubmed
```

`tests/ckg_pubmed/fixtures/` holds seven real records from the 2026
baseline and two synthetic files (a modern record and an update file
with a `DeleteCitation`). A test checks them against the DTD.
