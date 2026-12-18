from ckg_reporter.download import ExporterClient, ExporterFile, ExporterMirrorServer

from ..conftest import entry


def test_file_from_entry():
	file = ExporterFile.from_entry(entry("PROJECT", "EXPFND", 1985, "F.zip", to_year=1999))

	assert (file.group, file.doc_type, file.key, file.first_year, file.last_year) == ("PROJECT", "EXPFND", "1985", 1985, 1999)
	assert file.path == "files/EXPFND/F.zip"


def test_covers():
	single = ExporterFile.from_entry(entry("PROJECT", "EXPPRJ", 2024, "P.zip"))
	span = ExporterFile.from_entry(entry("PROJECT", "EXPFND", 1985, "F.zip", to_year=1999))

	assert single.covers() and single.covers(2024, 2024) and not single.covers(2025) and not single.covers(None, 2023)
	assert span.covers(1990, 1990) and span.covers(1999) and not span.covers(2000)


def test_download_url():
	client = ExporterClient("https://example.org")
	file = ExporterFile.from_entry(entry("LINK", "EXPPL", 2024, "L.zip"))

	assert client.download_url(file) == "https://example.org/services/exporter/DownloadFromDocService?DocType=EXPPL&KeyId=2024"


def test_list_files_oldest_first(site):
	with ExporterMirrorServer(site.root) as server:
		files = ExporterClient(server.url).list_files("PROJECT")

	assert [(file.doc_type, file.first_year) for file in files] == [("EXPFND", 1985), ("EXPPRJ", 2023), ("EXPPRJ", 2024)]
