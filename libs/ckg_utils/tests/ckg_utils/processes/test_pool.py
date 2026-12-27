import os
import subprocess
import sys
import time

import pytest

from ckg_utils.processes import worker_pool


# Starts two workers and says so, then waits to be killed. Each worker appends
# to a file for as long as it runs: "busy" ones as their job, and "idle" ones
# from a thread, with no job left to do.
RUN = """
import sys, time
from pathlib import Path
from ckg_utils.processes import worker_pool

def tick(path):
	while True:
		with open(path, "a", encoding="utf-8") as file:
			file.write("x")

		time.sleep(0.05)

def start_ticking(path):
	import threading
	threading.Thread(target=tick, args=(path,), daemon=True).start()
	time.sleep(0.5)  # Long enough for the other worker to take the other job.

if __name__ == "__main__":
	out, busy = Path(sys.argv[1]), sys.argv[2] == "busy"

	with worker_pool(2) as pool:
		futures = [pool.submit(tick if busy else start_ticking, str(out / name)) for name in ("a", "b")]

		while not all((out / name).exists() for name in ("a", "b")):
			time.sleep(0.05)

		if not busy:
			for future in futures:
				future.result()

		print("ready", flush=True)
		time.sleep(60)
"""


def sizes(path):
	return [(path / name).stat().st_size for name in ("a", "b")]


@pytest.mark.parametrize("state", ["busy", "idle"])
def test_workers_stop_when_their_parent_is_killed(tmp_path, state):
	script = tmp_path / "run.py"
	script.write_text(RUN, encoding="utf-8")

	with subprocess.Popen([sys.executable, str(script), str(tmp_path), state], stdout=subprocess.PIPE, text=True) as process:
		try:
			assert process.stdout.readline().strip() == "ready"
			before = sizes(tmp_path)
			time.sleep(1)
			assert all(new > old for new, old in zip(sizes(tmp_path), before, strict=True))
		finally:
			process.kill()

		process.wait()

	time.sleep(2)
	after = sizes(tmp_path)
	time.sleep(1)
	assert sizes(tmp_path) == after


def test_returns_results_and_errors():
	with worker_pool(2) as pool:
		assert list(pool.map(abs, [-1, -2, -3])) == [1, 2, 3]
		assert pool.submit(os.getpid).result() != os.getpid()

		with pytest.raises(ZeroDivisionError):
			pool.submit(divmod, 1, 0).result()
