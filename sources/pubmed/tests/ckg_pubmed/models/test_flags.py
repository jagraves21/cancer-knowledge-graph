import pytest

from ckg_pubmed.models import yn


@pytest.mark.parametrize(("value", "expected"), [("Y", True), ("N", False), (None, None)])
def test_yn(value, expected):
	assert yn(value) is expected


@pytest.mark.parametrize("value", ["y", "n", "", "Yes", "1"])
def test_yn_rejects_other_values(value):
	with pytest.raises(ValueError, match="Expected 'Y' or 'N'"):
		yn(value)
