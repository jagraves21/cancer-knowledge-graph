import gzip
import hashlib

import pytest

from ckg_utils.download import ChecksumError, download_file, format_md5_sidecar
from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.mirror import MirrorServer


CONTENT = b"<PubmedArticleSet>" + b"x" * 5000 + b"</PubmedArticleSet>"
COMPRESSED = gzip.compress(CONTENT)
DIGEST = hashlib.md5(COMPRESSED).hexdigest()


@pytest.fixture
def mirror(tmp_path):
	root = tmp_path / "mirror"
	root.mkdir()

	(root / "file.xml.gz").write_bytes(COMPRESSED)
	(root / "file.xml.gz.md5").write_text(format_md5_sidecar("file.xml.gz", DIGEST))
	(root / "bad.xml.gz").write_bytes(COMPRESSED)
	(root / "bad.xml.gz.md5").write_text(format_md5_sidecar("bad.xml.gz", "0" * 32))

	with MirrorServer(root) as server:
		yield server


@pytest.fixture
def out_dir(tmp_path):
	path = tmp_path / "out"
	path.mkdir()

	return path


@pytest.fixture
def transport():
	return HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0, timeout=5)


def test_download_with_md5_url(mirror, transport, out_dir):
	output = out_dir / "nested" / "file.xml.gz"

	result = download_file(
		transport,
		mirror.url + "file.xml.gz",
		output,
		md5_url=mirror.url + "file.xml.gz.md5",
	)

	assert result == output
	assert output.read_bytes() == COMPRESSED
	assert list(output.parent.iterdir()) == [output]


def test_download_reports_progress(mirror, transport, out_dir):
	chunks = []

	download_file(transport, mirror.url + "file.xml.gz", out_dir / "file.xml.gz", progress=chunks.append)

	assert sum(chunks) == len(COMPRESSED)


def test_uncompress_verifies_compressed_bytes(mirror, transport, out_dir):
	output = out_dir / "file.xml"

	download_file(
		transport,
		mirror.url + "file.xml.gz",
		output,
		expected_md5=DIGEST,
		uncompress=True,
	)

	assert output.read_bytes() == CONTENT
	assert list(out_dir.iterdir()) == [output]


@pytest.mark.parametrize("uncompress", [False, True])
def test_checksum_mismatch_leaves_nothing(mirror, transport, out_dir, uncompress):
	output = out_dir / "bad.xml.gz"

	with pytest.raises(ChecksumError):
		download_file(
			transport,
			mirror.url + "bad.xml.gz",
			output,
			md5_url=mirror.url + "bad.xml.gz.md5",
			uncompress=uncompress,
		)

	assert list(out_dir.iterdir()) == []


def test_existing_output_is_kept(mirror, transport, out_dir):
	output = out_dir / "file.xml.gz"
	output.write_bytes(b"cached")

	download_file(transport, mirror.url + "file.xml.gz", output)

	assert output.read_bytes() == b"cached"


def test_overwrite(mirror, transport, out_dir):
	output = out_dir / "file.xml.gz"
	output.write_bytes(b"stale")

	download_file(transport, mirror.url + "file.xml.gz", output, overwrite=True)

	assert output.read_bytes() == COMPRESSED


def test_missing_file_raises(mirror, transport, out_dir):
	with pytest.raises(HTTPError) as info:
		download_file(transport, mirror.url + "missing.xml.gz", out_dir / "x")

	assert info.value.status == 404
	assert list(out_dir.iterdir()) == []
