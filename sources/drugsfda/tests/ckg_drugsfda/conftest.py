import io
import zipfile

import pytest

from ckg_drugsfda.download import DrugsClient, fetch


# A cut-down copy of the FDA's tables: Gleevec's two applications, a generic with only a
# tentative approval, and an application whose approval has no known date.
TABLES = {
	"Applications": [
		"ApplNo\tApplType\tApplPublicNotes\tSponsorName",
		"021588\tNDA\t\tNOVARTIS",
		"021335\tNDA\t\tNOVARTIS",
		"209334\tANDA\tConsolidated into ANDA 204960.\tHENGRUI PHARMA",
		"060904\tANDA\t\tLILLY",
	],
	"Products": [
		"ApplNo\tProductNo\tForm\tStrength\tReferenceDrug\tDrugName\tActiveIngredient\tReferenceStandard",
		"021335\t002\tCAPSULE;ORAL\tEQ 100MG BASE\t1\tGLEEVEC\tIMATINIB MESYLATE\t0",
		"021335\t001\tCAPSULE;ORAL\tEQ 50MG BASE\t1\tGLEEVEC\tIMATINIB MESYLATE\t0",
		"021588\t001\tTABLET;ORAL\tEQ 100MG BASE\t1\tGLEEVEC\tIMATINIB MESYLATE \t0",
		'060904\t001\tVIAL\t5%;"10%"\t0\tMIXTURE\tALCOHOL; DEXTROSE\t0',
	],
	"MarketingStatus": [
		"MarketingStatusID\tApplNo\tProductNo",
		"3\t021335\t001",
		"3\t021335\t002",
		"1\t021588\t001",
	],
	"MarketingStatus_Lookup": [
		"MarketingStatusID\tMarketingStatusDescription",
		"1\tPrescription",
		"3\tDiscontinued",
	],
	"Submissions": [
		"ApplNo\tSubmissionClassCodeID\tSubmissionType\tSubmissionNo\tSubmissionStatus\tSubmissionStatusDate\t"
		"SubmissionsPublicNotes\tReviewPriority",
		"021335\t2\tSUPPL\t10\tAP\t2003-05-20 00:00:00\t\tPRIORITY",
		"021335\t2\tSUPPL\t4\tAP\t2002-02-01 00:00:00\t\tPRIORITY",
		"021335\t7\tORIG\t2\tAP\t2004-01-01 00:00:00\t\tSTANDARD",
		"021335\t7\tORIG\t1\tAP\t2001-05-10 00:00:00\t\tPRIORITY",
		"021588\t12\tORIG\t1\tAP\t2003-04-18 00:00:00\t\tPRIORITY",
		"209334\t\tORIG\t1\tTA\t2018-01-01 00:00:00\t\tSTANDARD",
		"060904\t\tORIG\t1\tAP\t1900-01-01 00:00:00\t\t",
	],
	"SubmissionClass_Lookup": [
		"SubmissionClassCodeID\tSubmissionClassCode\tSubmissionClassCodeDescription",
		"2\tEFFICACY\tEfficacy",
		"7\tTYPE 1\tType 1 - New Molecular Entity",
		"12\tTYPE 3\tType 3 - New Dosage Form",
	],
	"SubmissionPropertyType": [
		"ApplNo\tSubmissionType\tSubmissionNo\tSubmissionPropertyTypeCode\tSubmissionPropertyTypeID",
		"021335\tSUPPL     \t4\tOrphan\t5",
		"021335\tSUPPL     \t4\tNull\t7",
		"021335\tORIG      \t1\tNull\t0",
	],
}


def drugs_zip(tables):
	"""The tables as the FDA zips them."""
	buffer = io.BytesIO()

	with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
		for name, lines in tables.items():
			archive.writestr(f"{name}.txt", "".join(f"{line}\r\n" for line in lines).encode("cp1252"))

	return buffer.getvalue()


class FakeResponse(io.BytesIO):
	def __init__(self, body, headers):
		super().__init__(body)
		self.headers = headers
		self.sent = 0

	def read(self, size=-1):
		chunk = super().read(size)
		self.sent += len(chunk)

		return chunk


class FakeSite:
	"""Stands in for an ``HTTPTransport`` and the FDA's site behind it.

	Set ``body`` to serve other bytes and ``modified`` to serve another
	time. ``sent`` is how many bytes the last response gave.
	"""

	def __init__(self):
		self.body = drugs_zip(TABLES)
		self.modified = "Tue, 22 Dec 2026 12:31:34 GMT"
		self.urls = []
		self.response = None

	@property
	def sent(self):
		return self.response.sent

	def stream(self, url):
		self.urls.append(url)
		headers = {"Content-Length": str(len(self.body)), "Last-Modified": self.modified}
		self.response = FakeResponse(self.body, headers)

		return self.response


@pytest.fixture
def tables():
	"""The sample tables, as lists of lines a test can change."""
	return {name: list(lines) for name, lines in TABLES.items()}


@pytest.fixture
def site():
	return FakeSite()


@pytest.fixture
def client(site):
	return DrugsClient("http://site.test/", site)


@pytest.fixture
def source(client, tmp_path):
	"""A fetched directory."""
	fetch(client, tmp_path / "raw")

	return tmp_path / "raw"
