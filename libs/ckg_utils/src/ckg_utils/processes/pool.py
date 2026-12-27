"""Worker processes that never outlive the run that started them."""

import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor


def worker_pool(workers):
	"""A ``ProcessPoolExecutor`` of ``workers`` processes that stop when this one does, however it ends.

	A process that is force-killed, or that the system kills to free
	memory, cannot tell its workers to stop. An ordinary pool's workers
	would then finish what they were doing and wait for more, holding
	their memory until someone kills them too. These watch for this
	process to end, and stop at once.

	Workers are spawned, not forked, since DuckDB's threads make forking
	unsafe. A script that uses them needs ``if __name__ == "__main__":``.
	"""
	return ProcessPoolExecutor(
		max_workers=workers,
		mp_context=multiprocessing.get_context("spawn"),
		initializer=_watch_parent,
	)


def _watch_parent():
	threading.Thread(target=_stop_with_parent, name="watch-parent", daemon=True).start()


def _stop_with_parent():
	multiprocessing.parent_process().join()
	# Not sys.exit, which would end only this thread. Nothing is left to clean
	# up for: the next run deletes a killed run's work directory.
	os._exit(1)
