#!/usr/bin/env python3
"""Serve a local MESH_FILES directory at NLM's URL paths (/projects/mesh/MESH_FILES/...).

Point fetch.py --base-url (or any MeshClient) at the URL this prints.

Example:

	uv run sources/mesh/scripts/serve.py --root data/mesh/raw --port 8001
"""

import argparse
import logging
from pathlib import Path

from ckg_utils.mirror import MirrorServer

from ckg_mesh.download import URL_PATH


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--root", type=Path, required=True, help="Local MESH_FILES directory to serve.")
	parser.add_argument(
		"--host",
		default="127.0.0.1",
		help="Interface to bind (default 127.0.0.1, this machine only; 0.0.0.0 lets other machines connect).",
	)
	parser.add_argument("--port", type=int, default=8001, help="Port to bind (default 8001).")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	server = MirrorServer(args.root, host=args.host, port=args.port, prefix=URL_PATH)

	print(f"Serving {args.root} at {server.url}")

	if args.host == "0.0.0.0":
		print("Other machines can connect: use this machine's name or IP address in place of 0.0.0.0.")

	server.serve_forever()


if __name__ == "__main__":
	main()
