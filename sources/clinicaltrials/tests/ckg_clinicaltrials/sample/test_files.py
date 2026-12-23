import zipfile

import pytest

from ckg_clinicaltrials.sample import UnexpectedFileError, keep_trial, member_nct_id, sample_zip

from ..conftest import encode, nct_id, read_zip, studies_zip, study


@pytest.fixture
def source(tmp_path):
	path = tmp_path / "source.zip"
	path.write_bytes(studies_zip([study(number) for number in range(200)]))

	return path


def test_keeps_the_sampled_trials_byte_for_byte(source, tmp_path):
	target = tmp_path / "target.zip"
	result = sample_zip(source, target, 0.2)
	wanted = [study(number) for number in range(200) if keep_trial(f"NCT{number:08d}", 0.2)]

	assert (result.trials, result.kept_trials) == (200, len(wanted))
	assert 0 < len(wanted) < 200
	assert read_zip(target) == {f"{nct_id(value)[-2:]}/{nct_id(value)}.json": encode(value) for value in wanted}


def test_is_reproducible_and_nests(source, tmp_path):
	first, second, nested = (tmp_path / name for name in ("a.zip", "b.zip", "c.zip"))
	sample_zip(source, first, 0.1)
	sample_zip(source, second, 0.3)
	sample_zip(second, nested, 0.1)

	assert first.read_bytes() == nested.read_bytes()


def test_member_nct_id():
	assert member_nct_id("35/NCT03832335.json") == "NCT03832335"

	with pytest.raises(UnexpectedFileError):
		member_nct_id("Contents.txt")


def test_rejects_what_is_not_a_zip_of_studies(tmp_path):
	path = tmp_path / "bad.zip"
	path.write_bytes(b"<html>")

	with pytest.raises(UnexpectedFileError):
		sample_zip(path, tmp_path / "out.zip", 0.5)

	with zipfile.ZipFile(path, "w") as archive:
		archive.writestr("readme.txt", "hello")

	with pytest.raises(UnexpectedFileError, match="readme.txt"):
		sample_zip(path, tmp_path / "out.zip", 0.5)
