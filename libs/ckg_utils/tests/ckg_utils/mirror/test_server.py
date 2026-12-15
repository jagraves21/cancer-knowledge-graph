import hashlib

import pytest

from ckg_utils.download import parse_md5
from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.mirror import MirrorServer, parse_listing, write_md5_sidecars


@pytest.fixture
def root(tmp_path):
	root = tmp_path / "mirror"
	(root / "baseline").mkdir(parents=True)
	(root / "baseline" / "a.xml.gz").write_bytes(b"aaa")
	(root / "baseline" / "b.xml.gz").write_bytes(b"bbb")
	(root / "notes.txt").write_text("not data")

	return root


@pytest.fixture
def transport():
	return HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0, timeout=5)


class TestWriteMd5Sidecars:
	def test_writes_for_matching_files(self, root):
		written = write_md5_sidecars(root)

		assert [path.name for path in written] == ["a.xml.gz.md5", "b.xml.gz.md5"]
		assert parse_md5(written[0].read_text()) == hashlib.md5(b"aaa").hexdigest()
		assert not (root / "notes.txt.md5").exists()

	def test_keeps_existing_unless_forced(self, root):
		sidecar = root / "baseline" / "a.xml.gz.md5"
		sidecar.write_text("old")

		write_md5_sidecars(root)
		assert sidecar.read_text() == "old"

		write_md5_sidecars(root, force=True)
		assert sidecar.read_text() != "old"

	def test_custom_pattern(self, root):
		written = write_md5_sidecars(root, pattern="*.txt")

		assert [path.name for path in written] == ["notes.txt.md5"]


class TestMirrorServer:
	def test_serves_listing_and_files(self, root, transport):
		write_md5_sidecars(root)

		with MirrorServer(root) as server:
			assert server.url.startswith("http://127.0.0.1:")

			top = parse_listing(transport.get_text(server.url))
			baseline = parse_listing(transport.get_text(server.url + "baseline/"))
			data = transport.get(server.url + "baseline/a.xml.gz")

		assert [(entry.name, entry.is_dir) for entry in top] == [
			("baseline", True),
			("notes.txt", False),
		]
		assert [entry.name for entry in baseline] == [
			"a.xml.gz",
			"a.xml.gz.md5",
			"b.xml.gz",
			"b.xml.gz.md5",
		]
		assert data == b"aaa"

	def test_missing_file_is_404(self, root, transport):
		with MirrorServer(root) as server:
			with pytest.raises(HTTPError) as info:
				transport.get(server.url + "missing.xml.gz")

		assert info.value.status == 404

	def test_requires_directory(self, tmp_path):
		with pytest.raises(NotADirectoryError):
			MirrorServer(tmp_path / "missing")

	def test_cannot_start_twice(self, root):
		server = MirrorServer(root).start()

		try:
			with pytest.raises(RuntimeError):
				server.start()
		finally:
			server.stop()


class TestMirrorServerPrefix:
	def test_serves_under_prefix(self, root, transport):
		with MirrorServer(root, prefix="pubmed") as server:
			assert server.url.endswith("/pubmed/")

			page = transport.get_text(server.url + "baseline/")
			data = transport.get(server.url + "baseline/a.xml.gz")

			with pytest.raises(HTTPError) as outside:
				transport.get(server.url.replace("/pubmed/", "/") + "baseline/a.xml.gz")

		assert "<title>Index of /pubmed/baseline</title>" in page
		assert '<a href="/pubmed/">Parent Directory</a>' in page
		assert data == b"aaa"
		assert outside.value.status == 404

	def test_serves_index_html_when_present(self, root, transport):
		(root / "baseline" / "index.html").write_text("<html>static</html>")

		with MirrorServer(root) as server:
			page = transport.get_text(server.url + "baseline/")

		assert page == "<html>static</html>"
