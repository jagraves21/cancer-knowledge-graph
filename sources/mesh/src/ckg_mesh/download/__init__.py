"""Get MeSH descriptor files from NLM, or from a local mirror of them.

- ``MeshClient`` lists the descriptor years on NLM's ``MESH_FILES/xmlmesh/``
  page and gives their URLs.
- ``fetch_descriptors`` downloads one year's ``desc{year}.gz`` into a
  local directory laid out like ``MESH_FILES``, which ``scripts/serve.py``
  can serve at NLM's URL paths.
"""

from .client import (
	BASE_URL,
	URL_PATH,
	XMLMESH,
	MeshClient,
	descriptor_file_name,
)

from .fetch import NotDescriptorFileError, check_descriptor_file, fetch_descriptors


__all__ = [
	"BASE_URL",
	"URL_PATH",
	"XMLMESH",
	"MeshClient",
	"descriptor_file_name",

	"NotDescriptorFileError",
	"check_descriptor_file",
	"fetch_descriptors",
]
