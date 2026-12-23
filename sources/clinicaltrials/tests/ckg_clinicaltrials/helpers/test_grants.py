import pytest

from ckg_clinicaltrials.helpers import core_project_num


@pytest.mark.parametrize(
	("grant_id", "core"),
	[
		("R01CA123456", "R01CA123456"),
		("5R01CA123456-07A1", "R01CA123456"),
		(" p30ca016672 ", "P30CA016672"),
		("UL1RR024989", "UL1RR024989"),
		# Contracts: RePORTER's core number is the part before the first "-".
		("N01CM62208", "N01CM62208"),
		("N01CM37008-9-0-0", "N01CM37008"),
		("271201400069C-0-0-1", "271201400069C"),
		("75N91020C00043-0-9999-1", "75N91020C00043"),
		# Not a project number.
		("577", None),
		("2026A", None),
		("R01CA12345678", None),
		("", None),
	],
)
def test_core_project_num(grant_id, core):
	assert core_project_num(grant_id) == core
