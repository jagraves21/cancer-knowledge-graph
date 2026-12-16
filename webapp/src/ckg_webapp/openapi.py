API_VERSION = "0.1.0"

API_DESCRIPTION = """
The Cancer Knowledge Graph (CKG) tracks how cancer research funding turns
into papers, clinical trials and approved drugs.

The API serves the data the CKG sources build: each source writes its
own store, and the API reads them together.

## Status

Use `GET /api/v1/status` to see which stores are configured, whether
each one could be opened, and what it was built from.
"""

OPENAPI_TAGS = [
	{
		"name": "Status",
		"description": "Which data stores are loaded and what they were built from.",
	},
]
