#!/usr/bin/env python3
"""Write the API's OpenAPI document as YAML.

Run it after changing a route or a model, and commit the result; a test
fails when website/backend/openapi.yaml no longer matches the code.

Example:

	uv run website/backend/scripts/export_openapi.py --out website/backend/openapi.yaml
"""

import argparse
import os
from pathlib import Path

from ckg_webapp.spec import render_openapi


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="YAML file to write.")

	return parser.parse_args()


def main():
	args = parse_args()
	part = args.out.with_name(f"{args.out.name}.part")

	part.write_text(render_openapi(), encoding="utf-8", newline="\n")
	os.replace(part, args.out)

	print(f"Wrote {args.out}")


if __name__ == "__main__":
	main()
