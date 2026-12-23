#!/usr/bin/env python3
"""List the workspace packages whose tests need to run for a change.

A package is affected when a file inside it changed, or when it depends
(directly or through other packages) on an affected package. Changes to
shared files, such as the root pyproject.toml, uv.lock or the CI setup,
affect every package. Markdown files affect none, inside a package or
outside, and neither do other documentation changes outside packages.

Packages are discovered from the workspace members in the root
pyproject.toml, so new packages are picked up without editing CI.

A package can also have tests for files outside its directory, such as a
website it serves. A change to those files runs only the tests listed for
them, and does not affect the packages that depend on this one:

	[tool.ckg.ci.also-tests]
	"../frontend" = ["tests/test_frontend.py"]

Paths are relative to the package's directory.

Usage:
	affected_packages.py --base <git-ref> [--head <git-ref>]
	affected_packages.py --all
	affected_packages.py --files path [path ...]

Prints a JSON list of {"name": ..., "path": ..., "tests": ...} objects,
where tests is what to give pytest: the package, or some of its tests. With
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
from dataclasses import dataclass, field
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
	also_tests: dict[str, tuple[str, ...]] = field(default_factory=dict)

	def owns(self, file):
		"""Whether ``file`` (a ``PurePosixPath``) is inside this package."""
		return file.is_relative_to(self.path)

	def tests_for(self, file):
		"""The tests this package has for ``file``, which is outside it."""
		return {test for path, tests in self.also_tests.items() if file.is_relative_to(path) for test in tests}


def normalize(name):
	"""PEP 503 name normalization (``ckg_utils`` == ``ckg-utils``)."""
	return re.sub(r"[-_.]+", "-", name).lower()


def requirement_name(requirement):
	match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
	return normalize(match.group(1)) if match else None


def discover_packages(root):
	"""Return the workspace members, keyed by normalized name."""

	root = Path(root)

	def from_root(path):
		return path.resolve().relative_to(root.resolve()).as_posix()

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
		extra = project_config.get("tool", {}).get("ckg", {}).get("ci", {}).get("also-tests", {})

		packages[name] = Package(
			name=name,
			path=path.relative_to(root).as_posix(),
			dependencies=frozenset(
				filter(None, (requirement_name(item) for item in requirements))
			),
			also_tests={
				from_root(path / item): tuple(from_root(path / test) for test in tests)
				for item, tests in extra.items()
			},
		)

	return packages


def matches(file, patterns):
	return any(fnmatch.fnmatch(str(file), pattern) for pattern in patterns)


def whole_packages(packages):
	return {name: (package.path,) for name, package in packages.items()}


def affected_packages(packages, changed_files):
	"""Return what to test for ``changed_files``: the paths for pytest, by package name."""

	directly = set()
	outside = {}

	for file in changed_files:
		file = PurePosixPath(file)

		if matches(file, IGNORED_ANYWHERE):
			continue

		owners = {package.name for package in packages.values() if package.owns(file)}

		claims = {package.name: package.tests_for(file) for package in packages.values()}
		claims = {name: tests for name, tests in claims.items() if tests}

		if owners or claims:
			directly |= owners

			for name, tests in claims.items():
				outside.setdefault(name, set()).update(tests)
		elif not matches(file, IGNORED_PATTERNS):
			return whole_packages(packages)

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

	# A package tested as a whole already runs the tests it has for other files.
	return {name: tuple(sorted(tests)) for name, tests in outside.items()} | {
		name: (packages[name].path,) for name in affected
	}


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
		tests = whole_packages(packages)
	else:
		files = args.files or changed_files(args.base, args.head)
		tests = affected_packages(packages, files)

	selected = [
		{"name": packages[name].name, "path": packages[name].path, "tests": " ".join(tests[name])}
		for name in sorted(tests)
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
