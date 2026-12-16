from pathlib import Path

import pytest

from ckg_mesh.parse import read_descriptors


FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "desc_sample.xml"


@pytest.fixture(scope="session")
def descriptors():
	"""The records of fixtures/desc_sample.xml, by UI."""
	return read_descriptors(SAMPLE)
