"""Generic utilities shared by CKG sources.

Subpackages:

- ``ckg_utils.http``: HTTP transport with rate limiting and retries.
- ``ckg_utils.xml``: typed accessors for ElementTree elements.
- ``ckg_utils.io``: opening paths, bytes and streams, with gzip detection.
- ``ckg_utils.download``: checksummed, atomic file downloads.
- ``ckg_utils.rdf``: RDF terms and a streaming N-Triples writer.
- ``ckg_utils.parquet``: a batching Parquet writer.
- ``ckg_utils.sample``: deterministic, salted hash sampling by ID.
- ``ckg_utils.filters``: lists of IDs that say which records to keep.
- ``ckg_utils.progress``: progress reporting, with ``tqdm`` bars for scripts.
- ``ckg_utils.mirror``: Apache-style directory listings and a local
  HTTP mirror server for testing against bulk-download sites.

This package holds generic code only. Nothing here knows about any
specific data source.
"""
