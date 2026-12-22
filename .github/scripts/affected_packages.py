#!/usr/bin/env python3
"""List the workspace packages whose tests need to run for a change.

A package is affected when a file inside it changed, or when it depends
(directly or through other packages) on an affected package. Changes to
shared files, such as the root pyproject.toml, uv.lock or the CI setup,
affect every package. Markdown files affect none, inside a package or
outside, and neither do other documentation changes outside packages.

Packages are discovered from the workspace members in the root
pyproject.toml, so new packages are picked up without editing CI.

A package can also claim files outside its directory whose changes
should run its tests, such as a website it serves and tests:

	[tool.ckg.ci]
	also-tests = ["../frontend"]

Paths are relative to the package's directory.

Usage:
	affected_packages.py --base <git-ref> [--head <git-ref>]
	affected_packages.py --all
	affected_packages.py --files path [path ...]

Prints a JSON list of {"name": ..., "path": ...} objects. With
--github-output, also writes ``packages=<json>`` and ``any=<bool>`` to
the file named by $GITHUB_OUTPUT.
"""

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


# Files that cannot change test results, wherever they are. No test reads one.
IGNORED_ANYWHERE = ("*.md",)

# Files outside any package that cannot change test results.
IGNORED_PATTERNS = (
	"LICENSE",
	"docs/*",
	".gitignore",
)


@dataclass(frozen=True)
class Package:
	name: str
	path: str
	dependencies: frozenset[str]
	also_tests: tuple[str, ...] = ()

	def owns(self, file):
		"""Whether a change to ``file`` (a ``PurePosixPath``) runs this package's tests."""
		return any(file.is_relative_to(path) for path in (self.path, *self.also_tests))


def normalize(name):
	"""PEP 503 name normalization (``ckg_utils`` == ``ckg-utils``)."""
	return re.sub(r"[-_.]+", "-", name).lower()


def requirement_name(requirement):
	match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
	return normalize(match.group(1)) if match else None


def discover_packages(root):
	"""Return the workspace members, keyed by normalized name."""

	root = Path(root)
	config = tomllib.loads((root / "pyproject.toml").read_text())
	workspace = config.get("tool", {}).get("uv", {}).get("workspace", {})

	paths = set()

	for pattern in workspace.get("members", []):
		for path in root.glob(pattern):
			if (path / "pyproject.toml").is_file():
				paths.add(path)

	for pattern in workspace.get("exclude", []):
		paths -= set(root.glob(pattern))

	packages = {}

	for path in sorted(paths):
		project_config = tomllib.loads((path / "pyproject.toml").read_text())
		project = project_config.get("project", {})

		requirements = list(project.get("dependencies", []))

		for group in project.get("optional-dependencies", {}).values():
			requirements.extend(group)

		for group in project_config.get("dependency-groups", {}).values():
			requirements.extend(item for item in group if isinstance(item, str))

		name = normalize(project["name"])
		extra = project_config.get("tool", {}).get("ckg", {}).get("ci", {}).get("also-tests", [])

		packages[name] = Package(
			name=name,
			path=path.relative_to(root).as_posix(),
			dependencies=frozenset(
				filter(None, (requirement_name(item) for item in requirements))
			),
			also_tests=tuple(
				(path / item).resolve().relative_to(root.resolve()).as_posix() for item in extra
			),
		)

	return packages


def matches(file, patterns):
	return any(fnmatch.fnmatch(str(file), pattern) for pattern in patterns)


def affected_packages(packages, changed_files):
	"""Return the names of packages affected by ``changed_files``."""

	directly = set()

	for file in changed_files:
		file = PurePosixPath(file)

		if matches(file, IGNORED_ANYWHERE):
			continue

		owners = {package.name for package in packages.values() if package.owns(file)}

		if owners:
			directly |= owners
		elif not matches(file, IGNORED_PATTERNS):
			return set(packages)

	dependents = {name: set() for name in packages}

	for package in packages.values():
		for dependency in package.dependencies & set(packages):
			dependents[dependency].add(package.name)

	affected = set()
	pending = list(directly)

	while pending:
		name = pending.pop()

		if name not in affected:
			affected.add(name)
			pending.extend(dependents[name])

	return affected


def changed_files(base, head):
	result = subprocess.run(
		["git", "diff", "--name-only", f"{base}...{head}"],
		check=True,
		capture_output=True,
		text=True,
	)

	return [line for line in result.stdout.splitlines() if line]


def parse_args(argv):
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	source = parser.add_mutually_exclusive_group(required=True)
	source.add_argument("--base", help="Git ref to compare against")
	source.add_argument("--all", action="store_true", help="Select every package")
	source.add_argument("--files", nargs="+", help="Changed files, instead of git")
	parser.add_argument("--head", default="HEAD", help="Git ref with the changes")
	parser.add_argument("--root", default=".", help="Workspace root")
	parser.add_argument("--github-output", action="store_true")

	return parser.parse_args(argv)


def main(argv=None):
	args = parse_args(argv)
	packages = discover_packages(args.root)

	if args.all:
		names = set(packages)
	else:
		files = args.files or changed_files(args.base, args.head)
		names = affected_packages(packages, files)

	selected = [
		{"name": packages[name].name, "path": packages[name].path}
		for name in sorted(names)
	]

	text = json.dumps(selected)
	print(text)

	if args.github_output:
		with open(os.environ["GITHUB_OUTPUT"], "a") as output:
			output.write(f"packages={text}\n")
			output.write(f"any={'true' if selected else 'false'}\n")

	return 0


if __name__ == "__main__":
	sys.exit(main())
