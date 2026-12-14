import hashlib

import pytest

from ckg_utils.download import (
	ChecksumError,
	format_md5_sidecar,
	md5_file,
	parse_md5,
	verify_md5,
)


DATA = b"some bytes" * 1000
DIGEST = hashlib.md5(DATA).hexdigest()


@pytest.fixture
def data_file(tmp_path):
	path = tmp_path / "file.xml.gz"
	path.write_bytes(DATA)

	return path


def test_md5_file(data_file):
	assert md5_file(data_file, chunk_size=7) == DIGEST


@pytest.mark.parametrize(
	"text",
	[
		f"MD5(file.xml.gz)= {DIGEST}\n",
		f"{DIGEST}  file.xml.gz\n",
		f"file.xml.gz {DIGEST}",
		DIGEST.upper(),
	],
)
def test_parse_md5_formats(text):
	assert parse_md5(text) == DIGEST


@pytest.mark.parametrize("text", ["", "no digest here", f"{DIGEST} {DIGEST}"])
def test_parse_md5_rejects(text):
	with pytest.raises(ValueError):
		parse_md5(text)


def test_sidecar_round_trip():
	text = format_md5_sidecar("file.xml.gz", DIGEST.upper())

	assert text == f"MD5(file.xml.gz)= {DIGEST}\n"
	assert parse_md5(text) == DIGEST


def test_verify_md5(data_file):
	assert verify_md5(data_file, DIGEST.upper()) == DIGEST


def test_verify_md5_mismatch(data_file):
	with pytest.raises(ChecksumError) as info:
		verify_md5(data_file, "0" * 32)

	assert info.value.actual == DIGEST
