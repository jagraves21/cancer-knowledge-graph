"""MeSH source for the Cancer Knowledge Graph.

Subpackages:

- ``ckg_mesh.models``: ``Descriptor``, the fields of a MeSH descriptor
  record that the other subpackages use.
- ``ckg_mesh.parse``: stream descriptors from NLM's ``desc{year}`` XML.
- ``ckg_mesh.tree``: tree-number helpers and ``descriptors_under``, which
  turns "everything under C04" into a list of descriptors.
- ``ckg_mesh.filters``: write that list as a file for ckg_pubmed's
  ``--mesh-filter``.
- ``ckg_mesh.builder``: write descriptors and tree numbers as Parquet
  files, with a ``build.json`` summary.
- ``ckg_mesh.download``: ``MeshClient`` and ``fetch_descriptors`` for
  NLM's MeSH files or a local mirror of them.
"""
