import gzip
import io

import pytest

from ckg_pubtator3.download import FILES, GENE_INFO, GENES, RELATIONS, PubTatorClient, fetch


# Cut-down copies of NCBI's files. The disease is chronic myeloid leukemia (D015464), except in
# paper 9, where it is not a cancer.
RELATION_ROWS = [
	"1\tassociate\tDisease|MESH:D015464\tGene|25",
	"1\ttreat\tChemical|MESH:D000068877\tDisease|MESH:D015464",
	# Paper 2: "Ph" read as PAH, and "ER" as EREG.
	"2\tassociate\tDisease|MESH:D015464\tGene|5053",
	"2\tassociate\tDisease|MESH:D015464\tGene|2069",
	# Paper 3 names both EREG itself and "ER"; paper 4 has "ER" and a curated link to EREG.
	"3\tassociate\tDisease|MESH:D015464\tGene|2069",
	"4\tassociate\tDisease|MESH:D015464\tGene|2069",
	# Paper 5: once "ER" is ESR1, the first relation ties it to itself and the second repeats the third.
	"5\tassociate\tGene|2069\tGene|2099",
	"5\tassociate\tDisease|MESH:D015464\tGene|2069",
	"5\tassociate\tDisease|MESH:D015464\tGene|2099",
	# Papers 6 and 7: "Ph1" is the Philadelphia chromosome, but "PH1" is a disease of AGXT.
	"6\tassociate\tDisease|MESH:D015464\tGene|189",
	"7\tassociate\tDisease|MESH:D015464\tGene|189",
	"8\tcause\tDisease|MESH:D015464\tProteinMutation|RS#:121913459;HGVS:p.T315I;CorrespondingGene:25",
	"9\tassociate\tDisease|OMIM:259900\tGene|189",
]
GENE_ROWS = [
	"1\tGene\t25\tBCR-ABL|ABL1\tPubTator3",
	"2\tGene\t5053\tPh|Philadelphia chromosome\tPubTator3",
	"2\tGene\t2069\tER+|estrogen receptors.\tPubTator3|MESH",
	"3\tGene\t2069\tER|epiregulin\tPubTator3",
	"4\tGene\t2069\tER\tPubTator3|gene2pubmed",
	"5\tGene\t2069\tER\tPubTator3",
	"5\tGene\t2099\tESR1\tPubTator3",
	"6\tGene\t189\tPh1\tPubTator3",
	"7\tGene\t189\tPH1\tPubTator3",
	'9\tGene\t189\t"AGXT\tPubTator3',
]
GENE_INFO_ROWS = [
	"#tax_id\tGeneID\tSymbol\tdescription\ttype_of_gene\tFull_name_from_nomenclature_authority",
	"9606\t2099\tESR1\testrogen receptor 1\tprotein-coding\testrogen receptor 1",
	"9606\t25\tABL1\tABL proto-oncogene 1\tprotein-coding\tABL proto-oncogene 1, non-receptor tyrosine kinase",
	"9606\t100\tNEW1\tnew gene\t-\t-",
]


def gz(rows):
	return gzip.compress("".join(f"{row}\n" for row in rows).encode())


class FakeResponse(io.BytesIO):
	def __init__(self, body, headers):
		super().__init__(body)
		self.headers = headers


class FakeSite:
	"""Stands in for an ``HTTPTransport`` and NCBI's site behind it.

	Change ``bodies`` to serve other bytes and ``modified`` to serve
	other times, both by file name. ``urls`` lists what was asked for.
	"""

	def __init__(self):
		self.bodies = {RELATIONS: gz(RELATION_ROWS), GENES: gz(GENE_ROWS), GENE_INFO: gz(GENE_INFO_ROWS)}
		self.modified = dict.fromkeys(FILES, "Sun, 20 Dec 2026 09:31:38 GMT")
		self.urls = []

	def stream(self, url):
		self.urls.append(url)
		name = url.rpartition("/")[2]
		headers = {"Content-Length": str(len(self.bodies[name])), "Last-Modified": self.modified[name]}

		return FakeResponse(self.bodies[name], headers)


@pytest.fixture
def site():
	return FakeSite()


@pytest.fixture
def client(site):
	return PubTatorClient("http://site.test/", site)


@pytest.fixture
def source(client, tmp_path):
	"""A fetched directory."""
	fetch(client, tmp_path / "raw")

	return tmp_path / "raw"
