"""The API's OpenAPI document as YAML, for the committed ``website/backend/openapi.yaml``.

The code is the source of truth: routes and pydantic models make the
document, and ``scripts/export_openapi.py`` writes it out so it can be
read and reviewed without running the server. A test fails when the
committed file no longer matches the code.
"""

import yaml

from .config import Settings
from .main import create_app


HEADER = (
	"# Generated from the code by website/backend/scripts/export_openapi.py; do not edit by hand.\n"
	"# Change the routes or models, then run the script again.\n"
)


class _Dumper(yaml.SafeDumper):
	"""Writes multi-line strings (the API description) as readable ``|`` blocks."""


def _string(dumper, value):
	style = "|" if "\n" in value else None

	return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _string)


def openapi_document():
	"""The OpenAPI document as a ``dict`` (no stores are opened)."""
	return create_app(Settings()).openapi()


def render_openapi():
	"""The OpenAPI document as YAML text, keys in the order FastAPI writes them."""
	return HEADER + yaml.dump(openapi_document(), Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100)
