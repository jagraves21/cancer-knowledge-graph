#!/usr/bin/env python3
"""Serve a local ClinicalTrials.gov directory at the site's own URL paths.

Point fetch.py --base-url (or any TrialsClient) at the URL this prints.

Example:

	uv run sources/clinicaltrials/scripts/serve.py --root data/clinicaltrials/raw
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_clinicaltrials.download import TrialsMirrorServer


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--root", type=Path, required=True, help="Local ClinicalTrials.gov directory to serve.")
	parser.add_argument(
		"--host",
		default="127.0.0.1",
		help="Interface to bind (default 127.0.0.1, this machine only; 0.0.0.0 lets other machines connect).",
	)
	parser.add_argument("--port", type=int, default=8004, help="Port to bind (default 8004).")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	try:
		server = TrialsMirrorServer(args.root, host=args.host, port=args.port)
	except FileNotFoundError as error:
		sys.exit(f"Error: {error}")

	print(f"Serving {args.root} at {server.url}")

	if args.host == "0.0.0.0":
		print("Other machines can connect: use this machine's name or IP address in place of 0.0.0.0.")

	server.serve_forever()


if __name__ == "__main__":
	main()
