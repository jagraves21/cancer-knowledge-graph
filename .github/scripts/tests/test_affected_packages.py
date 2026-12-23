import importlib.util
import json
import subprocess
from pathlib import Path

import pytest


SCRIPT = Path(__file__).parents[1] / "affected_packages.py"

spec = importlib.util.spec_from_file_location("affected_packages", SCRIPT)
affected = importlib.util.module_from_spec(spec)
spec.loader.exec_module(affected)


def write_package(root, path, name, dependencies=(), dev=()):
	directory = root / path
	directory.mkdir(parents=True)

	text = f'[project]\nname = "{name}"\ndependencies = {json.dumps(list(dependencies))}\n'

	if dev:
		text += f"\n[dependency-groups]\ndev = {json.dumps(list(dev))}\n"

	(directory / "pyproject.toml").write_text(text)


@pytest.fixture
def workspace(tmp_path):
	"""utils <- dtd (dev only) ; utils <- pubmed ; nih (independent)."""

	(tmp_path / "pyproject.toml").write_text(
		'[tool.uv.workspace]\nmembers = ["libs/*", "sources/*"]\n'
	)
	write_package(tmp_path, "libs/ckg_utils", "ckg-utils")
	write_package(tmp_path, "libs/ckg_dtd", "ckg-dtd", ["lxml>=5"], dev=["ckg-utils"])
	write_package(tmp_path, "sources/pubmed", "ckg_pubmed", ["ckg_utils >=0.1", "rdflib"])
	write_package(tmp_path, "sources/nih_reporter", "ckg-nih-reporter", ["ckg-dtd"])
	(tmp_path / "libs" / "not_a_package").mkdir()

	return tmp_path


def names(workspace, *files):
	packages = affected.discover_packages(workspace)

	return sorted(affected.affected_packages(packages, files))


def test_discovers_members_without_a_package_list(workspace):
	packages = affected.discover_packages(workspace)

	assert sorted(packages) == ["ckg-dtd", "ckg-nih-reporter", "ckg-pubmed", "ckg-utils"]
	assert packages["ckg-pubmed"].path == "sources/pubmed"
	assert packages["ckg-pubmed"].dependencies == {"ckg-utils", "rdflib"}


def test_change_inside_a_leaf_package(workspace):
	assert names(workspace, "sources/pubmed/src/ckg_pubmed/parse.py") == ["ckg-pubmed"]


def test_dependents_are_included(workspace):
	assert names(workspace, "libs/ckg_utils/src/ckg_utils/http/transport.py") == [
		"ckg-dtd",
		"ckg-nih-reporter",
		"ckg-pubmed",
		"ckg-utils",
	]


def test_dependents_are_transitive(workspace):
	assert names(workspace, "libs/ckg_dtd/src/ckg_dtd/model/dtd.py") == ["ckg-dtd", "ckg-nih-reporter"]


def test_several_packages(workspace):
	assert names(workspace, "sources/pubmed/x.py", "sources/nih_reporter/y.py") == [
		"ckg-nih-reporter",
		"ckg-pubmed",
	]


@pytest.mark.parametrize("file", ["pyproject.toml", "uv.lock", ".github/workflows/tests.yml", "conftest.py"])
def test_shared_files_affect_everything(workspace, file):
	assert len(names(workspace, file)) == 4


@pytest.mark.parametrize("file", ["README.md", "docs/plan.md", "LICENSE", ".gitignore"])
def test_documentation_affects_nothing(workspace, file):
	assert names(workspace, file) == []


@pytest.mark.parametrize("file", ["sources/pubmed/README.md", "libs/ckg_utils/docs/plan.md"])
def test_markdown_inside_a_package_affects_nothing(workspace, file):
	assert names(workspace, file) == []


def test_markdown_does_not_hide_a_code_change(workspace):
	assert names(workspace, "libs/ckg_utils/README.md", "sources/pubmed/x.py") == ["ckg-pubmed"]


def test_similar_prefix_is_not_a_match(workspace):
	# libs/ckg_utils_extra is not inside libs/ckg_utils
	assert len(names(workspace, "libs/ckg_utils_extra/file.py")) == 4


def test_no_changes(workspace):
	assert names(workspace) == []


def test_cli_with_git(workspace):
	def git(*args):
		subprocess.run(["git", *args], cwd=workspace, check=True, capture_output=True)

	git("init", "-q", "-b", "main")
	git("-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
	git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
	git("checkout", "-q", "-b", "feature")
	(workspace / "libs/ckg_dtd/new.py").write_text("")
	git("add", "-A")
	git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "change")

	output = workspace / "github_output"
	result = subprocess.run(
		["python3", str(SCRIPT), "--base", "main", "--root", ".", "--github-output"],
		cwd=workspace,
		check=True,
		capture_output=True,
		text=True,
		env={"GITHUB_OUTPUT": str(output), "PATH": "/usr/bin:/bin:/usr/local/bin"},
	)

	selected = json.loads(result.stdout)

	assert [package["name"] for package in selected] == ["ckg-dtd", "ckg-nih-reporter"]
	assert [package["tests"] for package in selected] == ["libs/ckg_dtd", "sources/nih_reporter"]
	assert output.read_text() == f"packages={result.stdout.strip()}\nany=true\n"


@pytest.fixture
def website(tmp_path):
	"""webapp, with a test of the website's files, and tools that depend on it."""

	(tmp_path / "pyproject.toml").write_text('[tool.uv.workspace]\nmembers = ["website/backend", "tools"]\n')
	write_package(tmp_path, "website/backend", "ckg-webapp")
	write_package(tmp_path, "tools", "ckg-tools", ["ckg-webapp"])

	with (tmp_path / "website/backend/pyproject.toml").open("a") as file:
		file.write('\n[tool.ckg.ci.also-tests]\n"../frontend" = ["tests/test_frontend.py"]\n')

	return affected.discover_packages(tmp_path)


FRONTEND_TESTS = {"ckg-webapp": ("website/backend/tests/test_frontend.py",)}
WHOLE_BACKEND = {"ckg-webapp": ("website/backend",), "ckg-tools": ("tools",)}


@pytest.mark.parametrize(
	("files", "expected"),
	[
		(["website/frontend/js/app.js"], FRONTEND_TESTS),
		(["website/frontend/js/app.js", "website/backend/README.md"], FRONTEND_TESTS),
		(["website/backend/src/app.py"], WHOLE_BACKEND),
		(["website/frontend/js/app.js", "website/backend/src/app.py"], WHOLE_BACKEND),
		(["website/frontend/js/app.js", "uv.lock"], WHOLE_BACKEND),
		(["website/frontend/README.md"], {}),
	],
)
def test_files_outside_a_package_run_only_their_own_tests(website, files, expected):
	assert affected.affected_packages(website, files) == expected
