import io
import warnings

import pytest

from ckg_pubmed.files import (
	DEFAULT_DOCTYPE,
	UnsupportedDTDWarning,
	check_dtd,
	dtd_name,
	find_doctype,
	peek_doctype,
)


# The two DOCTYPE forms seen in the 2026 bulk files.
PUBLIC = (
	'<!DOCTYPE PubmedArticleSet PUBLIC "-//NLM//DTD PubMedArticle, 1st January 2025//EN" '
	'"https://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_250101.dtd">'
)
SYSTEM = '<!DOCTYPE PubmedArticleSet SYSTEM "http://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_250101.dtd">'


@pytest.mark.parametrize("doctype", [PUBLIC, SYSTEM, DEFAULT_DOCTYPE])
def test_find_and_name(doctype):
	head = f'<?xml version="1.0" encoding="utf-8"?>\n{doctype}\n<PubmedArticleSet>'.encode()

	assert find_doctype(head) == doctype
	assert dtd_name(doctype) == "pubmed_250101.dtd"


def test_no_doctype():
	assert find_doctype(b"<PubmedArticleSet>") is None
	assert dtd_name(None) is None


def test_check_supported_is_silent():
	with warnings.catch_warnings():
		warnings.simplefilter("error")

		assert check_dtd(PUBLIC) == "pubmed_250101.dtd"
		assert check_dtd(None) is None


def test_check_unsupported_warns():
	with pytest.warns(UnsupportedDTDWarning, match="pubmed_270101.dtd in x.xml.gz is not a supported"):
		assert check_dtd(SYSTEM.replace("250101", "270101"), "x.xml.gz") == "pubmed_270101.dtd"


def test_peek_doctype_replays_stream():
	document = f"{PUBLIC}\n<a>{'x' * 10000}</a>".encode()

	doctype, stream = peek_doctype(io.BytesIO(document))

	assert doctype == PUBLIC
	assert stream.read(10) + stream.read(5000) + stream.read() == document
