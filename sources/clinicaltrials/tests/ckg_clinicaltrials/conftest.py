import io
import json
import zipfile
from urllib.parse import parse_qs, urlsplit

import pytest

from ckg_utils.http import HTTPError

from ckg_clinicaltrials.download import TrialsClient


def study(number, year=2024):
	"""A small study in the site's JSON, with text outside ASCII."""
	return {
		"protocolSection": {
			"identificationModule": {"nctId": f"NCT{number:08d}", "briefTitle": f"Étude {number}"},
			"statusModule": {"studyFirstPostDateStruct": {"date": f"{year}-03-05", "type": "ACTUAL"}},
		},
		"hasResults": False,
	}


def encode(value):
	return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def nct_id(value):
	return value["protocolSection"]["identificationModule"]["nctId"]


def studies_zip(studies):
	"""The studies as the site zips them."""
	buffer = io.BytesIO()

	with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
		for value in studies:
			name = nct_id(value)
			info = zipfile.ZipInfo(f"{name[-2:]}/{name}.json", date_time=(2026, 12, 22, 5, 0, 4))
			info.compress_type = zipfile.ZIP_DEFLATED
			archive.writestr(info, encode(value))

	return buffer.getvalue()


def read_zip(path):
	"""``{member name: bytes}`` of a ZIP."""
	with zipfile.ZipFile(path) as archive:
		return {name: archive.read(name) for name in archive.namelist()}


class FakeSite:
	"""Stands in for an ``HTTPTransport`` and the site behind it.

	Set ``body`` to serve other bytes as the download, ``total`` to
	report another count, and ``on_download`` to do something meanwhile.
	"""

	def __init__(self, studies, timestamp="2026-12-22T10:00:05"):
		self.studies = studies
		self.timestamp = timestamp
		self.body = None
		self.total = None
		self.on_download = lambda: None
		self.downloads = 0
		self.searches = []

	def get(self, url, params=None, received=None):
		body = self._reply(url, params)

		if received is not None:
			received(len(body))

		return body

	def _reply(self, url, params):
		path = urlsplit(url).path

		if path == "/api/v2/version":
			return encode({"apiVersion": "2.0.5", "dataTimestamp": self.timestamp})

		if path == "/api/v2/stats/size":
			return encode({"totalStudies": len(self.studies) if self.total is None else self.total})

		if path == "/api/v2/studies":
			return self._search(dict(params))

		raise HTTPError(f"No such path: {path}", status=404, url=url)

	def download(self, url, output, progress=None):
		assert parse_qs(urlsplit(url).query) == {"format": ["json.zip"]}

		self.downloads += 1
		self.on_download()
		body = studies_zip(self.studies) if self.body is None else self.body
		output.write_bytes(body)
		progress(len(body))

	def _search(self, params):
		self.searches.append(params)
		start, end = params["filter.advanced"].removeprefix("AREA[StudyFirstPostDate]RANGE[").removesuffix("]").split(",")
		found = [
			value for value in self.studies
			if (start == "MIN" or start <= posted(value)) and (end == "MAX" or posted(value) <= end)
		]
		offset = int(params.get("pageToken", 0))
		after = offset + int(params["pageSize"])
		reply = {"studies": found[offset:after]}

		if params.get("countTotal"):
			reply["totalCount"] = len(found)

		if after < len(found):
			reply["nextPageToken"] = str(after)

		return encode(reply)


def posted(value):
	return value["protocolSection"]["statusModule"]["studyFirstPostDateStruct"]["date"]


@pytest.fixture
def site():
	"""200 studies, half posted in 2023 and half in 2024."""
	return FakeSite([study(number, 2023 + number % 2) for number in range(200)])


@pytest.fixture
def client(site):
	return TrialsClient("http://site.test/", site)
