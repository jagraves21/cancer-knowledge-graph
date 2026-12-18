"""Decide which projects belong to a sample.

A project is kept when a hash of its core project number (such as
``R01CA123456``) falls below the rate (see ``ckg_utils.sample``). Every
fiscal year of a project, and every row that names it, is therefore
kept or dropped together, and a smaller rate keeps a subset of a
larger one.
"""

import re

from ckg_utils.sample import keep


# A grant's full number: application type, activity code, institute,
# serial number, then "-" support year and suffix, such as
# 5R01CA123456-07A1. Its core number is the part in the group.
GRANT_NUMBER = re.compile(r"^\d?([A-Z][A-Z0-9]{2}[A-Z]{2}\d{6})(?:-|$)")


def core_project_num(full_project_num):
	"""Return the core project number of a full one.

	``"5R01CA123456-07A1"`` gives ``"R01CA123456"``. A number that is not
	a grant number, such as a contract's ``"75N91024D00003-0-759102400001-1"``,
	gives the part before its first ``-``. This matches ``CORE_PROJECT_NUM``
	in NIH's project files for grants and contracts; files without that
	column, such as the 1985 to 1999 funding update, need it.
	"""
	text = full_project_num.strip()
	match = GRANT_NUMBER.match(text)

	if match:
		return match.group(1)

	return text.split("-", 1)[0]


def keep_project(core_project_num, rate, salt=""):
	"""Return whether the project is in the sample of the given ``rate`` (0 to 1).

	Raises:
		ValueError: If ``rate`` is outside 0 to 1.
	"""
	return keep(core_project_num, rate, salt)
