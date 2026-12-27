import pytest

from ckg_chembl.download import RESOURCES, ChemblClient
from ckg_chembl.download.client import TARGETS


class Reply:
	def __init__(self, body):
		self.body = body

	def get(self, url, params=None, received=None):
		return self.body


def test_release(site):
	assert site.client().release() == ("ChEMBL_37", "2026-05-01")


def test_pages(site):
	records, total = site.client().page(RESOURCES[0], 240, 100)

	assert (len(records), total) == (10, 250)
	assert set(records[0]) == set(RESOURCES[0].fields)
	assert site.client().count(RESOURCES[1]) == 120


def test_pages_of_chosen_records(site):
	records, total = site.client().page(TARGETS, 0, 50, keys=["CHEMBL100", "CHEMBL101"])

	assert total == 2
	assert [record["target_chembl_id"] for record in records] == ["CHEMBL100", "CHEMBL101"]


@pytest.mark.parametrize("body, message", [
	(b"<html>Sorry</html>", "did not send JSON"),
	(b"[]", "did not send a JSON object"),
	(b"{}", "sent no molecules"),
])
def test_an_unexpected_reply_is_an_error(body, message):
	with pytest.raises(ValueError, match=message):
		ChemblClient("http://site.test/", Reply(body)).page(RESOURCES[0], 0, 100)


@pytest.mark.network
def test_the_real_site():
	client = ChemblClient()

	assert client.release()[0].startswith("ChEMBL_")

	for resource in RESOURCES:
		keys = ["CHEMBL203", "CHEMBL1862"] if resource.named_by else None
		records, total = client.page(resource, 0, 2, keys=keys)
		assert total == 2 if keys else total > 1000
		assert set(resource.fields) <= set(records[0])
