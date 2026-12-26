import subprocess
import sys
import time

import pytest

from ckg_utils.io import WorkDirectoryBusyError, work_directory


# Makes a work directory with a file in it, says so, and waits to be killed.
RUN = """
import sys, time
from ckg_utils.io import work_directory

with work_directory(sys.argv[1], "build") as work:
	(work / "half.parquet").write_bytes(b"half")
	print(work.name, flush=True)
	time.sleep(60)
"""


@pytest.fixture
def other_run(tmp_path):
	"""Another process that is using ``tmp_path``, and the name of its work directory."""
	with subprocess.Popen([sys.executable, "-c", RUN, str(tmp_path)], stdout=subprocess.PIPE, text=True) as process:
		try:
			yield process, process.stdout.readline().strip()
		finally:
			process.kill()


def directories(path):
	return [item.name for item in path.iterdir() if item.is_dir()]


def test_is_deleted_afterwards(tmp_path):
	out = tmp_path / "new" / "out"

	with work_directory(out, "build") as work:
		(work / "nested").mkdir()
		(work / "nested" / "file").write_text("x", encoding="utf-8")
		assert work.parent == out
		assert work.name.startswith(".build-")

	assert directories(out) == []


def test_is_deleted_after_an_error(tmp_path):
	with pytest.raises(KeyError):
		with work_directory(tmp_path, "build"):
			raise KeyError("x")

	assert directories(tmp_path) == []

	with work_directory(tmp_path, "build"):
		pass


def test_deletes_only_its_own_leftovers(tmp_path):
	for name in (".build-old1", ".build-old2", ".fetch-old", "build-old", "parts"):
		(tmp_path / name).mkdir()
		(tmp_path / name / "file").write_text("x", encoding="utf-8")

	(tmp_path / ".build-file").write_text("x", encoding="utf-8")

	with work_directory(tmp_path, "build") as work:
		assert sorted(directories(tmp_path)) == sorted([".fetch-old", "build-old", "parts", work.name])

	assert (tmp_path / ".build-file").is_file()


def test_a_second_run_is_refused(tmp_path, other_run):
	_, name = other_run

	with pytest.raises(WorkDirectoryBusyError, match="in use by another run"):
		with work_directory(tmp_path, "build"):
			pass

	assert (tmp_path / name / "half.parquet").is_file()

	# A directory for something else is not affected.
	with work_directory(tmp_path, "fetch"):
		pass


def test_cleans_up_after_a_killed_run(tmp_path, other_run):
	process, name = other_run
	process.kill()
	process.wait()
	assert directories(tmp_path) == [name]

	# Windows can take a moment to release the lock of a killed process.
	for attempt in range(50):
		try:
			with work_directory(tmp_path, "build") as work:
				assert directories(tmp_path) == [work.name]

			break
		except WorkDirectoryBusyError:
			if attempt == 49:
				raise

			time.sleep(0.1)

	assert directories(tmp_path) == []
