import logging
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock, Timeout


logger = logging.getLogger(__name__)


class WorkDirectoryBusyError(OSError):
	"""Raised when another run is using the same output directory."""


@contextmanager
def work_directory(parent, name):
	"""Make a directory in ``parent`` for a run's temporary files, and delete it afterwards.

	A script that is killed cannot delete its files, so each run starts by
	deleting the directories that earlier runs left behind. A lock keeps a
	run from deleting the files of one that is still going. The system
	releases the lock when a script ends, however it ends, on macOS, Linux,
	and Windows.

	The directory is ``.<name>-<random>``, and the lock is on the file
	``.<name>.lock`` beside it. That file can stay behind; it holds nothing.
	The name is new each time so that a worker process that outlives a
	killed script cannot write into the next run's directory.

	Args:
		parent: Where to make the directory, usually the output directory;
			created if needed. The lock is only dependable on a local disk.
		name: What the directory is for, such as ``"build"``. Runs that
			use the same ``parent`` and ``name`` cannot overlap.

	Yields:
		The directory, as a ``Path``.

	Raises:
		WorkDirectoryBusyError: If another run has the lock.
	"""
	parent = Path(parent)
	parent.mkdir(parents=True, exist_ok=True)
	lock = FileLock(parent / f".{name}.lock")

	try:
		lock.acquire(timeout=0)
	except Timeout:
		raise WorkDirectoryBusyError(
			f"{parent} is in use by another run; wait for it to finish, or stop it, and try again"
		) from None

	try:
		_remove_leftovers(parent, f".{name}-")

		with tempfile.TemporaryDirectory(prefix=f".{name}-", dir=parent) as work:
			yield Path(work)
	finally:
		lock.release()


def _remove_leftovers(parent, prefix):
	"""Delete the directories of runs that were killed."""
	for path in parent.iterdir():
		if not path.name.startswith(prefix) or path.is_symlink() or not path.is_dir():
			continue

		try:
			shutil.rmtree(path)
		except OSError as error:
			# Such as a file that a dying process still has open on Windows. The next run tries again.
			logger.warning("Could not delete %s, left by an earlier run: %s", path, error)
