#!/usr/bin/env python3
"""Serve the CKG API, and the website with --frontend.

--config is the webapp's TOML config file, which says where each data
store lives. Copy one from website/backend/examples/ to
website/backend/webapp.toml. The API is under /api/v1, its
interactive documentation at /docs.

Example:

	uv run website/backend/scripts/serve.py --config website/backend/webapp.toml --frontend website/frontend
"""

import argparse
import sys
from pathlib import Path

from ckg_webapp.config import ConfigError, load_settings
from ckg_webapp.main import run


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--config", type=Path, required=True, help="Config file (TOML).")
	parser.add_argument("--host", default="127.0.0.1", help="Address to listen on (default: %(default)s).")
	parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: %(default)s).")
	parser.add_argument("--frontend", type=Path, help="Website directory to serve at /.")
	parser.add_argument(
		"--cors-origins",
		nargs="*",
		default=[],
		help="Origins allowed to call the API from a page served elsewhere.",
	)

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		settings = load_settings(args.config)
	except ConfigError as error:
		sys.exit(f"Error: {error}")

	if args.frontend is not None and not args.frontend.is_dir():
		sys.exit(f"Error: no frontend directory at {args.frontend}")

	run(
		settings,
		host=args.host,
		port=args.port,
		frontend=args.frontend,
		cors_origins=args.cors_origins,
	)


if __name__ == "__main__":
	main()
