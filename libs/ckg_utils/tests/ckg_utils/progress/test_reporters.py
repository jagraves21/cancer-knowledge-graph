import io

import pytest

from ckg_utils.progress import Progress, TqdmProgress, reporters


def test_progress_methods_do_nothing():
	progress = Progress()

	progress.begin(3, "file")
	progress.start_item("a", 10)
	progress.item_update(5)
	progress.end_item()
	progress.received(5)
	progress.step()
	progress.end()


def test_tqdm_progress_draws_outer_and_item_bars():
	pytest.importorskip("tqdm")
	out = io.StringIO()
	progress = TqdmProgress(file=out)

	progress.begin(2, "file", name="Reading")
	progress.start_item("baseline/a.xml.gz", 100)
	progress.item_update(60)
	progress.item_update(60)

	assert progress._item.total == 120

	progress.end_item()
	progress.step()
	progress.end()

	text = out.getvalue()

	assert "1/2" in text
	assert "Reading" in text
	assert "file" in text
	assert progress._outer is None
	assert progress._item is None


def test_tqdm_progress_draws_bytes_received_and_their_speed(monkeypatch):
	pytest.importorskip("tqdm")
	now = [100.0]
	monkeypatch.setattr(reporters.time, "monotonic", lambda: now[0])
	out = io.StringIO()
	progress = TqdmProgress(file=out)

	progress.begin(2, "page")
	now[0] += 2
	progress.received(1024 * 1024)
	progress.received(2 * 1024 * 1024)
	progress.step()
	progress.begin(1, "page")

	assert "3.00MB, 1.50MB/s" in out.getvalue()

	now[0] += 1
	progress.received(2048)
	progress.step()
	progress.end()

	assert "2.00kB, 2.00kB/s" in out.getvalue()


def test_tqdm_progress_end_is_safe_without_begin():
	pytest.importorskip("tqdm")
	progress = TqdmProgress(file=io.StringIO())

	progress.item_update(5)
	progress.received(5)
	progress.step()
	progress.end()


def test_tqdm_progress_disable_draws_nothing():
	pytest.importorskip("tqdm")
	out = io.StringIO()
	progress = TqdmProgress(file=out, disable=True)

	progress.begin(1)
	progress.received(1)
	progress.start_item("x", 1)
	progress.item_update(1)
	progress.end()

	assert out.getvalue() == ""
