import zipfile

import pytest

from ckg_utils.http import HTTPTransport
from ckg_reporter.download import ExporterClient, ExporterMirrorServer, Manifest, SampleMismatchError, fetch_mirror
from ckg_reporter.sample import keep_project
from ckg_reporter.sample.files import UnexpectedFileError

from ..conftest import PATENT_CSV, STUDY_CSV, entry, project_csv


def client(server):
	return ExporterClient(server.url, HTTPTransport(min_request_interval=0, retry_delay=0, max_retries=0))


def read(path, name):
	with zipfile.ZipFile(path) as archive:
		return archive.read(name).decode("utf-8")


def test_whole_copy(site, tmp_path):
	out = tmp_path / "out"

	with ExporterMirrorServer(site.root) as server:
		result = fetch_mirror(client(server), out)

	assert len(result.written) == 4 and not result.skipped
	assert all((out / path).read_bytes() == (site.root / path).read_bytes() for path in result.written)

	manifest = Manifest.load(out)
	assert manifest.sample is None
	assert manifest.files["files/EXPPL/RePORTER_PUBLNK_C_2024.zip"]["entry"]["file_size"] == "~1MB"


def test_sampled_copy_keeps_link_tables_whole(site, tmp_path):
	out = tmp_path / "out"

	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(client(server), out, rate=0.25, salt="s")

	link = "files/EXPPL/RePORTER_PUBLNK_C_2024.zip"
	assert (out / link).read_bytes() == (site.root / link).read_bytes()

	record = Manifest.load(out).files["files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip"]
	text = read(out / "files/EXPPRJ/RePORTER_PRJ_C_FY2024.zip", "RePORTER_PRJ_C_FY2024.csv")
	expected = sum(keep_project(f"R01CA{number:06d}", 0.25, "s") for number in range(200))

	assert record["source_rows"] == 200
	assert record["rows"] == expected == text.count('","5R01CA')
	assert Manifest.load(out).sample == {"rate": 0.25, "salt": "s"}


def test_mirror_of_a_sample_samples_again(site, tmp_path):
	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(client(server), tmp_path / "ten", rate=0.5)

	with ExporterMirrorServer(tmp_path / "ten") as server:
		fetch_mirror(client(server), tmp_path / "one", rate=0.1)

	ten = Manifest.load(tmp_path / "ten").files["files/EXPPRJ/RePORTER_PRJ_C_FY2023.zip"]
	one = Manifest.load(tmp_path / "one").files["files/EXPPRJ/RePORTER_PRJ_C_FY2023.zip"]

	assert one["source_rows"] == ten["rows"]
	assert one["rows"] == sum(keep_project(f"R01CA{number:06d}", 0.1) for number in range(200))


def test_rerun_skips_present_files(site, tmp_path):
	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(client(server), tmp_path / "out")
		result = fetch_mirror(client(server), tmp_path / "out")

	assert not result.written and len(result.skipped) == 4


def test_rebuilt_file_is_fetched_again(site, tmp_path):
	out = tmp_path / "out"

	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(client(server), out)

		old = next(file for file in client(server).list_files("PROJECT") if file.key == "2023")
		site.remove(old)
		site.add(
			entry("PROJECT", "EXPPRJ", 2023, "RePORTER_PRJ_C_FY2023_v2.zip", created="2026-06-01T00:00:00"),
			{"RePORTER_PRJ_C_FY2023.csv": project_csv(2023, count=10)},
		)

		result = fetch_mirror(client(server), out)

	assert result.written == result.updated == ("files/EXPPRJ/RePORTER_PRJ_C_FY2023_v2.zip",)
	assert not (out / old.path).exists()
	assert old.path not in Manifest.load(out).files


def test_year_and_group_filters(site, tmp_path):
	with ExporterMirrorServer(site.root) as server:
		result = fetch_mirror(client(server), tmp_path / "out", groups=("PROJECT",), first_year=1990, last_year=2023)

	assert set(result.written) == {
		"files/EXPFND/RePORTER_PRJFUNDING_C_FY1985_FY1999.zip",
		"files/EXPPRJ/RePORTER_PRJ_C_FY2023.zip",
	}


def test_other_sample_settings_are_refused(site, tmp_path):
	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(client(server), tmp_path / "out", rate=0.5, groups=("LINK",))

		with pytest.raises(SampleMismatchError):
			fetch_mirror(client(server), tmp_path / "out", rate=0.1)


def test_a_web_page_in_place_of_a_zip_is_refused(site, tmp_path):
	path = site.root / "files/EXPPL/RePORTER_PUBLNK_C_2024.zip"
	path.write_text("<html>Service unavailable</html>")

	with ExporterMirrorServer(site.root) as server, pytest.raises(UnexpectedFileError, match="did not send a ZIP"):
		fetch_mirror(client(server), tmp_path / "out", groups=("LINK",))

	assert not list((tmp_path / "out").rglob("*.zip*"))


def test_clinical_studies_and_patents_are_copied_whole(site, tmp_path):
	site.add_whole("CLINICALSTUDY", STUDY_CSV)
	site.add_whole("PATENT", PATENT_CSV)

	with ExporterMirrorServer(site.root) as server:
		result = fetch_mirror(client(server), tmp_path / "out", rate=0.25, first_year=2024)

	for path in ("files/EXPCS/ClinicalStudies.csv", "files/EXPPAT/Patents.csv"):
		assert path in result.written
		assert (tmp_path / "out" / path).read_bytes() == (site.root / path).read_bytes()

	record = Manifest.load(tmp_path / "out").files["files/EXPPAT/Patents.csv"]
	assert (record["group"], record["key"], record["created"]) == ("PATENT", "1", "2026-12-20T19:30:35.309Z")
	assert "rows" not in record


def test_a_whole_file_is_fetched_again_when_nih_rewrites_it(site, tmp_path):
	site.add_whole("PATENT", PATENT_CSV)

	with ExporterMirrorServer(site.root) as server:
		fetch_mirror(client(server), tmp_path / "out", groups=("PATENT",))
		assert fetch_mirror(client(server), tmp_path / "out", groups=("PATENT",)).skipped == ("files/EXPPAT/Patents.csv",)

	site.add_whole("PATENT", PATENT_CSV, created="2026-12-21T19:30:35.309Z")

	with ExporterMirrorServer(site.root) as server:
		result = fetch_mirror(client(server), tmp_path / "out", groups=("PATENT",))

	assert result.written == result.updated == ("files/EXPPAT/Patents.csv",)


def test_a_whole_file_without_its_header_is_an_error(site, tmp_path):
	site.add_whole("PATENT", "<html>Not found</html>\n")

	with ExporterMirrorServer(site.root) as server, pytest.raises(UnexpectedFileError, match="expected CSV"):
		fetch_mirror(client(server), tmp_path / "out", groups=("PATENT",))

	assert not (tmp_path / "out" / "files/EXPPAT/Patents.csv").exists()
