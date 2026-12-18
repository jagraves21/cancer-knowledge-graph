import csv
import io
import zipfile

import pytest

from ckg_reporter.sample import keep_project, sample_zip
from ckg_reporter.sample.files import UnexpectedFileError

from ..conftest import funding_csv, project_csv, write_zip


def members(path):
	with zipfile.ZipFile(path) as archive:
		return {info.filename: archive.read(info) for info in archive.infolist()}


def rows(data):
	return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def test_rate_one_copies_every_member_byte_for_byte(tmp_path):
	source = write_zip(tmp_path / "in.zip", {"a.csv": project_csv(2024), "b.csv": funding_csv(1985)})

	result = sample_zip(source, tmp_path / "out.zip", 1)

	assert result.rows == result.kept_rows == 400
	assert members(tmp_path / "out.zip") == members(source)


def test_keeps_only_sampled_projects_with_records_intact(tmp_path):
	source = write_zip(tmp_path / "in.zip", {"a.csv": project_csv(2024)})

	result = sample_zip(source, tmp_path / "out.zip", 0.3, salt="x")
	kept = rows(members(tmp_path / "out.zip")["a.csv"])
	expected = [row for row in rows(members(source)["a.csv"]) if keep_project(row["CORE_PROJECT_NUM"], 0.3, "x")]

	assert result.rows == 200
	assert result.kept_rows == len(kept) == len(expected)
	assert kept == expected
	assert any("\r\n" in row["PROJECT_TERMS"] for row in kept)


def test_funding_file_is_sampled_by_its_full_project_number(tmp_path):
	source = write_zip(tmp_path / "in.zip", {"f.csv": funding_csv(1985)})

	sample_zip(source, tmp_path / "out.zip", 0.3)
	kept = {row["FULL_PROJECT_NUM"][1:12] for row in rows(members(tmp_path / "out.zip")["f.csv"])}

	assert kept == {f"R01CA{number:06d}" for number in range(200) if keep_project(f"R01CA{number:06d}", 0.3)}


def test_output_is_reproducible(tmp_path):
	source = write_zip(tmp_path / "in.zip", {"a.csv": project_csv(2024)})

	sample_zip(source, tmp_path / "one.zip", 0.2)
	sample_zip(source, tmp_path / "two.zip", 0.2)

	assert (tmp_path / "one.zip").read_bytes() == (tmp_path / "two.zip").read_bytes()


def test_rejects_a_file_without_a_project_column(tmp_path):
	source = write_zip(tmp_path / "in.zip", {"l.csv": '"PMID","PROJECT_NUMBER"\r\n"1","R01CA000001"\r\n'})

	with pytest.raises(UnexpectedFileError, match="CORE_PROJECT_NUM"):
		sample_zip(source, tmp_path / "out.zip", 0.5)


def test_rejects_a_file_that_is_not_a_zip(tmp_path):
	source = tmp_path / "in.zip"
	source.write_text("<html>Not found</html>")

	with pytest.raises(UnexpectedFileError, match="not a ZIP"):
		sample_zip(source, tmp_path / "out.zip", 0.5)
