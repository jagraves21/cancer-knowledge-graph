#!/usr/bin/env python3
"""Generate ckg_pubmed's view classes from a PubMed DTD.

Example:

	uv run sources/pubmed/scripts/generate_models.py \
		--dtd sources/pubmed/dtd/pubmed_250101.dtd \
		--out sources/pubmed/src/ckg_pubmed/models/pubmed_250101.py
"""

import argparse
import sys
from pathlib import Path

from ckg_dtd.exceptions import DTDParserError, ModelError

from ckg_pubmed.models.codegen import generate_models


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--dtd", type=Path, required=True, help="PubMed DTD to read.")
	parser.add_argument("--out", type=Path, required=True, help="Python module to write.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		source = generate_models(args.dtd)
	except (OSError, DTDParserError, ModelError) as error:
		sys.exit(f"Error: {error}")

	args.out.parent.mkdir(parents=True, exist_ok=True)
	args.out.write_text(source, encoding="utf-8")

	print(f"Wrote {args.out}")


if __name__ == "__main__":
	main()
