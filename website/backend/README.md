# ckg_webapp

The webapp. It reads databases built from the sources' files, links them on their native IDs, and serves an API (FastAPI) and a website (plain HTML, CSS and JavaScript). It never builds data itself. Runtime dependencies: `duckdb`, `fastapi`, `pyyaml`, `uvicorn`.

```mermaid
flowchart LR
    A["Browser"] -->|HTTP| B["api/"]
    B --> C["services/"]
    C --> D["stores.Database"]
    D --> E["pubmed.duckdb"]
    D --> F["mesh.duckdb"]
    D --> G["reporter.duckdb"]
    D --> H["clinicaltrials.duckdb"]
    D --> I["chembl.duckdb"]
    D --> J["drugsfda.duckdb"]
    D --> K["pubtator3.duckdb"]
```

## Running it

[`docs/local-setup/`](../../docs/local-setup/) covers building the databases and running the website, on one server or on two. In short, from the repository root:

```bash
cp website/backend/examples/quick.toml \
	website/backend/webapp.toml
cp website/frontend/examples/one-server.js \
	website/frontend/config.js
uv run website/backend/scripts/serve.py \
	--config website/backend/webapp.toml \
	--frontend website/frontend
```

Then open <http://127.0.0.1:8080/>. The interactive API documentation is at `/docs`, and the machine-readable schema at `/openapi.json`.

| Option | Default | Meaning |
| --- | --- | --- |
| `--config` | required | The config file. |
| `--host` | `127.0.0.1` | Address to listen on. |
| `--port` | `8080` | Port to listen on. |
| `--frontend` | none | Website directory to serve at `/`. Without it only the API is served. |
| `--cors-origins` | none | Origins allowed to call the API from a page served elsewhere. Not needed when the website is served by the same server. |

## Config

A config file has one `[stores.<name>]` table per data store. [`examples/`](examples/) has a complete file for every combination of builds in [`docs/local-setup/`](../../docs/local-setup/). `quick.toml` is for the quick builds, and `full.toml` for the 10% PubMed sample with the full builds. The others are named for their builds. Copy one to `webapp.toml` (git-ignored). It needs editing only for paths the guides don't use.

```toml
[stores.pubmed]
kind = "duckdb"
path = "data/pubmed/build2026-quick/pubmed.duckdb"
```

- **`kind`** is `duckdb` for now. A SPARQL store such as Fuseki will be another kind with an `endpoint` instead of a `path`.
- **`path`** is relative to the directory the server is started from.
- **The name** is how services refer to the store. DuckDB stores are attached read-only to one connection under their names, so a query can join them: `pubmed.article_mesh` to `mesh.tree_numbers`, `reporter.project_publications` to `pubmed.articles` on `pmid`, or `clinicaltrials.trial_mesh` to `mesh.tree_numbers` on `ui`.
- **A missing or unreadable store** does not stop the server. It shows as unavailable in `/api/v1/status`, the server logs why, and routes that need it answer `503` with the reason.

## API

All routes live under `/api/v1`.

### `GET /api/v1/status`

Which stores are configured and whether each could be opened. Nothing else: not the file paths and not what the data was built from. Why a store is down is in the server's log, and in the `503` a route that needs it answers.

```bash
curl http://127.0.0.1:8080/api/v1/status
```

```json
{
  "stores": [
    {"name": "pubmed", "available": true},
    {"name": "mesh", "available": true},
    {"name": "reporter", "available": true},
    {"name": "clinicaltrials", "available": true},
    {"name": "drugsfda", "available": true},
    {"name": "chembl", "available": true},
    {"name": "pubtator3", "available": true}
  ]
}
```

Counts in the examples below are illustrative.

### `GET /api/v1/pubmed/terms`

Finds cancer terms: MeSH descriptors under C04 Neoplasms whose name contains `q`, case ignored. Names starting with `q` come first, then the most-studied. `papers` counts papers indexed with the term or a narrower one. An empty `q` lists the most-studied cancer terms.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `q` | empty | Text to find in term names (at most 100 characters). |
| `limit` | `20` | Most terms to return, 1 to 100. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/terms?q=lung&limit=2'
```

```json
{
  "query": "lung",
  "terms": [
    {"ui": "D008175", "name": "Lung Neoplasms",
     "tree_numbers": ["C04.588.894.797.520", "C08.381.540", "C08.785.520"], "papers": 23817},
    {"ui": "D055752", "name": "Small Cell Lung Carcinoma",
     "tree_numbers": ["C04.557.470.035.510.700", "..."], "papers": 1630}
  ]
}
```

### `GET /api/v1/pubmed/publications-per-year`

Papers per year for one or more MeSH descriptors, one series per term in request order.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI; repeat for several (at most 10). |
| `include_narrower` | `true` | Also count papers indexed with any descriptor below the term in the MeSH tree. |
| `major_only` | `false` | Count a paper only when the matching term is one of its major topics. |
| `start_year`, `end_year` | first and last year any term has a paper | Years to count. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/publications-per-year?term=D008175&term=D001943&start_year=2020&end_year=2022'
```

```json
{
  "start_year": 2020,
  "end_year": 2022,
  "include_narrower": true,
  "major_only": false,
  "series": [
    {"ui": "D008175", "name": "Lung Neoplasms", "total": 4821,
     "counts": [{"year": 2020, "papers": 1534}, {"year": 2021, "papers": 1660}, {"year": 2022, "papers": 1627}]},
    {"ui": "D001943", "name": "Breast Neoplasms", "total": 5310,
     "counts": [{"year": 2020, "papers": 1702}, {"year": 2021, "papers": 1811}, {"year": 2022, "papers": 1797}]}
  ]
}
```

- **Major topics** are the headings NLM's indexers mark as a paper's main subjects (`article_mesh.major`), as PubMed's `[majr]` search uses. With `major_only`, a paper that mentions a cancer only in passing is left out. With `include_narrower` as well, a major narrower term counts.
- **Narrower terms** follow PubMed's own MeSH explosion: every tree number of the term counts, so Lung Neoplasms includes what sits under it in C08 as well as C04. A paper with several matching terms counts once.
- **Every year in the range** gets a count, zeros included, so series line up for a chart. Papers without a year are left out.
- **Counts are what the PubMed database holds.** The API does not know whether that database was built from all of PubMed or a sample of it.

### `GET /api/v1/pubmed/papers-per-year`

Totals per year, for every term at once: the denominators for a term's share of all papers and of cancer papers. The website loads them once and divides on its side.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `major_only` | `false` | Count `indexed_papers` and `cancer_papers` by major topics only, to match terms counted with `major_only`. |
| `start_year`, `end_year` | first and last year in the database | Years to return. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/papers-per-year?start_year=2024&end_year=2025'
```

```json
{
  "start_year": 2024,
  "end_year": 2025,
  "major_only": false,
  "provisional_from": 2025,
  "counts": [
    {"year": 2024, "papers": 1712004, "indexed_papers": 1520331, "cancer_papers": 183400},
    {"year": 2025, "papers": 1698220, "indexed_papers": 1104870, "cancer_papers": 131205}
  ]
}
```

- **`papers`** counts every paper with that year. **`indexed_papers`** counts those indexed with at least one MeSH descriptor: a paper with no MeSH terms yet cannot count for any term, so shares are taken of these. **`cancer_papers`** counts papers indexed with a term under C04 Neoplasms or anything below one of its tree numbers, the same explosion a term's own count uses, so a cancer term never outnumbers it.
- **`provisional_from`** is the first of the newest two years in the database, whatever range is asked for. Many of their papers are not indexed yet, so their counts will still rise.
- **With `major_only`**, `indexed_papers` counts papers with at least one major topic and `cancer_papers` those with a major cancer topic, so a term counted by major topics still never outnumbers them. `papers` is the same either way.
- **Computed once.** The totals depend only on the stores, which are read-only, so the server computes them on the first request for each `major_only` value and keeps them (`Database.memo`).

### `GET /api/v1/pubmed/subterm-counts`

A term's papers per year, broken down by its direct subterms in the MeSH tree, for the Breakdown page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term to break down. |
| `major_only` | `false` | Count papers only through headings that are major topics. |
| `start_year`, `end_year` | first and last year the term has a paper | Years to count. |
| `limit` | `7` | Most subterms listed one by one, 1 to 20; the rest are grouped into `other`. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/subterm-counts?term=D013899&start_year=2020&end_year=2020'
```

```json
{
  "term": {"ui": "D013899", "name": "Thoracic Neoplasms"},
  "ancestors": [{"ui": "D009369", "name": "Neoplasms"}, {"ui": "D009371", "name": "Neoplasms by Site"}],
  "start_year": 2020, "end_year": 2020, "major_only": false,
  "subterm_count": 2, "total": 2,
  "counts": [{"year": 2020, "papers": 2}],
  "unspecified": {"ui": null, "name": "Unspecified", "has_subterms": false, "total": 0, "fractional_total": 0.0,
                  "counts": [{"year": 2020, "papers": 0, "fractional": 0.0}]},
  "subterms": [
    {"ui": "D012142", "name": "Respiratory Tract Neoplasms", "has_subterms": true, "total": 2, "fractional_total": 1.5,
     "counts": [{"year": 2020, "papers": 2, "fractional": 1.5}]},
    {"ui": "D006338", "name": "Heart Neoplasms", "has_subterms": false, "total": 1, "fractional_total": 0.5,
     "counts": [{"year": 2020, "papers": 1, "fractional": 0.5}]}
  ],
  "other": null,
  "overlap": {"in_subterms": 2, "in_several": 1}
}
```

- **The branch.** The term counts every paper indexed with it or with anything below one of its tree numbers, as elsewhere. Each subterm counts its papers at or below it **within that branch**, so a subterm that also sits elsewhere in MeSH can count fewer papers here than on its own.
- **Two counts per year.** `papers` is full counting: a paper counts once in every subterm it falls in, so subterms add up to more than the term. `fractional` splits a paper in k subterms 1/k to each, so the subterms, `other`, and `unspecified` add up exactly to `counts`.
- **`unspecified`** is the papers in the branch but in none of its subterms: indexed with the term itself only. **`overlap`** says how many papers in the subterms fall in more than one.
- **`ancestors`** is the path from the top of the tree, following the term's first tree number under C04, for the breadcrumb. **`has_subterms`** says whether a subterm can be broken down in turn.
- **Subterms** are listed with the most papers first (full counting), up to `limit`; `other` groups the rest, counting a paper in several of them once.

### `GET /api/v1/pubmed/publication-types-per-year`

A term's papers per year by kind of research, from MeSH publication types, for the evidence pipeline on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term. |
| `include_narrower` | `true` | Also count papers indexed with narrower terms. |
| `major_only` | `false` | Count papers only through headings that are major topics. |
| `start_year`, `end_year` | first and last year the term has a paper | Years to count. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/publication-types-per-year?term=D008175&start_year=2020&end_year=2020'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "start_year": 2020, "end_year": 2020, "include_narrower": true, "major_only": false,
  "total": 2, "counts": [{"year": 2020, "papers": 2}],
  "groups": [
    {"id": "meta-analyses", "name": "Meta-analyses and systematic reviews",
     "types": ["Meta-Analysis", "Network Meta-Analysis", "Systematic Review"], "total": 0,
     "counts": [{"year": 2020, "papers": 0}]},
    {"id": "phase-3", "name": "Phase III Trials", "types": ["Clinical Trial, Phase III"], "total": 1,
     "counts": [{"year": 2020, "papers": 1}]},
    {"id": "other", "name": "Other papers", "types": [], "total": 1, "counts": [{"year": 2020, "papers": 1}]}
  ]
}
```

(Shortened: every response lists all ten groups.)

- **Groups, in priority order:** meta-analyses and systematic reviews, phase IV, III, II, and I trials, other randomized controlled trials, other clinical trials, reviews, case reports, and other papers. A paper with several types counts once, in the first group it belongs to, so a randomized phase III trial is a phase III trial. The groups never overlap and add up to `counts`.
- **`other`** is the papers with none of the grouped types, mostly original research (Journal Article).
- **Defined by name.** `services/evidence.py` names the publication types; their UIs come from `mesh.descriptors` at query time, so no UI is hard-coded and the join to `articles.publication_types` is on native UIs.

### `GET /api/v1/pubmed/term-growth`

Every cancer term's papers in an earlier and a recent period, and how they changed, for Rising and Falling on the Landscape page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `earlier`, `recent` | the newest five years that are not provisional, and the five before | Periods to compare, as `YYYY-YYYY`. |
| `major_only` | `false` | Count papers only through headings that are major topics, for the terms and for all cancer papers. |
| `min_papers` | `100` | Fewest papers, both periods together, for a term to be listed. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/term-growth?earlier=2014-2018&recent=2019-2023'
```

```json
{
  "earlier": {"start_year": 2014, "end_year": 2018, "papers": 160210, "per_year": 32042.0},
  "recent": {"start_year": 2019, "end_year": 2023, "papers": 191400, "per_year": 38280.0},
  "growth": 0.194682, "major_only": false, "min_papers": 100, "provisional_from": 2025, "excluded": 412,
  "terms": [
    {"ui": "D000077192", "name": "Adenocarcinoma of Lung", "tree_numbers": ["C04.557.470.035.100"],
     "earlier": {"start_year": 2014, "end_year": 2018, "papers": 610, "per_year": 122.0},
     "recent": {"start_year": 2019, "end_year": 2023, "papers": 1405, "per_year": 281.0},
     "growth": 1.303279, "share_growth": 0.928215}
  ]
}
```

(Shortened: every listed term is in `terms`.)

- **Two measures of growth.** `growth` is the change in average papers a year, so it includes PubMed's own growth. `share_growth` is the change in the term's share of cancer papers: 0 for a term that keeps pace with cancer research as a whole. Terms come fastest gain in share first.
- **Every term under C04**, counting narrower terms as Trends does. Neoplasms itself is left out: its papers are all cancer papers, the baseline. A term needs papers in both periods and `min_papers` in the two together; `excluded` counts the rest.
- **`tree_numbers`** are the term's tree numbers under C04, so the cancer map can place it in the tree; a term can sit in more than one place.
- **Computed once.** Papers per year for every cancer term are counted on the first request for each `major_only` value and kept (`Database.memo`), so other periods are sums over years with no new query.

### `GET /api/v1/pubmed/co-topics`

The drugs or techniques studied with a term, for Drugs and Techniques on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term. |
| `branch` | `D` | `D` for Chemicals and Drugs, `E` for Analytical, Diagnostic and Therapeutic Techniques, and Equipment. |
| `include_narrower` | `true` | Also count papers indexed with narrower terms. |
| `major_only` | `false` | Match the term only when it is a major topic of the paper. |
| `start_year`, `end_year` | first and last year the term has a paper | Years to count. |
| `limit` | `20` | Most co-topics to return, 1 to 50. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/co-topics?term=D008175&start_year=2020&end_year=2020&limit=1'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "branch": "D", "branch_name": "Chemicals and Drugs",
  "start_year": 2020, "end_year": 2020, "include_narrower": true, "major_only": false,
  "total": 2, "with_topic": 2,
  "counts": [{"year": 2020, "papers": 2}],
  "topics": [{"ui": "D002945", "name": "Cisplatin", "total": 2, "counts": [{"year": 2020, "papers": 2}]}]
}
```

- **A co-topic** is a descriptor with a tree number in the branch, indexed on the same paper as the term. It counts as indexed, on any of the paper's headings, without rolling up to broader descriptors, so Cisplatin and Platinum Compounds are separate. Topics come with the most papers first.
- **`counts`** is the term's papers per year, the base for shares; **`with_topic`** is how many of them have any descriptor from the branch.
- **The term** is matched as on Trends: narrower terms unless `include_narrower` is false, and only as a major topic with `major_only`. `major_only` does not apply to the co-topics.

### `GET /api/v1/pubmed/funding`

A term's papers that list a grant, and its funders, per year, for Funding on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term. |
| `by` | `agency` | Group funders by `agency`, as PubMed records it, or by the agency's `country`. |
| `include_narrower` | `true` | Also count papers indexed with narrower terms. |
| `major_only` | `false` | Match the term only when it is a major topic of the paper. |
| `start_year`, `end_year` | first and last year the term has a paper | Years to count. |
| `limit` | `8` | Most funders to return, 1 to 20. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/funding?term=D008175&start_year=2020&end_year=2020&limit=1'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "by": "agency", "start_year": 2020, "end_year": 2020, "include_narrower": true, "major_only": false,
  "total": 2, "with_grant": 2,
  "counts": [{"year": 2020, "papers": 2, "with_grant": 2}],
  "funders": [{"name": "NCI NIH HHS", "total": 1, "counts": [{"year": 2020, "papers": 1}]}],
  "other_funders": 2
}
```

- **`with_grant`** counts the term's papers that list at least one grant in `articles.grants`.
- **Funders** come with the most papers first. A paper listing several funders counts for each, and a funder counts a paper once however many of its grants the paper lists. `other_funders` says how many funders are not listed.
- **Incomplete data.** PubMed has recorded NIH grants for decades, but most other funders only when a journal deposits them, so NIH agencies and the United States look bigger than they are, and `with_grant` is a lower bound. The website says so beside the chart.

### `GET /api/v1/pubmed/tree/children`

One place in the MeSH tree and the places directly under it, for the Tree page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `parent` | `C04` | A tree number, such as `C04.588.894`. Any branch works, not only C04. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/tree/children?parent=C04.588.894'
```

```json
{
  "parent": {"tree_number": "C04.588.894", "ui": "D013899", "name": "Thoracic Neoplasms"},
  "ancestors": [
    {"tree_number": "C04", "ui": "D009369", "name": "Neoplasms"},
    {"tree_number": "C04.588", "ui": "D009371", "name": "Neoplasms by Site"}
  ],
  "children": [
    {"tree_number": "C04.588.894.309", "ui": "D006338", "name": "Heart Neoplasms",
     "child_count": 0, "papers": 572, "tree_numbers": ["C04.588.894.309"]}
  ]
}
```

(Shortened: every child is listed.)

- **`ancestors`** run from the top of the branch down to the parent's parent, for a breadcrumb.
- **`child_count`** is how many places sit directly under each child, so the page knows which can be expanded.
- **`papers`** counts every paper indexed with the term or anything below any of its tree numbers, over all years, as Trends counts. A term has the same count in every place it sits, and children's counts can add up to more or less than the parent's.
- **`tree_numbers`** are all of the child's places, in every branch, so the page can offer the others.
- **Errors.** `422` when `parent` is not a tree number (a letter, two digits, then groups of three digits); `404` when no descriptor has it.
- **Computed once** per parent and kept (`Database.memo`).

### `GET /api/v1/pubmed/tree/branch`

One place in the MeSH tree and the places under it, several levels at once, for the radial tree on the Tree page.

| Parameter | Default | Meaning |
|---|---|---|
| `root` | `C04` | A tree number, such as `C04.588.894`. Any branch works, not only C04. |
| `limit` | `150` | The most places to list, up to 500. |

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/tree/branch?root=C04.588.274.476.411'
```

```json
{
  "root": {"tree_number": "C04.588.274.476.411", "ui": "D007414", "name": "Intestinal Neoplasms", "child_count": 5, "papers": 5319, "tree_numbers": ["C04.588.274.476.411", "..."]},
  "ancestors": [{"tree_number": "C04", "ui": "D009369", "name": "Neoplasms"}, "..."],
  "levels": 4,
  "total_levels": 4,
  "total": 15,
  "places": [
    {"tree_number": "C04.588.274.476.411.184", "ui": "D002430", "name": "Cecal Neoplasms", "child_count": 1, "papers": 75, "tree_numbers": ["C04.588.274.476.411.184", "..."]},
    {"tree_number": "C04.588.274.476.411.184.290", "ui": "D001063", "name": "Appendiceal Neoplasms", "child_count": 0, "papers": 62, "tree_numbers": ["C04.588.274.476.411.184.290", "..."]}
  ]
}
```

(Shortened: every place is listed.)

- **Whole levels.** `places` has as many whole levels under the root as `limit` allows, and always the first, even when it is longer. `levels` is how many it has, `total_levels` how many there are, and `total` how many places sit under the root on all of them.
- **A flat list**, in tree number order. A place's parent is its tree number without the last group.
- **`papers`**, `child_count`, `tree_numbers`, `ancestors`, and the errors are the same as for `tree/children`.
- **Computed once** per root and limit and kept (`Database.memo`).

### `GET /api/v1/pubmed/tree/locations`

Every place a term sits in the MeSH tree, with the places above each one.

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/tree/locations?term=D008175'
```

```json
{
  "ui": "D008175", "name": "Lung Neoplasms",
  "locations": [
    {"tree_number": "C04.588.894.797.520", "ancestors": [
      {"tree_number": "C04", "ui": "D009369", "name": "Neoplasms"},
      {"tree_number": "C04.588", "ui": "D009371", "name": "Neoplasms by Site"},
      {"tree_number": "C04.588.894", "ui": "D013899", "name": "Thoracic Neoplasms"},
      {"tree_number": "C04.588.894.797", "ui": "D012142", "name": "Respiratory Tract Neoplasms"}]},
    {"tree_number": "C08.381.540", "ancestors": [
      {"tree_number": "C08", "ui": "D012140", "name": "Respiratory Tract Diseases"},
      {"tree_number": "C08.381", "ui": "D008171", "name": "Lung Diseases"}]}
  ]
}
```

- **Every branch**, not only C04, in tree number order. A term with no tree numbers has an empty `locations`. `404` when `term` is not a descriptor.

### `GET /api/v1/pubmed/terms-added`

The year each cancer term was added to MeSH, for the website's warnings about new terms.

```bash
curl 'http://127.0.0.1:8080/api/v1/pubmed/terms-added'
```

```json
{
  "terms": [
    {"ui": "D000077192", "name": "Adenocarcinoma of Lung", "year": 2019, "oldest_narrower": 1994},
    {"ui": "D064726", "name": "Triple Negative Breast Neoplasms", "year": 2014, "oldest_narrower": null}
  ]
}
```

- **`oldest_narrower`** is the year the first of the term's narrower terms was added. When it is earlier than `year`, papers on the narrower terms still count for the years before the term was added.
- **Needs only the `mesh` store**, with the `year_introduced` column. A store built before that column was added gets a `503` that says to build MeSH again.

### `GET /api/v1/reporter/dollars-per-year`

NIH's dollars and awards per fiscal year, and the institutes that paid the most, from the RePORTER store. The denominators for a term's share of NIH's money, as `papers-per-year` is for papers.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `start_year`, `end_year` | first and last fiscal year in the database | Fiscal years to sum. |
| `limit` | `8` | Most institutes to return, 1 to 30. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/dollars-per-year?start_year=2020&end_year=2021&limit=1'
```

```json
{
  "start_year": 2020, "end_year": 2021, "total": 2100,
  "dollars": [{"fiscal_year": 2020, "dollars": 1600, "awards": 2}, {"fiscal_year": 2021, "dollars": 500, "awards": 1}],
  "institutes": [{"name": "NCI", "total": 1200,
                  "dollars": [{"fiscal_year": 2020, "dollars": 1200}, {"fiscal_year": 2021, "dollars": 0}]}],
  "other_institutes": 2
}
```

- **Fiscal years** run from October to September: FY2024 began in October 2023.
- **Each dollar counts once.** The parts of a center grant (rows with a `subproject_id`) are left out, since their parent's `total_cost` and `funding_ics` already include them. `dollars` sums `total_cost`, and `awards` counts the awards left.
- **Institutes** are by acronym, such as `NCI`, as the RePORTER build names them. An award several institutes pay for counts each one's share for it, so the institutes add up to the year's dollars, give or take a few awards NIH lists without their shares.

### `GET /api/v1/reporter/cancer-categories`

NIH's dollars in its own cancer spending categories, such as Cancer, Lung Cancer, and Pediatric Cancer, over a span of fiscal years, from the RePORTER store. These are NIH's numbers, not traced through papers, to set beside `term-dollars`.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `start_year`, `end_year` | the five newest fiscal years with dollars | Fiscal years to sum. Give both or neither. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/cancer-categories?start_year=2020&end_year=2024'
```

```json
{
  "start_year": 2020, "end_year": 2024,
  "categories": [
    {"name": "Cancer", "names": ["Cancer", "Cancer**"], "ui": "D009369", "first_year": 2008, "dollars": 2200, "awards": 2},
    {"name": "Colorectal Cancer", "names": ["Colorectal Cancer", "Colo-Rectal Cancer"], "ui": "D015179", "first_year": 2021, "dollars": 1200, "awards": 1}
  ]
}
```

- **Categories** come from NIH's RCDC system, which tags each award with its spending categories from the award's text, from FY2008 on. The cancer ones are listed in `services/categories.py`, each with every name NIH has used for it (Colo-Rectal Cancer became Colorectal Cancer in FY2024) and the MeSH term it matches in `ui`, or null when none does, as for Cancer Genomics.
- **Dollars** sum `total_cost` for the awards with the category, each award in full, so the categories overlap and add up to more than Cancer. As in `dollars-per-year`, the parts of center grants are left out. `awards` counts projects with dollars in the span.
- **`first_year`** is the first fiscal year any award has the category, so a category that began inside the span can be told apart. Categories with no dollars in the span are left out, and the rest come most dollars first.

### `GET /api/v1/reporter/term-dollars`

NIH's dollars for a cancer term per fiscal year, traced through the papers projects list, for NIH Dollars on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term. |
| `include_narrower` | `true` | Also count the term's narrower terms. |
| `major_only` | `false` | Take only a paper's major topics as its cancer terms. |
| `start_year`, `end_year` | first and last fiscal year the term has dollars | Fiscal years to sum. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/term-dollars?term=D008175&start_year=2020&end_year=2021'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "start_year": 2020, "end_year": 2021, "include_narrower": true, "major_only": false,
  "total": 1950, "papers": 2, "projects": 2,
  "dollars": [{"fiscal_year": 2020, "dollars": 950, "projects": 2}, {"fiscal_year": 2021, "dollars": 1000, "projects": 1}]
}
```

- **Through papers.** A project has no MeSH terms, so in each fiscal year its dollars (`total_cost`, without subprojects) are shared equally among all the papers it lists that are in the PubMed store, whatever their year. Each paper's share is split equally among its cancer terms: descriptors under C04, or below a tree number of one, the same explosion `cancer_papers` uses. The term gets the part on itself, and with `include_narrower` the part on the terms below it.
- **It adds up.** A dollar goes to one cancer term per paper, so terms that do not overlap in the tree add up, and a term never gets more than its broader term. Papers with no cancer terms take their share away from every cancer term, as they should: a grant mostly about heart disease gives little to cancer. A term outside the cancer tree gets nothing.
- **With `major_only`**, a paper's cancer terms are only its major topics, for the term and for the split.
- **Projects without papers** add nothing, so the newest fiscal years, whose projects have published little yet, are lower than they will be. `papers` counts the term's papers that some project lists, and `projects` the projects with dollars for the term in the range.
- **The cancer descriptors** depend only on the MeSH store, so the server works them out once (`Database.memo`).

### `GET /api/v1/reporter/term-dollars-by`

A cancer term's NIH dollars per fiscal year, traced through papers as `term-dollars` does, split into groups, for the Split by choice of NIH Dollars on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term. |
| `by` | required | `institute`, `kind`, `activity`, or `award`. |
| `include_narrower` | `true` | Also count the term's narrower terms. |
| `major_only` | `false` | Take only a paper's major topics as its cancer terms. |
| `start_year`, `end_year` | first and last fiscal year the term has dollars | Fiscal years to sum. |
| `limit` | `8` | Most institutes or activity codes to return, up to 30. Kinds and award types are always all returned. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/term-dollars-by?term=D008175&by=institute&start_year=2020&end_year=2021'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"}, "by": "institute",
  "start_year": 2020, "end_year": 2021, "include_narrower": true, "major_only": false,
  "total": 1950,
  "groups": [
    {"key": "NCI", "name": "NCI", "total": 1250, "dollars": [{"fiscal_year": 2020, "dollars": 500}, {"fiscal_year": 2021, "dollars": 750}]},
    {"key": "NHLBI", "name": "NHLBI", "total": 300, "dollars": [{"fiscal_year": 2020, "dollars": 300}, {"fiscal_year": 2021, "dollars": 0}]},
    {"key": "NIEHS", "name": "NIEHS", "total": 250, "dollars": [{"fiscal_year": 2020, "dollars": 0}, {"fiscal_year": 2021, "dollars": 250}]}
  ],
  "other_total": 150, "other_dollars": [{"fiscal_year": 2020, "dollars": 150}, {"fiscal_year": 2021, "dollars": 0}], "other_groups": 0
}
```

- **The same dollars.** Each project's part for the term is the same as in `term-dollars`, and `total` matches it. The groups and `other_dollars` add up to the term's dollars each year, give or take a dollar of rounding.
- **`institute`** splits each award by the shares its institutes paid (`funding_ics`), the `limit` that paid the most first. Any part of an award with no institute recorded stays in `other_dollars`.
- **`kind`** groups activity codes: research projects (R and DP codes), centers and program projects (P), cooperative agreements (U), small business (R41 to R44, U43, U44, and SB1), training and careers (T, F, K, and D), intramural research (Z), contracts (N and Y), and other. RePORTER's own `funding_mechanism` is empty before FY2006, so the codes are used instead.
- **`activity`** gives the codes themselves, such as R01, P30, or U10, the `limit` with the most dollars first.
- **`award`** splits by application type: new awards (1), renewals (2), continuing years (5), and supplements and other changes (3, 4, 6 to 9, and none).
- **Groups past `limit`** go into `other_dollars`, and `other_groups` counts them.

### `GET /api/v1/reporter/cancer-term-dollars`

Every cancer term's NIH dollars over a span of years, and its papers, for Dollars and Papers on the Landscape page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `start_year`, `end_year` | `term-growth`'s default recent period | Fiscal years of dollars, and calendar years of papers. Give both or neither. |
| `include_centers` | `false` | Count center grants (P30 and P50) too. |
| `major_only` | `false` | Take only a paper's major topics as its cancer terms. |
| `min_papers` | `20` | The fewest papers a term needs to be listed. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/cancer-term-dollars?start_year=2020&end_year=2022&min_papers=2'
```

```json
{
  "start_year": 2020, "end_year": 2022, "include_centers": false, "major_only": false, "min_papers": 2,
  "all_cancer": {"ui": "D009369", "name": "Neoplasms", "tree_numbers": ["C04"], "dollars": 3450, "papers": 2, "paper_share": 2.0},
  "terms": [
    {"ui": "D009371", "name": "Neoplasms by Site", "tree_numbers": ["C04.588"], "dollars": 3450, "papers": 2, "paper_share": 2.0},
    {"ui": "D008175", "name": "Lung Neoplasms", "tree_numbers": ["C04.588.894.797.520"], "dollars": 2250, "papers": 2, "paper_share": 2.0}
  ],
  "excluded": 2
}
```

- **Dollars** are traced through papers as in `term-dollars`, narrower terms included, and summed over the years: with `include_centers`, a term's dollars match `term-dollars`' total for the same years.
- **Papers** are the term's papers, at or below it, published in those years that a counted project with dollars in them lists. `paper_share` counts each one by the part of it on the term, as its dollars do: a paper on lung and breast cancer is half Lung Neoplasms'. Papers per $1M is `paper_share` over `dollars` in millions, so a term is not favored for sharing its papers with other terms, and `all_cancer` (Neoplasms) gives the rate for cancer research as a whole.
- **Center grants** (P30 and P50) count for neither unless `include_centers` is set: one cancer center grant lists over 30,000 papers, which would swamp papers per $1M.
- **Terms** are those under C04, as on the Landscape page's other charts, most dollars first; terms with dollars but fewer than `min_papers` papers are counted in `excluded`.

### `GET /api/v1/reporter/term-recipients`

Who and where a cancer term's NIH dollars went, traced through papers as `term-dollars` does, for Where NIH's Dollars Go on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI of the term. |
| `by` | required | `organization`, `state`, `country`, or `investigator`. |
| `include_narrower` | `true` | Also count the term's narrower terms. |
| `major_only` | `false` | Take only a paper's major topics as its cancer terms. |
| `start_year`, `end_year` | first and last fiscal year the term has dollars | Fiscal years to sum. |
| `limit` | `20` | Most organizations, countries, or investigators to return, up to 100. States are always all returned. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/term-recipients?term=D008175&by=state&start_year=2020&end_year=2021'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"}, "by": "state",
  "start_year": 2020, "end_year": 2021, "include_narrower": true, "major_only": false,
  "total": 294325594,
  "recipients": [
    {"key": "MA", "name": "Massachusetts", "dollars": 44329253, "projects": 76, "city": null, "state": null, "country": null, "organization": null},
    {"key": "TX", "name": "Texas", "dollars": 33472554, "projects": 54, "city": null, "state": null, "country": null, "organization": null}
  ],
  "other_total": 0, "other_recipients": 0, "unknown_total": 17636937, "abroad_total": 1345026
}
```

- **Organizations** are told apart by NIH's ID for them (`org_ipf_code`), since names change over the years (MD Anderson's did in FY2006), and shown with their most recent name among the term's awards, with the city, state, and country of their latest one. NIH recorded the ID from FY2006, so an older award takes the ID most often recorded with its organization's name, then its project's latest ID, and only then its name (the key is then `name:` and the name).
- **States** are USPS codes, DC and the territories (such as PR and GU) included, for US awards. NIH's own labs (activity codes starting with Z) have no state in ExPORTER, so their dollars are in `unknown_total`; awards outside the US are in `abroad_total`.
- **Countries** are the receiving organization's; NIH's own labs, which have none recorded, count as the United States.
- **Investigators** are the awards' principal investigators by NIH profile ID, with their most recent name and the organization of their latest award for the term. An award with several PIs shares its dollars among them equally; awards listing none are in `unknown_total`.
- The recipients, `other_total` (those past `limit`), `unknown_total`, and `abroad_total` add up to `total`, give or take rounding.

### `GET /api/v1/reporter/term-investigators`

How many principal investigators lead a cancer term's NIH awards each fiscal year, and how many of them lead an NIH award for the first time, for Investigators per Fiscal Year on the Profile page. It takes `term`, `include_narrower`, `major_only`, `start_year`, and `end_year`, as `term-recipients` does.

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/term-investigators?term=D008175&start_year=2020&end_year=2021'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "start_year": 2020, "end_year": 2021, "include_narrower": true, "major_only": false,
  "investigators": 915, "new_from": 1990,
  "years": [
    {"fiscal_year": 2020, "investigators": 810, "new_investigators": 37},
    {"fiscal_year": 2021, "investigators": 784, "new_investigators": 31}
  ]
}
```

- An investigator counts in a year when an award with dollars for the term that year lists them, so, as with the dollars, the newest years show fewer than they will.
- A new investigator leads an NIH award, for any term, for the first time that year. Before `new_from`, five years after the store's first fiscal year, a PI's first year in the store is often not their first award, so those years have `null`.

### `GET /api/v1/reporter/term-papers`

A term's papers that NIH projects list in RePORTER, newest first, one page at a time, each with the projects that list it. This is the article list on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | (required) | MeSH descriptor UI. |
| `include_narrower` | `true` | Also count papers with the term's narrower terms. |
| `major_only` | `false` | Count a paper only when the term is a major topic. |
| `start_year`, `end_year` | none | Publication years to list; papers with no year are left out when either is given. |
| `limit` | `25` | Papers per page, 1 to 100. |
| `offset` | `0` | Papers to skip, for the next page. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/term-papers?term=D008175&limit=1'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "include_narrower": true, "major_only": false, "start_year": null, "end_year": null,
  "total": 3, "offset": 0,
  "papers": [
    {"pmid": 3, "year": 2020, "journal": "J",
     "grants": [{"core_project_num": "R21CA000009", "title": null, "activity": null, "institute": null,
                 "organization": null, "first_year": null, "last_year": null, "dollars": 0}]}
  ]
}
```

- **Papers** are the term's papers, as on the other pages, that some project in `project_publications` lists, newest first and then by PMID. `total` counts them all; `offset` and `limit` page through them. PubMed's store has no titles, so a paper comes with its PMID, year, and journal.
- **Grants** are the projects that list the paper, most dollars first. Title, activity code, and organization come from the project's newest fiscal year; `institute` is the one that paid the most for it, by acronym, from `funding_ics` (on a tie, the first by acronym); `dollars`, `first_year`, and `last_year` cover every fiscal year in the store with dollars, leaving out the parts of center grants as `dollars-per-year` does. A project RePORTER links but the store does not hold comes with its number only.

### `GET /api/v1/reporter/projects/{core_project_num}`

One NIH project by core project number, such as `R01CA288849`: what it is, its dollars per fiscal year, and a page of its papers. This is the grant panel on the Profile page, with the project's trials from the next route.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `core_project_num` | (required, in the path) | The project's core number; letters and digits, any case. |
| `limit` | `25` | Papers per page, 1 to 100. |
| `offset` | `0` | Papers to skip, for the next page. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/projects/R01CA000001?limit=1'
```

```json
{
  "core_project_num": "R01CA000001", "application_id": 2, "title": "Lung title", "activity": "R01",
  "institute": "NATIONAL CANCER INSTITUTE", "organization": "UNIV B", "city": "BOSTON", "state": "MA",
  "country": "UNITED STATES", "investigators": ["ONE, A", "TWO, B"],
  "project_start": "2019-07-01", "project_end": "2024-06-30", "total": 3000,
  "years": [{"fiscal_year": 2020, "dollars": 1000, "award": "1R01CA000001-01"},
            {"fiscal_year": 2021, "dollars": 0, "award": null},
            {"fiscal_year": 2022, "dollars": 2000, "award": "5R01CA000001-03"}],
  "papers_total": 4, "papers_in_pubmed": 3, "offset": 0,
  "papers": [{"pmid": 4, "year": 2022, "journal": "J", "in_pubmed": true}]
}
```

- **What it is**: title, activity code, administering institute (by full name), organization and its place, principal investigators, and project dates, all from the project's newest fiscal year. `application_id` is the newest award's, for RePORTER's project page (`https://reporter.nih.gov/project-details/<application_id>`).
- **Dollars** per fiscal year from the first to the last, gaps as zero, leaving out the parts of center grants as `dollars-per-year` does; `award` is that year's full project number.
- **Papers** are those `project_publications` lists, newest first, with year and journal from the PubMed store; papers the store does not have come last, with `in_pubmed` false. A project with papers but no awards still answers, with empty years.
- **`404`** when the store has neither awards nor papers for the number. Needs the pubmed and reporter stores.

### `GET /api/v1/reporter/projects/{core_project_num}/trials`

The clinical trials tied to one NIH project, latest start first, for the grant panel on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `core_project_num` | (required, in the path) | The project's core number; letters and digits, any case. |
| `limit` | `25` | Trials per page, 1 to 100. |
| `offset` | `0` | Trials to skip, for the next page. |

```bash
curl 'http://127.0.0.1:8080/api/v1/reporter/projects/P30CA016672/trials?limit=1&offset=1'
```

```json
{
  "core_project_num": "P30CA016672", "total": 730, "other_studies": 45, "offset": 1,
  "trials": [
    {"nct_id": "NCT07937696", "title": "A Vaccine (Nous-209) for the Reduction of Colorectal Lesion Size in Patients With Lynch Syndrome",
     "phase": "Phase 2", "status": "Not Yet Recruiting", "start": {"date": "2027-04-27", "estimated": true},
     "in_clinicaltrials": true, "listed_by_sponsor": true, "listed_by_reporter": true}
  ]
}
```

- **Two sources.** `listed_by_sponsor` is true when the trial's sponsor lists the project's number on ClinicalTrials.gov (`trial_grants`), and `listed_by_reporter` when NIH ties the trial to the project in RePORTER (`clinical_studies`). Each has links the other lacks. A trial in both is listed once, even when RePORTER has it under an older ID.
- **Trials only**, on any disease. Observational studies and expanded access programs tied to the project are counted in `other_studies` and left out of the list. Trials due to start later are included, and those with no known start come last.
- **Other stores.** The route needs only `reporter`. Without `clinicaltrials`, the list has only RePORTER's studies, of every type, with no phase or start. A trial the `clinicaltrials` store does not have keeps RePORTER's title and status, with `in_clinicaltrials` false.
- **No trials** gives an empty list, whether or not the store has the project.

### `GET /api/v1/clinicaltrials/trials-per-year`

Clinical trials started per year for one or more MeSH descriptors, one series per term in request order, from the ClinicalTrials.gov store.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI; repeat for several (at most 10). |
| `include_narrower` | `true` | Also count trials of any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | first and last year any term has a trial | Years to count. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/trials-per-year?term=D008175&start_year=2020&end_year=2021'
```

```json
{
  "start_year": 2020, "end_year": 2021, "include_narrower": true, "provisional_from": 2025,
  "series": [{"ui": "D008175", "name": "Lung Neoplasms", "total": 1010,
              "counts": [{"year": 2020, "trials": 480}, {"year": 2021, "trials": 530}]}],
  "cancer_trials": [{"year": 2020, "trials": 4000}, {"year": 2021, "trials": 4600}]
}
```

- **Interventional studies only:** those that test something on people. Observational studies and expanded access programs are left out.
- **A trial's terms** are the MeSH terms the site matched to its conditions, exploded as a paper's are, and a trial with several matching terms counts once. A trial whose conditions have no MeSH term counts for no term. Trials have no major topics, so there is no `major_only`.
- **The year** is the one the trial started. Trials with no start date, or due to start after the day of the data (the newest `last_updated`), are left out.
- **`cancer_trials`** counts the trials of any cancer term over the same years, for a term's share of cancer trials. Like `cancer_papers`, it covers everything below a cancer term's tree numbers in any branch, so a term never outnumbers it.
- **`provisional_from`** is the first of the newest two years of the data, whatever range is asked for. Many trials are registered after they start, so those counts will still rise.

### `GET /api/v1/clinicaltrials/cancer-term-trials`

Every cancer term's papers and trials over a span of years, for Trials and Papers on the Landscape page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `start_year`, `end_year` | `term-growth`'s default recent period | Years of papers and of trial starts. Give both or neither. |
| `min_papers` | `100` | The fewest papers a term needs to be listed. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/cancer-term-trials?start_year=2019&end_year=2022&min_papers=2'
```

```json
{
  "start_year": 2019, "end_year": 2022, "min_papers": 2, "provisional_from": 2025, "papers": 4, "trials": 4,
  "terms": [
    {"ui": "D008175", "name": "Lung Neoplasms", "tree_numbers": ["C04.588.894.797.520"], "papers": 3, "trials": 3},
    {"ui": "D009371", "name": "Neoplasms by Site", "tree_numbers": ["C04.588"], "papers": 3, "trials": 3}
  ],
  "excluded": 2
}
```

- **Papers** count as in `term-growth` and **trials** as in `trials-per-year`, narrower terms included in both. The trials are those that started in these years, not the ones the papers report.
- **`papers`** and **`trials`** at the top are all cancer papers and all cancer trials over the years, the rate to compare a term with.
- **Terms** are those under C04, most papers first. A term with enough papers is listed even with no trials. Terms with fewer than `min_papers` papers are counted in `excluded`.
- **Computed once.** The papers and trials per year of every term are counted once and kept (`Database.memo`), so changing the years is quick. Needs the pubmed, mesh, and clinicaltrials stores.

### `GET /api/v1/clinicaltrials/term-trials-by`

The trials `trials-per-year` counts for one term, split into groups, for the Clinical Trials tab on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `by` | required | `phase`, `status`, or `sponsor`. |
| `include_narrower` | `true` | Also count trials of any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | first and last year the term has a trial | Years to count. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/term-trials-by?term=D008175&by=phase&start_year=2020&end_year=2021'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"}, "by": "phase",
  "start_year": 2020, "end_year": 2021, "include_narrower": true, "provisional_from": 2025,
  "total": 1010, "counts": [{"year": 2020, "trials": 480}, {"year": 2021, "trials": 530}],
  "groups": [
    {"id": "phase-4", "name": "Phase 4", "total": 25, "counts": [{"year": 2020, "trials": 12}, {"year": 2021, "trials": 13}]},
    ...
  ]
}
```

- **The groups** never overlap and add up to `counts`. Every group of the split is returned, zeros included.
- **`phase`**: Phase 4, 3, 2/3, 2, 1/2, 1, Early Phase 1, and No Phase, such as a trial of a device or a procedure.
- **`status`** is each trial's status on the day of the data, not in the year it started. Trials enrolling by invitation count as Recruiting.
- **`sponsor`** is the site's class for the lead sponsor. It has one class for universities, hospitals, and foundations.

### `GET /api/v1/clinicaltrials/term-treatments`

The drugs or techniques tested in the most of a term's trials, per year, for Treatments Tested on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `branch` | `D` | `D` for drugs and chemicals, `E` for techniques and equipment. |
| `include_narrower` | `true` | Also count trials of any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | first and last year the term has a trial | Years to count. |
| `limit` | `20` | Most treatments to return, 1 to 50. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/term-treatments?term=D008175&start_year=2020&end_year=2020&limit=1'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"}, "branch": "D", "branch_name": "Chemicals and Drugs",
  "start_year": 2020, "end_year": 2020, "include_narrower": true, "provisional_from": 2025,
  "total": 480, "with_treatment": 310, "counts": [{"year": 2020, "trials": 480}],
  "treatments": [{"ui": "C582435", "name": "pembrolizumab", "total": 60, "counts": [{"year": 2020, "trials": 60}]}]
}
```

- **The trials** are those `trials-per-year` counts for the term, and the base for shares is `counts`.
- **Treatments** are the MeSH terms ClinicalTrials.gov matched to each trial's interventions, as matched: they are not rolled up to broader terms, and a trial of several counts for each. A treatment MeSH has no term for is missing.
- **New drugs** are often only supplementary concepts, with UIs that start with C and no place in the MeSH tree. They count under `D`, with the name ClinicalTrials.gov gives them. Descriptors have the name in the `mesh` store.
- **Terms from other branches**, such as Standard of Care, are not returned.

### `GET /api/v1/clinicaltrials/term-countries`

The countries with a site in the most of a term's trials, per year, for Where Trials Are Run on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `include_narrower` | `true` | Also count trials of any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | first and last year the term has a trial | Years to count. |
| `limit` | `20` | Most countries to return, 1 to 250. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/term-countries?term=D008175&start_year=2020&end_year=2020&limit=1'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"}, "start_year": 2020, "end_year": 2020, "include_narrower": true, "provisional_from": 2025,
  "total": 458, "with_country": 429, "several_countries": 94, "counts": [{"year": 2020, "trials": 458}],
  "countries": [{"name": "United States", "total": 217, "counts": [{"year": 2020, "trials": 217}]}],
  "other_countries": 62
}
```

- **The trials** are those `trials-per-year` counts for the term, and the base for shares is `counts`.
- **A trial with sites in several countries** counts once for each, so countries add up to more than the trials. `several_countries` is how many trials have sites in more than one.
- **Trials that list no site**, such as those withdrawn before they opened, count only in `total` and `counts`. `with_country` is how many list one.
- **Countries** have ClinicalTrials.gov's names. They are where the trials are run, not where the sponsors are. `other_countries` is how many are past `limit`.

### `GET /api/v1/clinicaltrials/term-results`

A term's finished trials per year, by whether their results were reported, for Results Reported on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `include_narrower` | `true` | Also count trials of any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | first and last year a trial of the term finished | Years to count. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/term-results?term=D008175&start_year=2020&end_year=2020'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"}, "start_year": 2020, "end_year": 2020, "include_narrower": true, "provisional_from": 2025,
  "total": 220, "counts": [{"year": 2020, "trials": 220}],
  "groups": [
    {"id": "posted-and-paper", "name": "Results Posted and a Paper", "total": 49, "counts": [{"year": 2020, "trials": 49}]},
    {"id": "posted", "name": "Results Posted Only", "total": 46, "counts": [{"year": 2020, "trials": 46}]},
    {"id": "paper", "name": "A Paper Only", "total": 50, "counts": [{"year": 2020, "trials": 50}]},
    {"id": "none", "name": "Neither", "total": 75, "counts": [{"year": 2020, "trials": 75}]}
  ]
}
```

- **The trials** are those `trials-per-year` counts for the term that are completed or terminated. Withdrawn trials never enrolled anyone, and the rest are not known to be over.
- **Years** are when a trial finished: its primary completion, when the last person was measured for its main outcome. Finished trials with no such date are left out.
- **The groups** never overlap and add up to `counts`: `posted-and-paper`, `posted`, `paper`, and `none`.
- **Papers** are those of type `RESULT` or `DERIVED` in `trial_publications`. A `DERIVED` paper names the trial and may not report its results.

### `GET /api/v1/clinicaltrials/term-trials`

A page of a term's trials, latest start first, for All Trials on the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `include_narrower` | `true` | Also list trials of any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | none | First and last start year to list. |
| `phase` | none | List only trials in this phase: a group ID of `term-trials-by` with `by=phase`, such as `phase-3`. |
| `status` | none | List only trials with this status: a group ID of `term-trials-by` with `by=status`, such as `recruiting`. |
| `limit` | `25` | Most trials to return, 1 to 100. |
| `offset` | `0` | Trials to skip, for the next page. |

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/term-trials?term=D008175&limit=1'
```

```json
{
  "term": {"ui": "D008175", "name": "Lung Neoplasms"},
  "include_narrower": true, "start_year": null, "end_year": null, "phase": null, "status": null, "total": 9290, "offset": 0,
  "trials": [{"nct_id": "NCT02220894", "title": "Study of Pembrolizumab Versus Chemotherapy in Lung Cancer",
              "phase": "Phase 3", "status": "Completed", "start": {"date": "2014-10-30", "estimated": false},
              "sponsor": "Merck Sharp & Dohme LLC", "enrollment": 1274, "enrollment_estimated": false, "has_results": true}]
}
```

- **The trials** are those `trials-per-year` counts for the term, so without `phase` and `status` `total` is its total, and with one of them it is that group's.
- **A date** is a day, or a month such as `2014-10` when that is all the site gives. `estimated` marks the sponsor's estimate.

### `GET /api/v1/clinicaltrials/trials/{nct_id}`

Everything about one trial, for the trial panel on the Profile page: titles, phase, status, dates, enrollment, sponsor, conditions, places, treatments, grants, and a page of its papers (`limit`, 1 to 100 and 25 by default, and `offset`).

```bash
curl 'http://127.0.0.1:8080/api/v1/clinicaltrials/trials/NCT02220894?limit=1'
```

- **Any kind of study** can be asked for, not only interventional ones. An older or duplicate NCT ID leads to the trial it became.
- **`papers`** are those the sponsor lists as reporting the trial's results (`reports_results`), and those linked because their PubMed records name the trial. Papers cited only as background are left out. They come newest first by PubMed ID.
- **`grants`** are the numbers the sponsor lists, so many trials with NIH money have none. `in_reporter` says whether the `reporter` store has the project, for a link to `reporter/projects/{core_project_num}`.
- **Other stores.** The route needs only `clinicaltrials`. Papers have a year and journal when the `pubmed` store has them, and grants a title when the `reporter` store does.

### `GET /api/v1/drugs/term-drugs`

A page of the drugs approved for a term, latest first, for the Approved Drugs tab of the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `include_narrower` | `true` | Also list drugs for any descriptor below the term in the MeSH tree. |
| `start_year`, `end_year` | none | First and last year of first approval to list. |
| `limit` | `25` | Most drugs to return, 1 to 100. |
| `offset` | `0` | Drugs to skip, for the next page. |

```bash
curl 'http://127.0.0.1:8080/api/v1/drugs/term-drugs?term=D015464&start_year=2001&end_year=2001'
```

```json
{
  "term": {"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"},
  "include_narrower": true, "start_year": 2001, "end_year": 2001, "fda_available": true, "total": 1, "undated": 0, "offset": 0,
  "drugs": [{"chembl_id": "CHEMBL941", "name": "IMATINIB", "kind": "Small molecule", "year": 2001,
             "fda": {"date": "2001-05-10", "appl_no": "021335", "brand": "GLEEVEC"},
             "cancers": [{"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"}]}]
}
```

- **The drugs** are those ChEMBL calls approved for the term, when that comes from a U.S. label (`FDA` or `DailyMed`), the European Medicines Agency (`EMA`), or the World Health Organization's classes of cancer drugs (`ATC` L01 and L02). An indication that rests only on clinical trials is left out, since a phase 4 trial is not an approval. Salts are counted with the drug they are made of.
- **`year`** is the drug's first approval for any disease. Neither source says when it was approved for each one.
- **`fda`** is the drug's first approval in Drugs@FDA, generics left out. The two sources share no ID, so it is found by the drug's names. It is null for drugs the FDA has not approved, and for cell and gene therapies, which Drugs@FDA does not have. `year` is then ChEMBL's, which can be another country's.
- **Other stores.** The route needs `chembl` and `mesh`. Without `drugsfda`, `fda_available` is false and every year is ChEMBL's.

### `GET /api/v1/drugs/approvals-per-year`

The names of the drugs approved for a term, by the year each was first approved, for the timeline on the Profile page. The parameters are those of `term-drugs`, without `limit` and `offset`.

```bash
curl 'http://127.0.0.1:8080/api/v1/drugs/approvals-per-year?term=D015464&start_year=2000&end_year=2007'
```

```json
{
  "term": {"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"},
  "include_narrower": true, "start_year": 2000, "end_year": 2007, "fda_available": true, "total": 3, "undated": 0,
  "years": [{"year": 2001, "drugs": ["IMATINIB"]}, {"year": 2006, "drugs": ["DASATINIB ANHYDROUS"]}, {"year": 2007, "drugs": ["NILOTINIB"]}]
}
```

- **The drugs and their years** are those of `term-drugs`. Years with no first approval are left out, and so are drugs with no known year, which `undated` counts.

### `GET /api/v1/drugs/term-targets`

The drugs approved for a term that act on a human gene, latest first, with those genes, for the marks on the Genes tab of the Profile page. The parameters are `term` and `include_narrower`, as in `term-drugs`.

```bash
curl 'http://127.0.0.1:8080/api/v1/drugs/term-targets?term=D015464'
```

One of the eight drugs in the answer:

```json
{"chembl_id": "CHEMBL941", "name": "IMATINIB", "kind": "Small molecule", "year": 2001,
 "fda": {"date": "2001-05-10", "appl_no": "021335", "brand": "GLEEVEC"},
 "cancers": [{"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"}],
 "targets": [{"mechanism": "Bcr/Abl fusion protein inhibitor", "genes": ["ABL1", "BCR"]},
             {"mechanism": "Platelet-derived growth factor receptor beta inhibitor", "genes": ["PDGFRB"]},
             {"mechanism": "Stem cell growth factor receptor inhibitor", "genes": ["KIT"]},
             {"mechanism": "Tyrosine-protein kinase ABL inhibitor", "genes": ["ABL1"]}]}
```

- **The drugs and their dates** are those of `term-drugs`. `total` counts all of them, and `drugs` leaves out those that act on no human gene, such as chemotherapy that damages DNA.
- **`targets`** come from ChEMBL, and are the same for every disease. A gene can be there without being why the drug works for the term: imatinib acts on KIT, but ABL1 is what matters in this leukemia. Genes go by their official symbols, as in `term-genes`.
- **Other stores.** The route needs `chembl` and `mesh`, and `drugsfda` for the FDA's dates. It answers `503` when the `chembl` store was built before it had targets.

### `GET /api/v1/genes/term-genes`

The human genes that the most of a term's papers tie to it, for the Genes tab of the Profile page.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `term` | required | MeSH descriptor UI. |
| `include_narrower` | `true` | Also count papers on any descriptor below the term in the MeSH tree, and genes tied to those. |
| `major_only` | `false` | Match the term only when it is a major topic of the paper. |
| `start_year`, `end_year` | first and last year the term has a paper | Years to count. |
| `limit` | `20` | Most genes to return, 1 to 50. |

```bash
curl 'http://127.0.0.1:8080/api/v1/genes/term-genes?term=D015464&start_year=2002&end_year=2002&limit=1'
```

```json
{
  "term": {"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"},
  "include_narrower": true,
  "major_only": false,
  "start_year": 2002,
  "end_year": 2002,
  "total": 26,
  "with_gene": 3,
  "all_genes": 2,
  "counts": [{"year": 2002, "papers": 26}],
  "genes": [{"gene_id": "25", "symbol": "ABL1", "name": "ABL proto-oncogene 1, non-receptor tyrosine kinase", "total": 3, "counts": [{"year": 2002, "papers": 3}]}]
}
```

- **A paper counts for a gene** when it is indexed with the term, as on the other tabs, and PubTator3 ties the gene to the term in its title or abstract, or to a term below it. A gene tied only to another disease in the paper does not count, and neither does one named only in the full text.
- **`counts`** is the term's papers per year, the base for shares. **`with_gene`** is how many of them tie any gene to it, and **`all_genes`** is how many genes those are.
- **Only papers in the `pubmed` store count,** so shares hold when it is a sample.
- **Other stores.** The route needs `pubtator3`, `pubmed`, and `mesh`.

### `GET /api/v1/genes/gene-papers`

A page of the papers `term-genes` counts for one gene, newest first. The parameters are those of `term-genes`, with these:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `gene` | required | NCBI Gene ID, such as `25` for ABL1. |
| `limit` | `25` | Most papers to return, 1 to 100. |
| `offset` | `0` | Papers to skip, for the next page. |

```bash
curl 'http://127.0.0.1:8080/api/v1/genes/gene-papers?term=D015464&gene=25&start_year=2002&end_year=2002&limit=1'
```

```json
{
  "term": {"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"},
  "gene": {"gene_id": "25", "symbol": "ABL1", "name": "ABL proto-oncogene 1, non-receptor tyrosine kinase"},
  "include_narrower": true,
  "major_only": false,
  "start_year": 2002,
  "end_year": 2002,
  "total": 3,
  "offset": 0,
  "papers": [{"pmid": 12454751, "year": 2002, "journal": "Leukemia", "cancers": [{"ui": "D015464", "name": "Leukemia, Myelogenous, Chronic, BCR-ABL Positive"}]}]
}
```

- **`cancers`** are the terms the paper ties the gene to, at or below `term`.

### `GET /api/v1/genes/gene-dollars`

NIH's dollars for each of some genes in a term, per fiscal year, for NIH Dollars on the Genes tab of the Profile page and for the gene panel. The parameters are `term`, `include_narrower`, and `major_only`, as in `term-genes`, with these:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `gene` | required | NCBI Gene ID, such as `673` for BRAF. Repeat it for more genes, up to 50. |
| `start_year`, `end_year` | first and last fiscal year in the store | Fiscal years to sum. |

```bash
curl 'http://127.0.0.1:8080/api/v1/genes/gene-dollars?term=D008545&gene=673&start_year=2010&end_year=2011'
```

```json
{
  "term": {"ui": "D008545", "name": "Melanoma"},
  "include_narrower": true,
  "major_only": false,
  "start_year": 2010,
  "end_year": 2011,
  "min_papers": 10,
  "genes": [{"gene_id": "673", "symbol": "BRAF", "name": "B-Raf proto-oncogene, serine/threonine kinase", "papers": 1005, "total": 11293395, "dollars": [{"fiscal_year": 2010, "dollars": 4612083}, {"fiscal_year": 2011, "dollars": 6681312}], "top_project": {"core_project_num": "P01CA114046", "title": "Targeted Therapies in Melanoma", "share": 0.0678}}]
}
```

- **How dollars reach a gene.** Each fiscal year of a project's dollars is shared equally among the papers it published from that year through three years later. A paper's share goes to its cancer terms equally, as in `term-dollars`, and the part for `term` to the genes the paper ties to it, equally.
- **Why not all of a project's papers, as in `term-dollars`.** A project rarely changes cancers, but one that runs for decades moves to new genes, and its early dollars would go to genes nobody knew yet. So genes' dollars do not add up to `term-dollars`. Dollars from a year with no paper in the four years are left out, as are papers that tie no gene to the term.
- **Too few papers.** A gene with fewer than `min_papers` papers that got dollars has null for `total`, `dollars`, and `top_project`, since one project could make up most of them. `papers` counts them over every fiscal year, so a short range hides no gene.
- **`top_project`** is the project with the most of the gene's dollars, and `share` its part of them.
- **Other stores.** The route needs `pubtator3`, `pubmed`, `mesh`, and `reporter`.

### Errors

| Status | When |
| --- | --- |
| `404` | A `term` is not a MeSH descriptor, a store has no such trial or project, or a `gene` is not a human gene. |
| `422` | The request is invalid: no `term` where one is needed, more than 10, a value that is not a descriptor UI (`D` and digits), an unknown `phase` or `status`, `start_year` after `end_year`, or a `limit` out of range. |
| `503` | A store the route needs is not configured or could not be opened. |

## OpenAPI

The code is the source of truth for the API: routes and models make the OpenAPI document FastAPI serves at `/openapi.json`. `openapi.yaml` is the same document, committed so it can be read and reviewed without running the server. After changing a route or a model, write it again:

```bash
uv run website/backend/scripts/export_openapi.py --out website/backend/openapi.yaml
```

A test fails when the committed file no longer matches the code.

## Website

`website/frontend/` is plain HTML, CSS and JavaScript with no build step, served at `/` by `--frontend` or by any static file server. `config.js` (git-ignored) says where the API is. Copy it from `examples/`: `one-server.js` for `/api/v1` on the same server, or `two-servers.js` for `http://127.0.0.1:8080/api/v1` when the API runs on its own server. Charts use [D3](https://d3js.org) 7.9.2, committed under `website/frontend/vendor/d3/` (see the README there), so the site works offline.

| Path | Purpose |
| --- | --- |
| `index.html` | The home page: what the site is about, and examples that open the other pages. |
| `trends.html` | The Trends page: term search, chosen terms, options, chart, notes, and table. |
| `landscape.html` | The Landscape page: term search, the chosen term, and six tabs: Rising and Falling (periods, measure, minimum papers, the scatter, the term picked, notes, and a table), Trials and Papers (years, fewest papers, the scatter, the term picked, notes, and a table), the Cancer Map (how to draw it, breadcrumb, color legend, sunburst or treemap, the term picked, and notes), Ranks by Decade (breadcrumb, bump chart, notes, and a table), and NIH's Cancer Categories (years, notes, and a table). |
| `profile.html` | The Profile page: one term, its options, the timeline with a chart, notes, and a table, the evidence pipeline with a legend, notes, and a table of groups, Drugs and Techniques with a heatmap, notes, and a table, Clinical Trials with a stacked chart, a legend, notes, and a table, Treatments Tested with a heatmap, notes, and a table, Where Trials Are Run with a line chart, a legend, notes, and a table, Results Reported with a stacked chart, a legend, notes, and a table, All Trials with Phase and Status menus, a table, paging, notes, and the trial panel, and Funding with a line chart, notes, and a table, then NIH Dollars with a line chart, notes, and a table, and Papers and Their NIH Grants with a table, paging, notes, and the grant panel. |
| `tree.html` | The Tree page: term search, the chosen term, and two tabs: Outline (Collapse All, the outline of the tree, and notes) and Radial Tree (breadcrumb, the chart, the term picked, and notes). |
| `breakdown.html` | The Breakdown page: one term, its breadcrumb, counting and measure options, the chart with a legend, notes, What Drove the Change, and a table of subterms. |
| `examples/` | Settings to copy to `config.js`: `apiBase`, where the API is, for one server or two. |
| `css/style.css` | Layout and colors. Light and dark colors are CSS variables; `--series-1` to `--series-8` are the line colors, in a fixed color-blind-safe order. |
| `js/api.js` | `api.getStatus`, `api.searchTerms`, `api.publicationsPerYear`, `api.papersPerYear`, `api.subtermCounts`, `api.publicationTypesPerYear`, `api.termGrowth`, `api.coTopics`, `api.funding`, `api.dollarsPerYear`, `api.termDollars`, `api.trialsPerYear`, `api.termTrialsBy`, `api.termTreatments`, `api.cancerTermTrials`, `api.termTrials`, `api.termDrugs`, `api.termTargets`, `api.approvalsPerYear`, `api.termGenes`, `api.geneDollars`, `api.genePapers`, `api.trial`, `api.projectTrials`, `api.treeChildren`, `api.treeBranch`, `api.treeLocations`: calls to the API at `config.js`'s `apiBase` (`/api/v1` if unset). |
| `js/util.js` | `util`: number, percent, and dollar formats, years, links to other websites (`util.outsideLink`, which open in a new tab), series colors, the status message, the store check, and redrawing on resize or a light/dark change. |
| `js/cautions.js` | `cautions`: the warnings about problems in the sources, such as few abstracts before 1975, with their words, the years they apply to, and the years to mark on a chart. |
| `js/nav.js` | `nav`: the list of pages and the navigation bar, whose links carry the chosen terms to the next page, and `nav.termMenu`, the Open In menu of a term on the Tree page. |
| `js/address-terms.js` | `addressTerms.check`: checks the terms of the address bar before a page starts, takes out those that are not cancer terms or not MeSH terms, and says why. |
| `js/term-picker.js` | `termPicker.create`: the search box with suggestions and the chosen terms as chips, the same up to eight on every page. On a page about one term the chip of the term shown is marked, and clicking another shows that one. A temporary term has a dashed chip after the others. |
| `js/charts/shared.js` | `chartParts`: the pieces every chart uses, such as the frame, year and value axes, the provisional band, marked years, labels at the right, readable text on any color, names wrapped over several lines, the middle of a round chart, and the tooltip. |
| `js/charts/stacked.js` | `stackedChart.draw`: the stacked area chart of parts that add up to a whole, with a hover line and a tooltip that lists every part and the total. |
| `js/charts/bars.js` | `barChart.draw`: horizontal bars of signed values, such as changes, growing left or right from zero, with each value at the end of its bar. |
| `js/charts/scatter.js` | `scatterChart.draw`: dots by size and growth, or by two sizes, on two log scales, with dashed reference lines, names beside chosen dots kept from overlapping, a tooltip, and click to pick. |
| `js/charts/bump.js` | `bumpChart.draw`: ranks over periods, one line per item, names at both ends, and hover to bring one line forward. |
| `js/charts/timeline.js` | `timelineChart.draw`: several yearly measures as rows of bars over the same years, each with its own scale, and a hover line through all of them with a tooltip that lists every value, and names such as the drugs of a year. |
| `js/charts/heatmap.js` | `heatmapChart.draw`: items by year as shaded cells on a square-root scale, with blank cells for no data, a legend, small triangles that flag cells, the provisional years marked, and a tooltip. |
| `js/charts/treemap.js` | `treemapChart.draw`: one level of a tree as boxes sized by value, with names and details where they fit, text that reads on any color, a tooltip, and click to zoom or pick. |
| `js/charts/sunburst.js` | `sunburstChart.draw`: three levels of a tree as rings around its root (two on a phone), with names where they fit, a tooltip, click to zoom or pick, the middle to go back up, and the rings moving from one view to the next. |
| `js/charts/radial-tree.js` | `radialTreeChart.draw`: a radial tidy tree, with the root in the middle and each level on a ring further out, as many as leave room for names, dots sized by value, a tooltip, click to pick, and the middle to go back up. |
| `js/charts/line.js` | `lineChart.draw`: the line chart of any yearly measure, with a hover line and tooltip, names at the line ends for up to four lines, dashed provisional years, and an optional gray reference line. |
| `js/pages/home.js` | The home page's behavior: the navigation, the store check, and sending old links to the Trends page (`/?term=...`) on to `trends.html`. |
| `js/pages/trends.js` | The Trends page's behavior: up to eight terms, options, the measures, the notes, the table, and the address bar. |
| `js/pages/landscape.js` | The Landscape page's behavior: the search box and the term the tabs share, the growth scatter and its table, dollars and papers, trials and papers, the cancer map and zooming through the tree, ranks by decade worked out from subterm counts, NIH's cancer categories, the notes, and the address bar. |
| `js/pages/profile.js` | The Profile page's behavior: one term, the timeline, the evidence pipeline in papers or shares, with or without other papers, the drugs and techniques heatmap, clinical trials by phase, status, or sponsor, the treatments tested heatmap, the lines of countries trials are run in, results reported, all trials a page at a time, the trial panel, the approved drugs a page at a time, the funding lines, NIH dollars in dollars or shares of NIH's, the papers and their grants a page at a time, the grant panel, the notes, the tables, and the address bar. |
| `js/pages/tree.js` | The Tree page's behavior: loading places as they are expanded, finding a term and opening the tree at each of its places, jumping to a term's other places, the radial tree of one branch, the notes, and the address bar. |
| `js/pages/breakdown.js` | The Breakdown page's behavior: one term, drilling down and back up, full or fractional counting, papers or shares, the notes, the table, and the address bar. |

- **One HTML file per page**, listed in `js/nav.js`. Every page loads `d3`, `config.js`, `api.js`, `util.js`, and `nav.js` first, then the modules it uses, and its own `js/pages/<page>.js` last. A page is added to the navigation only once it exists; a test checks both.
- **The navigation** sits beside the site name. Its links carry the chosen terms (`term=...`), so they stay chosen when you switch pages. The temporary term stays behind.
- **Open In menus** are only on the Tree page, for every cancer term listed: Trends, Breakdown, Profile, Cancer Map, and Ranks. Opening a term adds it to the chosen terms, as a search does, and marks it; with eight chosen, the menu asks to remove one first. A term with no place under Neoplasms, such as Shock, has no menu, since the other pages are only for cancer terms. The Cancer Map link is to the row's own place (`landscape.html?tab=map&term=D008175&map=C04.588.894.797.520`). On the other pages the navigation bar takes the marked term along.
- **Terms in a link** (`term=`) are checked first, from `tree/locations`. One that is not a MeSH term, or is neither a cancer term nor under one, is taken out of the address with a note that says why, and the page shows the terms left, or what it shows with none. The Tree page opens any MeSH term.
- **The chosen terms** are one list of up to eight, carried by every link between pages (`term=D008175&term=D001943`, read and written by `nav.chosen` and `nav.setChosen`). Trends shows them all. The other pages show one, the marked term: the last one, or the one in `show=`. Searching adds a term and marks it, and clicking a chip marks another. With no term every page starts with Neoplasms, which is then a term like any other.
- **The temporary term** (`temp=D055752`) keeps browsing from filling the list, or from removing a term in it. A term reached by clicking on a page, such as a subterm, a level above, a place on the map or the radial tree, a dot or a name in a table on Landscape, or a name in the ranks, is marked if it is in the list. Otherwise it is added after the others as the temporary term, in place of the last one, so there is at most one. Clicking its chip once it is marked, or finding it with a search, keeps it. It does not count toward the eight, and the links to the other pages leave it out, so Trends never has one.
- **The Back button** goes back through the terms chosen or clicked through, since each is a step in the browser's history (`nav.step`). Other changes to the view replace the address. Going to a step loads the page again.
- **The Breakdown page** (`breakdown.html?term=D009371&counting=full&measure=share&major=1&from=2000&to=2020`) starts at Neoplasms when no term is given. Fractional counting is drawn as a stacked area that adds up to the term, with Unspecified in gray; full counting as lines, never stacked, with the term as a gray line. Show switches between papers and the share of the term's papers. A subterm can be clicked, in the legend or the table, to show it, broken down if it has subterms of its own; the breadcrumb goes back up. Notes under the chart explain the counting, the overlap, Unspecified, and why a subterm can count fewer papers here than on Trends.
- **What drove the change** on the Breakdown page compares two periods (`earlier=2015-2019&recent=2020-2024`; by default the newest five years that are not provisional and the five before). Each bar is one part's change in average papers a year, or in percentage points of the term's papers when Show is a share. It always uses fractional counts, which the page already has, so the bars add up exactly to the term's change and no extra API call is needed.
- **The Landscape page** (`landscape.html?earlier=2010-2014&recent=2018-2022&measure=papers&min=50&major=1&term=D009371&map=C04.588&shape=boxes`) shows every cancer term at once. The three scatters show every chosen term (`term=`), and the cancer map and the ranks the marked one (`show=`). The scatters ring and name each chosen term's dot, with its numbers below, or say why it has no dot. Clicking a dot, or a name in a table, marks its term, as the temporary one when it is not in the list. The map zooms to the marked term, and the ranks are of its subterms. A term with no subterms is picked on the map in the level above it, and is ranked, in bold, among the subterms of the term above it. Until a term is chosen, that is Neoplasms. `map=` is the exact place chosen on the map, for a term with several; without it the map uses the first one listed. A chosen term with too few papers for the map gets a warning, and the map shows the level around it. **Rising and falling** plots every cancer term by its recent papers a year (across) and its growth (up), both on log scales. By default growth is the change in share of cancer papers, with a dashed line for keeping pace; Show switches to the change in papers, with lines for no change and for all cancer papers. Dots are blue when the term gained share and orange when it lost it. The **cancer map** (`map=C04.588&shape=boxes`) uses the same answer to show the cancer tree, each term sized by its recent papers a year and colored from orange (lost share) through gray (kept pace) to teal (gained), capped at halving and doubling. Draw As picks a sunburst of three levels (two on a phone), the default, or a treemap of one level. In the sunburst, the subterms of a term share out its width by papers. Papers in none of the subterms shown leave a gap, and subterms whose papers overlap are drawn narrower to fit, so slices compare within one term, and the tooltip has the counts. Clicking a term with subterms zooms in, and the breadcrumb, or the middle of the sunburst, goes back up. A term in two places in the tree appears in both. **Ranks by decade** ranks the subterms of one term by papers in each of the newest six decades, from `subterm-counts` with full counting, so no extra route is needed; clicking a name ranks its subterms, and the breadcrumb goes back up. **Dollars and papers** (`dyears=2015-2019&centers=1`) plots every cancer term by its NIH dollars over a span of fiscal years (across) and its papers per $1M against all cancer research (up), both on log scales, from `cancer-term-dollars`. Without typed years it uses the recent period of Rising and falling. Papers count in shares, as dollars do, so the dashed line is cancer research as a whole. Center grants are left out unless Include center grants is checked, and the table lists each term's dollars, papers, papers per $1M, and how that compares with all cancer research. **Trials and papers** (`tyears=2015-2019&tmin=50`) plots every cancer term by its papers over a span of years (across) and the trials started in them (up), both on log scales, from `cancer-term-trials`. The dashed line has the trials per 100 papers of cancer research as a whole: terms above it are teal, and terms below it, tested less than their papers would suggest, are orange. Terms with no trials are in the table and named in a note, since zero has no place on a log scale. Without typed years it uses the recent period of Rising and falling, and Major topic only does not apply. **NIH's cancer categories** (`cyears=2015-2019`) lists the dollars in NIH's own cancer spending categories from `cancer-categories`, with each one's projects, share of the Cancer category, and first fiscal year; clicking one marks the MeSH term it matches. Without typed years it uses the recent period of Rising and falling.
- **The Tree page** (`tree.html?term=D008175&at=C04.588.894`) is an outline of the MeSH tree, starting at C04 Neoplasms. Each row shows a tree number, the term's name, and its papers; clicking the arrow loads the places under it. Finding a term (or `term=`) opens the tree at every place it sits and highlights them; `at=` opens one place. A row lists the term's places in other branches under "also at"; clicking one opens that branch beside C04. Each row of a cancer term links to Trends, Breakdown, Profile, Cancer Map, and Ranks for it. Notes explain tree numbers, terms in several places, and why counts under a place need not add up. The **Radial Tree** tab (`tab=radial&branch=C04.588`) draws one branch from `tree/branch`: its top in the middle, and up to three levels around it, as many as fit (one on a phone). A dot's area is its papers. Clicking a term with places under it puts it in the middle and marks it, if it is a cancer term, and the breadcrumb, or the middle itself, goes back up. Back to Neoplasms returns to the top of the cancer tree from anywhere. The line under the chart has the picked term's papers, an Open In menu if it is a cancer term, and its other places. Finding a term opens the branch around its first place and marks the term.
- **The Profile page** (`profile.html?term=D008175&measure=share&other=1&narrower=0&major=1&from=2000&to=2020`) shows what kind of research a term has, starting at Neoplasms. A link can end with a section of its tab, such as `profile.html?tab=trials#countries-panel`, to open there. The **timeline**, the first tab, shows the term's NIH dollars from `term-dollars`, papers from `publication-types-per-year`, trials started from `term-trials-by`, and drugs first approved from `approvals-per-year`, as four rows of bars over the same years. It starts in 1985, the first year of NIH's records, unless From is set, and a note says how many drugs came earlier. A row whose data cannot be loaded is left out, with a warning. The **evidence pipeline** stacks its papers per year by kind, strongest evidence on top: meta-analyses, trials by phase (one blue family, darkest for phase IV), other randomized trials, other trials, reviews, and case reports. Other papers, most original research, are hidden unless Include other papers is checked, since they would dwarf the rest. Show switches to the share of all the term's papers, other papers included, so a share does not change when they are hidden. Notes explain that each paper counts once, in its strongest group. **Genes** (`genes=papers`) is a heatmap of the 20 human genes that the most of the term's papers tie to it, from `term-genes`, shaded in the same two ways as Drugs and techniques. NIH Dollars (`genes=dollars`) shades the same genes, in the same order, by their NIH dollars per fiscal year from `gene-dollars`, and leaves a row blank when the gene has too few papers with NIH dollars. The dollars load after the rest, and without them a warning says so and the chart shows papers. Clicking a gene, or one of its years, opens its **gene panel** from `gene-papers`: those papers, newest first, 25 at a time, each with its PMID (linked to PubMed) and the cancers the gene is tied to, and a link that opens the page's papers in PubMed together. A triangle marks each year when a drug approved for the term that acts on the gene was first approved, from `term-targets`, its tooltip names the drugs, and the gene panel draws the gene's NIH dollars per fiscal year above its papers, and lists all of its drugs above those: how each works, its first approval, the cancers it is approved for, and how many genes it acts on when there are more. Without the drugs, a warning says so, and the rest still shows. The panel closes when the term or the filters change, since it lists what the chart counts. **Drugs and techniques** (`branch=E&tmeasure=papers`) is a heatmap of the 20 drugs (or techniques) indexed on the most of the term's papers, one row each by year, shaded by their share of the term's papers that year or by papers. In shares, years with fewer than 10 of the term's papers are blank, since one paper would swing them. **Clinical trials** (`tby=status&trials=share`) stacks the term's trials started per year by phase, status, or sponsor from `term-trials-by`, as trials or as shares of the term's trials that year. Shares start in the first year with 10 of the term's trials. **Treatments tested** (`tbranch=E&treatments=trials`) is a heatmap, like Drugs and techniques, of the 20 drugs (or techniques) tested in the most of those trials, from `term-treatments`. **Where trials are run** (`countries=trials`) draws a line for each of the eight countries with a site in the most of those trials, from `term-countries`, as shares of the term's trials that year or as trials. They are never stacked, since a trial can have sites in several countries. The table lists 20. **Results reported** (`results=trials`) stacks the term's trials that finished each year by whether their results are on ClinicalTrials.gov, in a paper, both, or neither, from `term-results`, as shares or as trials. Its years are when trials finished, not when they started. **All trials** (`phase=phase-3&status=recruiting`) lists the same trials from `term-trials`, 25 at a time, latest start first, and its Phase and Status menus filter only the list. Clicking a trial's ID opens its **trial panel** from `trials/{nct_id}`: its details, a link to ClinicalTrials.gov, treatments, grants, and papers, 25 at a time. A grant RePORTER has opens the grant panel under the trial. Trials have no major topics, so Major Topic Only is turned off while this tab is open, and keeps its setting for the others. **Approved drugs** (`tab=approved`) lists the drugs approved for the term from `term-drugs`, 25 at a time, latest first approval first: each one's name (linked to ChEMBL) and brand, kind, first approval (a day linked to Drugs@FDA, or only ChEMBL's year), and the cancers at or below the term it is approved for. The years filter by first approval, and Major Topic Only is off here too. **Funding** (`funders=country&fmeasure=papers`) draws the share of the term's papers listing any grant as a gray line and the eight funders on the most papers, by agency or by country, as colored lines, never stacked, since a paper can list several. A note explains that PubMed's grant data is mostly NIH, so other funders look smaller than they are. **NIH dollars** (`dmeasure=share`) draws the term's NIH dollars per fiscal year from `term-dollars`, or their share of all of NIH's dollars from `dollars-per-year`, with the newest years shaded from the papers' provisional year on. **Split by** (`dby=institute`, `kind`, `activity`, or `award`) stacks the same dollars by institute, kind of grant, activity code, or new versus continuing awards from `term-dollars-by`, with the rest in a gray Other layer, and the table lists each group's dollars and share of the term's. Notes explain how dollars are traced through papers, that projects without papers add nothing yet, and that years are NIH fiscal years in nominal dollars. **Papers and their NIH grants** lists the term's papers that NIH projects list, from `term-papers`, 25 at a time, newest first: each paper's PMID (linked to PubMed), year, and journal, and its projects with their titles, activity codes, institutes, organizations, fiscal years, and dollars. It follows the page's term, years, narrower terms, and major topics. Clicking a project's number opens its **grant panel** from `projects/{core_project_num}`: title, activity code, institute, organization, investigators, and dates, a link to NIH RePORTER, its dollars per fiscal year with each year's award, its clinical trials from `projects/{core_project_num}/trials`, 10 at a time, and its papers, 25 at a time. A trial's ID opens the trial panel under the grant. **Where NIH's dollars go** (`places=state`, `country`, or `investigator`) lists the same dollars by the 20 organizations, countries, or investigators with the most, or by every US state, from `term-recipients`, with each one's share of the term's dollars and its projects, and the rest, the dollars abroad, and those with no place recorded below. US states adds a map of the states shaded by their dollars (`vendor/us-atlas`, drawn through `vendor/topojson-client`), with the territories in the table only. **Investigators per fiscal year** (`imeasure=new`) draws how many principal investigators lead the term's awards each year, or how many lead an NIH award for the first time, from `term-investigators`.
- **Up to eight terms**, one color each. With none in the address, the page starts with Neoplasms and adds it there. A term keeps its color until it is removed, so removing one never repaints the others.
- **Eight measures**, chosen with Show. **Papers** is the raw count. **% of all papers** divides by `indexed_papers` that year and **% of cancer papers** by `cancer_papers` (both from `papers-per-year`), so a term that only keeps pace with PubMed's growth shows a flat share. **Growth index** sets a base year to 100, with all indexed papers as a gray line on the same scale; the base year is the first year in the range when every term has papers, unless one is given. A note under the chart says how to read the measure.
- **NIH dollars** and **% of NIH dollars** show each term's NIH dollars per fiscal year from `term-dollars` (one request per term, kept while the options stay the same), or their share of all of NIH's dollars from `dollars-per-year`. Every term is drawn over the same fiscal years, zeros included. Years in the table are fiscal years, the total row sums the dollars or gives their share over the range, the newest years are not shaded (provisional years are about papers), and a note explains how dollars are traced through papers.
- **Trials** and **% of cancer trials** show the trials started on each term per year from `trials-per-year` (one request for all the terms, kept while they and the options stay the same), or their share of its `cancer_trials`. Shares start in the first year with 100 cancer trials, since few older trials are registered and one alone could be 100%. The provisional years are the trials' own, not the papers'. Trials have no major topics, so Major Topic Only is turned off while either is shown, and keeps its setting for the other measures.
- **Major topic only** counts a paper only when the term is one of its main subjects, for the terms and for the totals behind the shares and the index alike. A note under the chart says so while it is on.
- **Warnings about the sources.** Data Warnings, a list under the chart that starts closed, says when the years or numbers on screen run into a known problem in the data, and only then: few abstracts before 1975 (Genes), no trial phases before the early 1990s (the evidence pipeline), few trials registered before 2005 (trial charts), terms added to MeSH after the years start (charts of papers, from `terms-added`), COVID-19 papers from 2020 to 2022 (% of all papers), computers assigning MeSH terms since 2022 (papers by year), dollars over more than 10 years that are not adjusted for inflation, funders that PubMed leaves out, drugs marked by their first approval for any disease and on every gene they act on (Genes), and genes' NIH dollars, which look low in the newest years, do not add up to the term's, and can come mostly from one project (Genes). A dashed line marks the year the data changes, where there is one. It comes right after How to Read This, with the most serious first and their number in its title, and is left out when there are none. Messages about what someone chose, such as a term with no dot, are still boxes above the chart. On Rising and Falling and the cancer map, the tooltip also has the year such a term was added. They all come from `js/cautions.js`, so add or reword them there.
- **Provisional years.** From `provisional_from` on, lines are dashed over a shaded band, the table marks those years, and a note explains why their counts will still rise.
- **The address bar** holds the view (`/trends.html?term=D008175&term=D001943&narrower=0&major=1&from=2000&to=2020&measure=index&base=2000`), so it can be bookmarked or shared.
- **The table** under the chart has the same numbers in the chosen measure, newest year first, with totals for papers and the share over the whole range for the two shares.

## Code layout

| Path | Purpose |
| --- | --- |
| `scripts/serve.py` | Command line options; loads the config and calls `main.run`. |
| `scripts/export_openapi.py` | Writes `openapi.yaml` from the code. |
| `examples/` | Config files for the builds in `docs/local-setup/`, ready to copy to `webapp.toml`. |
| `openapi.yaml` | The API's OpenAPI document, generated; do not edit by hand. |
| `src/ckg_webapp/main.py` | `create_app` (routers under `/api/v1`, the website at `/`, CORS, the `503` handler) and `run`. |
| `src/ckg_webapp/config.py` | `load_settings`: the config file into `Settings`. |
| `src/ckg_webapp/stores/` | `Database`: the DuckDB stores attached read-only to one connection, with a status per store, and `memo` for results computed once, such as the yearly totals. |
| `src/ckg_webapp/api/` | One router per area. Routes are thin: they call a service and turn its errors into status codes. `dependencies.py` hands routes the `Database`. |
| `src/ckg_webapp/models/` | Request and response models (pydantic), with descriptions and examples for the documentation. |
| `src/ckg_webapp/services/` | The work behind the routes, with no HTTP in it. |
| `src/ckg_webapp/exceptions.py` | `StoreUnavailableError`, answered with `503`. |
| `src/ckg_webapp/openapi.py` | Version, description and tags for the API documentation. |
| `src/ckg_webapp/spec.py` | The OpenAPI document as YAML, for `export_openapi.py` and the drift test. |
| `../frontend/` | The website, served at `/` (see Website above). It sits beside this package, in `website/frontend/`. |

## Tests

```bash
uv run pytest website/backend
```

Tests build small DuckDB stores in a temporary directory and call the app through FastAPI's `TestClient`.
