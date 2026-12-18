import pytest

from ckg_utils.sample import keep
from ckg_reporter.sample import core_project_num, keep_project


@pytest.mark.parametrize(
	("full", "core"),
	[
		("5R01CA123456-07A1", "R01CA123456"),
		("1R21RR012635-01", "R21RR012635"),
		("R01CA123456", "R01CA123456"),
		("1Z01AI000352-03\t", "Z01AI000352"),
		("75N91024D00003-0-759102400001-1", "75N91024D00003"),
		("261201600006I-P00012-26100001-1", "261201600006I"),
		("NHD23002001_24-2388-0-0-1", "NHD23002001_24"),
	],
)
def test_core_project_num(full, core):
	assert core_project_num(full) == core


def test_keep_project_uses_the_shared_hash():
	projects = [f"R01CA{number:06d}" for number in range(500)]

	assert [keep_project(project, 0.3, "s") for project in projects] == [keep(project, 0.3, "s") for project in projects]
