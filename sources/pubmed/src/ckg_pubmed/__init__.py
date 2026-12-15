"""PubMed source for the Cancer Knowledge Graph.

Subpackages:

- ``ckg_pubmed.models``: typed views over PubMed XML, generated from the
  PubMed DTD, plus date classes and ``Y``/``N`` flag conversion.
- ``ckg_pubmed.parse``: stream ``PubmedArticle`` and ``DeleteCitation``
  records from files, bytes or streams.
- ``ckg_pubmed.helpers``: plain Python values (and native IDs) from an
  article view.
"""
