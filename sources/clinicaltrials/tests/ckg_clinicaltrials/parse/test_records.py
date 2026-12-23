import zipfile

import pytest

from ckg_clinicaltrials.parse import TrialParseError, iter_trials

from ..conftest import encode, studies_zip, study


def test_yields_every_trial(tmp_path):
	path = tmp_path / "studies.zip"
	path.write_bytes(studies_zip([study(1), study(2)]))

	assert list(iter_trials(path)) == [study(1), study(2)]


@pytest.mark.parametrize("body", [b"<html>", b"[]", b"{}", encode(study(2))])
def test_rejects_a_file_that_is_not_its_trial(tmp_path, body):
	path = tmp_path / "studies.zip"

	with zipfile.ZipFile(path, "w") as archive:
		archive.writestr("01/NCT00000001.json", body)

	with pytest.raises(TrialParseError, match="01/NCT00000001.json"):
		list(iter_trials(path))
