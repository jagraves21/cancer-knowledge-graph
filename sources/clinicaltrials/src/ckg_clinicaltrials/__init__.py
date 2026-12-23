"""ClinicalTrials.gov source for the Cancer Knowledge Graph.

Subpackages:

- ``ckg_clinicaltrials.download``: download the registry, whole, sampled,
  or for certain years, into a local directory, and serve that directory
  at ClinicalTrials.gov's own URL paths.
- ``ckg_clinicaltrials.sample``: keep a sample of trials, by a hash of
  the NCT ID.
- ``ckg_clinicaltrials.parse``: read trials from the download.
- ``ckg_clinicaltrials.helpers``: plain values from a trial.
- ``ckg_clinicaltrials.builder``: Parquet tables of trials, their MeSH
  terms, treatments, papers, and grants.
"""
