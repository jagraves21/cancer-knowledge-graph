import gzip

import pytest

from ckg_mesh.models import CHECK_TAG, TOPICAL, Descriptor
from ckg_mesh.parse import MeshParseError, iter_descriptors

from ..conftest import SAMPLE


def test_reads_every_record_in_order(descriptors):
	assert list(descriptors) == [
		"D009369",
		"D009370",
		"D002277",
		"D009371",
		"D001943",
		"D008175",
		"D001249",
		"D003920",
		"D005260",
	]


def test_reads_only_the_records_own_fields(descriptors):
	# Concept, term and referred-to names deeper in the record are not the record's.
	assert descriptors["D009369"] == Descriptor("D009369", "Neoplasms", ("C04",), TOPICAL, 1966)
	assert descriptors["D001943"].name == "Breast Neoplasms"
	assert descriptors["D001249"] == Descriptor(
		"D001249", "Asthma", ("C08.127.108", "C08.381.495.108"), TOPICAL
	)


def test_record_without_tree_numbers(descriptors):
	assert descriptors["D005260"] == Descriptor("D005260", "Female", (), CHECK_TAG)


def test_record_without_a_date_has_no_year(descriptors):
	assert descriptors["D001943"].year_introduced is None


def test_reads_gzip_bytes():
	data = gzip.compress(SAMPLE.read_bytes())

	assert len(list(iter_descriptors(data))) == 9


@pytest.mark.parametrize(
	"xml",
	[
		b"<DescriptorRecordSet><DescriptorRecord>",
		b"<DescriptorRecordSet><DescriptorRecord><DescriptorUI>D1</DescriptorUI></DescriptorRecord></DescriptorRecordSet>",
	],
)
def test_rejects_bad_input(xml):
	with pytest.raises(MeshParseError):
		list(iter_descriptors(xml))
