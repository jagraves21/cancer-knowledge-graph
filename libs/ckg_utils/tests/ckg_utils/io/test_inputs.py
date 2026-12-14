import gzip
import io

import pytest

from ckg_utils.io import is_gzip, is_gzip_file, open_input, read_input


DATA = b"<PubmedArticleSet/>"


def test_is_gzip():
	assert is_gzip(gzip.compress(DATA))
	assert not is_gzip(DATA)
	assert not is_gzip("text")


def test_is_gzip_file_ignores_extension(tmp_path):
	path = tmp_path / "no_extension"
	path.write_bytes(gzip.compress(DATA))

	assert is_gzip_file(path)


@pytest.mark.parametrize("compress", [False, True])
@pytest.mark.parametrize("as_str", [False, True])
def test_paths(tmp_path, compress, as_str):
	path = tmp_path / ("data.xml.gz" if compress else "data.xml")
	path.write_bytes(gzip.compress(DATA) if compress else DATA)

	assert read_input(str(path) if as_str else path) == DATA


def test_gzip_detected_without_gz_extension(tmp_path):
	path = tmp_path / "data.xml"
	path.write_bytes(gzip.compress(DATA))

	assert read_input(path) == DATA


@pytest.mark.parametrize("payload", [DATA, gzip.compress(DATA), bytearray(DATA)])
def test_bytes(payload):
	assert read_input(payload) == DATA


def test_file_object_is_not_closed():
	stream = io.BytesIO(DATA)

	with open_input(stream) as opened:
		assert opened is stream

	assert not stream.closed


def test_path_stream_is_closed(tmp_path):
	path = tmp_path / "data.xml"
	path.write_bytes(DATA)

	with open_input(path) as stream:
		pass

	assert stream.closed


def test_text_stream_is_encoded():
	assert read_input(io.StringIO("café")) == "café".encode("utf-8")


def test_missing_path(tmp_path):
	with pytest.raises(FileNotFoundError):
		read_input(tmp_path / "missing.xml")


def test_directory(tmp_path):
	with pytest.raises(IsADirectoryError):
		read_input(tmp_path)


def test_bad_type():
	with pytest.raises(TypeError):
		read_input(123)
